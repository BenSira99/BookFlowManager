"""
Dialogues sécurisés de réservation et validation de réservation.

Sécurité appliquée :
  - CWE-362 : Transactions atomiques (UPDATE conditionnel + INSERT)
  - CWE-20  : Validation stricte de toutes les entrées
  - CWE-404 : Context managers pour toutes les connexions DB
  - CWE-89  : Whitelist de types utilisateur
  - CWE-209 : Messages génériques sans détails techniques
  - CWE-693 : Protection anti double-clic
  - CWE-117 : Sanitization des logs
"""

import os
import re
import sys
import sqlite3

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QGroupBox, QLabel, QPushButton, QComboBox,
    QDateEdit, QMessageBox,
)
from PySide6.QtCore import Qt, QDate

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()


# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────

ALLOWED_USER_TYPES = {
    'eleve':       ('eleves', 'id_eleve'),
    'utilisateur': ('utilisateurs', 'id_utilisateur'),
    'admin':       ('admins', 'id_admin'),
}

# CWE-20 : Bornes de dates
MIN_RESERVATION_DAYS = 1
MAX_RESERVATION_DAYS = 30
MIN_EMPRUNT_DAYS = 1
MAX_EMPRUNT_DAYS = 90
MAX_NAME_LENGTH = 100
MAX_TITLE_LENGTH = 200

# CWE-117
_CRLF = re.compile(r'[\r\n\x00\x1b]')


class ReservationSecurityError(Exception):
    """Violation de sécurité dans le module de réservation."""
    pass


# ──────────────────────────────────────────────
# Utilitaires de sécurité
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
        raise ReservationSecurityError(f"{field} requis")
    try:
        v = int(value)
    except (ValueError, TypeError):
        raise ReservationSecurityError(f"{field} invalide")
    if v <= 0:
        raise ReservationSecurityError(f"{field} doit être positif")
    return v


def _validate_user_type(user_type: str) -> str:
    if user_type not in ALLOWED_USER_TYPES:
        raise ReservationSecurityError("Type d'utilisateur non autorisé")
    return user_type


def _parse_user_combo_data(combo_data: str) -> tuple:
    """Parse et valide les données du combo utilisateur.
    Format attendu : 'type_id' (ex: 'eleve_42')."""
    if not isinstance(combo_data, str):
        raise ReservationSecurityError("Données utilisateur invalides")

    parts = combo_data.split('_', 1)
    if len(parts) != 2:
        raise ReservationSecurityError("Format utilisateur invalide")

    user_type = _validate_user_type(parts[0])
    user_id = _validate_integer_id(parts[1], "ID utilisateur")

    return user_type, user_id


def _validate_name(name: str, field: str) -> str:
    if not isinstance(name, str):
        return ""
    sanitized = _CRLF.sub('', name.strip())
    return sanitized[:MAX_NAME_LENGTH]


def _validate_livre_info(info: dict) -> dict:
    """Valide la structure de livre_info (CWE-20)."""
    if not isinstance(info, dict):
        raise ReservationSecurityError("livre_info invalide")

    validated = {}

    # ID ressource (requis)
    validated['id_ressource'] = _validate_integer_id(
        info.get('id_ressource'), 'id_ressource'
    )

    # Texte (sanitisé)
    validated['titre'] = _sanitize_display(
        str(info.get('titre', 'N/A')), MAX_TITLE_LENGTH
    )
    validated['auteur'] = _sanitize_display(
        str(info.get('auteur', 'N/A')), MAX_NAME_LENGTH
    )
    validated['type_ressource'] = _sanitize_display(
        str(info.get('type_ressource', 'N/A')), 50
    )
    validated['localisation'] = _sanitize_display(
        str(info.get('localisation', 'Non spécifiée')), 100
    )
    validated['statut_general'] = _sanitize_display(
        str(info.get('statut_general', 'inconnu')), 20
    )

    return validated


