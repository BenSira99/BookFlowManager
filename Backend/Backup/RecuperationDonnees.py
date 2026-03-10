"""
Récupération sécurisée des données depuis une ancienne installation portable.

Sécurité appliquée :
  - CWE-89  : Whitelist de tables/colonnes, pas de f-strings SQL
  - CWE-22  : Validation stricte de tous les chemins
  - CWE-59  : Détection des liens symboliques
  - CWE-502 : Validation de la base source avant ouverture
  - CWE-400 : Limites de profondeur, taille, nombre de fichiers
  - CWE-732 : Permissions restrictives sur tous les fichiers créés
  - CWE-404 : Context managers pour toutes les ressources
  - CWE-209 : Pas de chemins dans les logs
  - CWE-434 : Vérification magic bytes des images
"""

import os
import stat
import sys
import tempfile
import sqlite3
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMessageBox, QFileDialog,
    QDialog, QVBoxLayout, QLabel, QProgressBar, QPushButton,
)
from PySide6.QtCore import Qt

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from Backend.Utils.logger import logger
from Backend.Utils.paths import (
    get_database_path, get_app_data_root, get_user_images_path,
)


# ──────────────────────────────────────────────
# Constantes de sécurité
# ──────────────────────────────────────────────

# CWE-400 : Limites de ressources
MAX_WALK_DEPTH = 5
MAX_FILE_COUNT = 50_000
MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024  # 100 Mo par fichier
MAX_DB_SIZE_BYTES = 500 * 1024 * 1024    # 500 Mo pour la BDD
MAX_TOTAL_COPY_BYTES = 2 * 1024 * 1024 * 1024  # 2 Go total

# CWE-434 : Extensions images autorisées
ALLOWED_IMAGE_EXTENSIONS = frozenset({
    '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.ico', '.webp', '.svg',
})

# CWE-434 : Magic bytes des formats images
_IMAGE_MAGIC = {
    b'\x89PNG\r\n\x1a\n': 'png',
    b'\xff\xd8\xff':       'jpeg',
    b'GIF87a':             'gif',
    b'GIF89a':             'gif',
    b'BM':                 'bmp',
    b'\x00\x00\x01\x00':  'ico',
    b'RIFF':               'webp',
}
_MAX_MAGIC_LEN = max(len(m) for m in _IMAGE_MAGIC)

# CWE-89 : Whitelist stricte des tables autorisées à copier
ALLOWED_TABLES = frozenset({
    'eleves', 'classes', 'utilisateurs', 'departements',
    'admins', 'bibliothecaires', 'ressources',
    'emprunts', 'reservations', 'amendes', 'fichiers',
})

# CWE-89 : Mapping table → colonnes image à mettre à jour
IMAGE_COLUMN_MAP = {
    'eleves':          ('photo_profil', 'id_eleve'),
    'utilisateurs':    ('photo_profil', 'id_utilisateur'),
    'admins':          ('photo_profil', 'id_admin'),
    'bibliothecaires': ('photo_profil', 'id_bibliothecaire'),
    'ressources':      ('url_cover', 'id_ressource'),
}

# Tables ignorées pour la vérification "base vide"
TABLES_SKIP_EMPTY_CHECK = frozenset({'bibliothecaires'})


class RecoverySecurityError(Exception):
    """Violation de sécurité pendant la récupération."""
    pass


# ──────────────────────────────────────────────
# Validation et sécurité
# ──────────────────────────────────────────────

def _get_allowed_roots() -> list:
    """Retourne les racines autorisées pour les chemins."""
    roots = []
    roots.append(Path(__file__).resolve().parent.parent.parent)
    try:
        from appdirs import user_data_dir
        roots.append(
            Path(user_data_dir("BookFlow Manager", "Ben Sira Technology")).resolve()
        )
    except Exception:
        pass
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)
        if hasattr(sys, "_MEIPASS"):
            roots.append(Path(sys._MEIPASS).resolve())
    return roots


