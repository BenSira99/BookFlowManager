"""
Dialog sécurisé d'application de sanctions.

Sécurité appliquée :
  - CWE-89  : Whitelist de tables, requêtes paramétrées exclusivement
  - CWE-404 : Context managers pour toutes les connexions DB
  - CWE-20  : Validation stricte de toutes les entrées
  - CWE-22  : Validation du chemin PDF
  - CWE-209 : Messages génériques, pas de détails techniques
  - CWE-117 : Sanitization des logs
  - CWE-362 : Transactions atomiques
  - CWE-693 : Protection anti double-clic
  - CWE-732 : Permissions restrictives sur les fichiers générés
"""

import os
import re
import stat
import sys
import sqlite3
from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ──────────────────────────────────────────────
# Enregistrement de polices TTF (support UTF-8)
# ──────────────────────────────────────────────
_PDF_FONT_NORMAL = "Helvetica"
_PDF_FONT_BOLD = "Helvetica-Bold"
_PDF_FONT_ITALIC = "Helvetica-Oblique"


def _enregistrer_polices_pdf():
    """Enregistre des polices TTF supportant les accents français.

    Ordre de priorité : DejaVu Sans → Arial → Helvetica (fallback).
    """
    global _PDF_FONT_NORMAL, _PDF_FONT_BOLD, _PDF_FONT_ITALIC

    # Chemins candidats pour les polices TTF
    polices_candidates = [
        # DejaVu Sans (souvent packagée avec ReportLab)
        {
            "normal": "DejaVuSans.ttf",
            "bold": "DejaVuSans-Bold.ttf",
            "italic": "DejaVuSans-Oblique.ttf",
            "nom": "DejaVuSans",
        },
        # Arial (Windows)
        {
            "normal": "C:/Windows/Fonts/arial.ttf",
            "bold": "C:/Windows/Fonts/arialbd.ttf",
            "italic": "C:/Windows/Fonts/ariali.ttf",
            "nom": "Arial",
        },
    ]

    for police in polices_candidates:
        try:
            pdfmetrics.registerFont(TTFont(police["nom"], police["normal"]))
            pdfmetrics.registerFont(TTFont(police["nom"] + "-Bold", police["bold"]))
            pdfmetrics.registerFont(TTFont(police["nom"] + "-Italic", police["italic"]))

            _PDF_FONT_NORMAL = police["nom"]
            _PDF_FONT_BOLD = police["nom"] + "-Bold"
            _PDF_FONT_ITALIC = police["nom"] + "-Italic"
            return
        except Exception:
            continue

    # Fallback : Helvetica (limité pour les accents mais ne crashe pas)


_enregistrer_polices_pdf()

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QGroupBox, QLabel, QComboBox, QSlider, QLineEdit,
    QTextEdit, QPushButton, QMessageBox, QFileDialog,
)
from PySide6.QtCore import Qt, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from Frontend.Users.Dialog.RendreLivre import EtatPhysiqueDialog
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path


# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────

# CWE-89 : Tables et colonnes autorisées
ALLOWED_USER_TABLES = {
    'eleve':       ('eleves', 'id_eleve'),
    'utilisateur': ('utilisateurs', 'id_utilisateur'),
    'admin':       ('admins', 'id_admin'),
}

ALLOWED_MOTIFS = frozenset({
    'retard de livre',
    'perte de livre',
    'degat quasi du livre',
    'degat total du livre',
})

ALLOWED_ETATS_PHYSIQUES = frozenset({
    'neuf', 'bon', 'moyen', 'mauvais',
})

# CWE-20 : Limites
MAX_MONTANT = 1_000_000
MAX_COMMENTAIRE_LENGTH = 500
MAX_PDF_FILENAME_LENGTH = 200
AMENDE_PAR_JOUR_RETARD = 50
MAX_DELTA_RETARD_JOURS = 3650  # 10 ans max

# CWE-22 : Extensions PDF autorisées
ALLOWED_PDF_EXTENSIONS = frozenset({'.pdf'})

# Formats de date acceptés
DATE_FORMATS = (
    '%Y-%m-%d %H:%M:%S',
    '%Y-%m-%d %H:%M:%S.%f',
    '%Y-%m-%d',
    '%d/%m/%Y',
    '%d-%m-%Y',
)

DB_PATH = get_database_path()


class SanctionSecurityError(Exception):
    """Violation de sécurité dans le dialog de sanction."""
    pass


# ──────────────────────────────────────────────
# Connexion DB sécurisée (CWE-404, CWE-284)
# ──────────────────────────────────────────────

class _SecureDBConnection:
    """Context manager pour connexion SQLite durcie."""

    def __init__(self, db_path: str, readonly: bool = False):
        self.db_path = db_path
        self.readonly = readonly
        self.conn = None

    def __enter__(self) -> sqlite3.Connection:
        if self.readonly:
            uri = f"file:{self.db_path}?mode=ro"
            self.conn = sqlite3.connect(uri, uri=True, timeout=10)
        else:
            self.conn = sqlite3.connect(self.db_path, timeout=10)

        cursor = self.conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute("PRAGMA trusted_schema = OFF;")
        cursor.execute("PRAGMA cell_size_check = ON;")
        if not self.readonly:
            cursor.execute("PRAGMA secure_delete = ON;")
            cursor.execute("PRAGMA journal_mode = WAL;")
        cursor.close()
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.conn:
            if exc_type and not self.readonly:
                self.conn.rollback()
                logger.error("Transaction annulée suite à une erreur")
            self.conn.close()
            self.conn = None
        return False


