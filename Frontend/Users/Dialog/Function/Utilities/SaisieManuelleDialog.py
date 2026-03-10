"""
Dialog sécurisé de saisie manuelle pour la recherche et réservation de livres.

Sécurité appliquée :
  - CWE-362 : Vérification de disponibilité déléguée au dialog de réservation (atomique)
  - CWE-404 : Context managers pour toutes les connexions DB
  - CWE-20  : Validation stricte de toutes les entrées
  - CWE-284 : PRAGMAs de sécurité activés
  - CWE-693 : Protection anti double-clic
  - CWE-209 : Messages génériques sans détails techniques
  - CWE-117 : Sanitization des logs
"""

import re
import sys
import sqlite3
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox,
    QHeaderView,
)
from PySide6.QtCore import Qt

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path
from Frontend.Users.Dialog.Reservation import ReservationDialog

DB_PATH = get_database_path()


# ──────────────────────────────────────────────
# Constantes
# ──────────────────────────────────────────────

MAX_SEARCH_LENGTH = 200
MAX_NAME_LENGTH = 100
MAX_TITLE_LENGTH = 200

ALLOWED_STATUTS_INDISPONIBLES = frozenset({'emprunté', 'reservé', 'hors usage'})

_CRLF = re.compile(r'[\r\n\x00\x1b]')


class SaisieManuelleSecurityError(Exception):
    """Violation de sécurité dans le dialog de saisie manuelle."""
    pass


# ──────────────────────────────────────────────
# Utilitaires
# ──────────────────────────────────────────────

def _sanitize_display(value, max_len: int = 100) -> str:
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return _CRLF.sub('', value)[:max_len]


def _validate_name(name: str, field: str) -> str:
    if not isinstance(name, str):
        return ""
    sanitized = _CRLF.sub('', name.strip())
    return sanitized[:MAX_NAME_LENGTH]


def _validate_integer_id(value, field: str) -> int:
    if value is None:
        raise SaisieManuelleSecurityError(f"{field} requis")
    try:
        v = int(value)
    except (ValueError, TypeError):
        raise SaisieManuelleSecurityError(f"{field} invalide")
    if v <= 0:
        raise SaisieManuelleSecurityError(f"{field} doit être positif")
    return v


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
            self.conn.close()
            self.conn = None
        return False


# ──────────────────────────────────────────────
# Dialog principal
# ──────────────────────────────────────────────

