"""
Dialog sécurisé de retour de livre avec scanner QR.

Sécurité appliquée :
  - CWE-502 : Validation stricte des données QR
  - CWE-89  : Whitelist de types utilisateur, requêtes paramétrées
  - CWE-362 : Transaction atomique vérification + retour
  - CWE-404 : Context managers pour toutes les connexions DB
  - CWE-20  : Validation de tous les paramètres (état physique, IDs)
  - CWE-400 : Limite de redémarrage caméra
  - CWE-209 : Messages génériques sans détails techniques
  - CWE-693 : Protection anti double-clic
  - CWE-117 : Sanitization des logs
"""

import re
import sys
import time
import sqlite3
from datetime import datetime, date
from pathlib import Path

import cv2
import numpy as np
from pyzbar.pyzbar import decode

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QGroupBox, QLabel, QPushButton, QComboBox,
    QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QRadioButton, QButtonGroup,
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap, QColor

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()

# ── Constantes caméra ──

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
# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────

# CWE-89 : Types utilisateur et colonnes SQL autorisées
ALLOWED_USER_TYPES = {
    'élève':      ('e.eleve_id',       'id_eleve'),
    'enseignant': ('e.utilisateur_id', 'id_utilisateur'),
    'personnel':  ('e.utilisateur_id', 'id_utilisateur'),
    'admin':      ('e.admin_id',       'id_admin'),
}

# CWE-20 : États physiques autorisés
ALLOWED_ETATS = frozenset({'neuf', 'bon', 'moyen', 'mauvais'})

# CWE-502 : QR code
MAX_QR_DATA_LENGTH = 500
QR_ALLOWED_PATTERN = re.compile(r'^[\w\-\.:/=+@#% ]{1,500}$', re.UNICODE)

# CWE-20 : Limites
MAX_SEARCH_LENGTH = 200
MAX_NAME_LENGTH = 100
MAX_RETARD_JOURS = 3650

# CWE-117
_CRLF = re.compile(r'[\r\n\x00\x1b]')


class RetourSecurityError(Exception):
    """Violation de sécurité dans le module de retour."""
    pass


# ──────────────────────────────────────────────
# Utilitaires de sécurité
# ──────────────────────────────────────────────

def _sanitize_log(value, max_len: int = 50) -> str:
    if not isinstance(value, str):
        value = str(value)
    return _CRLF.sub('⏎', value)[:max_len]


def _validate_qr_data(qr_data: str) -> str:
    if not isinstance(qr_data, str) or not qr_data:
        raise RetourSecurityError("Données QR invalides")
    if len(qr_data) > MAX_QR_DATA_LENGTH:
        raise RetourSecurityError("QR code trop long")
    if not QR_ALLOWED_PATTERN.match(qr_data):
        raise RetourSecurityError("QR code contient des caractères non autorisés")
    return qr_data


def _validate_integer_id(value, field: str) -> int:
    if value is None:
        raise RetourSecurityError(f"{field} requis")
    try:
        v = int(value)
    except (ValueError, TypeError):
        raise RetourSecurityError(f"{field} invalide")
    if v <= 0:
        raise RetourSecurityError(f"{field} doit être positif")
    return v


def _validate_etat_physique(etat: str) -> str:
    if etat not in ALLOWED_ETATS:
        raise RetourSecurityError("État physique non autorisé")
    return etat


def _validate_user_type_for_query(user_type: str) -> str:
    if user_type not in ALLOWED_USER_TYPES:
        raise RetourSecurityError("Type d'utilisateur non reconnu")
    return user_type


def _sanitize_display(text, max_len: int = 100) -> str:
    if not isinstance(text, str):
        text = str(text) if text is not None else ""
    sanitized = _CRLF.sub('', text)
    return sanitized[:max_len]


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
# Dialog principal : Scanner QR pour retour
# ──────────────────────────────────────────────