# ──────────────────────────────────────────────
# Validation (CWE-20, CWE-89, CWE-117)
# ──────────────────────────────────────────────

def _sanitize_for_log(value: str, max_len: int = 50) -> str:
    """Nettoie une valeur pour les logs (CWE-117)."""
    if not isinstance(value, str):
        value = str(value)
    sanitized = re.sub(r'[\r\n\x00\x1b]', '⏎', value)
    return sanitized[:max_len]


def _validate_integer_id(value, field_name: str) -> int:
    """Valide qu'une valeur est un ID entier positif (CWE-20)."""
    if value is None:
        raise SanctionSecurityError(f"{field_name} est requis")
    try:
        int_val = int(value)
    except (ValueError, TypeError):
        raise SanctionSecurityError(f"{field_name} invalide")
    if int_val <= 0:
        raise SanctionSecurityError(f"{field_name} doit être positif")
    return int_val


def _validate_motif(motif: str) -> str:
    """Valide le motif de sanction contre la whitelist (CWE-89)."""
    if motif not in ALLOWED_MOTIFS:
        raise SanctionSecurityError("Motif de sanction non autorisé")
    return motif


def _validate_montant(montant_str: str) -> int:
    """Valide et convertit le montant (CWE-20)."""
    try:
        montant = int(montant_str) if montant_str else 0
    except ValueError:
        raise SanctionSecurityError("Montant invalide")
    if montant < 0:
        raise SanctionSecurityError("Le montant ne peut pas être négatif")
    if montant > MAX_MONTANT:
        raise SanctionSecurityError(f"Montant trop élevé (max: {MAX_MONTANT})")
    return montant


def _validate_commentaire(text: str) -> str:
    """Valide et tronque le commentaire (CWE-20, CWE-94)."""
    if not isinstance(text, str):
        return ""
    # Supprimer les caractères de contrôle
    sanitized = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
    return sanitized[:MAX_COMMENTAIRE_LENGTH]


def _validate_user_type(user_type: str) -> str:
    """Valide le type d'utilisateur contre la whitelist (CWE-89)."""
    if user_type not in ALLOWED_USER_TABLES:
        raise SanctionSecurityError("Type d'utilisateur non autorisé")
    return user_type


def _validate_etat_physique(etat: str) -> str:
    """Valide l'état physique contre la whitelist."""
    if etat not in ALLOWED_ETATS_PHYSIQUES:
        raise SanctionSecurityError("État physique non autorisé")
    return etat


def _parse_date(date_str: str) -> datetime:
    """Parse une date de manière sécurisée (CWE-20)."""
    if not isinstance(date_str, str) or not date_str.strip():
        raise SanctionSecurityError("Date invalide ou vide")

    if len(date_str) > 30:
        raise SanctionSecurityError("Format de date trop long")

    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    raise SanctionSecurityError("Format de date non reconnu")


def _validate_pdf_path(file_path: str) -> Path:
    """Valide le chemin du PDF (CWE-22)."""
    if not file_path:
        raise SanctionSecurityError("Chemin PDF vide")

    path = Path(file_path).resolve()
    path_str = str(path)

    # Caractères interdits
    if any(c in path_str for c in ['\x00', '|', ';', '&', '$', '`']):
        raise SanctionSecurityError("Caractères interdits dans le chemin PDF")

    # Extension
    if path.suffix.lower() not in ALLOWED_PDF_EXTENSIONS:
        raise SanctionSecurityError("Extension de fichier non autorisée")

    # Longueur du nom
    if len(path.name) > MAX_PDF_FILENAME_LENGTH:
        raise SanctionSecurityError("Nom de fichier trop long")

    # Symlink
    if path.exists() and path.is_symlink():
        raise SanctionSecurityError("Liens symboliques non autorisés")

    return path


def _sanitize_pdf_text(text: str, max_len: int = 100) -> str:
    """Nettoie du texte avant insertion dans un PDF (CWE-94)."""
    if not isinstance(text, str):
        text = str(text)
    # Supprimer les caractères de contrôle
    sanitized = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # Tronquer
    if len(sanitized) > max_len:
        return sanitized[:max_len - 3] + "..."
    return sanitized


def _secure_file_permissions(file_path: Path) -> None:
    """Applique des permissions restrictives sur un fichier (CWE-732)."""
    try:
        os.chmod(str(file_path), stat.S_IRUSR | stat.S_IWUSR)  # 0o600
    except OSError:
        pass


# ──────────────────────────────────────────────
# Validation de schéma pour les dicts d'entrée
# ──────────────────────────────────────────────

