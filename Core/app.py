"""
Module principal de l'application BookFlow Manager.

Responsabilités :
    - Initialisation sécurisée de la base de données
    - Création et configuration de QApplication
    - Gestion du cycle de vie de l'application
    - Nettoyage des ressources à la fermeture

Ce module est appelé exclusivement par main.py.
"""
import sys
import os
import re
import atexit
import signal
import shutil
import logging
import traceback
import tempfile

# ═══════════════════════════════════════════════════════════
# SECTION 1 — IMPORTS SÉCURISÉS
# ═══════════════════════════════════════════════════════════

# Répertoire racine (déjà validé par main.py)
_root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _is_production():
    """Détecte si l'application tourne comme exécutable packagé."""
    return getattr(sys, "frozen", False)


# Logger — import sécurisé avec fallback
try:
    from Backend.Utils.logger import logger, setup_file_logging
except ImportError:
    # Fallback si le logger applicatif est indisponible
    logger = logging.getLogger("BookFlowManager")
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    
    def setup_file_logging():
        """Fallback no-op."""
        pass

# Version centralisée
__version__ = "1.1.0"
__app_name__ = "BookFlow Manager"
__publisher__ = "Ben Sira Technology"

# Chemin de la base de données
try:
    from Backend.Utils.paths import get_database_path
except ImportError as e:
    logger.critical(f"Module paths indisponible: {e}")
    raise

# PySide6
try:
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtCore import Qt
except ImportError as e:
    logger.critical("PySide6 non disponible — interface graphique impossible")
    raise

# Modules applicatifs
try:
    from Frontend.Views.Main.Page_de_chargement import PagedeChargement
    from Backend.Database.database import create_tables
    logger.info("Modules applicatifs chargés")
except ImportError as e:
    if _is_production():
        logger.critical("Composant d'interface manquant")
    else:
        logger.error(f"Import échoué: {e}")
    raise


# ═══════════════════════════════════════════════════════════
# SECTION 2 — CONSTANTES DE SÉCURITÉ
# ═══════════════════════════════════════════════════════════

# Arguments Qt autorisés avec validation des valeurs
_ALLOWED_QT_ARGS = {
    "-platform":       re.compile(r"^[a-zA-Z0-9_-]{1,32}$"),
    "-style":          re.compile(r"^[a-zA-Z0-9_-]{1,32}$"),
    "-dpi":            re.compile(r"^\d{1,3}$"),
    "-highdpiscaling": re.compile(r"^[01]$"),
    "-fontengine":     re.compile(r"^[a-zA-Z]{1,16}$"),
}

# Espace disque minimum requis (50 MB)
_MIN_DISK_SPACE_BYTES = 50 * 1024 * 1024

# Dossier temporaire de l'application
_APP_TEMP_DIR = os.path.join(tempfile.gettempdir(), "BookFlowManager")


# ═══════════════════════════════════════════════════════════
# SECTION 3 — FILTRAGE DES ARGUMENTS
# ═══════════════════════════════════════════════════════════

def _sanitize_argv():
    """
    Filtre les arguments de ligne de commande pour QApplication.
    
    Seuls les arguments Qt présents dans la liste blanche sont
    conservés, et leurs valeurs sont validées par regex.
    
    Returns:
        list: Arguments filtrés et validés.
    """
    safe = [sys.argv[0]] if sys.argv else [__app_name__]
    
    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i]
        
        if arg in _ALLOWED_QT_ARGS and i + 1 < len(sys.argv):
            value = sys.argv[i + 1]
            pattern = _ALLOWED_QT_ARGS[arg]
            
            if pattern.match(value):
                safe.extend([arg, value])
            else:
                logger.warning(
                    f"Argument Qt rejeté: {arg} (valeur invalide)"
                )
            i += 2
        else:
            # Argument inconnu — ignoré silencieusement
            i += 1
    
    return safe


# ═══════════════════════════════════════════════════════════
# SECTION 4 — INITIALISATION BASE DE DONNÉES
# ═══════════════════════════════════════════════════════════