class RendreLivreDialog(QDialog):
    qr_detected = Signal(str)

    def __init__(self, parent=None, user_data=None):
        super().__init__(parent)
        self._parent_ref = parent
        self._camera = None
        self._camera_restart_count = 0
        self._qr_processing = False

        # CWE-20 : Valider user_data
        if user_data and isinstance(user_data, dict):
            self._user_data = {
                k: _sanitize_display(str(v)) for k, v in user_data.items()
            }
        else:
            self._user_data = {}

        self._setup_ui()
        self._apply_styles()
        self._start_camera()

    def _setup_ui(self):
        self.setWindowTitle("Rendre un livre")
        self.setFixedSize(800, 600)

        layout = QVBoxLayout()

        title = QLabel("RENDRE UN LIVRE")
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

        instructions = QLabel("Scannez le QR code du livre à rendre")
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
                padding: 10px; min-height: 30px;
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
        if not self._camera or not self._camera.isOpened():
            return

        try:
            ret, frame = self._camera.read()
            if not ret or frame is None:
                self._handle_camera_failure()
                return

            frame = cv2.flip(frame, 1)

            if not self._qr_processing:
                decoded_objects = decode(frame)
                for obj in decoded_objects:
                    try:
                        qr_data = obj.data.decode('utf-8', errors='replace')
                        self._draw_qr_contour(frame, obj)
                        self.qr_detected.emit(qr_data)
                    except Exception:
                        continue

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            qt_img = QImage(
                rgb.data, w, h, ch * w, QImage.Format.Format_RGB888
            )
            pixmap = QPixmap.fromImage(qt_img)
            self._camera_label.setPixmap(
                pixmap.scaled(640, 480, Qt.AspectRatioMode.KeepAspectRatio)
            )

        except Exception:
            logger.warning("Erreur lors de la mise à jour de la frame")

    def _draw_qr_contour(self, frame, obj):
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

        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None
        time.sleep(0.5)
        self._start_camera()

    # ── QR ──

    def _on_qr_detected(self, qr_data: str):
        if self._qr_processing:
            return
        self._qr_processing = True

        try:
            self._timer.stop()
            if self._camera:
                self._camera.release()
                self._camera = None

            validated_qr = _validate_qr_data(qr_data)
            emprunt_info = self._verifier_emprunt(validated_qr)

            if emprunt_info:
                self._confirmer_retour(emprunt_info)
            else:
                QMessageBox.warning(
                    self, "Non trouvé",
                    "Ce livre n'est pas actuellement emprunté "
                    "ou le QR code n'est pas reconnu.",
                )
                self._qr_processing = False
                self._start_camera()

        except RetourSecurityError:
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

    def _verifier_emprunt(self, qr_data: str) -> dict | None:
        """Vérifie l'emprunt actif pour ce livre (CWE-404)."""
        try:
            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT e.id_emprunt, e.ressource_id, e.statut,
                           r.titre, r.auteur, r.localisation,
                           u.nom, u.prenom, u.type_utilisateur,
                           el.nom, el.prenom,
                           a.nom, a.prenom
                    FROM emprunts e
                    JOIN ressources r ON e.ressource_id = r.id_ressource
                    LEFT JOIN utilisateurs u
                        ON e.utilisateur_id = u.id_utilisateur
                    LEFT JOIN eleves el
                        ON e.eleve_id = el.id_eleve
                    LEFT JOIN admins a
                        ON e.admin_id = a.id_admin
                    WHERE r.qr_code = ? AND e.statut = 'actif'
                    """,
                    (qr_data,),
                )
                result = cursor.fetchone()

                if not result:
                    return None

                info = {
                    'id_emprunt': result[0],
                    'ressource_id': result[1],
                    'statut': result[2],
                    'titre': _sanitize_display(result[3]),
                    'auteur': _sanitize_display(result[4]),
                    'localisation': _sanitize_display(result[5]),
                }

                # Déterminer l'emprunteur
                if result[9]:  # eleve
                    info['nom'] = _sanitize_display(result[9])
                    info['prenom'] = _sanitize_display(result[10])
                    info['type'] = 'élève'
                elif result[6]:  # utilisateur
                    info['nom'] = _sanitize_display(result[6])
                    info['prenom'] = _sanitize_display(result[7])
                    info['type'] = _sanitize_display(result[8] or 'personnel')
                elif result[11]:  # admin
                    info['nom'] = _sanitize_display(result[11])
                    info['prenom'] = _sanitize_display(result[12])
                    info['type'] = 'admin'
                else:
                    info['nom'] = 'Inconnu'
                    info['prenom'] = ''
                    info['type'] = 'inconnu'

                return info

        except sqlite3.Error:
            logger.error("Erreur lors de la vérification de l'emprunt")
            return None

    def _confirmer_retour(self, emprunt_info: dict):
        """Confirmation sécurisée du retour."""
        safe_titre = _sanitize_display(emprunt_info.get('titre', 'N/A'))
        safe_loc = _sanitize_display(emprunt_info.get('localisation', 'N/A'))
        safe_nom = _sanitize_display(
            f"{emprunt_info.get('prenom', '')} {emprunt_info.get('nom', '')}"
        )

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation de retour")
        msg_box.setText(
            f"Confirmer le retour du livre ?\n\n"
            f"Titre : {safe_titre}\n"
            f"Rayon : {safe_loc}\n"
            f"Emprunté par : {safe_nom}"
        )
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()

        if msg_box.clickedButton() == btn_oui:
            if self._enregistrer_retour_atomique(emprunt_info):
                QMessageBox.information(
                    self, "Succès", "Livre retourné avec succès."
                )
                self.accept()
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Erreur lors du retour du livre.",
                )
                self._qr_processing = False
                self._start_camera()
        else:
            self._qr_processing = False
            self._start_camera()

    def _enregistrer_retour_atomique(self, emprunt_info: dict) -> bool:
        """Enregistre le retour en transaction atomique (CWE-362)."""
        # Demander l'état physique
        dialog = EtatPhysiqueDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False

        etat = dialog.get_etat_physique()
        if not etat:
            return False

        try:
            validated_etat = _validate_etat_physique(etat)
            emprunt_id = _validate_integer_id(
                emprunt_info.get('id_emprunt'), 'id_emprunt'
            )
            ressource_id = _validate_integer_id(
                emprunt_info.get('ressource_id'), 'ressource_id'
            )
        except RetourSecurityError:
            logger.error("Données de retour invalides")
            return False

        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # CWE-362 : UPDATE conditionnel atomique
                cursor.execute(
                    """
                    UPDATE emprunts
                    SET date_retour_effective = datetime('now'),
                        statut = 'retourné',
                        donnee_scannee = 'non'
                    WHERE id_emprunt = ? AND statut = 'actif'
                    """,
                    (emprunt_id,),
                )

                if cursor.rowcount == 0:
                    logger.warning("Emprunt déjà retourné ou introuvable")
                    return False

                cursor.execute(
                    """
                    UPDATE ressources
                    SET statut_general = 'disponible',
                        etat_physique = ?
                    WHERE id_ressource = ?
                    """,
                    (validated_etat, ressource_id),
                )

                conn.commit()

            logger.info("Retour enregistré avec succès (transaction atomique)")
            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors du retour")
            return False

    # ── Navigation ──

    def _open_manuel_dialog(self):
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None

        dialog = SaisieManuelleRetourDialog(
            self._parent_ref, self._user_data
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()

    def _close_camera_and_reject(self):
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None
        self.reject()

    def closeEvent(self, event):
        self._timer.stop()
        if self._camera:
            self._camera.release()
            self._camera = None
        super().closeEvent(event)


# ──────────────────────────────────────────────
# Dialog saisie manuelle retour
# ──────────────────────────────────────────────

class SaisieManuelleRetourDialog(QDialog):

    def __init__(self, parent=None, user_data=None):
        super().__init__(parent)
        self._parent_ref = parent
        self._confirm_in_progress = False

        if user_data and isinstance(user_data, dict):
            self._user_data = {
                k: _sanitize_display(str(v)) for k, v in user_data.items()
            }
        else:
            self._user_data = {}

        self._setup_ui()
        self._apply_styles()
        self._charger_emprunts()

    def _setup_ui(self):
        self.setWindowTitle("Saisie manuelle - Retour")
        self.setFixedSize(900, 600)

        layout = QVBoxLayout()

        title = QLabel("SAISIE MANUELLE DU RETOUR")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 16px; font-weight: bold; "
            "color: #1A365D; margin: 10px;"
        )
        layout.addWidget(title)

        if self._user_data:
            safe_name = _sanitize_display(
                f"{self._user_data.get('prenom', '')} "
                f"{self._user_data.get('nom', '')}"
            )
            user_info = QLabel(f"Retour pour : {safe_name}")
            user_info.setStyleSheet(
                "font-weight: bold; color: #2C5282; margin: 5px;"
            )
            layout.addWidget(user_info)

        # Recherche
        search_layout = QHBoxLayout()
        search_label = QLabel("Rechercher:")
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText(
            "Rechercher par titre, localisation..."
        )
        self._search_edit.setMaxLength(MAX_SEARCH_LENGTH)
        self._search_edit.textChanged.connect(self._filtrer_tableau)

        search_layout.addWidget(search_label)
        search_layout.addWidget(self._search_edit)
        layout.addLayout(search_layout)

        # Tableau
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels([
            "ID", "Œuvre", "Date emprunt",
            "Date retour", "Temps restant", "Localisation",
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
        self._btn_valider = QPushButton("Valider le retour")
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

    def _charger_emprunts(self):
        """Charge les emprunts avec requête sécurisée (CWE-89)."""
        try:
            user_type_raw = self._user_data.get('type_utilisateur', '')

            # CWE-89 : Whitelist stricte
            try:
                validated_type = _validate_user_type_for_query(user_type_raw)
            except RetourSecurityError:
                logger.error("Type d'utilisateur non reconnu")
                QMessageBox.critical(
                    self, "Erreur",
                    "Type d'utilisateur non reconnu.",
                )
                return

            # Obtenir la colonne SQL depuis la whitelist
            sql_column, id_field = ALLOWED_USER_TYPES[validated_type]

            user_id = self._user_data.get(id_field)
            if not user_id:
                logger.warning("ID utilisateur manquant")
                return

            try:
                validated_id = _validate_integer_id(user_id, id_field)
            except RetourSecurityError:
                logger.error("ID utilisateur invalide")
                return

            # CWE-89 : La colonne vient de la whitelist, pas de l'utilisateur
            query = f"""
                SELECT
                    e.id_emprunt,
                    r.titre,
                    e.date_emprunt,
                    e.date_retour_prevue,
                    r.localisation
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE {sql_column} = ? AND e.statut = 'actif'
                ORDER BY e.date_retour_prevue
            """

            with _SecureDBConnection(DB_PATH, readonly=True) as conn:
                cursor = conn.cursor()
                cursor.execute(query, (validated_id,))
                emprunts = cursor.fetchall()

            self._table.setRowCount(len(emprunts))

            for row, emprunt in enumerate(emprunts):
                # ID
                self._table.setItem(
                    row, 0, QTableWidgetItem(str(emprunt[0]))
                )
                # Œuvre
                self._table.setItem(
                    row, 1, QTableWidgetItem(
                        _sanitize_display(str(emprunt[1]))
                    )
                )
                # Date emprunt
                date_emp = str(emprunt[2] or 'N/A').split(' ')[0]
                self._table.setItem(row, 2, QTableWidgetItem(date_emp))

                # Date retour prévue
                date_ret = str(emprunt[3] or 'N/A').split(' ')[0]
                self._table.setItem(row, 3, QTableWidgetItem(date_ret))

                # Temps restant
                temps = self._calculer_temps_restant(emprunt[3])
                item_temps = QTableWidgetItem(temps)
                if "retard" in temps.lower():
                    item_temps.setForeground(QColor(220, 53, 69))
                elif "aujourd'hui" in temps.lower():
                    item_temps.setForeground(QColor(255, 153, 0))
                self._table.setItem(row, 4, item_temps)

                # Localisation
                self._table.setItem(
                    row, 5, QTableWidgetItem(
                        _sanitize_display(str(emprunt[4] or ''))
                    )
                )

            self._table.resizeColumnsToContents()
            if emprunts:
                self._table.selectRow(0)

        except sqlite3.Error:
            logger.error("Erreur lors du chargement des emprunts")

    def _calculer_temps_restant(self, date_retour_prevue) -> str:
        if not date_retour_prevue:
            return "Date non définie"
        try:
            date_str = str(date_retour_prevue).split(' ')[0]
            date_retour = datetime.strptime(date_str, "%Y-%m-%d").date()
            aujourdhui = date.today()

            if date_retour < aujourdhui:
                jours = min((aujourdhui - date_retour).days, MAX_RETARD_JOURS)
                return f"En retard de {jours} jour(s)"
            elif date_retour == aujourdhui:
                return "À rendre aujourd'hui"
            else:
                jours = (date_retour - aujourdhui).days
                return f"{jours} jour(s) restant(s)"
        except Exception:
            return "Erreur calcul"

    def _filtrer_tableau(self):
        search = self._search_edit.text()[:MAX_SEARCH_LENGTH].lower()
        for row in range(self._table.rowCount()):
            match = False
            for col in [1, 5]:
                item = self._table.item(row, col)
                if item and search in item.text().lower():
                    match = True
                    break
            self._table.setRowHidden(row, not match)

    def _valider_selection(self):
        """Valide avec protection double-clic (CWE-693)."""
        if self._confirm_in_progress:
            return
        self._confirm_in_progress = True
        self._btn_valider.setEnabled(False)

        try:
            current_row = self._table.currentRow()
            if current_row == -1:
                QMessageBox.warning(
                    self, "Sélection invalide",
                    "Veuillez sélectionner un emprunt.",
                )
                return

            item_id = self._table.item(current_row, 0)
            if not item_id:
                QMessageBox.warning(
                    self, "Erreur",
                    "Impossible de récupérer l'emprunt sélectionné.",
                )
                return

            try:
                emprunt_id = _validate_integer_id(
                    item_id.text(), 'id_emprunt'
                )
            except RetourSecurityError:
                QMessageBox.warning(self, "Erreur", "ID d'emprunt invalide.")
                return

            # État physique
            dialog_etat = EtatPhysiqueDialog(self)
            if dialog_etat.exec() != QDialog.DialogCode.Accepted:
                return

            etat = dialog_etat.get_etat_physique()
            if not etat:
                return

            try:
                validated_etat = _validate_etat_physique(etat)
            except RetourSecurityError:
                QMessageBox.warning(
                    self, "Erreur", "État physique invalide."
                )
                return

            if self._enregistrer_retour_atomique(emprunt_id, validated_etat):
                QMessageBox.information(
                    self, "Succès", "Livre retourné avec succès."
                )
                self.accept()
            else:
                QMessageBox.critical(
                    self, "Erreur", "Erreur lors du retour du livre."
                )

        except Exception:
            logger.error("Erreur inattendue lors du retour")
            QMessageBox.critical(
                self, "Erreur",
                "Une erreur inattendue est survenue.",
            )

        finally:
            self._confirm_in_progress = False
            self._btn_valider.setEnabled(True)

    def _enregistrer_retour_atomique(
        self, emprunt_id: int, etat_physique: str
    ) -> bool:
        """Retour atomique (CWE-362)."""
        try:
            with _SecureDBConnection(DB_PATH) as conn:
                cursor = conn.cursor()

                # Récupérer et verrouiller l'emprunt
                cursor.execute(
                    "SELECT ressource_id FROM emprunts "
                    "WHERE id_emprunt = ? AND statut = 'actif'",
                    (emprunt_id,),
                )
                result = cursor.fetchone()
                if not result:
                    logger.warning("Emprunt introuvable ou déjà retourné")
                    return False

                ressource_id = result[0]

                # UPDATE conditionnel atomique
                cursor.execute(
                    """
                    UPDATE emprunts
                    SET date_retour_effective = datetime('now'),
                        statut = 'retourné',
                        donnee_scannee = 'non'
                    WHERE id_emprunt = ? AND statut = 'actif'
                    """,
                    (emprunt_id,),
                )

                if cursor.rowcount == 0:
                    return False

                cursor.execute(
                    """
                    UPDATE ressources
                    SET statut_general = 'disponible',
                        etat_physique = ?
                    WHERE id_ressource = ?
                    """,
                    (etat_physique, ressource_id),
                )

                conn.commit()

            logger.info("Retour enregistré (transaction atomique)")
            return True

        except sqlite3.Error:
            logger.error("Erreur DB lors du retour")
            return False


# ──────────────────────────────────────────────
# Dialog état physique sécurisé
# ──────────────────────────────────────────────

class EtatPhysiqueDialog(QDialog):
    """Dialog sécurisé pour le choix de l'état physique."""

    _ETATS = [
        ('neuf', "Neuf - Comme neuf, aucune détérioration"),
        ('bon', "Bon - Légères traces d'usage"),
        ('moyen', "Moyen - Usure modérée mais utilisable"),
        ('mauvais', "Mauvais - Détérioré, à réparer ou désherber"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("État physique du livre")
        self.setFixedSize(400, 300)
        self._etat_physique = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout()

        title = QLabel(
            "Veuillez sélectionner l'état physique du livre retourné :"
        )
        title.setStyleSheet(
            "font-weight: bold; font-size: 14px; margin: 10px;"
        )
        layout.addWidget(title)

        self._radio_group = QButtonGroup(self)

        for idx, (valeur, description) in enumerate(self._ETATS):
            radio = QRadioButton(description)
            radio.setStyleSheet("""
                QRadioButton {
                    font-size: 12px; padding: 8px; margin: 5px;
                }
                QRadioButton::indicator { width: 20px; height: 20px; }
            """)
            # CWE-20 : Stocker la valeur validée
            radio.setProperty("etat_value", valeur)
            self._radio_group.addButton(radio, idx)
            layout.addWidget(radio)

        # Sélectionner "bon" par défaut
        buttons = self._radio_group.buttons()
        if len(buttons) > 1:
            buttons[1].setChecked(True)

        # Boutons
        button_layout = QHBoxLayout()

        btn_ok = QPushButton("Confirmer")
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #2C5282; color: white;
                border: none; border-radius: 5px;
                padding: 8px 15px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1A365D; }
        """)
        btn_ok.clicked.connect(self.accept)

        btn_cancel = QPushButton("Annuler")
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #718096; color: white;
                border: none; border-radius: 5px;
                padding: 8px 15px; font-weight: bold;
            }
            QPushButton:hover { background-color: #4A5568; }
        """)
        btn_cancel.clicked.connect(self.reject)

        button_layout.addWidget(btn_ok)
        button_layout.addWidget(btn_cancel)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def accept(self):
        selected = self._radio_group.checkedButton()
        if selected:
            etat = selected.property("etat_value")
            # CWE-20 : Validation whitelist
            if etat in ALLOWED_ETATS:
                self._etat_physique = etat
                super().accept()
            else:
                QMessageBox.warning(
                    self, "Erreur", "État physique invalide."
                )
        else:
            QMessageBox.warning(
                self, "Sélection requise",
                "Veuillez sélectionner un état physique.",
            )

    def get_etat_physique(self) -> str | None:
        return self._etat_physique