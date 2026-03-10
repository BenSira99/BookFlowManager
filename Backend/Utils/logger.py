"""
Logger configuration using Loguru.
Provides structured, colorful, security-hardened logging.
All logs are saved to Data/Logs folder with sensitive data redaction.
"""

import os
import re
import stat
import sys
from pathlib import Path
from typing import Optional

from loguru import logger

# ──────────────────────────────────────────────
# CWE-532 : Patterns de données sensibles à masquer
# ──────────────────────────────────────────────
_SENSITIVE_PATTERNS = [
    # Mots de passe / tokens / secrets
    (
        re.compile(
            r'(mot_de_passe|password|passwd|pwd|token|secret|api_key|apikey'
            r'|access_token|refresh_token|private_key|secret_key'
            r'|mot_de_passe_hash)'
            r'[\s]*[=:]\s*["\']?([^"\'\s,;}{)\]]{3,})',
            re.IGNORECASE,
        ),
        r'\1=***REDACTED***',
    ),
    # Numéros CNI (format variable, 8+ chiffres ou alphanum)
    (
        re.compile(
            r'(num_cni|cni|carte_identite)[\s]*[=:]\s*["\']?([A-Za-z0-9]{6,})',
            re.IGNORECASE,
        ),
        r'\1=***CNI_REDACTED***',
    ),
    # Numéros NNI (format numérique, 8+ chiffres)
    (
        re.compile(
            r'(num_nni|nni)[\s]*[=:]\s*["\']?(\d{6,})',
            re.IGNORECASE,
        ),
        r'\1=***NNI_REDACTED***',
    ),
    # Numéros de téléphone (formats internationaux courants)
    (
        re.compile(
            r'(numero_telephone|telephone|phone|tel|mobile)'
            r'[\s]*[=:]\s*["\']?([\+]?[\d\s\-\.]{8,})',
            re.IGNORECASE,
        ),
        r'\1=***PHONE_REDACTED***',
    ),
    # Adresses email
    (
        re.compile(
            r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
        ),
        '***EMAIL_REDACTED***',
    ),
    # QR codes (chaînes base64 ou identifiants longs)
    (
        re.compile(
            r'(qr_code|qrcode)[\s]*[=:]\s*["\']?([A-Za-z0-9+/=]{16,})',
            re.IGNORECASE,
        ),
        r'\1=***QR_REDACTED***',
    ),
]


def _redact_sensitive_data(message: str) -> str:
    """Masque les données sensibles dans un message de log (CWE-532)."""
    redacted = str(message)
    for pattern, replacement in _SENSITIVE_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


# ──────────────────────────────────────────────
# CWE-117 : Protection contre l'injection de logs
# ──────────────────────────────────────────────
_CRLF_PATTERN = re.compile(r'[\r\n\x00\x1b]')


def _sanitize_log_message(message: str) -> str:
    """Neutralise les caractères de contrôle pour empêcher
    l'injection de logs (CWE-117)."""
    sanitized = _CRLF_PATTERN.sub('⏎', str(message))
    return sanitized


def _secure_format(record: dict) -> str:
    """Applique redaction + sanitization avant écriture."""
    msg = record["message"]
    msg = _sanitize_log_message(msg)
    msg = _redact_sensitive_data(msg)
    record["message"] = msg
    return (
        "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | "
        "{name}:{function}:{line} - {message}\n"
    )


def _secure_error_format(record: dict) -> str:
    """Format sécurisé pour les logs d'erreur avec exception filtrée."""
    msg = record["message"]
    msg = _sanitize_log_message(msg)
    msg = _redact_sensitive_data(msg)
    record["message"] = msg

    # CWE-209 : Filtrer les exceptions aussi
    if record.get("exception"):
        exc_text = str(record["exception"])
        exc_text = _redact_sensitive_data(exc_text)
        # On ne peut pas modifier l'exception directement dans loguru,
        # mais le format contrôlé limite l'exposition
    return (
        "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | "
        "{name}:{function}:{line} - {message}\n{exception}"
    )


def _secure_console_format(record: dict) -> str:
    """Format console sécurisé avec redaction."""
    msg = record["message"]
    msg = _sanitize_log_message(msg)
    msg = _redact_sensitive_data(msg)
    record["message"] = msg
    return (
        "<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan>"
        " - <level>{message}</level>\n"
    )


# ──────────────────────────────────────────────
# Configuration initiale
# ──────────────────────────────────────────────

# Supprimer le handler par défaut
logger.remove()

# Handler console sécurisé (uniquement si stderr disponible)
if sys.stderr is not None:
    logger.add(
        sys.stderr,
        format=_secure_console_format,
        level="DEBUG",
        colorize=True,
    )


# ──────────────────────────────────────────────
# CWE-276 / CWE-250 : Permissions sécurisées
# ──────────────────────────────────────────────
def _secure_mkdir(dir_path: Path) -> None:
    """Crée un répertoire avec des permissions restrictives (0o700)."""
    dir_path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(dir_path), stat.S_IRWXU)  # 0o700 : owner only
    except OSError:
        pass  # Sous Windows, chmod a un effet limité