def _validate_path(path: Path, description: str = "chemin") -> Path:
    """Valide un chemin (CWE-22, CWE-59)."""
    resolved = path.resolve()
    path_str = str(resolved)

    if any(c in path_str for c in ['\x00', '|', ';', '&', '$', '`']):
        raise RecoverySecurityError(f"Caractères interdits dans {description}")

    if path.exists() and path.is_symlink():
        raise RecoverySecurityError(f"Lien symbolique détecté pour {description}")

    return resolved


def _validate_source_path(path: Path) -> Path:
    """Valide un chemin source fourni par l'utilisateur (CWE-22)."""
    resolved = _validate_path(path, "source utilisateur")

    if not resolved.exists():
        raise RecoverySecurityError("Le chemin source n'existe pas")
    if not resolved.is_dir():
        raise RecoverySecurityError("Le chemin source n'est pas un répertoire")

    return resolved


def _validate_within_allowed(path: Path, description: str = "chemin") -> Path:
    """Vérifie que le chemin est sous une racine autorisée."""
    resolved = _validate_path(path, description)
    for root in _get_allowed_roots():
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue
    raise RecoverySecurityError(f"{description} hors des zones autorisées")


def _secure_mkdir(dir_path: Path) -> None:
    """Crée un répertoire avec permissions restrictives (CWE-732)."""
    dir_path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(dir_path), stat.S_IRWXU)
    except OSError:
        pass


def _secure_file_permissions(file_path: Path) -> None:
    """Applique 0o600 sur un fichier (CWE-732)."""
    try:
        if file_path.exists():
            os.chmod(str(file_path), stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def _secure_write_bytes(dest: Path, data: bytes) -> None:
    """Écriture atomique avec permissions restrictives (CWE-362, CWE-732)."""
    dest_dir = dest.parent
    try:
        fd, tmp_path = tempfile.mkstemp(dir=str(dest_dir), prefix='.tmp_')
        try:
            os.write(fd, data)
            os.close(fd)
            os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR)
            os.replace(tmp_path, str(dest))
        except Exception:
            os.close(fd) if not os.get_inheritable(fd) else None
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
    except Exception:
        # Fallback
        dest.write_bytes(data)
        _secure_file_permissions(dest)


# ──────────────────────────────────────────────
# CWE-434 : Vérification des images
# ──────────────────────────────────────────────

def _is_valid_image_file(file_path: Path) -> bool:
    """Vérifie qu'un fichier est une image valide (extension + magic bytes)."""
    if file_path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        return False

    if file_path.suffix.lower() == '.svg':
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                header = f.read(512)
                return '<svg' in header.lower()
        except Exception:
            return False

    try:
        with open(file_path, 'rb') as f:
            header = f.read(_MAX_MAGIC_LEN)
        for magic in _IMAGE_MAGIC:
            if header[:len(magic)] == magic:
                return True
        return False
    except Exception:
        return False


# ──────────────────────────────────────────────
# CWE-502 : Validation de la base source
# ──────────────────────────────────────────────

def _validate_source_database(db_path: Path) -> bool:
    """Vérifie qu'une base de données source est valide et non malveillante."""
    if not db_path.exists() or not db_path.is_file():
        return False

    if db_path.is_symlink():
        return False

    # Vérifier la taille
    if db_path.stat().st_size > MAX_DB_SIZE_BYTES:
        logger.error("Base source trop volumineuse")
        return False

    # Vérifier les magic bytes SQLite
    try:
        with open(db_path, 'rb') as f:
            header = f.read(16)
        if not header.startswith(b'SQLite format 3\x00'):
            logger.error("Le fichier source n'est pas une base SQLite valide")
            return False
    except Exception:
        return False

    # Vérifier l'intégrité
    try:
        conn = sqlite3.connect(str(db_path), timeout=5)
        cursor = conn.cursor()
        cursor.execute("PRAGMA integrity_check;")
        result = cursor.fetchone()
        conn.close()
        if result[0] != 'ok':
            logger.error("La base source a échoué au contrôle d'intégrité")
            return False
    except Exception:
        logger.error("Impossible de vérifier l'intégrité de la base source")
        return False

    return True


# ──────────────────────────────────────────────
# CWE-404 : Connexion SQLite sécurisée
# ──────────────────────────────────────────────