def _validate_reservation_info(info: dict) -> dict:
    """Valide la structure de reservation_info (CWE-20)."""
    if not isinstance(info, dict):
        raise ReservationSecurityError("reservation_info invalide")

    validated = {}

    # IDs optionnels
    for field in ('id_reservation', 'ressource_id',
                  'eleve_id', 'utilisateur_id', 'admin_id'):
        val = info.get(field)
        if val is not None:
            try:
                validated[field] = _validate_integer_id(val, field)
            except ReservationSecurityError:
                pass  # Champ optionnel

    # Texte
    validated['titre'] = _sanitize_display(
        str(info.get('titre', 'N/A')), MAX_TITLE_LENGTH
    )
    validated['nom'] = _sanitize_display(
        str(info.get('nom', '')), MAX_NAME_LENGTH
    )
    validated['prenom'] = _sanitize_display(
        str(info.get('prenom', '')), MAX_NAME_LENGTH
    )
    validated['date_reservation'] = _sanitize_display(
        str(info.get('date_reservation', 'N/A')), 30
    )

    return validated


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
# Dialog de réservation
# ──────────────────────────────────────────────

class ReservationDialog(QDialog):
    """Dialog sécurisé pour la réservation d'un livre."""

    def __init__(self, livre_info, parent=None, nom="", prenom="", user=""):
        super().__init__(parent)

        # CWE-20 : Validation des entrées
        self._livre_info = _validate_livre_info(livre_info)
        self._nom = _validate_name(str(nom) if nom else "", "nom")
        self._prenom = _validate_name(str(prenom) if prenom else "", "prenom")
        self._user = _sanitize_display(str(user) if user else "Système", 50)
        self._parent_ref = parent
        self._confirm_in_progress = False

        self._setup_ui()
        self._apply_styles()

    def _setup_ui(self):
        self.setWindowTitle("Réservation de livre")
        self.setFixedSize(500, 400)

        layout = QVBoxLayout()

        # Titre
        title = QLabel(
            f"RÉSERVER LE LIVRE\n{self._livre_info['titre']}"
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 16px; font-weight: bold; "
            "color: #1A365D; margin: 10px;"
        )
        layout.addWidget(title)

        # Informations du livre
        info_group = QGroupBox("Informations du livre")
        info_layout = QFormLayout()

        info_layout.addRow("Titre:", QLabel(self._livre_info['titre']))
        info_layout.addRow("Auteur:", QLabel(self._livre_info['auteur']))
        info_layout.addRow(
            "Type:",
            QLabel(
                f"{self._livre_info['type_ressource']} "
                f"situé au rayon: {self._livre_info['localisation']}"
            ),
        )

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Formulaire
        form_group = QGroupBox("Détails de la réservation")
        form_layout = QFormLayout()

        # Sélection utilisateur
        self._utilisateur_combo = QComboBox()
        self._charger_utilisateurs()
        form_layout.addRow("Utilisateur :", self._utilisateur_combo)

        # Date d'expiration avec bornes (CWE-20)
        self._date_expiration_edit = QDateEdit()
        self._date_expiration_edit.setDate(
            QDate.currentDate().addDays(7)
        )
        self._date_expiration_edit.setMinimumDate(
            QDate.currentDate().addDays(MIN_RESERVATION_DAYS)
        )
        self._date_expiration_edit.setMaximumDate(
            QDate.currentDate().addDays(MAX_RESERVATION_DAYS)
        )
        self._date_expiration_edit.setCalendarPopup(True)
        form_layout.addRow(
            "Date d'expiration :", self._date_expiration_edit
        )

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        # Boutons
        button_layout = QHBoxLayout()
        self._btn_reserver = QPushButton("Confirmer la réservation")
        self._btn_annuler = QPushButton("Annuler")

        self._btn_reserver.clicked.connect(self._confirmer_reservation)
        self._btn_annuler.clicked.connect(self.reject)

        button_layout.addWidget(self._btn_reserver)
        button_layout.addWidget(self._btn_annuler)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background-color: #F7FAFC; }
            QGroupBox {
                font-weight: bold; font-size: 14px; color: #2D3748;
                border: 2px solid #CBD5E0; border-radius: 8px;
                margin-top: 10px; padding-top: 10px;
            }
            QLabel {
                color: #1A365D; font-family: 'Roboto';
                font-size: 14px; font-weight: bold;
            }
            QComboBox, QDateEdit {
                border: 1px solid #E2E8F0; border-radius: 5px;
                padding: 5px; background-color: white;
                font-family: 'Roboto'; min-height: 30px; font-size: 14px;
            }
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px;
                font-family: 'Roboto'; font-size: 16px;
                font-weight: bold; padding: 10px; min-height: 30px;
            }
            QPushButton:hover { background-color: #1A365D; }
        """)

    def _charger_utilisateurs(self):
        """Charge les utilisateurs correspondants (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()

                queries = [
                    (
                        "SELECT id_eleve, nom, prenom FROM eleves "
                        "WHERE statut_compte = 'actif' "
                        "AND nom = ? AND prenom = ?",
                        'eleve', 'Élève',
                    ),
                    (
                        "SELECT id_utilisateur, nom, prenom FROM utilisateurs "
                        "WHERE statut_compte = 'actif' "
                        "AND nom = ? AND prenom = ?",
                        'utilisateur', 'Personnel',
                    ),
                    (
                        "SELECT id_admin, nom, prenom FROM admins "
                        "WHERE statut_compte = 'actif' "
                        "AND nom = ? AND prenom = ?",
                        'admin', 'Admin',
                    ),
                ]

                for query, user_type, display_type in queries:
                    cursor.execute(query, (self._nom, self._prenom))
                    for row in cursor.fetchall():
                        display = (
                            f"{_sanitize_display(str(row[2]))} "
                            f"{_sanitize_display(str(row[1]))} "
                            f"({display_type})"
                        )
                        data = f"{user_type}_{row[0]}"
                        self._utilisateur_combo.addItem(display, data)

            logger.info("Utilisateurs chargés avec succès")

        except sqlite3.Error:
            logger.error("Erreur lors du chargement des utilisateurs")

    def _confirmer_reservation(self):
        """Confirme la réservation avec protection double-clic (CWE-693)."""
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._btn_reserver.setEnabled(False)

        try:
            combo_data = self._utilisateur_combo.currentData()
            if not combo_data:
                QMessageBox.warning(
                    self, "Sélection invalide",
                    "Veuillez sélectionner un utilisateur.",
                )
                return

            # CWE-20 : Valider le combo
            user_type, user_id = _parse_user_combo_data(combo_data)

            # CWE-20 : Valider la date
            expiration_date = self._date_expiration_edit.date()
            today = QDate.currentDate()
            days_diff = today.daysTo(expiration_date)

            if days_diff < MIN_RESERVATION_DAYS or days_diff > MAX_RESERVATION_DAYS:
                QMessageBox.warning(
                    self, "Date invalide",
                    f"La date d'expiration doit être entre "
                    f"{MIN_RESERVATION_DAYS} et {MAX_RESERVATION_DAYS} jours.",
                )
                return

            # CWE-362 : Réservation atomique
            if self._creer_reservation_atomique(
                user_type, user_id, expiration_date
            ):
                QMessageBox.information(
                    self, "Succès",
                    "Réservation créée avec succès.",
                )
                self.accept()
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de créer la réservation.\n"
                    "Le livre n'est peut-être plus disponible.",
                )

        except ReservationSecurityError as e:
            logger.warning("Validation échouée pour la réservation")
            QMessageBox.warning(self, "Erreur de validation", str(e))

        except Exception:
            logger.error("Erreur inattendue lors de la réservation")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._btn_reserver.setEnabled(True)

    def _creer_reservation_atomique(
        self, user_type: str, user_id: int, expiration_date: QDate
    ) -> bool:
        """Crée la réservation en transaction atomique (CWE-362)."""
        _validate_user_type(user_type)
        ressource_id = self._livre_info['id_ressource']

        eleve_id = user_id if user_type == 'eleve' else None
        utilisateur_id = user_id if user_type == 'utilisateur' else None
        admin_id = user_id if user_type == 'admin' else None

        date_exp_str = expiration_date.toString('yyyy-MM-dd')

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # CWE-362 : UPDATE conditionnel atomique
                # Ne réserve que si le livre est encore disponible
                cursor.execute(
                    """
                    UPDATE ressources
                    SET statut_general = 'reservé'
                    WHERE id_ressource = ?
                      AND statut_general = 'disponible'
                      AND desherbage IS NULL
                    """,
                    (ressource_id,),
                )

                if cursor.rowcount == 0:
                    logger.warning(
                        "Livre non disponible pour la réservation"
                    )
                    return False

                # Insérer la réservation
                cursor.execute(
                    """
                    INSERT INTO reservations (
                        ressource_id, utilisateur_id, eleve_id, admin_id,
                        date_reservation, date_expiration_reservation,
                        statut, traitee_par
                    ) VALUES (
                        ?, ?, ?, ?,
                        datetime('now'), ?,
                        'en cours', ?
                    )
                    """,
                    (
                        ressource_id,
                        utilisateur_id,
                        eleve_id,
                        admin_id,
                        date_exp_str,
                        self._user,
                    ),
                )

                # Commit atomique
                conn.commit()

            logger.info("Réservation créée avec succès (transaction atomique)")
            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors de la réservation")
            return False


# ──────────────────────────────────────────────
# Dialog de validation de réservation
# ──────────────────────────────────────────────

class ValiderReservationDialog(QDialog):
    """Dialog sécurisé pour valider une réservation et créer l'emprunt."""

    def __init__(self, reservation_info, parent=None, user=""):
        super().__init__(parent)

        # CWE-20 : Validation
        self._reservation_info = _validate_reservation_info(reservation_info)
        self._user = _sanitize_display(str(user) if user else "Système", 50)
        self._parent_ref = parent
        self._confirm_in_progress = False

        self._setup_ui()
        self._apply_styles()

    def _setup_ui(self):
        self.setWindowTitle("Valider la réservation")
        self.setFixedSize(450, 600)

        layout = QVBoxLayout()

        # Titre
        title = QLabel("VALIDATION DE RÉSERVATION")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; "
            "color: #1A365D; margin: 15px;"
        )
        layout.addWidget(title)

        # Informations
        info_group = QGroupBox("Informations de la réservation")
        info_layout = QFormLayout()

        info_layout.addRow(
            "Livre réservé:",
            QLabel(self._reservation_info.get('titre', 'N/A')),
        )
        info_layout.addRow(
            "Réservateur:",
            QLabel(
                f"{self._reservation_info.get('prenom', '')} "
                f"{self._reservation_info.get('nom', '')}"
            ),
        )
        info_layout.addRow(
            "Date de réservation:",
            QLabel(self._reservation_info.get('date_reservation', 'N/A')),
        )

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Dates d'emprunt
        dates_group = QGroupBox("Dates d'emprunt")
        dates_layout = QFormLayout()

        # Date d'emprunt (aujourd'hui, non modifiable)
        self._date_emprunt_edit = QDateEdit()
        self._date_emprunt_edit.setDate(QDate.currentDate())
        self._date_emprunt_edit.setEnabled(False)
        self._date_emprunt_edit.setMaximumDate(QDate.currentDate())
        dates_layout.addRow("Date d'emprunt :", self._date_emprunt_edit)

        # Date de retour avec bornes (CWE-20)
        self._date_retour_edit = QDateEdit()
        self._date_retour_edit.setDate(
            QDate.currentDate().addDays(14)
        )
        self._date_retour_edit.setMinimumDate(
            QDate.currentDate().addDays(MIN_EMPRUNT_DAYS)
        )
        self._date_retour_edit.setMaximumDate(
            QDate.currentDate().addDays(MAX_EMPRUNT_DAYS)
        )
        self._date_retour_edit.setCalendarPopup(True)
        dates_layout.addRow("Date de retour prévue :", self._date_retour_edit)

        dates_group.setLayout(dates_layout)
        layout.addWidget(dates_group)

        # Boutons
        button_layout = QHBoxLayout()
        self._btn_valider = QPushButton("Confirmer l'emprunt")
        self._btn_annuler = QPushButton("Annuler")

        self._btn_valider.clicked.connect(self._valider_emprunt)
        self._btn_annuler.clicked.connect(self.reject)

        button_layout.addWidget(self._btn_valider)
        button_layout.addWidget(self._btn_annuler)
        layout.addLayout(button_layout)

        self.setLayout(layout)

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
            QDateEdit {
                border: 1px solid #E2E8F0; border-radius: 5px;
                padding: 5px; background-color: white;
                font-family: 'Roboto'; font-size: 14px; min-height: 30px;
            }
            QDateEdit:focus { border: 1px solid #2C5282; }
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px;
                font-family: 'Roboto'; font-size: 16px;
                font-weight: bold; padding: 10px; min-height: 30px;
            }
            QPushButton:hover { background-color: #1A365D; }
        """)

    def _valider_emprunt(self):
        """Valide la réservation et crée l'emprunt (CWE-693)."""
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._btn_valider.setEnabled(False)

        try:
            date_emprunt = self._date_emprunt_edit.date()
            date_retour = self._date_retour_edit.date()

            # CWE-20 : Validation des dates
            if not date_emprunt.isValid() or not date_retour.isValid():
                QMessageBox.warning(
                    self, "Dates invalides",
                    "Veuillez sélectionner des dates valides.",
                )
                return

            if date_retour <= date_emprunt:
                QMessageBox.warning(
                    self, "Dates invalides",
                    "La date de retour doit être postérieure "
                    "à la date d'emprunt.",
                )
                return

            days_diff = date_emprunt.daysTo(date_retour)
            if days_diff < MIN_EMPRUNT_DAYS or days_diff > MAX_EMPRUNT_DAYS:
                QMessageBox.warning(
                    self, "Date invalide",
                    f"La durée d'emprunt doit être entre "
                    f"{MIN_EMPRUNT_DAYS} et {MAX_EMPRUNT_DAYS} jours.",
                )
                return

            # Valider les IDs requis
            ressource_id = self._reservation_info.get('ressource_id')
            id_reservation = self._reservation_info.get('id_reservation')

            if not ressource_id:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de trouver la ressource associée.",
                )
                return

            # CWE-362 : Transaction atomique
            if self._creer_emprunt_atomique(
                date_emprunt.toString('yyyy-MM-dd'),
                date_retour.toString('yyyy-MM-dd'),
            ):
                QMessageBox.information(
                    self, "Succès",
                    "Réservation validée et emprunt créé avec succès.",
                )
                self.accept()
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de valider la réservation.\n"
                    "La ressource n'est peut-être plus disponible.",
                )

        except ReservationSecurityError as e:
            logger.warning("Validation échouée")
            QMessageBox.warning(self, "Erreur de validation", str(e))

        except Exception:
            logger.error("Erreur inattendue lors de la validation")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._btn_valider.setEnabled(True)

    def _creer_emprunt_atomique(
        self, date_emprunt: str, date_retour: str
    ) -> bool:
        """Crée l'emprunt en transaction atomique (CWE-362).

        3 opérations atomiques :
        1. UPDATE ressources SET statut = 'emprunté' WHERE statut = 'reservé'
        2. UPDATE reservations SET statut = 'validée'
        3. INSERT INTO emprunts
        """
        # Récupérer et valider les IDs
        try:
            ressource_id = _validate_integer_id(
                self._reservation_info.get('ressource_id'), 'ressource_id'
            )
        except ReservationSecurityError:
            logger.error("ressource_id invalide")
            return False

        id_reservation = self._reservation_info.get('id_reservation')
        eleve_id = self._reservation_info.get('eleve_id')
        utilisateur_id = self._reservation_info.get('utilisateur_id')
        admin_id = self._reservation_info.get('admin_id')
        traitee_par = self._user or "Système"

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # 1) UPDATE conditionnel : emprunté seulement si reservé
                cursor.execute(
                    """
                    UPDATE ressources
                    SET statut_general = 'emprunté'
                    WHERE id_ressource = ?
                      AND statut_general = 'reservé'
                    """,
                    (ressource_id,),
                )

                if cursor.rowcount == 0:
                    logger.warning(
                        "Ressource non réservée ou déjà empruntée"
                    )
                    return False

                # 2) Valider la réservation
                if id_reservation:
                    cursor.execute(
                        """
                        UPDATE reservations
                        SET statut = 'validée',
                            date_validation_reservation = datetime('now'),
                            donnee_scannee = 'non'
                        WHERE id_reservation = ?
                          AND statut = 'en cours'
                        """,
                        (id_reservation,),
                    )

                    if cursor.rowcount == 0:
                        logger.warning(
                            "Réservation déjà validée ou introuvable"
                        )
                        # Rollback via context manager
                        raise sqlite3.IntegrityError(
                            "Réservation non trouvée"
                        )

                # 3) Créer l'emprunt
                cursor.execute(
                    """
                    INSERT INTO emprunts (
                        ressource_id, utilisateur_id, eleve_id, admin_id,
                        date_emprunt, date_retour_prevue,
                        statut, traitee_par
                    ) VALUES (?, ?, ?, ?, ?, ?, 'actif', ?)
                    """,
                    (
                        ressource_id,
                        utilisateur_id,
                        eleve_id,
                        admin_id,
                        date_emprunt,
                        date_retour,
                        traitee_par,
                    ),
                )

                # Commit atomique des 3 opérations
                conn.commit()

            logger.info(
                "Réservation validée et emprunt créé "
                "(transaction atomique)"
            )
            return True

        except sqlite3.IntegrityError:
            logger.error("Conflit d'intégrité lors de la validation")
            return False

        except sqlite3.Error:
            logger.error("Erreur DB lors de la validation")
            return False