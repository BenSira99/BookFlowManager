# Page_de_chargement.py
"""Page de chargement (splash screen) de l'application BookFlow Manager"""

import sys
import os

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from pathlib import Path
# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = Path(__file__).resolve().parent.parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# Logger
from Backend.Utils.logger import logger


class PagedeChargement(QMainWindow) :
    def __init__(self) :
        super().__init__()
        logger.info("Initialisation de la page de chargement")
        self.setWindowTitle("BookFlow Manager - Chargement")
        self.setFixedSize(800, 500)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Configuration du conteneur principal
        self.container = QFrame(self)
        self.container.setGeometry(0, 0, 800, 500)
        self.container.setObjectName("content_area")
        # Correction du chemin pour le background
        # Pour l'image de fond
        bg_path = os.path.join(os.path.dirname(__file__), '../../Assets/Images/Chargement/Pagedechargement.png')
        bg_path = os.path.normpath(bg_path)

        logger.debug(f"Chemin image fond: {bg_path}")
        logger.debug(f"Fichier existe: {os.path.exists(bg_path)}")

        if not os.path.exists(bg_path):
            logger.warning(f"Image de fond introuvable: {bg_path}")
            # Fallback - couleur unie
            self.container.setStyleSheet("""
                #content_area {
                    background-color: #1A365D;
                    border-radius: 20px;
                }
            """)
        else:
            bg_path = bg_path.replace("\\", "/")
            self.container.setStyleSheet(f"""
                #content_area {{
                    background-color: #1A365D;
                    border-radius: 20px;
                    background-image: url('{bg_path}');
                    background-repeat: no-repeat;
                    background-position: left;
                }}
            """)
        
        # Logo de l'application
        # Pour le logo
        logo_path =  os.path.join(os.path.dirname(__file__), '../../Assets/Images/Logo/bookflow_manager.png')
        logo_path = os.path.normpath(logo_path)

        logger.debug(f"Chemin logo: {logo_path}")
        logger.debug(f"Logo existe: {os.path.exists(logo_path)}")

        logo_label = QLabel(self.container)
        logo_label.setGeometry(350, 45, 100, 100)

        if os.path.exists(logo_path):
            logo_pixmap = QPixmap(logo_path)
            if logo_pixmap.isNull():
                logger.error(f"Échec du chargement du logo: {logo_path}")
                # Option: utiliser un QLabel texte en fallback
                logo_label.setText("Logo")
                logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                logo_label.setStyleSheet("color: white; font-size: 16px;")
            else:
                # Vérifier la taille avant scaling
                logger.debug(f"Taille originale logo: {logo_pixmap.width()}x{logo_pixmap.height()}")
                logo_pixmap = logo_pixmap.scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                logo_label.setPixmap(logo_pixmap)
        else:
            logger.warning(f"Fichier logo introuvable: {logo_path}")
            logo_label.setText("Logo Non Trouvé")
            logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            logo_label.setStyleSheet("color: white; font-size: 16px;")
        
        # Titre de l'application
        self.title_label = QLabel("BookFlow Manager", self.container)
        self.title_label.setGeometry(0, 150, 800, 60)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("""
            QLabel {
                color: #F7FAFC;
                font-family: 'Montserrat';
                font-size: 36px;
                font-weight: bold;
            }
        """)
        
        # Sous-titre
        self.subtitle_label = QLabel("Système de Gestion de Bibliothèque", self.container)
        self.subtitle_label.setGeometry(0, 210, 800, 30)
        self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle_label.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                font-family: 'Open Sans';
                font-size: 16px;
            }
        """)
        
        # Zone de progression
        self.progress_container = QFrame(self.container)
        self.progress_container.setGeometry(100, 280, 600, 40)
        self.progress_container.setStyleSheet("""
            QFrame {
                background-color: #2C5282;
                border-radius: 15px;
            }
        """)
        
        # Barre de progression
        self.progress_bar = QProgressBar(self.progress_container)
        self.progress_bar.setGeometry(3, 3, 594, 34)
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #E2E8F0;
                color: #1A365D;
                border-radius: 14px;
                text-align: center;
                font-size: 14px;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #38A169;
                border-radius: 14px;
            }
        """)
        self.progress_bar.setValue(0)
        
        # Message de chargement
        self.loading_label = QLabel("Initialisation...", self.container)
        self.loading_label.setGeometry(0, 350, 800, 30)
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_label.setStyleSheet("""
            QLabel {
                color: #F7FAFC;
                font-family: 'Roboto';
                font-size: 14px;
            }
        """)
        
        # Copyright
        self.copyright_label = QLabel("© 2025 BookFlow Manager", self.container)
        self.copyright_label.setGeometry(0, 460, 800, 20)
        self.copyright_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.copyright_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-family: 'Roboto';
                font-size: 13px;
            }
        """)
        # Copyright
        self.copyright_label = QLabel("2026.1.1", self.container)
        self.copyright_label.setGeometry(720, 25, 800, 20)
        #self.copyright_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.copyright_label.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                font-family: 'Roboto';
                font-size: 13px;
                font-weight: bold;
            }
        """)
        
        # Configuration du timer pour la simulation de chargement
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_progress)
        self.timer.start(50)  # Mise à jour toutes les 50ms
        self.counter = 0
        
        # Liste des messages de chargement
        self.loading_messages = [
            "Initialisation...",
            "Chargement des modules...",
            "Connexion à la base de données...",
            "Chargement des ressources...",
            "Préparation de l'interface...",
            "Finalisation..."
        ]
    
    def update_progress(self):
        # Simulation de chargement
        self.counter += 1
        progress_value = min(self.counter, 100)
        self.progress_bar.setValue(progress_value)
        
        # Mise à jour du message de chargement
        message_index = min(progress_value // 20, len(self.loading_messages) - 1)
        self.loading_label.setText(self.loading_messages[message_index])
        
        # Quand le chargement est terminé
        if progress_value >= 100:
            self.timer.stop()
            QTimer.singleShot(500, self.close_and_open_login)
    
    def check_and_request_admin(self):
        """Vérifie les droits admin et redémarre avec élévation si nécessaire.
        Retourne True si on peut continuer, False si on doit quitter.
        Stocke le statut admin dans QApplication.instance().property('has_admin_rights')"""
        import platform
        import ctypes
        
        if platform.system() != "Windows":
            # Sur Linux/Mac, on suppose que l'utilisateur a les droits
            QApplication.instance().setProperty('has_admin_rights', True)
            return True
        
        try:
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
        except:
            is_admin = False
        
        if is_admin:
            logger.info("Application démarrée avec droits administrateur")
            QApplication.instance().setProperty('has_admin_rights', True)
            return True
        
        # Demander l'élévation avec QMessageBox
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Droits Administrateur Requis")
        msg_box.setText("Cette application nécessite des droits administrateur pour modifier l'heure système.\n\nVoulez-vous redémarrer avec les droits appropriés ?")
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        msg_box.setDefaultButton(QMessageBox.StandardButton.Yes)
        msg_box.button(QMessageBox.StandardButton.Yes).setText("Oui")
        msg_box.button(QMessageBox.StandardButton.No).setText("Non")
        
        result = msg_box.exec()
        
        if result == QMessageBox.StandardButton.Yes:
            try:
                if getattr(sys, 'frozen', False):
                    # Mode packagé
                    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "", None, 1)
                else:
                    # Mode développement
                    import os
                    script = os.path.abspath(sys.argv[0])
                    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{script}"', None, 1)
                logger.info("Redémarrage avec droits admin...")
                # Fermer l'application actuelle
                QApplication.instance().quit()
                return False
            except Exception as e:
                logger.error(f"Échec de l'élévation: {e}")
                QMessageBox.critical(self, "Erreur", f"Impossible de redémarrer en mode administrateur:\n{e}")
                QApplication.instance().setProperty('has_admin_rights', False)
                return False
        else:
            logger.warning("Utilisateur a refusé l'élévation admin - DateHeureMiseaJour sera ignoré")
            # Marquer que l'utilisateur n'a pas les droits admin
            QApplication.instance().setProperty('has_admin_rights', False)
            # Continuer quand même, mais DateHeureMiseaJour sera sauté
            return True
    
    def close_and_open_login(self):
        # Vérifier les droits admin APRÈS le chargement, AVANT la récupération
        if not self.check_and_request_admin():
            return  # L'application va se fermer et redémarrer
        
        # Ouverture de la récupération de données
        from Backend.Backup.RecuperationDonnees import RecuperationDonnees
        
        # Lancer la récupération
        recovery = RecuperationDonnees()
        recovery.run_interactive()
        
        # Fermer la fenêtre de chargement après la transition
        self.close()