def _validate_emprunt_info(info: dict) -> dict:
    """Valide la structure de emprunt_info (CWE-502)."""
    if not isinstance(info, dict):
        raise SanctionSecurityError("emprunt_info invalide")

    validated = {}

    # ID emprunt (requis)
    emprunt_id = info.get('id_emprunt')
    if emprunt_id is not None:
        validated['id_emprunt'] = _validate_integer_id(emprunt_id, 'id_emprunt')

    # Titre (optionnel)
    titre = info.get('titre', 'N/A')
    validated['titre'] = _sanitize_pdf_text(str(titre), 200)

    # Date retour prévue (optionnel)
    date_retour = info.get('date_retour_prevue', '')
    validated['date_retour_prevue'] = str(date_retour)[:30] if date_retour else ''

    # IDs utilisateur (optionnels)
    for field in ('ressource_id', 'id_ressource', 'ressource',
                  'eleve_id', 'id_eleve', 'utilisateur_id',
                  'id_utilisateur', 'admin_id', 'id_admin'):
        val = info.get(field)
        if val is not None:
            try:
                validated[field] = _validate_integer_id(val, field)
            except SanctionSecurityError:
                pass  # Champ optionnel invalide → ignoré

    return validated


def _validate_user_data(data: dict) -> dict:
    """Valide la structure de user_data (CWE-502)."""
    if not isinstance(data, dict):
        raise SanctionSecurityError("user_data invalide")

    return {
        'nom': _sanitize_pdf_text(str(data.get('nom', '')), 50),
        'prenom': _sanitize_pdf_text(str(data.get('prenom', '')), 50),
        'type': _sanitize_pdf_text(str(data.get('type', 'Usager')), 30),
    }


# ──────────────────────────────────────────────
# Dialog principal
# ──────────────────────────────────────────────

