"""
Dialog sécurisé de prolongation de réservation.

Sécurité appliquée :
  - CWE-362 : UPDATE conditionnel atomique (vérification serveur)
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
# Constantes
# ──────────────────────────────────────────────

MAX_PROLONGATIONS_RESERVATION = 3
MAX_PROLONGATION_DAYS = 30
DEFAULT_PROLONGATION_DAYS = 7
MAX_NAME_LENGTH = 100
MAX_TITLE_LENGTH = 200

_CRLF = re.compile(r'[\r\n\x00\x1b]')


class ProlongationReservationSecurityError(Exception):
    """Violation de sécurité dans le module de prolongation réservation."""
    pass


# ──────────────────────────────────────────────
# Utilitaires
# ──────────────────────────────────────────────

def _sanitize_display(value, max_len: int = 100) -> str:
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return _CRLF.sub('', value)[:max_len]


def _validate_integer_id(value, field: str) -> int:
    if value is None:
        raise ProlongationReservationSecurityError(f"{field} requis")
    try:
        v = int(value)
    except (ValueError, TypeError):
        raise ProlongationReservationSecurityError(f"{field} invalide")
    if v <= 0:
        raise ProlongationReservationSecurityError(f"{field} doit être positif")
    return v


def _validate_reservation_info(info: dict) -> dict:
    """Valide la structure de reservation_info (CWE-20)."""
    if not isinstance(info, dict):
        raise ProlongationReservationSecurityError("reservation_info invalide")

    validated = {}

    # ID réservation (requis)
    validated['id_reservation'] = _validate_integer_id(
        info.get('id_reservation'), 'id_reservation'
    )

    # Texte (sanitisé)
    validated['titre'] = _sanitize_display(
        str(info.get('titre', 'N/A')), MAX_TITLE_LENGTH
    )
    validated['type_ressource'] = _sanitize_display(
        str(info.get('type_ressource', 'N/A')), 50
    )
    validated['date_reservation'] = _sanitize_display(
        str(info.get('date_reservation', 'N/A')), 30
    )
    validated['date_expiration_reservation'] = _sanitize_display(
        str(info.get('date_expiration_reservation', 'N/A')), 30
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
# Dialog principal
# ──────────────────────────────────────────────

class ProlongerReservationDialog(QDialog):
    """Dialog sécurisé pour la prolongation d'une réservation."""

    def __init__(self, reservation_info, parent=None):
        super().__init__(parent)

        # CWE-20 : Validation des entrées
        self._reservation_info = _validate_reservation_info(reservation_info)
        self._confirm_in_progress = False

        self.setWindowTitle("Prolonger la réservation")
        self.setFixedSize(400, 350)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout()

        # ── Informations ──
        info_group = QGroupBox("Informations de la réservation")
        form_layout = QFormLayout()

        form_layout.addRow(
            "Livre:",
            QLabel(self._reservation_info.get('titre', 'N/A')),
        )
        form_layout.addRow(
            "Type:",
            QLabel(self._reservation_info.get('type_ressource', 'N/A')),
        )
        form_layout.addRow(
            "Date réservation:",
            QLabel(self._reservation_info.get('date_reservation', 'N/A')),
        )
        form_layout.addRow(
            "Date expiration actuelle:",
            QLabel(self._reservation_info.get(
                'date_expiration_reservation', 'N/A'
            )),
        )

        info_group.setLayout(form_layout)
        layout.addWidget(info_group)

        # ── Nouvelle date ──
        date_group = QGroupBox("Nouvelle date d'expiration")
        date_layout = QVBoxLayout()

        date_layout.addWidget(
            QLabel("Sélectionnez la nouvelle date d'expiration:")
        )

        self._date_edit = QDateEdit()
        self._date_edit.setCalendarPopup(True)
        self._date_edit.setDate(
            QDate.currentDate().addDays(DEFAULT_PROLONGATION_DAYS)
        )
        # CWE-20 : Bornes min et max
        self._date_edit.setMinimumDate(
            QDate.currentDate().addDays(1)
        )
        self._date_edit.setMaximumDate(
            QDate.currentDate().addDays(MAX_PROLONGATION_DAYS)
        )

        date_layout.addWidget(self._date_edit)
        date_group.setLayout(date_layout)
        layout.addWidget(date_group)

        # ── Boutons ──
        button_layout = QHBoxLayout()
        self._ok_btn = QPushButton("Valider")
        self._cancel_btn = QPushButton("Annuler")

        # Vérifier la limite côté client (HINT, pas de sécurité)
        prolongations = self._get_prolongations_count()

        if prolongations >= MAX_PROLONGATIONS_RESERVATION:
            QMessageBox.warning(
                self, "Limite atteinte",
                f"Cette réservation a déjà été prolongée "
                f"{prolongations} fois.\n"
                f"La limite de {MAX_PROLONGATIONS_RESERVATION} "
                f"prolongation(s) est atteinte.",
            )
            self._ok_btn.setEnabled(False)
            self._date_edit.setEnabled(False)

        self._ok_btn.clicked.connect(self._valider_prolongation)
        self._cancel_btn.clicked.connect(self.reject)

        button_layout.addWidget(self._ok_btn)
        button_layout.addWidget(self._cancel_btn)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def _get_prolongations_count(self) -> int:
        """Récupère le nombre de prolongations (CWE-404)."""
        reservation_id = self._reservation_info.get('id_reservation')
        if not reservation_id:
            return 0

        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT prolongations_effectuees "
                    "FROM reservations WHERE id_reservation = ?",
                    (reservation_id,),
                )
                result = cursor.fetchone()
                if result and result[0] is not None:
                    return max(0, int(result[0]))
            return 0

        except (sqlite3.Error, ValueError):
            logger.warning(
                "Impossible de récupérer le nombre de prolongations"
            )
            return 0

    def _valider_prolongation(self):
        """Valide et applique la prolongation (CWE-693, CWE-362)."""
        # CWE-693 : Anti double-clic
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._ok_btn.setEnabled(False)

        try:
            new_date = self._date_edit.date()

            # CWE-20 : Validation date
            if not new_date.isValid():
                QMessageBox.warning(
                    self, "Date invalide",
                    "Veuillez sélectionner une date valide.",
                )
                return

            today = QDate.currentDate()
            days_diff = today.daysTo(new_date)

            if days_diff < 1:
                QMessageBox.warning(
                    self, "Date invalide",
                    "La date doit être dans le futur.",
                )
                return

            if days_diff > MAX_PROLONGATION_DAYS:
                QMessageBox.warning(
                    self, "Date invalide",
                    f"La prolongation maximale est de "
                    f"{MAX_PROLONGATION_DAYS} jours.",
                )
                return

            # CWE-362 : Mise à jour atomique
            date_str = new_date.toString("yyyy-MM-dd")

            if self._prolonger_atomique(date_str):
                logger.info(
                    "Réservation prolongée avec succès "
                    "(transaction atomique)"
                )
                QMessageBox.information(
                    self, "Succès",
                    "La réservation a été prolongée avec succès.",
                )
                super().accept()
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de prolonger la réservation.\n"
                    "La limite de prolongation a peut-être "
                    "été atteinte ou la réservation n'est plus active.",
                )

        except ProlongationReservationSecurityError as e:
            logger.warning("Validation échouée pour la prolongation")
            QMessageBox.warning(self, "Erreur de validation", str(e))

        except Exception:
            logger.error(
                "Erreur inattendue lors de la prolongation de réservation"
            )
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._ok_btn.setEnabled(True)

    def _prolonger_atomique(self, nouvelle_date: str) -> bool:
        """Prolonge la réservation en transaction atomique (CWE-362).

        L'UPDATE conditionnel vérifie côté serveur :
        1. La réservation existe
        2. La réservation est en cours (pas annulée/expirée/validée)
        3. Le nombre de prolongations est < MAX_PROLONGATIONS_RESERVATION
        """
        reservation_id = self._reservation_info.get('id_reservation')
        if not reservation_id:
            return False

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # CWE-362 : UPDATE conditionnel atomique
                cursor.execute(
                    """
                    UPDATE reservations
                    SET date_expiration_reservation = ?,
                        prolongations_effectuees = prolongations_effectuees + 1,
                        donnee_scannee = 'non'
                    WHERE id_reservation = ?
                      AND statut = 'en cours'
                      AND prolongations_effectuees < ?
                    """,
                    (
                        nouvelle_date,
                        reservation_id,
                        MAX_PROLONGATIONS_RESERVATION,
                    ),
                )

                if cursor.rowcount == 0:
                    logger.warning(
                        "Prolongation refusée : réservation introuvable, "
                        "inactive ou limite atteinte"
                    )
                    return False

                conn.commit()

            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors de la prolongation de réservation")
            return False