def _init_database():
    """
    Initialise la base de données avec vérifications de sécurité.
    
    Vérifications effectuées :
        1. Résolution du chemin de la base
        2. Existence/création du répertoire parent
        3. Permissions d'écriture
        4. Espace disque disponible
        5. Création des tables
    
    Returns:
        tuple: (db_path, error_code)
            - (str, 0) si succès
            - (None, 1) si échec
    """
    # 1. Résolution du chemin
    try:
        db_path = get_database_path()
        if not db_path:
            logger.critical("Chemin de base de données vide")
            return None, 1
    except Exception as e:
        logger.critical(f"Impossible de déterminer le chemin de la base: {e}")
        return None, 1
    
    db_dir = os.path.dirname(db_path)
    
    # 2. Création du répertoire si nécessaire
    if not os.path.isdir(db_dir):
        try:
            os.makedirs(db_dir, exist_ok=True)
            logger.info(f"Répertoire DB créé: {db_dir}")
        except OSError as e:
            logger.critical(f"Impossible de créer le répertoire DB: {e.strerror}")
            return None, 1
    
    # 3. Vérification des permissions d'écriture
    if not os.access(db_dir, os.W_OK):
        logger.critical(
            f"Permissions insuffisantes sur le répertoire de données. "
            f"Vérifiez les droits d'accès."
        )
        return None, 1
    
    if os.path.exists(db_path) and not os.access(db_path, os.W_OK):
        logger.critical("Base de données en lecture seule")
        return None, 1
    
    # 4. Vérification de l'espace disque
    try:
        disk_usage = shutil.disk_usage(db_dir)
        if disk_usage.free < _MIN_DISK_SPACE_BYTES:
            free_mb = disk_usage.free // (1024 * 1024)
            logger.warning(
                f"Espace disque faible: {free_mb} MB restants "
                f"(minimum recommandé: {_MIN_DISK_SPACE_BYTES // (1024 * 1024)} MB)"
            )
    except OSError:
        # Ne pas bloquer si la vérification est impossible
        pass
    
    # 5. Création des tables
    try:
        create_tables(db_path)
        logger.info("Base de données initialisée avec succès")
        return db_path, 0
    except Exception as e:
        logger.critical(f"Erreur initialisation DB: {e}")
        logger.debug(traceback.format_exc())
        if _is_production():
            logger.critical(
                "Impossible d'initialiser la base de données. "
                "L'application ne peut pas démarrer."
            )
        return None, 1


# ═══════════════════════════════════════════════════════════
# SECTION 5 — NETTOYAGE DES RESSOURCES
# ═══════════════════════════════════════════════════════════

def _cleanup():
    """
    Nettoyage garanti à la fermeture de l'application.
    
    Opérations :
        1. Fermeture des connexions de base de données
        2. Suppression des fichiers temporaires
        3. Flush et fermeture des logs
    
    Note:
        Cette fonction est enregistrée via atexit et ne doit
        JAMAIS lever d'exception.
    """
    try:
        # 1. Fermeture des connexions DB
        try:
            import sqlite3
            # SQLite ferme automatiquement les connexions orphelines
            # mais on force le garbage collector
            import gc
            gc.collect()
        except Exception:
            pass
        
        # 2. Suppression des fichiers temporaires de l'application
        if os.path.isdir(_APP_TEMP_DIR):
            try:
                shutil.rmtree(_APP_TEMP_DIR, ignore_errors=True)
            except Exception:
                pass
        
        # 3. Flush des logs
        try:
            logger.info("Nettoyage terminé — arrêt de l'application")
            logging.shutdown()
        except Exception:
            pass
    
    except Exception:
        # Le cleanup ne doit JAMAIS planter
        pass


# Enregistrer le nettoyage
atexit.register(_cleanup)


# ═══════════════════════════════════════════════════════════
# SECTION 6 — SIGNAL HANDLERS
# ═══════════════════════════════════════════════════════════

def _setup_signal_handlers():
    """
    Configure les handlers de signaux pour un arrêt propre.
    
    SIGINT (Ctrl+C) et SIGTERM déclenchent QApplication.quit()
    pour permettre un arrêt ordonné de la boucle d'événements Qt.
    """
    def _graceful_shutdown(sig, frame):
        sig_name = signal.Signals(sig).name if hasattr(signal, 'Signals') else str(sig)
        logger.info(f"Signal {sig_name} reçu — arrêt propre")
        
        app = QApplication.instance()
        if app is not None:
            app.quit()
        else:
            sys.exit(0)
    
    signal.signal(signal.SIGINT, _graceful_shutdown)
    signal.signal(signal.SIGTERM, _graceful_shutdown)


# ═══════════════════════════════════════════════════════════
# SECTION 7 — VÉRIFICATIONS SYSTÈME
# ═══════════════════════════════════════════════════════════

