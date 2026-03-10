"""
Dialog sécurisé d'emprunt de livre avec scanner QR.

Sécurité appliquée :
  - CWE-502 : Validation stricte des données QR
  - CWE-20  : Validation de toutes les entrées utilisateur
  - CWE-362 : Transaction atomique vérification + insertion
  - CWE-404 : Context managers pour toutes les connexions DB
  - CWE-89  : Whitelist de types utilisateur
  - CWE-400 : Limite de redémarrage caméra
  - CWE-209 : Messages génériques sans détails techniques
  - CWE-693 : Protection anti double-clic
  - CWE-117 : Sanitization des logs
"""

import re
import sys
import sqlite3
import time
from pathlib import Path
from datetime import date

import cv2
import numpy as np
from pyzbar.pyzbar import decode

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QGroupBox, QLabel, QPushButton, QComboBox,
    QDateEdit, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox,
)
from PySide6.QtCore import Qt, QTimer, QDate, Signal
from PySide6.QtGui import QImage, QPixmap

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()


# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────
# Configurations à essayer dans l'ordre (CWE-20 : valeurs fixes, pas d'entrée utilisateur)
_CAMERA_CONFIGS = [
    (cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'), 1280, 720),  # Logitech C270
    (cv2.VideoWriter_fourcc('Y', 'U', 'Y', 'V'), 640, 480),   # Générique
    (-1, 640, 480),                                             # Codec par défaut
]

MAX_CAMERA_RESTART_ATTEMPTS = 3
MAX_CAMERA_INDEX = 5
CAMERA_FRAME_INTERVAL_MS = 30
CAMERA_INIT_DELAY = 2
CAMERA_CONFIG_RETRY = 3
CAMERA_CONFIG_DELAY = 0.5
# CWE-89 : Whitelist des types utilisateur et tables associées
ALLOWED_USER_TYPES = {
    'eleve':       ('eleves', 'id_eleve'),
    'utilisateur': ('utilisateurs', 'id_utilisateur'),
    'admin':       ('admins', 'id_admin'),
}

# CWE-502 : Validation des QR codes
MAX_QR_DATA_LENGTH = 500
QR_ALLOWED_PATTERN = re.compile(r'^[\w\-\.:/=+@#% ]{1,500}$', re.UNICODE)

# CWE-20 : Limites d'emprunt
MIN_EMPRUNT_DAYS = 1
MAX_EMPRUNT_DAYS = 90
MAX_NAME_LENGTH = 100
MAX_SEARCH_LENGTH = 200

# CWE-117 : Nettoyage logs
_CRLF_PATTERN = re.compile(r'[\r\n\x00\x1b]')


class EmpruntSecurityError(Exception):
    """Violation de sécurité dans le module d'emprunt."""
    pass


# ──────────────────────────────────────────────
# Utilitaires de sécurité
# ──────────────────────────────────────────────

def _sanitize_log(value: str, max_len: int = 50) -> str:
    """Nettoie une valeur pour les logs (CWE-117)."""
    if not isinstance(value, str):
        value = str(value)
    return _CRLF_PATTERN.sub('⏎', value)[:max_len]


def _validate_qr_data(qr_data: str) -> str:
    """Valide les données d'un QR code (CWE-502, CWE-20)."""
    if not isinstance(qr_data, str):
        raise EmpruntSecurityError("Données QR invalides")

    if len(qr_data) == 0:
        raise EmpruntSecurityError("QR code vide")

    if len(qr_data) > MAX_QR_DATA_LENGTH:
        raise EmpruntSecurityError("QR code trop long")

    if not QR_ALLOWED_PATTERN.match(qr_data):
        raise EmpruntSecurityError("QR code contient des caractères non autorisés")

    return qr_data


def _validate_name(name: str, field: str) -> str:
    """Valide un nom/prénom (CWE-20)."""
    if not isinstance(name, str):
        return ""
    sanitized = _CRLF_PATTERN.sub('', name.strip())
    if len(sanitized) > MAX_NAME_LENGTH:
        raise EmpruntSecurityError(f"{field} trop long")
    return sanitized


def _validate_integer_id(value, field: str) -> int:
    """Valide un ID entier positif (CWE-20)."""
    if value is None:
        raise EmpruntSecurityError(f"{field} requis")
    try:
        int_val = int(value)
    except (ValueError, TypeError):
        raise EmpruntSecurityError(f"{field} invalide")
    if int_val <= 0:
        raise EmpruntSecurityError(f"{field} doit être positif")
    return int_val


def _validate_user_type(user_type: str) -> str:
    """Valide le type d'utilisateur (CWE-89)."""
    if user_type not in ALLOWED_USER_TYPES:
        raise EmpruntSecurityError("Type d'utilisateur non autorisé")
    return user_type


def _parse_user_combo_data(combo_data: str) -> tuple:
    """Parse et valide les données du combo utilisateur (CWE-20).

    Format attendu : "type_id" (ex: "eleve_42")
    Returns: (user_type, user_id)
    """
    if not isinstance(combo_data, str):
        raise EmpruntSecurityError("Données utilisateur invalides")

    parts = combo_data.split('_', 1)
    if len(parts) != 2:
        raise EmpruntSecurityError("Format de données utilisateur invalide")

    user_type = _validate_user_type(parts[0])
    user_id = _validate_integer_id(parts[1], "ID utilisateur")

    return user_type, user_id


# ──────────────────────────────────────────────
# CWE-404 / CWE-284 : Connexion DB sécurisée
# ──────────────────────────────────────────────

class _SecureDBConnection:
    """Context manager pour connexion SQLite sécurisée."""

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
            self.conn.close()
            self.conn = None
        return False


# ──────────────────────────────────────────────
# Dialog principal : Scanner QR
# ──────────────────────────────────────────────

class EmprunterLivreDialog(QDialog):
    """Dialog d'emprunt avec scanner QR sécurisé."""

    qr_detected = Signal(str)

    def __init__(self, parent=None, user="", nom_user="", prenom_user=""):
        super().__init__(parent)
        self._parent_ref = parent
        self._user = _validate_name(str(user) if user else "", "user")
        self._nom = _validate_name(str(nom_user) if nom_user else "", "nom")
        self._prenom = _validate_name(str(prenom_user) if prenom_user else "", "prenom")
        self._camera = None
        self._camera_restart_count = 0
        self._qr_processing = False

        self._setup_ui()
        self._apply_styles()
        self._start_camera()

    def _setup_ui(self):
        self.setWindowTitle("Emprunter un livre")
        self.setFixedSize(800, 600)

        layout = QVBoxLayout()

        title = QLabel("EMPRUNTER UN LIVRE")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 18px; font-weight: bold; "
            "color: #1A365D; margin: 15px;"
        )
        layout.addWidget(title)

        self._camera_label = QLabel()
        self._camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._camera_label.setStyleSheet(
            "border: 2px solid #2C5282; background-color: black;"
        )
        self._camera_label.setMinimumSize(640, 480)
        layout.addWidget(self._camera_label)

        instructions = QLabel("Scannez le QR code du livre à emprunter")
        instructions.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instructions.setStyleSheet(
            "font-size: 14px; color: #4A5568; margin: 10px;"
        )
        layout.addWidget(instructions)

        button_layout = QHBoxLayout()
        self._btn_annuler = QPushButton("Annuler")
        self._btn_manuel = QPushButton("Saisie manuelle")

        self._btn_annuler.clicked.connect(self._close_camera_and_reject)
        self._btn_manuel.clicked.connect(self._open_manuel_dialog)
        self.qr_detected.connect(self._on_qr_detected)

        button_layout.addWidget(self._btn_annuler)
        button_layout.addWidget(self._btn_manuel)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        self._timer = QTimer()
        self._timer.timeout.connect(self._update_frame)

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background-color: #F7FAFC; }
            QLabel {
                color: #1A365D; font-family: 'Roboto';
                font-size: 14px; font-weight: bold;
            }
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px;
                font-family: 'Roboto'; font-size: 16px;
                font-weight: bold; padding: 10px; min-height: 30px;
            }
            QPushButton:hover { background-color: #1A365D; }
        """)

    # ── Caméra ──

    def _start_camera(self) -> bool:
        """Démarre la caméra avec détection multi-backend, multi-index
        et multi-codec (Logitech C270 compatible)."""
        try:
            if self._camera:
                self._camera.release()
                self._camera = None

            import platform
            system = platform.system()

            if system == "Windows":
                backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
            elif system == "Darwin":
                backends = [cv2.CAP_AVFOUNDATION]
            else:
                backends = [cv2.CAP_V4L2, cv2.CAP_GSTREAMER, cv2.CAP_ANY]

            camera_found = False

            for backend in backends:
                if camera_found:
                    break

                for index in range(MAX_CAMERA_INDEX + 1):
                    try:
                        self._camera = cv2.VideoCapture(index, backend)

                        if not self._camera.isOpened():
                            self._camera.release()
                            continue

                        time.sleep(CAMERA_INIT_DELAY)
                        ret, frame = self._camera.read()

                        if not ret or frame is None:
                            self._camera.release()
                            continue

                        # ── Multi-codec Logitech C270 + génériques ──
                        for codec, width, height in _CAMERA_CONFIGS:
                            try:
                                if codec != -1:
                                    self._camera.set(
                                        cv2.CAP_PROP_FOURCC, codec
                                    )

                                self._camera.set(
                                    cv2.CAP_PROP_FRAME_WIDTH, width
                                )
                                self._camera.set(
                                    cv2.CAP_PROP_FRAME_HEIGHT, height
                                )

                                # Vérifier que la config fonctionne
                                for _ in range(CAMERA_CONFIG_RETRY):
                                    ret, frame = self._camera.read()
                                    if ret and frame is not None:
                                        logger.info(
                                            "Caméra configurée avec succès"
                                        )
                                        camera_found = True
                                        break
                                    time.sleep(CAMERA_CONFIG_DELAY)

                                if camera_found:
                                    break

                            except Exception:
                                continue

                        if camera_found:
                            break

                        self._camera.release()

                    except Exception:
                        if self._camera:
                            self._camera.release()
                        continue

            if not camera_found:
                logger.warning("Aucune caméra fonctionnelle trouvée")
                QMessageBox.warning(
                    self, "Caméra",
                    "Impossible d'accéder à la caméra.\n\n"
                    "Veuillez vérifier :\n"
                    "1. Que la caméra est bien branchée\n"
                    "2. Que les pilotes sont installés\n"
                    "3. Qu'aucune autre application n'utilise la caméra",
                )
                self._open_manuel_dialog()
                return False

            self._camera_restart_count = 0
            self._timer.start(CAMERA_FRAME_INTERVAL_MS)
            return True

        except Exception:
            logger.error("Erreur d'initialisation de la caméra")
            QMessageBox.warning(
                self, "Caméra",
                "Erreur d'accès à la caméra.\n"
                "Veuillez utiliser la saisie manuelle.",
            )
            self._open_manuel_dialog()
            return False

    def _update_frame(self):
        """Met à jour l'affichage et détecte les QR codes."""
        if not self._camera or not self._camera.isOpened():
            return

        try:
            ret, frame = self._camera.read()
            if not ret or frame is None:
                self._handle_camera_failure()
                return

            frame = cv2.flip(frame, 1)

            # Détection QR
            if not self._qr_processing:
                decoded_objects = decode(frame)
                for obj in decoded_objects:
                    try:
                        qr_data = obj.data.decode('utf-8', errors='replace')
                        # Dessiner le contour
                        self._draw_qr_contour(frame, obj)
                        self.qr_detected.emit(qr_data)
                    except Exception:
                        continue

            # Affichage
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            qt_img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
            pixmap = QPixmap.fromImage(qt_img)
            self._camera_label.setPixmap(
                pixmap.scaled(640, 480, Qt.AspectRatioMode.KeepAspectRatio)
            )

        except Exception:
            logger.warning("Erreur lors de la mise à jour de la frame")

    def _draw_qr_contour(self, frame, obj):
        """Dessine le contour du QR code détecté."""
        try:
            points = obj.polygon
            if len(points) > 4:
                hull = cv2.convexHull(
                    np.array([p for p in points], dtype=np.float32)
                )
                hull = list(map(tuple, np.squeeze(hull)))
            else:
                hull = [(p.x, p.y) for p in points]

            n = len(hull)
            for j in range(n):
                cv2.line(frame, hull[j], hull[(j + 1) % n], (0, 255, 0), 3)
        except Exception:
            pass

    def _handle_camera_failure(self):
        """Gère les échecs caméra avec limite de redémarrage (CWE-400)."""
        self._camera_restart_count += 1

        if self._camera_restart_count > MAX_CAMERA_RESTART_ATTEMPTS:
            logger.error("Limite de redémarrage caméra atteinte")
            self._timer.stop()
            if self._camera:
                self._camera.release()
                self._camera = None
            QMessageBox.warning(
                self, "Caméra",
                "La caméra ne répond plus.\n"
                "Veuillez utiliser la saisie manuelle.",
            )
            return

        logger.warning("Tentative de redémarrage caméra")
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None
        time.sleep(0.5)
        self._start_camera()

    # ── Traitement QR ──

    def _on_qr_detected(self, qr_data: str):
        """Traite les données QR de manière sécurisée (CWE-502)."""
        if self._qr_processing:
            return
        self._qr_processing = True

        try:
            self._timer.stop()
            if self._camera:
                self._camera.release()
                self._camera = None

            # CWE-502 : Validation stricte
            validated_qr = _validate_qr_data(qr_data)

            livre_info = self._verifier_livre(validated_qr)
            if livre_info:
                self._verifier_disponibilite(livre_info)
            else:
                QMessageBox.warning(
                    self, "Livre non trouvé",
                    "Le QR code scanné ne correspond à aucun livre.",
                )
                self._qr_processing = False
                self._start_camera()

        except EmpruntSecurityError:
            logger.warning("QR code invalide détecté")
            QMessageBox.warning(
                self, "QR invalide",
                "Le QR code scanné n'est pas valide.",
            )
            self._qr_processing = False
            self._start_camera()

        except Exception:
            logger.error("Erreur lors du traitement du QR code")
            QMessageBox.warning(
                self, "Erreur",
                "Erreur lors du traitement du QR code.",
            )
            self._qr_processing = False
            self._start_camera()

    def _verifier_livre(self, qr_data: str) -> dict | None:
        """Vérifie l'existence du livre (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT id_ressource, titre, auteur,
                           statut_general, localisation
                    FROM ressources
                    WHERE qr_code = ? AND desherbage IS NULL
                    """,
                    (qr_data,),
                )
                result = cursor.fetchone()

                if result:
                    cols = [
                        'id_ressource', 'titre', 'auteur',
                        'statut_general', 'localisation',
                    ]
                    return dict(zip(cols, result))
            return None

        except sqlite3.Error:
            logger.error("Erreur lors de la vérification du livre")
            return None

    def _verifier_disponibilite(self, livre_info: dict):
        """Vérifie la disponibilité du livre."""
        if livre_info.get('statut_general') != 'disponible':
            QMessageBox.warning(
                self, "Livre indisponible",
                "Ce livre n'est pas disponible actuellement.",
            )
            self._qr_processing = False
            self._start_camera()
        else:
            self._open_dialog_emprunt(livre_info)

    def _open_dialog_emprunt(self, livre_info: dict):
        """Ouvre le dialogue de complétion d'emprunt."""
        dialog = CompleterEmpruntDialog(
            livre_info, self._parent_ref,
            self._user, self._nom, self._prenom,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()
        else:
            self._qr_processing = False
            self._start_camera()

    def _open_manuel_dialog(self):
        """Ouvre le dialogue de saisie manuelle."""
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None

        dialog = SaisieManuelleEmpruntDialog(
            self._parent_ref, self._user, self._nom, self._prenom,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()

    def _close_camera_and_reject(self):
        """Libère la caméra et ferme."""
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None
        self.reject()

    def closeEvent(self, event):
        """Garantit la libération de la caméra (CWE-404)."""
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None
        super().closeEvent(event)


# ──────────────────────────────────────────────
# Dialog saisie manuelle
# ──────────────────────────────────────────────

class SaisieManuelleEmpruntDialog(QDialog):
    """Dialog de saisie manuelle pour l'emprunt."""

    def __init__(self, parent=None, user="", nom="", prenom=""):
        super().__init__(parent)
        self._parent_ref = parent
        self._user = _validate_name(str(user) if user else "", "user")
        self._nom = _validate_name(str(nom) if nom else "", "nom")
        self._prenom = _validate_name(str(prenom) if prenom else "", "prenom")

        self._setup_ui()
        self._apply_styles()
        self._charger_livres_disponibles()

    def _setup_ui(self):
        self.setWindowTitle("Saisie manuelle - Emprunt")
        self.setFixedSize(800, 600)

        layout = QVBoxLayout()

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
        self._search_edit.setMaxLength(MAX_SEARCH_LENGTH)
        self._search_edit.textChanged.connect(self._filtrer_tableau)

        search_layout.addWidget(search_label)
        search_layout.addWidget(self._search_edit)
        layout.addLayout(search_layout)

        # Tableau
        self._table_widget = QTableWidget()
        self._table_widget.setColumnCount(5)
        self._table_widget.setHorizontalHeaderLabels(
            ["ID", "Titre", "Auteur", "Genre", "Localisation"]
        )
        self._table_widget.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._table_widget.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._table_widget.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self._table_widget.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table_widget.doubleClicked.connect(self._valider_selection)
        layout.addWidget(self._table_widget)

        # Info utilisateur
        if self._nom and self._prenom:
            user_info = QLabel(
                f"Emprunt pour : {_sanitize_log(self._prenom)} "
                f"{_sanitize_log(self._nom)}"
            )
            user_info.setStyleSheet(
                "font-weight: bold; color: #2C5282; margin: 5px;"
            )
            layout.addWidget(user_info)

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

    def _charger_livres_disponibles(self):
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

            self._table_widget.setRowCount(len(livres))
            for row, livre in enumerate(livres):
                for col, value in enumerate(livre):
                    item = QTableWidgetItem(str(value) if value else "")
                    self._table_widget.setItem(row, col, item)

            self._table_widget.resizeColumnsToContents()

            if livres:
                self._table_widget.selectRow(0)

        except sqlite3.Error:
            logger.error("Erreur lors du chargement des livres")

    def _filtrer_tableau(self):
        """Filtre le tableau par texte de recherche."""
        # CWE-20 : Limiter la longueur
        search_text = self._search_edit.text()[:MAX_SEARCH_LENGTH].lower()

        for row in range(self._table_widget.rowCount()):
            match = False
            for col in range(1, self._table_widget.columnCount()):
                item = self._table_widget.item(row, col)
                if item and search_text in item.text().lower():
                    match = True
                    break
            self._table_widget.setRowHidden(row, not match)

    def _valider_selection(self):
        """Valide la sélection du livre."""
        current_row = self._table_widget.currentRow()
        if current_row == -1:
            QMessageBox.warning(
                self, "Sélection invalide",
                "Veuillez sélectionner un livre.",
            )
            return

        item_id = self._table_widget.item(current_row, 0)
        if not item_id:
            QMessageBox.warning(
                self, "Erreur",
                "Impossible de récupérer le livre sélectionné.",
            )
            return

        try:
            livre_id = _validate_integer_id(item_id.text(), "ID livre")
        except EmpruntSecurityError:
            QMessageBox.warning(self, "Erreur", "ID de livre invalide.")
            return

        livre_info = self._get_livre_info(livre_id)
        if livre_info:
            self._open_dialog_emprunt(livre_info)

    def _get_livre_info(self, livre_id: int) -> dict | None:
        """Récupère les infos du livre (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT id_ressource, titre, auteur,
                           statut_general, localisation
                    FROM ressources
                    WHERE id_ressource = ? AND desherbage IS NULL
                    """,
                    (livre_id,),
                )
                result = cursor.fetchone()

                if result:
                    cols = [
                        'id_ressource', 'titre', 'auteur',
                        'statut_general', 'localisation',
                    ]
                    return dict(zip(cols, result))
            return None

        except sqlite3.Error:
            logger.error("Erreur lors de la récupération du livre")
            return None

    def _open_dialog_emprunt(self, livre_info: dict):
        """Ouvre le dialogue d'emprunt."""
        dialog = CompleterEmpruntDialog(
            livre_info, self._parent_ref,
            self._user, self._nom, self._prenom,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()


# ──────────────────────────────────────────────
# Dialog de complétion d'emprunt
# ──────────────────────────────────────────────

class CompleterEmpruntDialog(QDialog):
    """Dialog pour finaliser un emprunt de manière sécurisée."""

    def __init__(self, livre_info, parent=None, user="", nom="", prenom=""):
        super().__init__(parent)

        # Validation des entrées
        if not isinstance(livre_info, dict):
            raise EmpruntSecurityError("livre_info invalide")

        self._livre_info = {
            'id_ressource': _validate_integer_id(
                livre_info.get('id_ressource'), 'id_ressource'
            ),
            'titre': _sanitize_log(
                str(livre_info.get('titre', 'N/A')), 200
            ),
            'auteur': _sanitize_log(
                str(livre_info.get('auteur', 'N/A')), 100
            ),
            'statut_general': str(
                livre_info.get('statut_general', 'inconnu')
            ),
            'localisation': _sanitize_log(
                str(livre_info.get('localisation', 'N/A')), 100
            ),
        }

        self._parent_ref = parent
        self._user = _validate_name(str(user) if user else "", "user")
        self._nom = _validate_name(str(nom) if nom else "", "nom")
        self._prenom = _validate_name(str(prenom) if prenom else "", "prenom")
        self._confirm_in_progress = False

        self._setup_ui()
        self._apply_styles()

    def _setup_ui(self):
        self.setWindowTitle("Confirmer l'emprunt")
        self.setFixedSize(500, 400)

        layout = QVBoxLayout()

        title = QLabel(
            f"EMPRUNT DU LIVRE\n{self._livre_info['titre']}"
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 16px; font-weight: bold; "
            "color: #1A365D; margin: 10px;"
        )
        layout.addWidget(title)

        # Infos livre
        info_group = QGroupBox("Informations du livre")
        info_layout = QFormLayout()

        info_layout.addRow("Titre:", QLabel(self._livre_info['titre']))
        info_layout.addRow("Auteur:", QLabel(self._livre_info['auteur']))
        info_layout.addRow(
            "Localisation:",
            QLabel(self._livre_info['localisation']),
        )

        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Formulaire
        form_group = QGroupBox("Détails de l'emprunt")
        form_layout = QFormLayout()

        self._utilisateur_combo = QComboBox()
        self._charger_utilisateurs()
        form_layout.addRow("Utilisateur :", self._utilisateur_combo)

        # CWE-20 : Bornes de date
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
        form_layout.addRow("Date de retour prévue :", self._date_retour_edit)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        # Boutons
        button_layout = QHBoxLayout()
        self._btn_emprunter = QPushButton("Confirmer l'emprunt")
        self._btn_annuler = QPushButton("Annuler")

        self._btn_emprunter.clicked.connect(self._confirmer_emprunt)
        self._btn_annuler.clicked.connect(self.reject)

        button_layout.addWidget(self._btn_emprunter)
        button_layout.addWidget(self._btn_annuler)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background-color: #F7FAFC; }
            QGroupBox {
                font-weight: bold; border: 2px solid #CBD5E0;
                border-radius: 8px; margin-top: 10px;
            }
            QLabel {
                color: #1A365D; font-family: 'Roboto';
                font-size: 14px; font-weight: bold;
            }
            QComboBox, QDateEdit {
                border: 1px solid #E2E8F0; border-radius: 5px;
                padding: 5px; min-height: 30px;
            }
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px; padding: 10px;
            }
        """)

    def _charger_utilisateurs(self):
        """Charge les utilisateurs correspondants (CWE-404, CWE-89)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()

                # Requêtes paramétrées pour chaque type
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
                        display = f"{row[1]} {row[2]} ({display_type})"
                        data = f"{user_type}_{row[0]}"
                        self._utilisateur_combo.addItem(display, data)

        except sqlite3.Error:
            logger.error("Erreur lors du chargement des utilisateurs")

    def _confirmer_emprunt(self):
        """Confirme l'emprunt de manière sécurisée."""
        # CWE-693 : Anti double-clic
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._btn_emprunter.setEnabled(False)

        try:
            combo_data = self._utilisateur_combo.currentData()
            if not combo_data:
                QMessageBox.warning(
                    self, "Sélection invalide",
                    "Veuillez sélectionner un utilisateur.",
                )
                return

            # CWE-20 : Parser et valider
            user_type, user_id = _parse_user_combo_data(combo_data)

            # CWE-20 : Valider la date
            retour_date = self._date_retour_edit.date()
            today = QDate.currentDate()

            days_diff = today.daysTo(retour_date)
            if days_diff < MIN_EMPRUNT_DAYS or days_diff > MAX_EMPRUNT_DAYS:
                QMessageBox.warning(
                    self, "Date invalide",
                    f"La date de retour doit être entre "
                    f"{MIN_EMPRUNT_DAYS} et {MAX_EMPRUNT_DAYS} jours.",
                )
                return

            # CWE-362 : Transaction atomique
            if self._creer_emprunt_atomique(user_type, user_id, retour_date):
                QMessageBox.information(
                    self, "Succès", "Emprunt créé avec succès."
                )
                self.accept()
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Impossible de créer l'emprunt. "
                    "Le livre n'est peut-être plus disponible.",
                )

        except EmpruntSecurityError as e:
            logger.warning("Validation échouée pour l'emprunt")
            QMessageBox.warning(self, "Erreur de validation", str(e))

        except Exception:
            logger.error("Erreur inattendue lors de l'emprunt")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._btn_emprunter.setEnabled(True)

    def _creer_emprunt_atomique(
        self,
        user_type: str,
        user_id: int,
        retour_date: QDate,
    ) -> bool:
        """Crée l'emprunt en transaction atomique (CWE-362).

        Vérifie la disponibilité ET insère dans la même transaction
        pour éviter les doubles emprunts.
        """
        _validate_user_type(user_type)
        ressource_id = self._livre_info['id_ressource']

        eleve_id = user_id if user_type == 'eleve' else None
        utilisateur_id = user_id if user_type == 'utilisateur' else None
        admin_id = user_id if user_type == 'admin' else None

        date_retour_str = retour_date.toString('yyyy-MM-dd')

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # CWE-362 : Vérifier ET réserver atomiquement
                # UPDATE conditionnel : ne modifie que si disponible
                cursor.execute(
                    """
                    UPDATE ressources
                    SET statut_general = 'emprunté'
                    WHERE id_ressource = ?
                      AND statut_general = 'disponible'
                      AND desherbage IS NULL
                    """,
                    (ressource_id,),
                )

                if cursor.rowcount == 0:
                    # Le livre n'était plus disponible
                    logger.warning(
                        "Livre non disponible lors de la tentative d'emprunt"
                    )
                    return False

                # Insérer l'emprunt
                cursor.execute(
                    """
                    INSERT INTO emprunts (
                        ressource_id, utilisateur_id, eleve_id, admin_id,
                        date_emprunt, date_retour_prevue,
                        statut, traitee_par
                    ) VALUES (
                        ?, ?, ?, ?,
                        datetime('now'), ?,
                        'actif', ?
                    )
                    """,
                    (
                        ressource_id,
                        utilisateur_id,
                        eleve_id,
                        admin_id,
                        date_retour_str,
                        self._user or "Système",
                    ),
                )

                # Commit atomique des deux opérations
                conn.commit()

            logger.info("Emprunt créé avec succès (transaction atomique)")
            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors de la création de l'emprunt")
            return False