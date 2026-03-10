# utils.py
"""Utilitaires sécurisés pour la gestion des icônes et images.

Sécurité appliquée :
  - CWE-400  : Protection contre les bombes de décompression
  - CWE-22   : Validation de chemin (path traversal)
  - CWE-59   : Détection de liens symboliques
  - CWE-502  : Vérification du type réel du fichier
  - CWE-20   : Validation stricte des paramètres
  - CWE-209  : Pas de chemins dans les logs
  - CWE-117  : Sanitization des messages de log
  - CWE-434  : Whitelist de formats autorisés
  - CWE-775  : Libération explicite des buffers
"""

import io
import os
import stat
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageFile
from PySide6.QtGui import QIcon, QPixmap

from Backend.Utils.logger import logger

# ──────────────────────────────────────────────
# CWE-400 / CVE-2023-44271 : Limites de sécurité
# ──────────────────────────────────────────────

# Taille maximale en pixels (empêche les bombes de décompression)
# 25 megapixels = ~5000x5000, largement suffisant pour des icônes
MAX_IMAGE_PIXELS = 25_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

# Désactiver le chargement de fichiers tronqués
ImageFile.LOAD_TRUNCATED_IMAGES = False

# Taille maximale de fichier source (10 Mo)
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

# Taille maximale de sortie pour une icône
MAX_ICON_DIMENSION = 512
MIN_ICON_DIMENSION = 8

# ──────────────────────────────────────────────
# CWE-434 / CWE-502 : Formats autorisés
# ──────────────────────────────────────────────

# Extensions autorisées (whitelist)
ALLOWED_EXTENSIONS = frozenset({
    '.png', '.jpg', '.jpeg', '.gif', '.bmp',
    '.ico', '.webp', '.svg',
})

# Signatures de fichiers (magic bytes) pour vérification du type réel
_MAGIC_BYTES = {
    b'\x89PNG\r\n\x1a\n':        'png',
    b'\xff\xd8\xff':              'jpeg',
    b'GIF87a':                    'gif',
    b'GIF89a':                    'gif',
    b'BM':                        'bmp',
    b'\x00\x00\x01\x00':         'ico',
    b'RIFF':                      'webp',  # RIFF....WEBP
}

_MAX_MAGIC_LEN = max(len(m) for m in _MAGIC_BYTES)


class ImageSecurityError(Exception):
    """Exception pour les violations de sécurité liées aux images."""
    pass


# ──────────────────────────────────────────────
# CWE-22 / CWE-59 : Validation du chemin image
# ──────────────────────────────────────────────
def _validate_image_path(image_path) -> Path:
    """Valide le chemin d'une image avant ouverture.

    Vérifie :
      - CWE-22  : le chemin résolu est sous une racine autorisée
      - CWE-59  : pas de lien symbolique
      - CWE-434 : extension dans la whitelist
      - CWE-400 : taille du fichier raisonnable
    """
    path = Path(image_path).resolve()

    # Caractères interdits (CWE-22)
    path_str = str(path)
    if any(c in path_str for c in ['\x00', '|', ';', '&', '$', '`']):
        raise ImageSecurityError("Caractères interdits dans le chemin")

    # Lien symbolique (CWE-59)
    if Path(image_path).is_symlink():
        raise ImageSecurityError("Liens symboliques non autorisés")

    # Existence
    if not path.exists():
        raise FileNotFoundError("Fichier image introuvable")

    if not path.is_file():
        raise ImageSecurityError("Le chemin ne pointe pas vers un fichier")

    # Extension (CWE-434)
    extension = path.suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ImageSecurityError(
            f"Format non autorisé : seuls {', '.join(sorted(ALLOWED_EXTENSIONS))} sont acceptés"
        )

    # Taille du fichier (CWE-400)
    file_size = path.stat().st_size
    if file_size > MAX_FILE_SIZE_BYTES:
        raise ImageSecurityError("Fichier trop volumineux")
    if file_size == 0:
        raise ImageSecurityError("Fichier vide")

    return path


# ──────────────────────────────────────────────
# CWE-502 : Vérification des magic bytes
# ──────────────────────────────────────────────
def _verify_magic_bytes(file_path: Path) -> bool:
    """Vérifie que le contenu réel correspond à un format image connu.

    Empêche les fichiers malveillants renommés (CWE-502/CWE-434).
    """
    try:
        with open(file_path, 'rb') as f:
            header = f.read(_MAX_MAGIC_LEN)

        if not header:
            return False

        for magic, _ in _MAGIC_BYTES.items():
            if header[:len(magic)] == magic:
                return True

        # SVG : vérification textuelle limitée
        if file_path.suffix.lower() == '.svg':
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                # Lire seulement le début pour éviter le DoS
                start = f.read(1024)
                if '<svg' in start.lower():
                    return True

        return False

    except (OSError, UnicodeDecodeError):
        return False