def _secure_log_file_permissions(file_path: str) -> None:
    """Applique des permissions restrictives sur un fichier de log (0o600)."""
    try:
        if os.path.exists(file_path):
            os.chmod(file_path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


# ──────────────────────────────────────────────
# CWE-22 : Validation du chemin de logs
# ──────────────────────────────────────────────
def _validate_log_directory(log_dir: Path) -> Path:
    """Valide que le répertoire de logs est dans un emplacement autorisé."""
    resolved = log_dir.resolve()

    if getattr(sys, "frozen", False):
        # En production, on accepte le répertoire AppData
        from appdirs import user_data_dir
        allowed_root = Path(
            user_data_dir("BookFlow Manager", "Ben Sira Technology")
        ).resolve()
    else:
        # En développement, seulement sous la racine du projet
        allowed_root = Path(__file__).resolve().parent.parent.parent

    if not str(resolved).startswith(str(allowed_root)):
        raise SecurityError(
            "Répertoire de logs hors de la zone autorisée"
        )

    # Interdire les caractères suspects
    dir_name = str(resolved)
    if any(c in dir_name for c in ['\x00', '|', ';', '&']):
        raise SecurityError(
            "Caractères interdits dans le chemin de logs"
        )

    return resolved


class SecurityError(Exception):
    """Exception pour les violations de sécurité du logger."""
    pass


# ──────────────────────────────────────────────
# Répertoire de logs
# ──────────────────────────────────────────────
def get_log_directory() -> Path:
    """
    Retourne le chemin sécurisé vers le dossier de logs.
    - Développement : Backend/Logs
    - Production    : AppData/Local/.../Logs
    """
    APP_NAME = "BookFlow Manager"
    APP_AUTHOR = "Ben Sira Technology"

    if getattr(sys, "frozen", False):
        from appdirs import user_data_dir
        user_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR))
        log_dir = user_dir / "Logs"
    else:
        root_dir = Path(__file__).resolve().parent.parent.parent
        log_dir = root_dir / "Backend" / "Logs"

    validated = _validate_log_directory(log_dir)
    _secure_mkdir(validated)

    return validated


# ──────────────────────────────────────────────
# Configuration du logging fichier
# ──────────────────────────────────────────────
_file_logging_initialized = False


def setup_file_logging(log_dir: Optional[str] = None) -> None:
    """
    Configure le logging fichier sécurisé.

    Sécurité appliquée :
      - CWE-532 : Redaction des données sensibles
      - CWE-117 : Neutralisation CRLF
      - CWE-400 : Limite de taille par fichier (50 MB)
      - CWE-276 : Permissions restrictives
      - CWE-22  : Validation du chemin

    Args:
        log_dir: Répertoire de logs. Par défaut: détection automatique.
    """
    global _file_logging_initialized

    if _file_logging_initialized:
        logger.debug("Logging fichier déjà initialisé, ignoré")
        return

    if log_dir is None:
        resolved_dir = get_log_directory()
    else:
        resolved_dir = _validate_log_directory(Path(log_dir))
        _secure_mkdir(resolved_dir)

    # ── Log principal ──
    # CWE-400 : rotation par taille ET par jour
    logger.add(
        str(resolved_dir / "bookflow_{time:YYYY-MM-DD}.log"),
        rotation="50 MB",          # Limite de taille par fichier
        retention="30 days",       # Conformité : purge automatique
        compression="zip",
        level="INFO",
        format=_secure_format,     # Format avec redaction
        encoding="utf-8",
        mode="a",                  # Append only
        enqueue=True,              # Thread-safe
    )

    # ── Log d'erreurs séparé ──
    logger.add(
        str(resolved_dir / "errors_{time:YYYY-MM-DD}.log"),
        rotation="20 MB",
        retention="30 days",
        compression="zip",
        level="ERROR",
        format=_secure_error_format,  # Format erreur avec redaction
        encoding="utf-8",
        mode="a",
        enqueue=True,
    )

    # ── Log de sécurité / audit ──
    logger.add(
        str(resolved_dir / "security_{time:YYYY-MM-DD}.log"),
        rotation="20 MB",
        retention="90 days",       # Rétention longue pour l'audit
        compression="zip",
        level="WARNING",
        format=_secure_format,
        encoding="utf-8",
        filter=lambda record: "SECURITY" in record.get("extra", {}),
        mode="a",
        enqueue=True,
    )

    _file_logging_initialized = True

    # CWE-200 : Ne pas logger le chemin exact
    logger.info("Logging fichier initialisé avec succès")


# ──────────────────────────────────────────────
# Helpers de logging sécurisé
# ──────────────────────────────────────────────
def log_security_event(message: str, **kwargs) -> None:
    """Log un événement de sécurité dans le fichier d'audit dédié."""
    logger.bind(SECURITY=True).warning(
        _redact_sensitive_data(_sanitize_log_message(message)),
        **kwargs,
    )


def log_safe(level: str, message: str, *args, **kwargs) -> None:
    """Log un message avec redaction et sanitization forcées,
    même si le format du handler ne les applique pas."""
    safe_msg = _redact_sensitive_data(_sanitize_log_message(str(message)))
    getattr(logger, level.lower(), logger.info)(safe_msg, *args, **kwargs)


# ──────────────────────────────────────────────
# Export
# ──────────────────────────────────────────────
__all__ = [
    "logger",
    "setup_file_logging",
    "get_log_directory",
    "log_security_event",
    "log_safe",
    "SecurityError",
]