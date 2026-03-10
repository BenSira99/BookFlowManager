"""
Dialog sécurisé de prolongation d'emprunt.

Sécurité appliquée :
  - CWE-362 : Vérification + UPDATE atomique côté serveur (SQL)
  - CWE-404 : Context manager pour toutes les connexions DB
  - CWE-20  : Validation stricte de toutes les entrées
  - CWE-284 : PRAGMAs de sécurité activés
  - CWE-693 : Protection anti double-clic
  - CWE-209 : Messages génériques sans détails techniques
  - CWE-117 : Sanitization des logs
"""

import re
import sys
import sqlite3
from datetime import datetime
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QGroupBox, QDateEdit, QPushButton, QMessageBox,
)
from PySide6.QtCore import Qt, QDate

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()


# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────

MAX_PROLONGATIONS = 2
MAX_PROLONGATION_DAYS = 60       # Max 60 jours de prolongation
PROLONGATION_WARNING_DAYS = 30   # Avertissement au-delà de 30 jours
DEFAULT_PROLONGATION_DAYS = 7
MAX_NAME_LENGTH = 200
MAX_TITLE_LENGTH = 200

# Formats de date acceptés
DATE_FORMATS = ('%Y-%m-%d', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S')

# CWE-117
_CRLF = re.compile(r'[\r\n\x00\x1b]')


class ProlongationSecurityError(Exception):
    """Violation de sécurité dans le module de prolongation."""
    pass


# ──────────────────────────────────────────────
# Utilitaires
# ──────────────────────────────────────────────

def _sanitize_log(value, max_len: int = 50) -> str:
    if not isinstance(value, str):
        value = str(value)
    return _CRLF.sub('⏎', value)[:max_len]


def _sanitize_display(value, max_len: int = 100) -> str:
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return _CRLF.sub('', value)[:max_len]


def _validate_integer_id(value, field: str) -> int:
    if value is None:
        raise ProlongationSecurityError(f"{field} requis")
    try:
        v = int(value)
    except (ValueError, TypeError):
        raise ProlongationSecurityError(f"{field} invalide")
    if v <= 0:
        raise ProlongationSecurityError(f"{field} doit être positif")
    return v


def _validate_emprunt_info(info: dict) -> dict:
    """Valide la structure de emprunt_info (CWE-20)."""
    if not isinstance(info, dict):
        raise ProlongationSecurityError("emprunt_info invalide")

    validated = {}

    # ID emprunt (requis)
    validated['id_emprunt'] = _validate_integer_id(
        info.get('id_emprunt'), 'id_emprunt'
    )

    # Texte (sanitisé)
    validated['titre'] = _sanitize_display(
        str(info.get('titre', 'N/A')), MAX_TITLE_LENGTH
    )
    validated['nom'] = _sanitize_display(
        str(info.get('nom', '')), MAX_NAME_LENGTH
    )
    validated['prenom'] = _sanitize_display(
        str(info.get('prenom', '')), MAX_NAME_LENGTH
    )

    # Dates (chaînes brutes, parsées plus tard)
    validated['date_emprunt'] = str(
        info.get('date_emprunt', '')
    )[:30]
    validated['date_retour_prevue'] = str(
        info.get('date_retour_prevue', '')
    )[:30]

    # Prolongations effectuées (CWE-20)
    try:
        prolongations = int(info.get('prolongations_effectuees', 0))
        validated['prolongations_effectuees'] = max(0, prolongations)
    except (ValueError, TypeError):
        validated['prolongations_effectuees'] = 0

    return validated


def _parse_date_string(date_string: str) -> QDate:
    """Parse une chaîne de date en QDate de manière sécurisée."""
    if not date_string or date_string == '0':
        return QDate()

    if len(date_string) > 30:
        return QDate()

    for fmt in DATE_FORMATS:
        try:
            date_obj = datetime.strptime(date_string.strip(), fmt)
            return QDate(date_obj.year, date_obj.month, date_obj.day)
        except ValueError:
            continue

    return QDate()


def _format_date_display(date_value) -> str:
    """Formate une date pour l'affichage."""
    if not date_value or date_value == '0':
        return "N/A"

    try:
        for fmt in DATE_FORMATS:
            try:
                if isinstance(date_value, str):
                    date_obj = datetime.strptime(date_value.strip(), fmt)
                    return date_obj.strftime('%d/%m/%Y')
            except ValueError:
                continue
    except Exception:
        pass

    return _sanitize_display(str(date_value), 30)


# ──────────────────────────────────────────────
# CWE-404 / CWE-284 : Connexion DB sécurisée
# ──────────────────────────────────────────────

class _SecureDBConnection:
    def __init__(self, db_path: str, readonly: bool = False):
        self.db_path = db_path
        self.readonly = readonly
        self.conn = None

    def __enter__(self) -> sqlite3.Connection:
        if self.readonly:
            self.conn = sqlite3.connect(
                f"file:{self.db_path}?mode=ro", uri=True, timeout=10
            )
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
# Dialog principal
# ──────────────────────────────────────────────

class ProlongerEmpruntDialog(QDialog):
    """Dialog sécurisé pour la prolongation d'un emprunt."""

    def __init__(self, emprunt_info, parent=None, user=""):
        super().__init__(parent)

        # CWE-20 : Validation des entrées
        self._emprunt_info = _validate_emprunt_info(emprunt_info)
        self._user = _sanitize_display(str(user) if user else "Système", 50)
        self._parent_ref = parent
        self._confirm_in_progress = False

        logger.info("Initialisation du dialog de prolongation")
        self._setup_ui()
        self._apply_styles()

    def _setup_ui(self):
        self.setWindowTitle("Prolonger l'emprunt")
        self.setFixedSize(450, 700)

        layout = QVBoxLayout()

        # Titre
        title = QLabel("PROLONGATION D'EMPRUNT")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; "
            "color: #1A365D; margin: 15px;"
        )
        layout.addWidget(title)

        # ── Informations de l'emprunt ──
        info_group = QGroupBox("Informations de l'emprunt")
        info_layout = QFormLayout()

        info_layout.addRow(
            "Livre emprunté:",
            QLabel(self._emprunt_info.get('titre', 'N/A')),
        )
        info_layout.addRow(
            "Emprunteur:",
            QLabel(
                f"{self._emprunt_info.get('prenom', '')} "
                f"{self._emprunt_info.get('nom', '')}"
            ),
        )
        info_layout.addRow(
            "Date d'emprunt:",
            QLabel(_format_date_display(
                self._emprunt_info.get('date_emprunt', 'N/A')
            )),
        )
        info_layout.addRow(
            "Date de retour actuelle:",
            QLabel(_format_date_display(
                self._emprunt_info.get('date_retour_prevue', 'N/A')
            )),
        )

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # ── Formulaire de prolongation ──
        form_group = QGroupBox("Nouvelle date de retour")
        form_layout = QFormLayout()

        # Parser la date de retour actuelle
        date_retour_actuelle = _parse_date_string(
            self._emprunt_info.get('date_retour_prevue', '')
        )

        # Configurer le sélecteur de date
        self._nouvelle_date_edit = QDateEdit()
        self._nouvelle_date_edit.setCalendarPopup(True)

        if date_retour_actuelle.isValid():
            default_date = date_retour_actuelle.addDays(DEFAULT_PROLONGATION_DAYS)
            min_date = date_retour_actuelle.addDays(1)
            # CWE-20 : Borne max pour empêcher des prolongations absurdes
            max_date = date_retour_actuelle.addDays(MAX_PROLONGATION_DAYS)
        else:
            default_date = QDate.currentDate().addDays(DEFAULT_PROLONGATION_DAYS)
            min_date = QDate.currentDate().addDays(1)
            max_date = QDate.currentDate().addDays(MAX_PROLONGATION_DAYS)

        self._nouvelle_date_edit.setDate(default_date)
        self._nouvelle_date_edit.setMinimumDate(min_date)
        self._nouvelle_date_edit.setMaximumDate(max_date)

        # Label jours supplémentaires (déclaré avant le check prolongations)
        self._jours_supp_label = QLabel("0 jours")

        # ── Vérification limite de prolongations ──
        prolongations_actuelles = self._emprunt_info.get(
            'prolongations_effectuees', 0
        )

        # CWE-362 : La vérification côté client est un HINT,
        # la vraie vérification se fait dans le SQL atomique
        limite_atteinte = prolongations_actuelles >= MAX_PROLONGATIONS

        if limite_atteinte:
            QMessageBox.warning(
                self, "Limite atteinte",
                f"Cet emprunt a déjà été prolongé "
                f"{prolongations_actuelles} fois.\n"
                f"La limite de {MAX_PROLONGATIONS} prolongation(s) "
                f"est atteinte.",
            )
            self._btn_valider = QPushButton("Valider la prolongation")
            self._btn_annuler = QPushButton("Fermer")
            self._btn_valider.setEnabled(False)
            self._nouvelle_date_edit.setEnabled(False)
        else:
            self._btn_valider = QPushButton("Valider la prolongation")
            self._btn_annuler = QPushButton("Annuler")

        form_layout.addRow("Nouvelle date de retour*:", self._nouvelle_date_edit)
        form_layout.addRow("Jours supplémentaires:", self._jours_supp_label)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        # Mise à jour dynamique des jours
        self._nouvelle_date_edit.dateChanged.connect(
            self._update_jours_supplementaires
        )
        self._update_jours_supplementaires()

        # Boutons
        button_layout = QHBoxLayout()
        button_layout.addWidget(self._btn_valider)
        button_layout.addWidget(self._btn_annuler)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Connexions
        self._btn_valider.clicked.connect(self._valider_prolongation)
        self._btn_annuler.clicked.connect(self.reject)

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
    # Logique métier
    # ──────────────────────────────────────────

    def _update_jours_supplementaires(self):
        """Calcule et affiche le nombre de jours supplémentaires."""
        date_retour_actuelle = _parse_date_string(
            self._emprunt_info.get('date_retour_prevue', '')
        )
        if date_retour_actuelle.isValid():
            nouvelle_date = self._nouvelle_date_edit.date()
            jours_supp = date_retour_actuelle.daysTo(nouvelle_date)
            # CWE-20 : Borner l'affichage
            jours_supp = max(0, min(jours_supp, MAX_PROLONGATION_DAYS))
            self._jours_supp_label.setText(f"{jours_supp} jours")
        else:
            self._jours_supp_label.setText("N/A")

    def _valider_prolongation(self):
        """Valide la prolongation avec toutes les vérifications."""
        # CWE-693 : Anti double-clic
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._btn_valider.setEnabled(False)

        try:
            nouvelle_date = self._nouvelle_date_edit.date()
            date_retour_actuelle = _parse_date_string(
                self._emprunt_info.get('date_retour_prevue', '')
            )

            # CWE-20 : Validation date
            if not nouvelle_date.isValid():
                QMessageBox.warning(
                    self, "Date invalide",
                    "Veuillez sélectionner une date valide.",
                )
                return

            if date_retour_actuelle.isValid() and nouvelle_date <= date_retour_actuelle:
                QMessageBox.warning(
                    self, "Date invalide",
                    "La nouvelle date doit être postérieure "
                    "à la date de retour actuelle.",
                )
                return

            # Vérifier le nombre de jours
            jours_supp = (
                date_retour_actuelle.daysTo(nouvelle_date)
                if date_retour_actuelle.isValid()
                else 0
            )

            if jours_supp > MAX_PROLONGATION_DAYS:
                QMessageBox.warning(
                    self, "Prolongation trop longue",
                    f"La prolongation maximale est de "
                    f"{MAX_PROLONGATION_DAYS} jours.",
                )
                return

            # Avertissement pour prolongation importante (> 30 jours)
            if jours_supp > PROLONGATION_WARNING_DAYS:
                msg_box = QMessageBox(self)
                msg_box.setWindowTitle("Prolongation importante")
                msg_box.setText(
                    f"Vous allez prolonger de {jours_supp} jours. "
                    f"Êtes-vous sûr ?"
                )
                msg_box.setIcon(QMessageBox.Icon.Question)
                btn_oui = msg_box.addButton(
                    "Oui", QMessageBox.ButtonRole.YesRole
                )
                btn_non = msg_box.addButton(
                    "Non", QMessageBox.ButtonRole.NoRole
                )
                msg_box.setDefaultButton(btn_non)
                msg_box.exec()

                if msg_box.clickedButton() != btn_oui:
                    return

            # CWE-362 : Mise à jour atomique avec vérification serveur
            date_str = nouvelle_date.toString('yyyy-MM-dd')
            if self._mettre_a_jour_emprunt_atomique(date_str):
                QMessageBox.information(
                    self, "Succès",
                    "Emprunt prolongé avec succès.",
                )
                self.accept()
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de prolonger l'emprunt.\n"
                    "La limite de prolongation a peut-être "
                    "été atteinte.",
                )

        except ProlongationSecurityError as e:
            logger.warning("Validation échouée pour la prolongation")
            QMessageBox.warning(self, "Erreur de validation", str(e))

        except Exception:
            logger.error("Erreur inattendue lors de la prolongation")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._btn_valider.setEnabled(True)

    def _mettre_a_jour_emprunt_atomique(self, nouvelle_date: str) -> bool:
        """Met à jour l'emprunt en vérifiant la limite côté serveur (CWE-362).

        La condition WHERE vérifie que :
        1. L'emprunt existe
        2. L'emprunt est actif
        3. Le nombre de prolongations est < MAX_PROLONGATIONS

        Si rowcount == 0, soit l'emprunt n'existe pas,
        soit la limite est atteinte → refus atomique.
        """
        emprunt_id = self._emprunt_info.get('id_emprunt')
        if not emprunt_id:
            return False

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # CWE-362 : UPDATE conditionnel atomique
                # Vérifie la limite de prolongations côté serveur
                cursor.execute(
                    """
                    UPDATE emprunts
                    SET date_retour_prevue = ?,
                        prolongations_effectuees = prolongations_effectuees + 1,
                        donnee_scannee = 'non'
                    WHERE id_emprunt = ?
                      AND statut = 'actif'
                      AND prolongations_effectuees < ?
                    """,
                    (nouvelle_date, emprunt_id, MAX_PROLONGATIONS),
                )

                if cursor.rowcount == 0:
                    logger.warning(
                        "Prolongation refusée : emprunt introuvable, "
                        "inactif ou limite atteinte"
                    )
                    return False

                conn.commit()

            logger.info("Emprunt prolongé avec succès (transaction atomique)")
            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors de la prolongation")
            return False