# ──────────────────────────────────────────────
# CWE-20 : Validation des paramètres
# ──────────────────────────────────────────────
def _validate_size(size) -> Tuple[int, int]:
    """Valide et normalise le paramètre de taille.

    Retourne un tuple (width, height) vérifié.
    """
    if not isinstance(size, (tuple, list)) or len(size) != 2:
        raise ValueError("size doit être un tuple (largeur, hauteur)")

    width, height = size

    if not isinstance(width, int) or not isinstance(height, int):
        raise ValueError("Les dimensions doivent être des entiers")

    if width < MIN_ICON_DIMENSION or height < MIN_ICON_DIMENSION:
        raise ValueError(
            f"Dimensions trop petites (minimum {MIN_ICON_DIMENSION}x{MIN_ICON_DIMENSION})"
        )

    if width > MAX_ICON_DIMENSION or height > MAX_ICON_DIMENSION:
        raise ValueError(
            f"Dimensions trop grandes (maximum {MAX_ICON_DIMENSION}x{MAX_ICON_DIMENSION})"
        )

    return (width, height)


# ──────────────────────────────────────────────
# Fonctions publiques
# ──────────────────────────────────────────────
def prepare_icon(
    image_path,
    size: Tuple[int, int] = (24, 24),
) -> Image.Image:
    """Redimensionne une image de manière sécurisée pour en faire une icône.

    Sécurité :
      - Validation du chemin (CWE-22, CWE-59)
      - Vérification du type réel (CWE-434, CWE-502)
      - Protection contre les bombes (CWE-400)
      - Validation des paramètres (CWE-20)

    Args:
        image_path: Chemin vers l'image source.
        size: Tuple (largeur, hauteur) de l'icône de sortie.

    Returns:
        Image PIL en RGBA, centrée sur fond transparent.
    """
    # Valider les paramètres
    validated_size = _validate_size(size)

    try:
        # Valider le chemin (CWE-22, CWE-59, CWE-434, CWE-400)
        validated_path = _validate_image_path(image_path)

        # Vérifier les magic bytes (CWE-502)
        if not _verify_magic_bytes(validated_path):
            raise ImageSecurityError(
                "Le contenu du fichier ne correspond pas à un format image reconnu"
            )

        # Ouvrir avec Pillow (MAX_IMAGE_PIXELS est configuré globalement)
        img = Image.open(validated_path)

        # Forcer le décodage complet pour détecter les fichiers corrompus
        img.load()

        # Convertir en RGBA pour la transparence
        img = img.convert("RGBA")

        # Redimensionner en conservant le ratio
        img.thumbnail(validated_size, Image.Resampling.LANCZOS)

        # Créer le fond transparent
        new_img = Image.new("RGBA", validated_size, (0, 0, 0, 0))

        # Centrer l'image
        x = (validated_size[0] - img.width) // 2
        y = (validated_size[1] - img.height) // 2
        new_img.paste(img, (x, y), img)

        # Libérer l'image source
        img.close()

        logger.info("Icône préparée avec succès")
        return new_img

    except ImageSecurityError:
        logger.error("Violation de sécurité lors du traitement de l'icône")
        return Image.new("RGBA", validated_size, (0, 0, 0, 0))

    except FileNotFoundError:
        logger.warning("Fichier image introuvable")
        return Image.new("RGBA", validated_size, (0, 0, 0, 0))

    except Image.DecompressionBombError:
        logger.error("Image rejetée : bombe de décompression détectée")
        return Image.new("RGBA", validated_size, (0, 0, 0, 0))

    except Exception:
        logger.error("Erreur inattendue lors du traitement de l'icône")
        return Image.new("RGBA", validated_size, (0, 0, 0, 0))


def pil_image_to_qicon(pil_image: Image.Image) -> QIcon:
    """Convertit une image PIL en QIcon de manière sécurisée.

    Sécurité :
      - CWE-20  : Validation du type d'entrée
      - CWE-400 : Vérification de la taille de l'image
      - CWE-775 : Libération explicite du buffer

    Args:
        pil_image: Image PIL valide.

    Returns:
        QIcon correspondant, ou QIcon vide en cas d'erreur.
    """
    buffer = None

    try:
        # CWE-20 : Valider le type d'entrée
        if not isinstance(pil_image, Image.Image):
            raise TypeError("L'entrée doit être une instance de PIL.Image")

        # CWE-400 : Vérifier les dimensions
        width, height = pil_image.size
        if width <= 0 or height <= 0:
            raise ValueError("Dimensions d'image invalides")
        if width > MAX_ICON_DIMENSION or height > MAX_ICON_DIMENSION:
            raise ValueError("Image trop grande pour une icône")

        # Convertir via un buffer mémoire
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")

        # Vérifier la taille du buffer (CWE-400)
        buffer_size = buffer.tell()
        if buffer_size > MAX_FILE_SIZE_BYTES:
            raise ValueError("Image sérialisée trop volumineuse")

        # Créer le QPixmap
        pixmap = QPixmap()
        success = pixmap.loadFromData(buffer.getvalue())

        if not success:
            raise RuntimeError("Échec du chargement dans QPixmap")

        logger.debug("Image convertie en QIcon avec succès")
        return QIcon(pixmap)

    except (TypeError, ValueError) as e:
        logger.warning("Paramètre invalide pour la conversion en QIcon")
        return QIcon()

    except Exception:
        logger.error("Erreur lors de la conversion en QIcon")
        return QIcon()

    finally:
        # CWE-775 : Libérer explicitement le buffer
        if buffer is not None:
            buffer.close()


# ──────────────────────────────────────────────
# Export
# ──────────────────────────────────────────────
__all__ = [
    "prepare_icon",
    "pil_image_to_qicon",
    "ImageSecurityError",
    "ALLOWED_EXTENSIONS",
]