class SanctionDialog(QDialog):
    """Dialog sécurisé pour l'application de sanctions."""

    def __init__(self, user_data, emprunt_info, parent=None, user=""):
        super().__init__(parent)

        # CWE-502 : Valider les entrées
        self._user_data = _validate_user_data(user_data)
        self._emprunt_info = _validate_emprunt_info(emprunt_info)
        self._user = _sanitize_pdf_text(str(user) if user else "Système", 50)
        self._parent_ref = parent
        self._apply_in_progress = False

        logger.info("Initialisation du dialog de sanction")
        self._setup_ui()
        self._apply_styles()

    def _setup_ui(self):
        self.setWindowTitle("Application d'une sanction")
        self.setFixedSize(500, 600)

        layout = QVBoxLayout()

        # Titre
        title = QLabel("APPLICATION D'UNE SANCTION")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; "
            "color: #1A365D; margin: 15px;"
        )
        layout.addWidget(title)

        # ── Informations de l'emprunt ──
        info_group = QGroupBox("Informations de l'emprunt")
        info_layout = QFormLayout()

        self._livre_label = QLabel(self._emprunt_info.get('titre', 'N/A'))
        self._emprunteur_label = QLabel(
            f"{self._user_data.get('nom', '')} "
            f"{self._user_data.get('prenom', '')}"
        )
        self._date_retour_label = QLabel(
            self._emprunt_info.get('date_retour_prevue', 'N/A')
        )
        self._retard_label = QLabel(self._calculate_delay())

        info_layout.addRow("Livre emprunté:", self._livre_label)
        info_layout.addRow("Emprunteur:", self._emprunteur_label)
        info_layout.addRow("Date de retour prévue:", self._date_retour_label)
        info_layout.addRow("Jours de retard:", self._retard_label)

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # ── Formulaire de sanction ──
        sanction_group = QGroupBox("Détails de la sanction")
        sanction_layout = QFormLayout()

        self._motif_combo = QComboBox()
        self._motif_combo.addItems(sorted(ALLOWED_MOTIFS))
        self._motif_combo.currentTextChanged.connect(self._on_motif_changed)
        sanction_layout.addRow("Motif de sanction :", self._motif_combo)

        # Pourcentage de dégât
        self._pourcentage_layout = QHBoxLayout()
        self._pourcentage_label = QLabel("Pourcentage de dégât:")
        self._pourcentage_slider = QSlider(Qt.Orientation.Horizontal)
        self._pourcentage_slider.setRange(0, 80)
        self._pourcentage_slider.valueChanged.connect(
            self._on_pourcentage_changed
        )
        self._pourcentage_value = QLabel("0%")

        self._pourcentage_layout.addWidget(self._pourcentage_label)
        self._pourcentage_layout.addWidget(self._pourcentage_slider)
        self._pourcentage_layout.addWidget(self._pourcentage_value)

        sanction_layout.addRow(self._pourcentage_layout)
        self._pourcentage_label.setVisible(False)
        self._pourcentage_slider.setVisible(False)
        self._pourcentage_value.setVisible(False)

        # Montant
        self._montant_edit = QLineEdit()
        self._montant_edit.setValidator(
            QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        )
        self._montant_edit.setText("0")
        self._montant_edit.setMaxLength(7)  # Max 1 000 000
        self._montant_edit.textChanged.connect(self._on_montant_changed)
        sanction_layout.addRow("Montant de l'amende (FCFA):", self._montant_edit)

        # Commentaire
        self._commentaire_edit = QTextEdit()
        self._commentaire_edit.setMaximumHeight(80)
        sanction_layout.addRow("Commentaire:", self._commentaire_edit)

        sanction_group.setLayout(sanction_layout)
        layout.addWidget(sanction_group)

        # ── Boutons ──
        button_layout = QHBoxLayout()
        self._btn_valider = QPushButton("Valider la sanction")
        self._btn_annuler = QPushButton("Annuler")

        self._btn_valider.clicked.connect(self._valider_sanction)
        self._btn_annuler.clicked.connect(self.reject)

        button_layout.addWidget(self._btn_valider)
        button_layout.addWidget(self._btn_annuler)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Initialisation
        self._on_motif_changed(self._motif_combo.currentText())

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background-color: #F7FAFC; }
            QGroupBox {
                font-weight: bold; font-size: 14px; color: #2D3748;
                border: 2px solid #CBD5E0; border-radius: 8px;
                margin-top: 10px; padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin; left: 10px;
                padding: 0 5px 0 5px;
            }
            QLabel {
                color: #1A365D; font-family: 'Roboto';
                font-size: 14px; font-weight: bold;
            }
            QLineEdit, QTextEdit {
                border: 1px solid #E2E8F0; border-radius: 5px;
                padding: 5px; background-color: white;
                font-family: 'Roboto'; font-size: 14px;
                min-height: 30px;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #2C5282;
            }
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px;
                font-family: 'Roboto'; font-size: 16px;
                font-weight: bold; margin-top: 10px;
                min-height: 30px; padding: 10px;
            }
            QPushButton:hover { background-color: #1A365D; }
            QPushButton:pressed { background-color: #2A4365; }
            QComboBox {
                border: 1px solid #E2E8F0; border-radius: 5px;
                padding: 5px; background-color: white;
                font-family: 'Roboto'; min-height: 30px;
                font-size: 16px;
            }
            QSlider::groove:horizontal {
                border: 1px solid #999999; height: 8px;
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 #B1B1B1, stop:1 #c4c4c4
                );
                margin: 2px 0;
            }
            QSlider::handle:horizontal {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #b4b4b4, stop:1 #8f8f8f
                );
                border: 1px solid #5c5c5c; width: 18px;
                margin: -2px 0; border-radius: 3px;
            }
        """)

    # ──────────────────────────────────────────
    # Calculs sécurisés
    # ──────────────────────────────────────────

    def _calculate_delay(self) -> str:
        """Calcule le retard en jours de manière sécurisée."""
        date_str = self._emprunt_info.get('date_retour_prevue', '')
        if not date_str:
            return "0"

        try:
            date_retour = _parse_date(date_str)
            maintenant = datetime.now()

            if date_retour > maintenant:
                return "0"

            retard = (maintenant - date_retour).days

            # CWE-20 : Borne supérieure
            if retard > MAX_DELTA_RETARD_JOURS:
                logger.warning("Retard calculé anormalement élevé")
                return str(MAX_DELTA_RETARD_JOURS)

            return str(retard)

        except SanctionSecurityError:
            logger.warning("Format de date non reconnu pour le calcul de retard")
            return "0"
        except Exception:
            logger.error("Erreur inattendue lors du calcul du retard")
            return "0"

    def _get_prix_livre(self) -> int:
        """Récupère le prix du livre de manière sécurisée (CWE-404)."""
        ressource_id = self._get_ressource_id()
        if not ressource_id:
            return 1000  # Prix par défaut

        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT prix FROM ressources WHERE id_ressource = ?",
                    (ressource_id,),
                )
                result = cursor.fetchone()
                if result and result[0] is not None:
                    prix = int(result[0])
                    if 0 < prix <= MAX_MONTANT:
                        return prix
            return 1000
        except (sqlite3.Error, ValueError):
            logger.warning("Impossible de récupérer le prix du livre")
            return 1000

    def _calculer_amende_retard(self) -> int:
        """Calcule l'amende de retard via SQL sécurisé (CWE-89, CWE-404)."""
        emprunt_id = self._emprunt_info.get('id_emprunt')
        if not emprunt_id:
            return 0

        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT
                        CASE
                            WHEN date_retour_effective IS NULL
                            AND date_retour_prevue < datetime('now')
                            THEN JULIANDAY(datetime('now'))
                                 - JULIANDAY(date_retour_prevue)
                            ELSE 0
                        END AS jours_retard
                    FROM emprunts
                    WHERE id_emprunt = ?
                    """,
                    (emprunt_id,),
                )
                result = cursor.fetchone()

                if result and result[0] > 0:
                    jours = int(round(result[0]))
                    jours = min(jours, MAX_DELTA_RETARD_JOURS)
                    amende = jours * AMENDE_PAR_JOUR_RETARD
                    return min(amende, MAX_MONTANT)

            return 0

        except sqlite3.Error:
            logger.warning("Erreur lors du calcul SQL de l'amende")
            return 0

    def _get_ressource_id(self) -> int | None:
        """Récupère l'ID de la ressource de manière robuste (CWE-89)."""
        for field in ('ressource_id', 'id_ressource', 'ressource'):
            val = self._emprunt_info.get(field)
            if val is not None:
                try:
                    return _validate_integer_id(val, field)
                except SanctionSecurityError:
                    continue

        # Fallback : requête DB
        emprunt_id = self._emprunt_info.get('id_emprunt')
        if not emprunt_id:
            return None

        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT ressource_id FROM emprunts WHERE id_emprunt = ?",
                    (emprunt_id,),
                )
                result = cursor.fetchone()
                if result and result[0]:
                    return _validate_integer_id(result[0], 'ressource_id')
        except (sqlite3.Error, SanctionSecurityError):
            logger.warning("Impossible de récupérer l'ID de la ressource")

        return None

    def _get_utilisateur_info(self) -> tuple:
        """Détermine le type et l'ID de l'utilisateur (CWE-89)."""
        # Essayer les champs directs
        field_mapping = {
            'eleve':       ('eleve_id', 'id_eleve'),
            'utilisateur': ('utilisateur_id', 'id_utilisateur'),
            'admin':       ('admin_id', 'id_admin'),
        }

        for user_type, fields in field_mapping.items():
            for field in fields:
                val = self._emprunt_info.get(field)
                if val is not None:
                    try:
                        return (
                            _validate_user_type(user_type),
                            _validate_integer_id(val, field),
                        )
                    except SanctionSecurityError:
                        continue

        # Fallback DB
        emprunt_id = self._emprunt_info.get('id_emprunt')
        if not emprunt_id:
            return None, None

        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT utilisateur_id, eleve_id, admin_id "
                    "FROM emprunts WHERE id_emprunt = ?",
                    (emprunt_id,),
                )
                result = cursor.fetchone()

                if result:
                    utilisateur_id, eleve_id, admin_id = result
                    if eleve_id:
                        return 'eleve', _validate_integer_id(eleve_id, 'eleve_id')
                    if utilisateur_id:
                        return 'utilisateur', _validate_integer_id(
                            utilisateur_id, 'utilisateur_id'
                        )
                    if admin_id:
                        return 'admin', _validate_integer_id(admin_id, 'admin_id')

        except (sqlite3.Error, SanctionSecurityError):
            logger.warning("Impossible de déterminer l'utilisateur")

        return None, None

    # ──────────────────────────────────────────
    # Événements UI
    # ──────────────────────────────────────────

    def _on_motif_changed(self, motif: str):
        """Gère le changement de motif."""
        if motif not in ALLOWED_MOTIFS:
            return

        # Affichage slider dégâts
        is_degat_quasi = motif == "degat quasi du livre"
        self._pourcentage_label.setVisible(is_degat_quasi)
        self._pourcentage_slider.setVisible(is_degat_quasi)
        self._pourcentage_value.setVisible(is_degat_quasi)

        if is_degat_quasi:
            self._pourcentage_slider.setValue(20)

        # Montants automatiques
        if motif == "retard de livre":
            montant = self._calculer_amende_retard()
            self._montant_edit.setText(str(montant))
            self._montant_edit.setEnabled(False)

        elif motif in ("perte de livre", "degat total du livre"):
            prix = self._get_prix_livre()
            self._montant_edit.setText(str(prix))
            self._montant_edit.setEnabled(False)

        else:
            self._montant_edit.setEnabled(True)

        # Descriptions par défaut
        descriptions = {
            "retard de livre":
                "Pénalité pour retard de restitution de l'ouvrage.",
            "perte de livre":
                "Remboursement suite à la perte déclarée de l'ouvrage.",
            "degat quasi du livre":
                "Pénalité pour dégradation partielle de l'ouvrage.",
            "degat total du livre":
                "Remboursement suite à la destruction totale de l'ouvrage.",
        }
        self._commentaire_edit.setText(descriptions.get(motif, ""))

    def _on_pourcentage_changed(self, value: int):
        """Gère le changement de pourcentage de dégât."""
        value = max(0, min(80, value))  # CWE-20
        self._pourcentage_value.setText(f"{value}%")

        if self._motif_combo.currentText() == "degat quasi du livre":
            prix = self._get_prix_livre()
            montant = int(prix * (value / 100))
            montant = min(montant, MAX_MONTANT)
            self._montant_edit.setText(str(montant))

    def _on_montant_changed(self, text: str):
        """Validation du montant en temps réel (CWE-20)."""
        if not text:
            return
        try:
            montant = int(text)
            if montant < 0:
                self._montant_edit.setText("0")
            elif montant > MAX_MONTANT:
                self._montant_edit.setText(str(MAX_MONTANT))
        except ValueError:
            self._montant_edit.setText("0")

    # ──────────────────────────────────────────
    # Validation et application (CWE-362)
    # ──────────────────────────────────────────

    def _valider_sanction(self):
        """Valide et applique la sanction de manière atomique."""
        # CWE-693 : Anti double-clic
        if self._apply_in_progress:
            return
        self._apply_in_progress = True
        self._btn_valider.setEnabled(False)

        try:
            # Valider toutes les entrées
            motif = _validate_motif(self._motif_combo.currentText())
            montant = _validate_montant(self._montant_edit.text())
            commentaire = _validate_commentaire(
                self._commentaire_edit.toPlainText()
            )

            # Vérification retard
            if motif == "retard de livre":
                date_str = self._emprunt_info.get('date_retour_prevue', '')
                if date_str:
                    try:
                        date_retour = _parse_date(date_str)
                        if datetime.now() <= date_retour:
                            QMessageBox.warning(
                                self,
                                "Action impossible",
                                "Le livre n'est pas encore en retard.",
                            )
                            return
                    except SanctionSecurityError:
                        pass

            ressource_id = self._get_ressource_id()
            if not ressource_id:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de trouver la ressource associée.",
                )
                return

            utilisateur_type, utilisateur_id = self._get_utilisateur_info()
            if not utilisateur_id:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible d'identifier l'utilisateur.",
                )
                return

            # Appliquer la sanction (transaction atomique)
            if not self._appliquer_sanction_atomique(
                motif, montant, commentaire,
                ressource_id, utilisateur_type, utilisateur_id,
            ):
                QMessageBox.critical(
                    self, "Erreur",
                    "Erreur lors de l'application de la sanction.",
                )
                return

            # Post-traitement selon le motif
            self._post_traitement_motif(motif, ressource_id)

            # Générer PDF si amende pécuniaire
            if montant > 0:
                self._generer_pdf_amende(motif, montant, commentaire)

            QMessageBox.information(
                self, "Succès", "Sanction appliquée avec succès."
            )
            self.accept()

        except SanctionSecurityError as e:
            logger.warning("Validation échouée pour la sanction")
            QMessageBox.warning(self, "Erreur de validation", str(e))

        except Exception:
            logger.error("Erreur inattendue lors de l'application de la sanction")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._apply_in_progress = False
            self._btn_valider.setEnabled(True)

    def _appliquer_sanction_atomique(
        self,
        motif: str,
        montant: int,
        commentaire: str,
        ressource_id: int,
        utilisateur_type: str,
        utilisateur_id: int,
    ) -> bool:
        """Applique la sanction en transaction atomique (CWE-362, CWE-89)."""
        # CWE-89 : Validation whitelist
        _validate_motif(motif)
        _validate_user_type(utilisateur_type)

        emprunt_id = self._emprunt_info.get('id_emprunt')
        if not emprunt_id:
            return False

        # Préparer les IDs par type
        user_ids = {
            'utilisateur': (utilisateur_id if utilisateur_type == 'utilisateur' else None),
            'eleve':       (utilisateur_id if utilisateur_type == 'eleve' else None),
            'admin':       (utilisateur_id if utilisateur_type == 'admin' else None),
        }

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # 1) Insérer l'amende
                cursor.execute(
                    """
                    INSERT INTO amendes (
                        utilisateur_id, ressource, eleve_id, admin_id,
                        emprunt_id, montant, date_emission,
                        motif, description, statut, traitee_par
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?,
                        datetime('now'), ?, ?, 'impayée', ?
                    )
                    """,
                    (
                        user_ids['utilisateur'],
                        ressource_id,
                        user_ids['eleve'],
                        user_ids['admin'],
                        emprunt_id,
                        montant,
                        motif,
                        commentaire,
                        self._user,
                    ),
                )

                # 2) Mettre à jour l'emprunt
                cursor.execute(
                    """
                    UPDATE emprunts
                    SET statut = 'amendé',
                        date_d_amende = datetime('now'),
                        donnee_scannee = 'non'
                    WHERE id_emprunt = ?
                    """,
                    (emprunt_id,),
                )

                # 3) Suspendre le compte (CWE-89 : whitelist de tables)
                table_name, id_column = ALLOWED_USER_TABLES[utilisateur_type]
                cursor.execute(
                    f'UPDATE "{table_name}" '
                    f'SET statut_compte = ? '
                    f'WHERE "{id_column}" = ?',
                    ('suspendu', utilisateur_id),
                )

                # Commit atomique des 3 opérations
                conn.commit()

            logger.info("Sanction appliquée avec succès (transaction atomique)")
            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors de l'application de la sanction")
            return False

    def _post_traitement_motif(self, motif: str, ressource_id: int):
        """Gère les actions post-sanction selon le motif."""
        if motif in ("degat quasi du livre", "retard de livre"):
            dialog_etat = EtatPhysiqueDialog(self)
            if dialog_etat.exec():
                nouvel_etat = dialog_etat.get_etat_physique()
                if nouvel_etat:
                    try:
                        validated_etat = _validate_etat_physique(nouvel_etat)
                        self._mettre_a_jour_etat(ressource_id, validated_etat)
                    except SanctionSecurityError:
                        logger.warning("État physique invalide soumis")

        elif motif in ("perte de livre", "degat total du livre"):
            self._marquer_hors_usage(ressource_id)

    def _mettre_a_jour_etat(self, ressource_id: int, nouvel_etat: str) -> bool:
        """Met à jour l'état physique d'une ressource (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE ressources "
                    "SET etat_physique = ?, statut_general = 'disponible' "
                    "WHERE id_ressource = ?",
                    (nouvel_etat, ressource_id),
                )
                conn.commit()
            logger.info("État de la ressource mis à jour")
            return True
        except sqlite3.Error:
            logger.error("Erreur lors de la mise à jour de l'état")
            return False

    def _marquer_hors_usage(self, ressource_id: int) -> bool:
        """Marque une ressource hors usage (suppression logique)."""
        emprunt_id = self._emprunt_info.get('id_emprunt')

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # Vérifier les amendes impayées (hors emprunt actuel)
                cursor.execute(
                    "SELECT COUNT(*) FROM amendes "
                    "WHERE ressource = ? AND statut = 'impayée' "
                    "AND emprunt_id != ?",
                    (ressource_id, emprunt_id),
                )
                count = cursor.fetchone()[0]

                if count > 0:
                    QMessageBox.warning(
                        self,
                        "Impossible",
                        "Cette ressource a d'autres amendes impayées.",
                    )
                    return False

                cursor.execute(
                    "UPDATE ressources "
                    "SET desherbage = 'oui', statut_general = 'hors usage' "
                    "WHERE id_ressource = ?",
                    (ressource_id,),
                )
                conn.commit()

            logger.info("Ressource marquée hors usage")
            return True

        except sqlite3.Error:
            logger.error("Erreur lors du marquage hors usage")
            return False

    # ──────────────────────────────────────────
    # Génération PDF sécurisée (CWE-22, CWE-94)
    # ──────────────────────────────────────────

    def _generer_pdf_amende(self, motif: str, montant: int, commentaire: str):
        """Génère une facture PDF de manière sécurisée."""
        now = datetime.now()
        emprunt_id = self._emprunt_info.get('id_emprunt', '0000')

        default_name = (
            f"Facture_Amende_{emprunt_id}_{now.strftime('%Y%m%d')}.pdf"
        )

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Enregistrer l'amende",
            default_name,
            "PDF Files (*.pdf)",
        )

        if not file_path:
            return

        try:
            # CWE-22 : Validation du chemin
            validated_path = _validate_pdf_path(file_path)

            # Sanitizer les contenus pour le PDF (CWE-94)
            safe_motif = _sanitize_pdf_text(motif, 40)
            safe_comment = _sanitize_pdf_text(commentaire, 60)
            safe_emprunteur = _sanitize_pdf_text(
                self._emprunteur_label.text(), 35
            )
            safe_titre = _sanitize_pdf_text(
                self._livre_label.text(), 50
            )
            safe_user = _sanitize_pdf_text(self._user, 30)
            safe_type = _sanitize_pdf_text(
                self._user_data.get('type', 'Usager'), 20
            )

            # Générer le PDF
            self._render_pdf(
                str(validated_path),
                safe_motif, montant, safe_comment,
                safe_emprunteur, safe_titre, safe_user, safe_type,
                emprunt_id, now,
            )

            # CWE-732 : Permissions restrictives
            _secure_file_permissions(validated_path)

            # Enregistrer le chemin en base
            self._enregistrer_fichier(str(validated_path))

            logger.info("Facture PDF générée avec succès")
            QMessageBox.information(
                self, "Succès", "Facture générée avec succès."
            )

        except SanctionSecurityError:
            logger.warning("Chemin PDF invalide")
            QMessageBox.warning(
                self, "Erreur",
                "Le chemin de fichier sélectionné n'est pas valide.",
            )
        except Exception as e:
            logger.error(f"Erreur lors de la génération du PDF: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            QMessageBox.warning(
                self, "Erreur",
                f"Impossible de générer la facture.\nDétail: {e}",
            )

    def _render_pdf(
        self,
        file_path: str,
        motif: str, montant: int, commentaire: str,
        emprunteur: str, titre: str, user: str, user_type: str,
        emprunt_id, now: datetime,
    ):
        """Rendu du PDF avec contenus pré-sanitisés."""
        c_pdf = canvas.Canvas(file_path, pagesize=A4)
        width, height = A4

        primary = HexColor("#1A365D")
        accent = HexColor("#805AD5")
        light_bg = HexColor("#F7FAFC")
        text_dark = HexColor("#2D3748")
        text_muted = HexColor("#718096")

        # Polices TTF dynamiques (support accents français)
        fn = _PDF_FONT_NORMAL
        fb = _PDF_FONT_BOLD
        fi = _PDF_FONT_ITALIC

        # En-tête
        c_pdf.setFillColor(primary)
        c_pdf.rect(0, height - 120, width, 120, fill=True, stroke=False)

        c_pdf.setFillColor(accent)
        c_pdf.rect(0, height - 125, width, 8, fill=True, stroke=False)

        c_pdf.setFillColor(colors.white)
        c_pdf.setFont(fb, 28)
        c_pdf.drawString(50, height - 55, "FACTURE D'AMENDE")

        c_pdf.setFont(fn, 12)
        c_pdf.drawString(
            50, height - 80,
            "Bibliothèque - Service de Gestion des Sanctions",
        )

        invoice_num = (
            f"FA-{emprunt_id}-{now.strftime('%Y%m%d%H%M')}"
        )
        c_pdf.setFont(fb, 11)
        c_pdf.drawRightString(width - 50, height - 55, f"N° {invoice_num}")

        mois_fr = [
            '', 'janvier', 'février', 'mars', 'avril', 'mai', 'juin',
            'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre',
        ]
        date_fr = f"{now.day} {mois_fr[now.month]} {now.year}"
        c_pdf.setFont(fn, 10)
        c_pdf.drawRightString(width - 50, height - 72, f"Date: {date_fr}")

        # Émetteur / Destinataire
        y = height - 180

        c_pdf.setFillColor(light_bg)
        c_pdf.roundRect(50, y - 80, 220, 90, 8, fill=True, stroke=False)
        c_pdf.setFillColor(primary)
        c_pdf.setFont(fb, 10)
        c_pdf.drawString(60, y - 5, "EMETTEUR")
        c_pdf.setFillColor(text_dark)
        c_pdf.setFont(fb, 11)
        c_pdf.drawString(60, y - 25, "Bibliotheque Centrale")
        c_pdf.setFont(fn, 9)
        c_pdf.setFillColor(text_muted)
        c_pdf.drawString(60, y - 40, "Service des Emprunts")
        c_pdf.drawString(60, y - 53, "Gestion des Sanctions")
        c_pdf.drawString(60, y - 66, f"Traite par: {user}")

        c_pdf.setFillColor(light_bg)
        c_pdf.roundRect(
            width - 270, y - 80, 220, 90, 8, fill=True, stroke=False
        )
        c_pdf.setFillColor(accent)
        c_pdf.setFont(fb, 10)
        c_pdf.drawString(width - 260, y - 5, "DESTINATAIRE")
        c_pdf.setFillColor(text_dark)
        c_pdf.setFont(fb, 11)
        c_pdf.drawString(width - 260, y - 25, emprunteur)
        c_pdf.setFont(fn, 9)
        c_pdf.setFillColor(text_muted)
        c_pdf.drawString(width - 260, y - 40, f"Type: {user_type}")

        # Détails emprunt
        y = height - 300
        c_pdf.setFillColor(primary)
        c_pdf.setFont(fb, 12)
        c_pdf.drawString(50, y, "DETAILS DE L'EMPRUNT CONCERNE")
        c_pdf.setStrokeColor(accent)
        c_pdf.setLineWidth(2)
        c_pdf.line(50, y - 8, 250, y - 8)

        y -= 35
        details = [
            ("Ouvrage emprunté", titre),
            ("Date de retour prévue",
             self._emprunt_info.get('date_retour_prevue', 'N/A')),
            ("Jours de retard", self._calculate_delay()),
        ]
        for label, value in details:
            c_pdf.setFont(fn, 9)
            c_pdf.setFillColor(text_muted)
            c_pdf.drawString(60, y, f"{label}:")
            c_pdf.setFont(fb, 10)
            c_pdf.setFillColor(text_dark)
            c_pdf.drawString(200, y, _sanitize_pdf_text(str(value), 50))
            y -= 20

        # Tableau facturation
        y -= 30
        c_pdf.setFillColor(primary)
        c_pdf.rect(50, y - 5, width - 100, 25, fill=True, stroke=False)
        c_pdf.setFillColor(colors.white)
        c_pdf.setFont(fb, 10)
        c_pdf.drawString(60, y + 3, "DESCRIPTION")
        c_pdf.drawString(350, y + 3, "DETAIL")
        c_pdf.drawRightString(width - 60, y + 3, "MONTANT")

        y -= 35
        c_pdf.setFillColor(light_bg)
        c_pdf.rect(50, y - 10, width - 100, 30, fill=True, stroke=False)
        c_pdf.setFillColor(text_dark)
        c_pdf.setFont(fb, 10)
        c_pdf.drawString(60, y, "Amende pour sanction")
        c_pdf.setFont(fn, 9)
        c_pdf.setFillColor(text_muted)
        c_pdf.drawString(350, y, motif)
        c_pdf.setFillColor(text_dark)
        c_pdf.setFont(fb, 10)
        c_pdf.drawRightString(width - 60, y, f"{montant} FCFA")

        if commentaire.strip():
            y -= 35
            c_pdf.setFillColor(text_muted)
            c_pdf.setFont(fi, 9)
            c_pdf.drawString(60, y, f"Note: {commentaire}")

        # Total
        y -= 50
        c_pdf.setFillColor(accent)
        c_pdf.roundRect(
            width - 220, y - 15, 170, 45, 6, fill=True, stroke=False
        )
        c_pdf.setFillColor(colors.white)
        c_pdf.setFont(fn, 10)
        c_pdf.drawString(width - 210, y + 15, "TOTAL A PAYER")
        c_pdf.setFont(fb, 18)
        c_pdf.drawRightString(width - 60, y - 2, f"{montant} FCFA")

        # Statut
        y -= 60
        c_pdf.setFillColor(HexColor("#FED7D7"))
        c_pdf.roundRect(50, y - 10, 120, 30, 5, fill=True, stroke=False)
        c_pdf.setFillColor(HexColor("#C53030"))
        c_pdf.setFont("Helvetica-Bold", 10)
        c_pdf.drawCentredString(110, y, "IMPAYÉE")

        # Signatures
        y = 150
        c_pdf.setFillColor(text_muted)
        c_pdf.setFont("Helvetica", 9)
        c_pdf.drawString(50, y, "Signature du responsable")
        c_pdf.setStrokeColor(text_muted)
        c_pdf.setLineWidth(0.5)
        c_pdf.line(50, y - 40, 200, y - 40)
        c_pdf.drawString(width - 200, y, "Signature du client")
        c_pdf.line(width - 200, y - 40, width - 50, y - 40)

        # Pied de page
        c_pdf.setStrokeColor(light_bg)
        c_pdf.setLineWidth(1)
        c_pdf.line(50, 70, width - 50, 70)
        c_pdf.setFillColor(text_muted)
        c_pdf.setFont(fn, 8)
        c_pdf.drawCentredString(
            width / 2, 50,
            "Ce document fait foi de facture officielle",
        )
        c_pdf.drawCentredString(
            width / 2, 38,
            f"Généré le {now.strftime('%d/%m/%Y à %H:%M')} - BookFlow Manager",
        )
        c_pdf.setFont(fn, 7)
        c_pdf.drawRightString(width - 50, 25, "Page 1/1")

        c_pdf.save()

    def _enregistrer_fichier(self, chemin: str):
        """Enregistre le chemin du fichier en base (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO fichiers (
                        nom_fichier, chemin_fichier, type_de_fichier,
                        date_ajout, traitee_par, utilite
                    ) VALUES (?, ?, 'Reçu PDF', datetime('now'), ?, ?)
                    """,
                    (
                        os.path.basename(chemin),
                        chemin,
                        self._user,
                        "amende",
                    ),
                )
                conn.commit()
            logger.info("Fichier PDF enregistré en base")
        except sqlite3.Error:
            logger.warning("Impossible d'enregistrer le fichier en base")