class SaisieManuelleDialog(QDialog):
    """Dialog sécurisé de saisie manuelle pour la recherche de livres."""

    def __init__(self, parent=None, user="", nom="", prenom=""):
        super().__init__(parent)

        # CWE-20 : Validation des entrées
        self._parent_ref = parent
        self._user = _validate_name(str(user) if user else "", "user")
        self._nom = _validate_name(str(nom) if nom else "", "nom")
        self._prenom = _validate_name(str(prenom) if prenom else "", "prenom")
        self._confirm_in_progress = False

        self._setup_ui()
        self._apply_styles()
        self._charger_livres()

    def _setup_ui(self):
        self.setWindowTitle("Saisie manuelle du livre")
        self.setFixedSize(800, 600)

        layout = QVBoxLayout()

        # Titre
        title = QLabel("SAISIE MANUELLE DU LIVRE")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 16px; font-weight: bold; "
            "color: #1A365D; margin: 10px;"
        )
        layout.addWidget(title)

        # Recherche
        search_layout = QHBoxLayout()
        search_label = QLabel("Rechercher:")
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText(
            "Rechercher par titre, auteur, genre, localisation..."
        )
        # CWE-20 : Limiter la longueur
        self._search_edit.setMaxLength(MAX_SEARCH_LENGTH)
        self._search_edit.textChanged.connect(self._filtrer_tableau)

        search_layout.addWidget(search_label)
        search_layout.addWidget(self._search_edit)
        layout.addLayout(search_layout)

        # Tableau
        self._table = QTableWidget()
        self._table.setColumnCount(5)
        self._table.setHorizontalHeaderLabels([
            "ID", "Titre", "Auteur", "Genre", "Localisation",
        ])
        self._table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table.doubleClicked.connect(self._valider_selection)
        layout.addWidget(self._table)

        # Boutons
        button_layout = QHBoxLayout()
        self._btn_valider = QPushButton("Valider la sélection")
        self._btn_annuler = QPushButton("Annuler")

        self._btn_valider.clicked.connect(self._valider_selection)
        self._btn_annuler.clicked.connect(self.reject)

        button_layout.addWidget(self._btn_valider)
        button_layout.addWidget(self._btn_annuler)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background-color: #F7FAFC; }
            QLabel {
                color: #1A365D; font-family: 'Roboto';
                font-size: 14px; font-weight: bold;
            }
            QLineEdit {
                border: 1px solid #E2E8F0; border-radius: 5px;
                padding: 8px; background-color: white;
                font-family: 'Roboto'; font-size: 14px;
            }
            QTableWidget {
                border: 1px solid #E2E8F0; border-radius: 5px;
                background-color: white; gridline-color: #E2E8F0;
                font-family: 'Roboto'; font-size: 12px;
            }
            QTableWidget::item {
                padding: 8px; border-bottom: 1px solid #F1F5F9;
            }
            QTableWidget::item:selected {
                background-color: #2C5282; color: white;
            }
            QHeaderView::section {
                background-color: #2C5282; color: white;
                padding: 8px; border: none; font-weight: bold;
            }
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px;
                font-family: 'Roboto'; font-size: 14px;
                font-weight: bold; padding: 10px; min-height: 30px;
            }
            QPushButton:hover { background-color: #1A365D; }
        """)

    # ──────────────────────────────────────────
    # Chargement et filtrage
    # ──────────────────────────────────────────

    def _charger_livres(self):
        """Charge les livres disponibles (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT id_ressource, titre, auteur, genre, localisation
                    FROM ressources
                    WHERE statut_general = 'disponible'
                      AND desherbage IS NULL
                    ORDER BY titre
                    """
                )
                livres = cursor.fetchall()

            self._table.setRowCount(len(livres))

            for row, livre in enumerate(livres):
                for col, value in enumerate(livre):
                    item = QTableWidgetItem(
                        _sanitize_display(str(value) if value else "", 200)
                    )
                    self._table.setItem(row, col, item)

            self._table.resizeColumnsToContents()

            if livres:
                self._table.selectRow(0)

        except sqlite3.Error:
            logger.error("Erreur lors du chargement des livres")

    def _filtrer_tableau(self):
        """Filtre le tableau par texte de recherche."""
        # CWE-20 : Limiter la longueur
        search_text = self._search_edit.text()[:MAX_SEARCH_LENGTH].lower()

        for row in range(self._table.rowCount()):
            match = False
            for col in range(1, self._table.columnCount()):
                item = self._table.item(row, col)
                if item and search_text in item.text().lower():
                    match = True
                    break
            self._table.setRowHidden(row, not match)

    # ──────────────────────────────────────────
    # Sélection et réservation
    # ──────────────────────────────────────────

    def _valider_selection(self):
        """Valide la sélection avec protection double-clic (CWE-693)."""
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._btn_valider.setEnabled(False)

        try:
            current_row = self._table.currentRow()
            if current_row == -1:
                QMessageBox.warning(
                    self, "Sélection invalide",
                    "Veuillez sélectionner un livre dans le tableau.",
                )
                return

            item_id = self._table.item(current_row, 0)
            if not item_id:
                QMessageBox.warning(
                    self, "Erreur",
                    "Impossible de récupérer le livre sélectionné.",
                )
                return

            # CWE-20 : Validation de l'ID
            try:
                livre_id = _validate_integer_id(item_id.text(), "ID livre")
            except SaisieManuelleSecurityError:
                QMessageBox.warning(self, "Erreur", "ID de livre invalide.")
                return

            livre_info = self._get_livre_info(livre_id)
            if livre_info:
                self._verifier_et_reserver(livre_info)
            else:
                QMessageBox.warning(
                    self, "Erreur",
                    "Impossible de récupérer les informations du livre.",
                )

        except Exception:
            logger.error("Erreur inattendue lors de la sélection")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._btn_valider.setEnabled(True)

    def _get_livre_info(self, livre_id: int) -> dict | None:
        """Récupère les informations du livre (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT id_ressource, titre, auteur,
                           type_ressource, statut_general, localisation
                    FROM ressources
                    WHERE id_ressource = ?
                      AND desherbage IS NULL
                    """,
                    (livre_id,),
                )
                result = cursor.fetchone()

                if result:
                    cols = [
                        'id_ressource', 'titre', 'auteur',
                        'type_ressource', 'statut_general', 'localisation',
                    ]
                    info = dict(zip(cols, result))
                    # Sanitiser les valeurs textuelles
                    for key in ('titre', 'auteur', 'type_ressource', 'localisation'):
                        info[key] = _sanitize_display(
                            str(info.get(key, '')), MAX_TITLE_LENGTH
                        )
                    return info
            return None

        except sqlite3.Error:
            logger.error("Erreur lors de la récupération du livre")
            return None

    def _verifier_et_reserver(self, livre_info: dict):
        """Vérifie la disponibilité et ouvre le dialog de réservation.

        Note CWE-362 : La vérification ici est un HINT côté client.
        La vraie vérification atomique se fait dans ReservationDialog
        via UPDATE conditionnel WHERE statut = 'disponible'.
        """
        statut = livre_info.get('statut_general', '')

        if statut in ALLOWED_STATUTS_INDISPONIBLES:
            # CWE-209 : Message générique sans le statut brut
            QMessageBox.information(
                self, "Livre indisponible",
                "Ce livre n'est pas disponible actuellement.",
            )
        elif statut == 'disponible':
            self._open_reservation_dialog(livre_info)
        else:
            # Statut inconnu → traiter comme indisponible
            logger.warning("Statut de livre inconnu détecté")
            QMessageBox.information(
                self, "Livre indisponible",
                "Ce livre n'est pas disponible actuellement.",
            )

    def _open_reservation_dialog(self, livre_info: dict):
        """Ouvre le dialog de réservation sécurisé."""
        dialog = ReservationDialog(
            livre_info,
            self._parent_ref,
            self._nom,
            self._prenom,
            self._user,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()