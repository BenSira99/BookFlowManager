"""
Dialog sécurisé de mise à jour de la date et l'heure système.

Sécurité appliquée :
  - CWE-78  : Validation stricte des entrées avant commandes système
  - CWE-250 : Drop de privilèges documenté
  - CWE-20  : Bornes de date/heure raisonnables
  - CWE-209 : Messages d'erreur génériques à l'utilisateur
  - CWE-117 : Sanitization des logs
  - CWE-693 : Rate limiting des modifications
  - CWE-252 : Vérification complète des codes retour
"""

import sys
import os
import platform
import subprocess
import ctypes
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from Backend.Utils.logger import logger, setup_file_logging
from Frontend.Views.Main.Interface import Interface

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QPushButton, QCalendarWidget, QSpinBox, QMessageBox,
    QGraphicsDropShadowEffect,
)
from PySide6.QtCore import Qt, QTime, QDate, QPoint
from PySide6.QtGui import QColor


# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────

# CWE-20 : Bornes de date raisonnables
MIN_ALLOWED_YEAR = datetime.now().year - 1
MAX_ALLOWED_YEAR = datetime.now().year + 1

# CWE-693 : Rate limiting
MIN_APPLY_INTERVAL_SECONDS = 5
_last_apply_timestamp = 0.0

# CWE-78 : Regex de validation stricte pour les chaînes date/heure
_DATE_REGEX = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_TIME_REGEX = re.compile(r'^\d{2}:\d{2}:\d{2}$')
_MACOS_DATE_REGEX = re.compile(r'^\d{12}$')


class DateTimeSecurityError(Exception):
    """Violation de sécurité lors de la modification date/heure."""
    pass


# ──────────────────────────────────────────────
# Validation
# ──────────────────────────────────────────────

def _validate_date_range(year: int, month: int, day: int) -> None:
    """Valide que la date est dans une plage raisonnable (CWE-20)."""
    if not isinstance(year, int) or not isinstance(month, int) or not isinstance(day, int):
        raise DateTimeSecurityError("Paramètres de date invalides")

    if year < MIN_ALLOWED_YEAR or year > MAX_ALLOWED_YEAR:
        raise DateTimeSecurityError(
            f"Année hors limites ({MIN_ALLOWED_YEAR}-{MAX_ALLOWED_YEAR})"
        )

    if month < 1 or month > 12:
        raise DateTimeSecurityError("Mois invalide")

    if day < 1 or day > 31:
        raise DateTimeSecurityError("Jour invalide")

    # Vérifier la validité réelle de la date
    try:
        datetime(year, month, day)
    except ValueError:
        raise DateTimeSecurityError("Date invalide")


def _validate_time_range(hour: int, minute: int) -> None:
    """Valide les valeurs d'heure (CWE-20)."""
    if not isinstance(hour, int) or not isinstance(minute, int):
        raise DateTimeSecurityError("Paramètres d'heure invalides")

    if hour < 0 or hour > 23:
        raise DateTimeSecurityError("Heure hors limites (0-23)")

    if minute < 0 or minute > 59:
        raise DateTimeSecurityError("Minutes hors limites (0-59)")


def _validate_date_string(date_str: str, pattern: re.Pattern, label: str) -> str:
    """Valide une chaîne date/heure contre un pattern strict (CWE-78)."""
    if not isinstance(date_str, str):
        raise DateTimeSecurityError(f"{label} n'est pas une chaîne")

    # Longueur maximale raisonnable
    if len(date_str) > 20:
        raise DateTimeSecurityError(f"{label} trop long")

    # Caractères interdits (injection)
    if any(c in date_str for c in [';', '|', '&', '$', '`', '\n', '\r', '\x00', "'"]):
        raise DateTimeSecurityError(f"Caractères interdits dans {label}")

    if not pattern.match(date_str):
        raise DateTimeSecurityError(f"Format {label} invalide")

    return date_str


