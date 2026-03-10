import os
import stat
import sys
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from appdirs import user_data_dir
from .logger import logger

APP_NAME = "BookFlow Manager"
APP_AUTHOR = "Ben Sira Technology"
_DB_FILENAME = "bookflow_manager.db"


# ──────────────────────────────────────────────
# Exceptions
# ──────────────────────────────────────────────
class PathSecurityError(Exception):
    """Violation de sécurité sur un chemin."""
    pass


# ──────────────────────────────────────────────
# CWE-22 / CWE-59 : Validation de chemin
# ──────────────────────────────────────────────
def _get_allowed_roots() -> list[Path]:
    """Retourne la liste des répertoires racine autorisés."""
    roots = []

    # Racine du projet (développement)
    project_root = Path(__file__).resolve().parent.parent.parent
    roots.append(project_root)

    # Répertoire AppData utilisateur (production)
    try:
        user_root = Path(user_data_dir(APP_NAME, APP_AUTHOR)).resolve()
        roots.append(user_root)
    except Exception:
        pass

    # MEIPASS PyInstaller (production onefile)
    if hasattr(sys, "_MEIPASS"):
        roots.append(Path(sys._MEIPASS).resolve())

    # Répertoire de l'exécutable (production onedir)
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)

    return roots


def _validate_path(path: Path, description: str = "chemin") -> Path:
    """Valide qu'un chemin résolu est dans une zone autorisée.

    Corrige CWE-22 (path traversal) et CWE-59 (symlink).
    """
    resolved = path.resolve()

    # CWE-59 : Détecter les liens symboliques
    try:
        if path.exists() and path.is_symlink():
            raise PathSecurityError(
                f"Lien symbolique détecté pour {description}"
            )
    except OSError:
        pass

    # Vérifier les caractères interdits (CWE-22)
    path_str = str(resolved)
    if any(c in path_str for c in ['\x00', '|', ';', '&', '$', '`']):
        raise PathSecurityError(
            f"Caractères interdits dans {description}"
        )

    # Vérifier que le chemin est sous une racine autorisée
    allowed_roots = _get_allowed_roots()
    for root in allowed_roots:
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue

    raise PathSecurityError(
        f"Le {description} est hors des zones autorisées"
    )


def _validate_path_component(name: str) -> str:
    """Valide un composant individuel de chemin."""
    if not name or '..' in name or '/' in name or '\\' in name:
        raise PathSecurityError("Composant de chemin invalide")
    if any(c in name for c in ['\x00', '|', ';', '&', '$', '`']):
        raise PathSecurityError("Caractères interdits dans le nom")
    return name


# ──────────────────────────────────────────────
# CWE-732 / CWE-250 : Permissions sécurisées
# ──────────────────────────────────────────────
def _secure_mkdir(dir_path: Path) -> None:
    """Crée un répertoire avec permissions restrictives (0o700)."""
    dir_path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(dir_path), stat.S_IRWXU)  # rwx------
    except OSError:
        # Windows : chmod limité, acceptable
        pass


def _secure_file_permissions(file_path: Path) -> None:
    """Applique les permissions 0o600 (rw-------) sur un fichier."""
    try:
        if file_path.exists():
            os.chmod(str(file_path), stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def _secure_touch(file_path: Path) -> None:
    """Crée un fichier vide avec des permissions restrictives (CWE-377).

    Utilise os.open avec O_CREAT|O_EXCL pour éviter les TOCTOU (CWE-362).
    """
    try:
        # O_CREAT | O_EXCL = création atomique, échoue si le fichier existe
        fd = os.open(
            str(file_path),
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            stat.S_IRUSR | stat.S_IWUSR,  # 0o600
        )
        os.close(fd)
    except FileExistsError:
        # Le fichier existe déjà, s'assurer des permissions
        _secure_file_permissions(file_path)
    except OSError:
        # Fallback
        file_path.touch(exist_ok=True)
        _secure_file_permissions(file_path)


# ──────────────────────────────────────────────
# CWE-276 : Copie sécurisée de fichier
# ──────────────────────────────────────────────
def _secure_copy(src: Path, dst: Path) -> None:
    """Copie un fichier de manière sécurisée avec permissions correctes.

    Corrige CWE-276 (shutil.copy2 copie les permissions source)
    et CWE-362 (TOCTOU via fichier temporaire + rename atomique).
    """
    dst_dir = dst.parent

    # Créer dans un fichier temporaire d'abord (TOCTOU mitigation)
    try:
        fd, tmp_path = tempfile.mkstemp(
            dir=str(dst_dir),
            prefix='.tmp_db_',
            suffix='.db',
        )
        os.close(fd)

        # Copier le contenu (pas les permissions)
        shutil.copyfile(str(src), tmp_path)

        # Appliquer les permissions restrictives
        os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR)  # 0o600

        # Renommage atomique
        os.replace(tmp_path, str(dst))

    except Exception:
        # Nettoyage du fichier temporaire en cas d'erreur
        try:
            if 'tmp_path' in locals() and os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except OSError:
            pass
        raise