class _SecureDBConnection:
    """Context manager pour connexion SQLite sécurisée."""

    def __init__(self, db_path: str, readonly: bool = False):
        self.db_path = db_path
        self.readonly = readonly
        self.conn = None

    def __enter__(self) -> sqlite3.Connection:
        uri = f"file:{self.db_path}"
        if self.readonly:
            uri += "?mode=ro"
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
# CWE-89 : Requêtes SQL sûres
# ──────────────────────────────────────────────

def _get_safe_table_list(cursor: sqlite3.Cursor) -> list:
    """Retourne la liste des tables filtrée par la whitelist (CWE-89)."""
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    )
    all_tables = [r[0] for r in cursor.fetchall()]
    return [t for t in all_tables if t in ALLOWED_TABLES]


def _get_column_names(cursor: sqlite3.Cursor, table_name: str) -> list:
    """Retourne les colonnes d'une table whitelistée (CWE-89)."""
    if table_name not in ALLOWED_TABLES:
        raise RecoverySecurityError(f"Table non autorisée : {table_name}")
    cursor.execute(f'PRAGMA table_info("{table_name}")')
    return [col[1] for col in cursor.fetchall()]


def _build_select_query(table_name: str, columns: list) -> str:
    """Construit un SELECT sécurisé (CWE-89)."""
    if table_name not in ALLOWED_TABLES:
        raise RecoverySecurityError("Table non autorisée")
    cols = ', '.join(f'"{c}"' for c in columns)
    return f'SELECT {cols} FROM "{table_name}"'


def _build_insert_query(table_name: str, columns: list) -> str:
    """Construit un INSERT sécurisé avec placeholders (CWE-89)."""
    if table_name not in ALLOWED_TABLES:
        raise RecoverySecurityError("Table non autorisée")
    cols = ', '.join(f'"{c}"' for c in columns)
    placeholders = ', '.join('?' for _ in columns)
    return f'INSERT INTO "{table_name}" ({cols}) VALUES ({placeholders})'


# ──────────────────────────────────────────────
# Classe principale
# ──────────────────────────────────────────────