def _check_rate_limit() -> None:
    """Empêche les modifications trop fréquentes (CWE-693)."""
    global _last_apply_timestamp
    now = time.monotonic()
    if now - _last_apply_timestamp < MIN_APPLY_INTERVAL_SECONDS:
        raise DateTimeSecurityError(
            "Modification trop fréquente, veuillez patienter"
        )
    _last_apply_timestamp = now


# ──────────────────────────────────────────────
# Commandes système sécurisées (CWE-78)
# ──────────────────────────────────────────────

def _apply_windows_time(year, month, day, hour, minute) -> None:
    """Applique la date/heure sous Windows via l'API kernel32 (CWE-78, CWE-252)."""

    class SYSTEMTIME(ctypes.Structure):
        _fields_ = [
            ("wYear", ctypes.c_ushort),
            ("wMonth", ctypes.c_ushort),
            ("wDayOfWeek", ctypes.c_ushort),
            ("wDay", ctypes.c_ushort),
            ("wHour", ctypes.c_ushort),
            ("wMinute", ctypes.c_ushort),
            ("wSecond", ctypes.c_ushort),
            ("wMilliseconds", ctypes.c_ushort),
        ]

    st = SYSTEMTIME()
    st.wYear = ctypes.c_ushort(year)
    st.wMonth = ctypes.c_ushort(month)
    st.wDay = ctypes.c_ushort(day)
    st.wHour = ctypes.c_ushort(hour)
    st.wMinute = ctypes.c_ushort(minute)
    st.wSecond = ctypes.c_ushort(0)
    st.wMilliseconds = ctypes.c_ushort(0)

    kernel32 = ctypes.windll.kernel32

    # CWE-252 : Vérifier le retour ET GetLastError
    success = kernel32.SetLocalTime(ctypes.byref(st))
    if not success:
        error_code = kernel32.GetLastError()
        logger.error(f"SetLocalTime échoué, code erreur : {error_code}")
        if error_code == 1314:  # ERROR_PRIVILEGE_NOT_HELD
            raise PermissionError("Privilèges administrateur requis")
        raise OSError("Impossible de modifier l'heure système")


def _apply_linux_time(year, month, day, hour, minute) -> None:
    """Applique la date/heure sous Linux via la commande date (CWE-78)."""
    dt_string = f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:00"

    # CWE-78 : Validation stricte du format
    date_part = f"{year:04d}-{month:02d}-{day:02d}"
    time_part = f"{hour:02d}:{minute:02d}:00"
    _validate_date_string(date_part, _DATE_REGEX, "date Linux")
    _validate_date_string(time_part, _TIME_REGEX, "heure Linux")

    validated_string = f"{date_part} {time_part}"

    # CWE-78 : Arguments séparés, pas de shell=True
    result = subprocess.run(
        ["sudo", "date", "-s", validated_string],
        capture_output=True,
        text=True,
        timeout=10,
        shell=False,
        env=_get_sanitized_env(),
    )

    if result.returncode != 0:
        logger.error("Commande date échouée sous Linux")
        raise PermissionError("Impossible de modifier l'heure système")


def _apply_macos_time(year, month, day, hour, minute) -> None:
    """Applique la date/heure sous macOS via la commande date (CWE-78)."""
    date_str = f"{month:02d}{day:02d}{hour:02d}{minute:02d}{year:04d}"

    # CWE-78 : Validation stricte
    _validate_date_string(date_str, _MACOS_DATE_REGEX, "date macOS")

    result = subprocess.run(
        ["sudo", "date", date_str],
        capture_output=True,
        text=True,
        timeout=10,
        shell=False,
        env=_get_sanitized_env(),
    )

    if result.returncode != 0:
        logger.error("Commande date échouée sous macOS")
        raise PermissionError("Impossible de modifier l'heure système")