# ──────────────────────────────────────────────
# CWE-427 : Base packagée validée
# ──────────────────────────────────────────────
def _packaged_base() -> Path:
    """Retourne le chemin de base des ressources packagées.

    Valide le chemin pour empêcher la manipulation (CWE-427).
    """
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            base = Path(sys._MEIPASS).resolve()
        else:
            exe_dir = Path(sys.executable).resolve().parent
            internal_dir = exe_dir / "_internal"
            base = internal_dir if internal_dir.exists() else exe_dir

        # CWE-427 : Vérifier que le chemin est raisonnable
        base_str = str(base)
        if any(c in base_str for c in ['\x00', '|', ';', '&']):
            raise PathSecurityError(
                "Chemin de base packagée contient des caractères suspects"
            )

        return base

    # Développement : racine du projet
    return Path(__file__).resolve().parents[2]


# ──────────────────────────────────────────────
# Fonctions publiques
# ──────────────────────────────────────────────
def get_database_path() -> str:
    """Retourne le chemin sécurisé vers la base de données.

    - Développement : Backend/Database/bookflow_manager.db
    - Production    : AppData avec copie sécurisée depuis le bundle
    """
    _validate_path_component(_DB_FILENAME)

    if not getattr(sys, "frozen", False):
        backend_dir = Path(__file__).resolve().parent.parent
        db_path = backend_dir / "Database" / _DB_FILENAME
        validated = _validate_path(db_path, "base de données (dev)")
        return str(validated)

    # ── Mode production ──
    user_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR)).resolve()
    _secure_mkdir(user_dir)

    target_db = user_dir / _DB_FILENAME
    validated_target = _validate_path(target_db, "base de données (prod)")

    try:
        if not validated_target.exists():
            src = _packaged_base() / "Backend" / "Database" / _DB_FILENAME

            if src.exists():
                # CWE-59 : vérifier que la source n'est pas un symlink
                if src.is_symlink():
                    raise PathSecurityError(
                        "Source DB est un lien symbolique"
                    )

                try:
                    _secure_copy(src, validated_target)
                    logger.info("Base de données copiée vers le répertoire utilisateur")
                except Exception:
                    logger.warning("Échec de la copie de la base packagée")
                    _secure_touch(validated_target)
            else:
                _secure_touch(validated_target)
                logger.info("Base de données vide créée")

    except PathSecurityError:
        logger.error("Violation de sécurité lors de l'accès à la base de données")
        raise
    except Exception:
        logger.error("Erreur lors de la préparation de la base de données")
        try:
            _secure_touch(validated_target)
        except Exception:
            pass

    # Vérification finale des permissions
    _secure_file_permissions(validated_target)

    return str(validated_target)


def get_app_data_root() -> Path:
    """Retourne le répertoire racine sécurisé pour les données utilisateur."""
    if not getattr(sys, "frozen", False):
        root = Path(__file__).resolve().parents[2]
        return _validate_path(root, "racine projet")

    user_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR)).resolve()
    _secure_mkdir(user_dir)
    return _validate_path(user_dir, "racine données utilisateur")


def get_bundled_database_path() -> Path:
    """Retourne le chemin vers la base packagée dans _internal."""
    bundled = _packaged_base() / "Backend" / "Database" / _DB_FILENAME
    return _validate_path(bundled, "base de données packagée")


def get_images_path() -> Path:
    """Retourne le chemin vers les images (assets packagés en lecture seule)."""
    images = _packaged_base() / "Data" / "Images"
    return _validate_path(images, "répertoire images")


def get_user_images_path() -> Path:
    """Retourne un répertoire images accessible en écriture.

    - Développement : Data/Images dans le projet
    - Production    : AppData/.../Images
    """
    if not getattr(sys, "frozen", False):
        img_dir = Path(__file__).resolve().parents[2] / "Data" / "Images"
        validated = _validate_path(img_dir, "images utilisateur (dev)")
        _secure_mkdir(validated)
        return validated

    user_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR)).resolve()
    img_dir = user_dir / "Images"
    validated = _validate_path(img_dir, "images utilisateur (prod)")
    _secure_mkdir(validated)
    return validated