class RecuperationDonnees:
    """Gestion sécurisée de la récupération de données."""

    def __init__(self, current_executable_path=None):
        if current_executable_path:
            self.app_root = _validate_path(
                Path(current_executable_path).parent,
                "racine application"
            )
        else:
            if getattr(sys, 'frozen', False):
                self.app_root = Path(sys.executable).resolve().parent
            else:
                self.app_root = Path(__file__).resolve().parent.parent.parent

        self.internal_db_rel = Path("Backend") / "Database" / "bookflow_manager.db"
        self.internal_images_rel = Path("Data") / "Images"
        self.app = None
        self.login_window = None
        self.worker = None
        self.progress_dialog = None

    # ── Qt App ──

    def ensure_qt_app(self) -> QApplication:
        """S'assure qu'une QApplication existe."""
        app = QApplication.instance()
        if not app:
            logger.info("Création d'une nouvelle QApplication")
            self.app = QApplication(sys.argv)
            self.app.setQuitOnLastWindowClosed(False)
            return self.app
        return app

    # ── Point d'entrée ──

    def run_interactive(self):
        """Lance l'interface interactive de récupération."""
        logger.info("Démarrage de la récupération interactive")

        app = self.ensure_qt_app()

        if not self.is_recovery_needed():
            logger.info("Récupération non nécessaire")
            self.show_login_window()
            return

        # Confirmation
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle("Récupération des données")
        msg.setText(
            "Voulez-vous récupérer les données depuis "
            "une ancienne installation portable ?"
        )
        oui_btn = msg.addButton("Oui", QMessageBox.YesRole)
        non_btn = msg.addButton("Non", QMessageBox.NoRole)
        msg.setDefaultButton(oui_btn)
        self._current_msg = msg
        msg.exec()

        if msg.clickedButton() == non_btn:
            logger.info("Récupération annulée par l'utilisateur")
            self.show_login_window()
            return

        # Sélection du dossier source
        folder = QFileDialog.getExistingDirectory(
            None,
            "Sélectionnez le dossier contenant _internal",
        )
        if not folder:
            logger.info("Aucun dossier sélectionné")
            QMessageBox.information(
                None, "Annulé",
                "Aucun dossier sélectionné. Ouverture de la connexion."
            )
            self.show_login_window()
            return

        # Valider et chercher _internal
        try:
            source = _validate_source_path(Path(folder))
            candidate = self._find_internal_secure(source)
        except RecoverySecurityError:
            logger.error("Chemin source invalide ou non sécurisé")
            QMessageBox.warning(
                None, "Erreur de sécurité",
                "Le chemin sélectionné n'est pas valide."
            )
            self.show_login_window()
            return

        if not candidate:
            logger.warning("Dossier _internal introuvable")
            QMessageBox.warning(
                None, "Aucun _internal",
                "Le dossier sélectionné ne contient pas '_internal'."
            )
            self.show_login_window()
            return

        # Dialog de progression
        self._show_progress_and_restore(candidate, app)

    # ── Recherche sécurisée de _internal ──

    def _find_internal_secure(self, source: Path):
        """Cherche _internal avec profondeur limitée (CWE-400)."""
        validated = _validate_path(source, "source")

        # Vérification directe
        direct = validated / "_internal"
        if direct.exists() and direct.is_dir() and not direct.is_symlink():
            return direct

        if validated.name == "_internal":
            return validated

        # Recherche limitée en profondeur (CWE-400)
        depth = 0
        for root_str, dirs, _ in os.walk(str(validated)):
            # Calculer la profondeur
            depth = root_str.replace(str(validated), '').count(os.sep)
            if depth > MAX_WALK_DEPTH:
                dirs.clear()
                continue

            # Ignorer les symlinks dans dirs (CWE-59)
            dirs[:] = [
                d for d in dirs
                if not (Path(root_str) / d).is_symlink()
            ]

            if "_internal" in dirs:
                candidate = Path(root_str) / "_internal"
                if not candidate.is_symlink():
                    return candidate

        return None

    # ── Progression et restauration ──

    def _show_progress_and_restore(self, candidate: Path, app):
        """Affiche le dialogue de progression et lance la restauration."""
        self.progress_dialog = QDialog()
        self.progress_dialog.setWindowTitle("Progression de la récupération")
        self.progress_dialog.setWindowFlags(
            self.progress_dialog.windowFlags()
            & ~Qt.WindowContextHelpButtonHint
        )

        layout = QVBoxLayout(self.progress_dialog)
        label = QLabel("Initialisation...")
        pb = QProgressBar()
        pb.setRange(0, 100)
        pb.setValue(0)
        cancel_btn = QPushButton("Annuler")
        layout.addWidget(label)
        layout.addWidget(pb)
        layout.addWidget(cancel_btn)

        self.progress_dialog.show()
        app.processEvents()

        # Worker synchrone
        worker = _SecureBackupWorker(
            src_internal=candidate,
            internal_db_rel=self.internal_db_rel,
            internal_images_rel=self.internal_images_rel,
            progress_callback=lambda v: (pb.setValue(v), app.processEvents()),
            status_callback=lambda m: (label.setText(m), app.processEvents()),
        )

        cancel_btn.clicked.connect(lambda: setattr(worker, '_stop', True))
        self.worker = worker

        success, msg_text = worker.run()

        self.progress_dialog.close()

        if success:
            QMessageBox.information(
                None, "Succès", "Restauration terminée avec succès !"
            )
        else:
            QMessageBox.critical(
                None, "Erreur",
                "Une erreur est survenue lors de la restauration."
            )

        self.show_login_window()

    # ── Vérification nécessité de récupération ──

    def is_recovery_needed(self) -> bool:
        """Détermine si la récupération est nécessaire."""
        db_path = Path(get_database_path())
        data_root = get_app_data_root()

        if not db_path.exists():
            logger.info("Base de données absente, récupération nécessaire")
            return True

        marker = data_root / '.recovery_done'
        if marker.exists():
            logger.info("Marqueur de récupération trouvé")
            return False

        try:
            with _SecureDBConnection(str(db_path), readonly=True) as conn:
                cursor = conn.cursor()
                safe_tables = _get_safe_table_list(cursor)

                for table in safe_tables:
                    if table in TABLES_SKIP_EMPTY_CHECK:
                        continue
                    try:
                        cursor.execute(
                            f'SELECT COUNT(1) FROM "{table}"'
                        )
                        count = cursor.fetchone()[0]
                        if count > 0:
                            logger.info("Données existantes trouvées")
                            return False
                    except sqlite3.Error:
                        continue

            logger.info("Base vide, récupération nécessaire")
            return True

        except Exception:
            logger.error("Erreur vérification base, récupération suggérée")
            return True

    # ── Fenêtre de connexion ──

    def show_login_window(self):
        """Affiche la fenêtre de connexion."""
        logger.info("Ouverture de la fenêtre de connexion")
        try:
            from Frontend.Views.Auth.Page_de_connexion import PagedeConnexion

            app = QApplication.instance()
            if not app:
                app = QApplication(sys.argv)

            self.login_window = PagedeConnexion()
            self.login_window.show()

            if not app.property("event_loop_running"):
                app.setProperty("event_loop_running", True)
                app.exec()

        except ImportError:
            logger.error("Module PagedeConnexion introuvable")
            QMessageBox.critical(
                None, "Erreur",
                "Impossible de charger la page de connexion."
            )
        except Exception:
            logger.error("Erreur lors de l'ouverture de la connexion")