def _get_sanitized_env() -> dict:
    """Retourne un environnement minimal pour subprocess (CWE-78)."""
    safe_env = {}
    # Seulement les variables nécessaires
    for key in ('PATH', 'HOME', 'USER', 'LANG', 'LC_ALL'):
        if key in os.environ:
            safe_env[key] = os.environ[key]
    return safe_env


# ──────────────────────────────────────────────
# Dialog principal
# ──────────────────────────────────────────────

class DateHeureMiseaJour(QDialog):
    """Dialog sécurisé pour la modification de la date et l'heure système."""

    def __init__(self, parent=None, user_name="User"):
        super().__init__(parent)
        self.user_name = str(user_name) if user_name else "User"
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(450, 600)

        self.old_pos = None
        self.is_modified = False
        self._apply_in_progress = False

        logger.info("Initialisation du dialog date/heure")
        self._setup_ui()

    def _setup_ui(self):
        """Construit l'interface utilisateur."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # Conteneur principal
        self.container = QFrame()
        self.container.setObjectName("container")
        self.container.setStyleSheet("""
            QFrame#container {
                background-color: white;
                border-radius: 20px;
                border: 1px solid #E2E8F0;
            }
        """)

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 60))
        shadow.setOffset(0, 5)
        self.container.setGraphicsEffect(shadow)

        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(20, 20, 20, 20)
        container_layout.setSpacing(15)

        # ── En-tête ──
        header_layout = QHBoxLayout()

        title_label = QLabel("Modifier Date & Heure")
        title_label.setStyleSheet("""
            font-family: 'Segoe UI', sans-serif;
            font-size: 18px; font-weight: bold; color: #2D3748;
        """)

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self._check_modifications_and_close)
        self.close_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent; color: #A0AEC0;
                font-weight: bold; border: none;
                border-radius: 15px; font-size: 16px;
            }
            QPushButton:hover {
                background-color: #FED7D7; color: #C53030;
            }
        """)

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.close_btn)

        # ── Calendrier ──
        content_layout = QVBoxLayout()
        content_layout.setSpacing(20)

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.setVerticalHeaderFormat(
            QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader
        )
        self.calendar.clicked.connect(self._on_modification)

        # CWE-20 : Restreindre les dates sélectionnables
        self.calendar.setMinimumDate(QDate(MIN_ALLOWED_YEAR, 1, 1))
        self.calendar.setMaximumDate(QDate(MAX_ALLOWED_YEAR, 12, 31))

        self.calendar.setStyleSheet("""
            QCalendarWidget QToolButton {
                color: #2D3748; icon-size: 20px;
                font-weight: bold; background-color: transparent;
                border: none; margin: 5px;
            }
            QCalendarWidget QToolButton:hover {
                background-color: #EDF2F7; border-radius: 5px;
            }
            QCalendarWidget QMenu {
                width: 150px; left: 20px; color: white;
                font-size: 14px; background-color: #2D3748;
            }
            QCalendarWidget QSpinBox {
                width: 70px; font-size: 14px; color: #2D3748;
                border-bottom: 2px solid #3182CE;
            }
            QCalendarWidget QWidget#qt_calendar_navigationbar {
                background-color: white;
                border-bottom: 1px solid #E2E8F0;
            }
            QCalendarWidget QAbstractItemView:enabled {
                font-size: 14px; color: #4A5568;
                background-color: white;
                selection-background-color: #3182CE;
                selection-color: white; border: none;
            }
            QCalendarWidget QAbstractItemView:disabled {
                color: #CBD5E0;
            }
        """)

        # ── Heure ──
        time_container = QHBoxLayout()
        time_container.setSpacing(10)

        time_label = QLabel("Heure :")
        time_label.setStyleSheet(
            "font-size: 16px; font-weight: bold; color: #4A5568;"
        )

        spinbox_style = """
            QSpinBox {
                border: 2px solid #E2E8F0; border-radius: 8px;
                padding: 5px 10px; font-size: 18px;
                font-weight: bold; color: #2D3748;
                background-color: white; min-width: 60px;
            }
            QSpinBox:focus { border: 2px solid #3182CE; }
        """

        current_time = QTime.currentTime()

        self.hour_spin = QSpinBox()
        self.hour_spin.setRange(0, 23)
        self.hour_spin.setValue(current_time.hour())
        self.hour_spin.setMinimumHeight(45)
        self.hour_spin.setSuffix(" h")
        self.hour_spin.valueChanged.connect(self._on_modification)
        self.hour_spin.setStyleSheet(spinbox_style)

        self.minute_spin = QSpinBox()
        self.minute_spin.setRange(0, 59)
        self.minute_spin.setValue(current_time.minute())
        self.minute_spin.setMinimumHeight(45)
        self.minute_spin.setMinimumWidth(60)
        self.minute_spin.setSuffix(" min")
        self.minute_spin.valueChanged.connect(self._on_modification)
        self.minute_spin.setStyleSheet(spinbox_style)

        time_container.addWidget(time_label)
        time_container.addWidget(self.hour_spin)
        time_container.addWidget(self.minute_spin)

        content_layout.addWidget(self.calendar)
        content_layout.addLayout(time_container)

        # ── Pied de page ──
        footer_layout = QHBoxLayout()

        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.setFixedSize(120, 45)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self._check_modifications_and_close)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #EDF2F7; color: #4A5568;
                border: none; border-radius: 10px;
                font-weight: bold; font-size: 14px;
            }
            QPushButton:hover {
                background-color: #E2E8F0; color: #2D3748;
            }
        """)

        self.validate_btn = QPushButton("Valider")
        self.validate_btn.setFixedSize(120, 45)
        self.validate_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.validate_btn.clicked.connect(self._apply_system_datetime)
        self.validate_btn.setStyleSheet("""
            QPushButton {
                background-color: #3182CE; color: white;
                border: none; border-radius: 10px;
                font-weight: bold; font-size: 14px;
            }
            QPushButton:hover { background-color: #2B6CB0; }
            QPushButton:pressed { background-color: #2C5282; }
        """)

        footer_layout.addStretch()
        footer_layout.addWidget(self.cancel_btn)
        footer_layout.addWidget(self.validate_btn)

        # Assemblage
        container_layout.addLayout(header_layout)
        container_layout.addLayout(content_layout)
        container_layout.addStretch()
        container_layout.addLayout(footer_layout)
        main_layout.addWidget(self.container)

    # ── Événements souris (déplacement) ──

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.old_pos = event.globalPosition().toPoint()

    def mouseMoveEvent(self, event):
        if self.old_pos:
            delta = event.globalPosition().toPoint() - self.old_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.old_pos = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):
        self.old_pos = None

    # ── Logique métier ──

    def _on_modification(self):
        """Marque qu'une modification a été faite."""
        self.is_modified = True

    def _check_modifications_and_close(self):
        """Demande confirmation si des modifications non sauvées."""
        if self.is_modified:
            logger.debug("Fermeture avec modifications non enregistrées")

            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Enregistrer les modifications")
            msg_box.setText(
                "Voulez-vous appliquer les modifications avant de quitter ?"
            )
            msg_box.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            msg_box.setDefaultButton(QMessageBox.StandardButton.Yes)
            msg_box.setStyleSheet("""
                QMessageBox { background-color: white; }
                QLabel { color: #2D3748; font-size: 14px; }
                QPushButton {
                    min-width: 80px; padding: 5px; border-radius: 5px;
                }
            """)
            msg_box.button(QMessageBox.StandardButton.Yes).setText("Oui")
            msg_box.button(QMessageBox.StandardButton.No).setText("Non")

            result = msg_box.exec()
            if result == QMessageBox.StandardButton.Yes:
                self._apply_system_datetime()
            else:
                self.close()
        else:
            self.close()

    def _extract_and_validate_inputs(self) -> tuple:
        """Extrait et valide les entrées utilisateur (CWE-20).

        Returns:
            Tuple (year, month, day, hour, minute) validé.

        Raises:
            DateTimeSecurityError si les valeurs sont invalides.
        """
        selected_date = self.calendar.selectedDate()
        hour = self.hour_spin.value()
        minute = self.minute_spin.value()

        year = selected_date.year()
        month = selected_date.month()
        day = selected_date.day()

        # Validation complète
        _validate_date_range(year, month, day)
        _validate_time_range(hour, minute)

        # Vérification supplémentaire : la date ne doit pas être
        # absurdement éloignée du présent (± 2 ans)
        target = datetime(year, month, day, hour, minute)
        now = datetime.now()
        delta = abs((target - now).days)
        if delta > 730:  # 2 ans
            raise DateTimeSecurityError(
                "La date cible est trop éloignée de la date actuelle"
            )

        return year, month, day, hour, minute

    def _apply_system_datetime(self):
        """Applique la date/heure au système de manière sécurisée."""

        # CWE-693 : Empêcher les clics multiples
        if self._apply_in_progress:
            return
        self._apply_in_progress = True
        self.validate_btn.setEnabled(False)

        try:
            # CWE-693 : Rate limiting
            _check_rate_limit()

            # CWE-20 : Validation complète des entrées
            year, month, day, hour, minute = self._extract_and_validate_inputs()

            logger.info("Tentative de mise à jour de l'heure système")

            current_os = platform.system()

            if current_os == "Windows":
                _apply_windows_time(year, month, day, hour, minute)
            elif current_os == "Linux":
                _apply_linux_time(year, month, day, hour, minute)
            elif current_os == "Darwin":
                _apply_macos_time(year, month, day, hour, minute)
            else:
                raise DateTimeSecurityError("Système d'exploitation non supporté")

            # Succès
            logger.info("Date et heure système mises à jour avec succès")
            self.is_modified = False
            self.accept()

            # Lancer l'interface principale
            self._launch_interface()

        except DateTimeSecurityError as e:
            logger.warning("Validation échouée pour la modification date/heure")
            QMessageBox.warning(
                self,
                "Valeur invalide",
                str(e),
            )

        except PermissionError:
            logger.error("Privilèges insuffisants pour modifier l'heure")
            QMessageBox.critical(
                self,
                "Erreur de Permission",
                "Impossible de modifier l'heure système.\n"
                "Lancez l'application en tant qu'administrateur.",
            )

        except subprocess.TimeoutExpired:
            logger.error("Timeout lors de la commande système")
            QMessageBox.critical(
                self,
                "Erreur",
                "La commande système a pris trop de temps.",
            )

        except Exception:
            # CWE-209 : Message générique, pas de détails techniques
            logger.error("Erreur inattendue lors de la mise à jour date/heure")
            QMessageBox.critical(
                self,
                "Erreur",
                "Une erreur inattendue est survenue.\n"
                "Veuillez réessayer ou contacter le support.",
            )

        finally:
            self._apply_in_progress = False
            self.validate_btn.setEnabled(True)

    def _launch_interface(self):
        """Lance l'interface principale (CWE-250 : documenté)."""
        # NOTE SÉCURITÉ : L'interface hérite des privilèges admin.
        # Dans un environnement de production, il faudrait :
        # 1. Séparer le processus de modification d'heure
        # 2. Lancer l'interface dans un processus sans privilèges
        # Ceci est une limitation connue et documentée.

        try:
            self.interface = Interface(self.user_name)
            self.interface.show()
            self.close()
            logger.info("Interface principale lancée")

        except ImportError:
            logger.error("Module Interface introuvable")
            QMessageBox.critical(
                self,
                "Erreur",
                "Impossible de charger l'application principale.",
            )
        except Exception:
            logger.error("Erreur lors du lancement de l'interface")
            QMessageBox.critical(
                self,
                "Erreur",
                "Impossible de lancer l'application principale.",
            )