def _check_system_requirements():
    """
    Vérifie les prérequis système avant le lancement.
    
    Vérifications :
        - Version minimale de Windows (10+)
        - Architecture 64-bit
        - Mémoire disponible
    
    Returns:
        list: Liste des avertissements (vide si tout est OK).
    """
    warnings_list = []
    
    # Vérification Windows
    if sys.platform == "win32":
        try:
            import platform
            version = platform.version()
            major = int(version.split(".")[0])
            if major < 10:
                warnings_list.append(
                    f"Windows {major} détecté. "
                    f"BookFlow Manager requiert Windows 10 ou supérieur."
                )
        except (ValueError, IndexError):
            pass
    
    # Vérification architecture
    if sys.maxsize <= 2**31:
        warnings_list.append(
            "Architecture 32-bit détectée. "
            "BookFlow Manager est optimisé pour 64-bit."
        )
    
    # Vérification mémoire (optionnel, via psutil si disponible)
    try:
        import psutil
        mem = psutil.virtual_memory()
        if mem.available < 256 * 1024 * 1024:  # 256 MB minimum
            free_mb = mem.available // (1024 * 1024)
            warnings_list.append(
                f"Mémoire disponible faible: {free_mb} MB. "
                f"BookFlow Manager recommande au moins 256 MB libres."
            )
    except ImportError:
        pass
    
    return warnings_list


# ═══════════════════════════════════════════════════════════
# SECTION 8 — POINT D'ENTRÉE DE L'APPLICATION
# ═══════════════════════════════════════════════════════════

def BookFlowManagerApp():
    """
    Initialise et lance l'application BookFlow Manager.
    
    Séquence de démarrage :
        1. Initialisation du logging fichier
        2. Vérifications système
        3. Installation des signal handlers
        4. Initialisation de la base de données
        5. Création de QApplication
        6. Affichage de la page de chargement
        7. Boucle d'événements Qt
    
    Returns:
        int: Code de sortie de l'application.
            - 0 : arrêt normal
            - 1 : erreur
    """
    # ── 1. Logging fichier ─────────────────────────────
    try:
        setup_file_logging()
    except Exception as e:
        logger.warning(f"Logging fichier non disponible: {e}")
    
    logger.info(f"Démarrage de {__app_name__} v{__version__}")
    
    # ── 2. Vérifications système ───────────────────────
    system_warnings = _check_system_requirements()
    for warning in system_warnings:
        logger.warning(warning)
    
    # Avertir si Windows < 10 détecté (sans bloquer)
    critical_warnings = [
        w for w in system_warnings if "requiert Windows" in w
    ]
    if critical_warnings:
        logger.warning(critical_warnings[0])
        # Nous ne bloquons plus l'exécution ici selon les instructions de flexibilité
    
    # ── 3. Signal handlers ─────────────────────────────
    _setup_signal_handlers()
    
    # ── 4. Base de données ─────────────────────────────
    db_path, err = _init_database()
    if err:
        try:
            temp_app = QApplication.instance() or QApplication([__app_name__])
            QMessageBox.critical(
                None,
                __app_name__,
                "Impossible d'initialiser la base de données.\n"
                "Vérifiez les permissions et l'espace disque disponible.\n\n"
                "Si le problème persiste, réinstallez l'application."
            )
        except Exception:
            pass
        return 1
    
    # ── 5. Création de QApplication ────────────────────
    try:
        app = QApplication(_sanitize_argv())
    except Exception as e:
        logger.critical(f"Impossible de créer l'interface graphique: {e}")
        return 1
    
    # Métadonnées de l'application
    app.setApplicationDisplayName(__app_name__)
    app.setOrganizationName(__publisher__)
    app.setApplicationVersion(__version__)
    app.setApplicationName(__app_name__)
    
    # Attributs Qt pour le rendu
    app.setAttribute(Qt.ApplicationAttribute.AA_DontCreateNativeWidgetSiblings, True)
    
    logger.debug("QApplication configurée")
    
    # ── 6. Page de chargement ──────────────────────────
    try:
        splash_screen = PagedeChargement()
        splash_screen.show()
    except Exception as e:
        logger.critical(f"Impossible d'afficher l'interface: {e}")
        if not _is_production():
            logger.debug(traceback.format_exc())
        return 1
    
    logger.info("Application lancée avec succès")
    
    # ── 7. Boucle d'événements ─────────────────────────
    # Marqueur pour empêcher d'autres composants de lancer exec()
    app.setProperty("event_loop_running", True)
    
    try:
        exit_code = app.exec()
    except Exception as e:
        logger.critical(f"Crash de la boucle d'événements: {type(e).__name__}")
        if not _is_production():
            logger.debug(traceback.format_exc())
        exit_code = 1
    
    logger.info(f"Application terminée (code: {exit_code})")
    return exit_code