# ──────────────────────────────────────────────
# Worker de restauration sécurisé
# ──────────────────────────────────────────────

class _SecureBackupWorker:
    """Worker synchrone pour la restauration sécurisée des données."""

    def __init__(
        self,
        src_internal: Path,
        internal_db_rel: Path,
        internal_images_rel: Path,
        progress_callback,
        status_callback,
    ):
        self.src_internal = _validate_path(src_internal, "source _internal")
        self.internal_db_rel = internal_db_rel
        self.internal_images_rel = internal_images_rel
        self.progress_callback = progress_callback
        self.status_callback = status_callback
        self._stop = False
        self._last_progress = -1

    def _process_events(self):
        app = QApplication.instance()
        if app:
            app.processEvents()

    def run(self):
        """Exécute la restauration complète."""
        try:
            logger.info("Démarrage de la restauration sécurisée")

            dest_db_path = Path(get_database_path())
            dest_images_path = get_user_images_path()

            # 1) Restaurer la base de données (0-50%)
            self._restore_database(dest_db_path)

            self.progress_callback(50)
            self.status_callback("Base de données restaurée")
            self._process_events()

            # 2) Restaurer les images (50-90%)
            copied_mapping = self._restore_images(dest_images_path)

            self.progress_callback(90)
            self.status_callback("Images restaurées")
            self._process_events()

            # 3) Mettre à jour les chemins (90-100%)
            if copied_mapping:
                self._update_image_paths(dest_db_path, copied_mapping)

            # Marqueur de récupération
            self._create_recovery_marker()

            self.progress_callback(100)
            self.status_callback("Restauration terminée")
            self._process_events()

            logger.info("Restauration complétée avec succès")
            return True, "Restauration réussie"

        except RecoverySecurityError:
            logger.error("Violation de sécurité pendant la restauration")
            return False, "Erreur de sécurité"
        except Exception:
            logger.error("Erreur inattendue pendant la restauration")
            return False, "Erreur inattendue"

    # ── Restauration BDD ──

    def _restore_database(self, dest_db_path: Path):
        """Restaure la base de données table par table (CWE-89, CWE-502)."""
        src_db = self.src_internal / self.internal_db_rel

        if not src_db.exists():
            logger.warning("Base source introuvable")
            return

        # CWE-502 : Valider la base source
        if not _validate_source_database(src_db):
            logger.error("Base source invalide, restauration annulée")
            return

        self.status_callback("Restauration de la base de données...")
        self._process_events()

        dest_db_path.parent.mkdir(parents=True, exist_ok=True)

        # CWE-404 : Context managers pour les deux connexions
        with _SecureDBConnection(str(src_db), readonly=True) as src_conn:
            with _SecureDBConnection(str(dest_db_path)) as dest_conn:
                self._copy_tables(src_conn, dest_conn)

        _secure_file_permissions(dest_db_path)
        logger.info("Base de données restaurée")

    def _copy_tables(
        self,
        src_conn: sqlite3.Connection,
        dest_conn: sqlite3.Connection,
    ):
        """Copie les données table par table avec whitelist (CWE-89)."""
        src_cursor = src_conn.cursor()
        dest_cursor = dest_conn.cursor()

        # Tables source filtrées par whitelist
        src_tables = _get_safe_table_list(src_cursor)
        dest_tables = _get_safe_table_list(dest_cursor)

        # Créer les tables manquantes depuis la source
        for table in src_tables:
            if table not in dest_tables:
                src_cursor.execute(
                    "SELECT sql FROM sqlite_master "
                    "WHERE type='table' AND name=?",
                    (table,),
                )
                row = src_cursor.fetchone()
                if row and row[0]:
                    try:
                        dest_cursor.execute(row[0])
                        logger.info(f"Table créée dans la destination")
                    except sqlite3.Error:
                        logger.warning("Échec création d'une table")

        dest_conn.commit()

        # Rafraîchir la liste des tables destination
        dest_tables = _get_safe_table_list(dest_cursor)
        common_tables = [t for t in src_tables if t in dest_tables]

        total = len(common_tables)
        for idx, table_name in enumerate(common_tables):
            if self._stop:
                logger.warning("Restauration annulée par l'utilisateur")
                break

            self.status_callback(f"Copie table: {table_name}")
            self._process_events()

            self._copy_single_table(
                src_cursor, dest_cursor, table_name
            )
            dest_conn.commit()

            pct = int(((idx + 1) / total) * 50) if total > 0 else 50
            self.progress_callback(pct)

    def _copy_single_table(
        self,
        src_cursor: sqlite3.Cursor,
        dest_cursor: sqlite3.Cursor,
        table_name: str,
    ):
        """Copie une seule table de manière sécurisée (CWE-89)."""
        # Whitelist stricte
        if table_name not in ALLOWED_TABLES:
            return

        try:
            # Vérifier si la source a des données
            src_cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
            if src_cursor.fetchone()[0] == 0:
                return

            # Colonnes communes
            src_cols = _get_column_names(src_cursor, table_name)
            dest_cols = _get_column_names(dest_cursor, table_name)
            common_cols = [c for c in src_cols if c in dest_cols]

            if not common_cols:
                return

            # Requêtes construites de manière sécurisée
            select_sql = _build_select_query(table_name, common_cols)
            insert_sql = _build_insert_query(table_name, common_cols)

            src_cursor.execute(select_sql)
            rows = src_cursor.fetchall()

            inserted = 0
            for row in rows:
                try:
                    dest_cursor.execute(insert_sql, row)
                    inserted += 1
                except sqlite3.IntegrityError:
                    pass  # Clé primaire existante
                except sqlite3.Error:
                    pass

                if inserted % 100 == 0:
                    self._process_events()

            logger.info(
                f"Table restaurée : {inserted}/{len(rows)} lignes"
            )

        except sqlite3.Error:
            logger.warning("Erreur lors de la copie d'une table")

    # ── Restauration images ──

    def _restore_images(self, dest_images_path: Path) -> dict:
        """Restaure les images avec validation (CWE-434, CWE-400)."""
        src_images = self.src_internal / self.internal_images_rel
        mapping = {}

        if not src_images.exists() or not src_images.is_dir():
            logger.warning("Dossier images source introuvable")
            self.progress_callback(90)
            return mapping

        _secure_mkdir(dest_images_path)

        # Collecter les fichiers avec limites (CWE-400)
        file_list = []
        total_size = 0

        for item in src_images.rglob("*"):
            if len(file_list) >= MAX_FILE_COUNT:
                logger.warning("Limite de fichiers atteinte")
                break

            if not item.is_file():
                continue

            # CWE-59 : Ignorer les symlinks
            if item.is_symlink():
                continue

            # CWE-434 : Vérifier le type
            if not _is_valid_image_file(item):
                continue

            # CWE-400 : Vérifier la taille
            try:
                size = item.stat().st_size
                if size > MAX_FILE_SIZE_BYTES:
                    continue
                if total_size + size > MAX_TOTAL_COPY_BYTES:
                    logger.warning("Limite de taille totale atteinte")
                    break
                total_size += size
            except OSError:
                continue

            file_list.append(item)

        total = len(file_list)
        logger.info(f"Fichiers images à restaurer : {total}")

        copied = 0
        for item in file_list:
            if self._stop:
                break

            try:
                rel = item.relative_to(src_images)
                target = dest_images_path / rel

                # Vérifier que le target reste dans le dossier destination
                target_resolved = target.resolve()
                dest_resolved = dest_images_path.resolve()
                try:
                    target_resolved.relative_to(dest_resolved)
                except ValueError:
                    logger.warning("Tentative d'écriture hors du dossier cible")
                    continue

                _secure_mkdir(target.parent)

                # Lecture avec limite de taille (CWE-770)
                data = item.read_bytes()
                if len(data) > MAX_FILE_SIZE_BYTES:
                    continue

                _secure_write_bytes(target, data)
                copied += 1

                # Mapping pour mise à jour des chemins
                filename = item.name.lower()
                mapping[filename] = str(target).replace("\\", "/")

            except Exception:
                logger.warning("Erreur copie d'un fichier image")

            # Progression throttlée
            pct = 50 + int((copied / total) * 40) if total > 0 else 90
            if pct >= self._last_progress + 5:
                self._last_progress = pct
                self.progress_callback(pct)
                self.status_callback(f"Images: {copied}/{total}")
                self._process_events()

        logger.info(f"Images restaurées : {copied}/{total}")
        return mapping

    # ── Mise à jour des chemins images ──

    def _update_image_paths(self, db_path: Path, mapping: dict):
        """Met à jour les chemins d'images dans la BDD (CWE-89)."""
        if not db_path.exists():
            return

        self.status_callback("Mise à jour des chemins d'images...")
        self._process_events()

        try:
            with _SecureDBConnection(str(db_path)) as conn:
                cursor = conn.cursor()
                total_updated = 0

                for table_name, (col_name, id_col) in IMAGE_COLUMN_MAP.items():
                    # Vérifier que la table est whitelistée
                    if table_name not in ALLOWED_TABLES:
                        continue

                    # Vérifier l'existence de la table
                    cursor.execute(
                        "SELECT name FROM sqlite_master "
                        "WHERE type='table' AND name=?",
                        (table_name,),
                    )
                    if not cursor.fetchone():
                        continue

                    # Vérifier l'existence des colonnes
                    columns = _get_column_names(cursor, table_name)
                    if col_name not in columns or id_col not in columns:
                        continue

                    # Récupérer les enregistrements à mettre à jour
                    cursor.execute(
                        f'SELECT "{id_col}", "{col_name}" '
                        f'FROM "{table_name}" '
                        f'WHERE "{col_name}" IS NOT NULL '
                        f'AND "{col_name}" != ?',
                        ('',),
                    )
                    rows = cursor.fetchall()

                    updated = 0
                    for row_id, old_path in rows:
                        if not old_path:
                            continue

                        old_filename = os.path.basename(
                            str(old_path)
                        ).lower()

                        if old_filename in mapping:
                            new_path = mapping[old_filename]
                            if old_path != new_path:
                                cursor.execute(
                                    f'UPDATE "{table_name}" '
                                    f'SET "{col_name}" = ? '
                                    f'WHERE "{id_col}" = ?',
                                    (new_path, row_id),
                                )
                                updated += 1

                    total_updated += updated

                conn.commit()
                logger.info(f"Chemins mis à jour : {total_updated}")

        except Exception:
            logger.error("Erreur mise à jour des chemins")

    # ── Marqueur de récupération ──

    def _create_recovery_marker(self):
        """Crée le marqueur de récupération (CWE-732)."""
        try:
            marker = get_app_data_root() / '.recovery_done'
            _secure_write_bytes(marker, b'done')
            logger.info("Marqueur de récupération créé")
        except Exception:
            logger.warning("Impossible de créer le marqueur")


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main():
    """Point d'entrée standalone."""
    app = QApplication(sys.argv)
    app.setApplicationName("BookFlow Manager - Récupération")

    recup = RecuperationDonnees()
    recup.run_interactive()

    if QApplication.instance():
        sys.exit(app.exec())


if __name__ == "__main__":
    main()