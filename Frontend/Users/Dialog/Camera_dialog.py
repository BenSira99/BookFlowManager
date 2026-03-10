# Camera_dialog.py
"""Dialogue de scan QR code avec caméra"""

import sys
import sqlite3
from pathlib import Path

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# OpenCV and QR code detection
import cv2
import numpy as np
from pyzbar.pyzbar import decode
import sys
from pathlib import Path
    
# Ajouter le chemin racine du projet à sys.path
root_dir = Path(__file__).resolve().parent.parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))
# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path
import platform
import time


DB_PATH = get_database_path()

class CameraDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scanner un code QR")
        self.setGeometry(100, 50, 800, 620)
        
        # Variables supplémentaires pour la compatibilité
        self.camera_backend = None
        self.camera_index = None
        self.capturing = False

        # Style (garde ton style)
        self.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 16px;
                font-weight: bold;
                padding: 10px;
                margin: 5px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
        """)

        layout = QVBoxLayout()
        self.setLayout(layout)

        # Titre
        title = QLabel("Scanner le code QR de l'utilisateur")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2C5282; margin: 10px;")
        layout.addWidget(title)

        # Widget pour afficher la caméra
        self.video_label = QLabel()
        self.video_label.setMinimumSize(640, 480)
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setStyleSheet("border: 2px solid #2C5282; background-color: black;")
        self.video_label.setText("Initialisation de la caméra...")
        layout.addWidget(self.video_label)
        
        # Label d'état de la caméra
        self.status_label = QLabel("Détection de la caméra en cours...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.status_label)

        # Buttons: Rechercher + Annuler
        btn_layout = QHBoxLayout()
        layout.addLayout(btn_layout)

        self.search_button = QPushButton("Rechercher")
        self.search_button.setFixedHeight(50)
        self.search_button.clicked.connect(self.open_search_dialog)
        btn_layout.addWidget(self.search_button)

        # Spacer
        btn_layout.addStretch()

        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.setFixedHeight(50)
        self.cancel_button.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_button)

        # Initialisation des variables
        self.cap = None
        self.qr_data = None

        # Timer pour la détection QR
        self.timer = QTimer()
        self.timer.timeout.connect(self.detect_qr)

        # Démarrer automatiquement la caméra
        self.start_camera()

    def get_available_backends(self):
        """Retourne les backends disponibles selon l'OS"""
        system = platform.system()
        
        if system == "Windows":
            # Windows: DSHOW pour Logitech, MSMF pour moderne
            return [
                cv2.CAP_DSHOW,    # DirectShow - excellent pour Logitech
                cv2.CAP_MSMF,     # Media Foundation
                cv2.CAP_ANY       # Dernier recours
            ]
        elif system == "Darwin":  # macOS
            return [cv2.CAP_AVFOUNDATION]
        else:  # Linux
            return [
                cv2.CAP_V4L2,     # Video4Linux2
                cv2.CAP_GSTREAMER,# GStreamer
                cv2.CAP_ANY
            ]
    
    def configure_camera(self):
        """Configure la caméra pour une compatibilité maximale"""
        if not self.cap or not self.cap.isOpened():
            return False
            
        # Configurations à essayer (codec, largeur, hauteur)
        configs_to_try = [
            # Logitech C270 optimal
            (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),
            # Compatibilité générique
            (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),
            # Codec par défaut
            (-1, 640, 480),
            # Basse résolution pour compatibilité maximale
            (-1, 320, 240),
        ]
        
        for codec, width, height in configs_to_try:
            try:
                if codec != -1:
                    self.cap.set(cv2.CAP_PROP_FOURCC, codec)
                
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                
                # Vérifier si la configuration fonctionne
                for attempt in range(3):
                    ret, frame = self.cap.read()
                    if ret and frame is not None:
                        actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                        actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        
                        backend_name = "DSHOW" if self.camera_backend == cv2.CAP_DSHOW else "MSMF" if self.camera_backend == cv2.CAP_MSMF else "AUTRE"
                        self.status_label.setText(f"Caméra active: {actual_width}x{actual_height} ({backend_name})")
                        logger.info(f"Caméra configurée: index={self.camera_index}, backend={backend_name}, résolution={actual_width}x{actual_height}")
                        return True
                    time.sleep(0.05)
                    
            except Exception as e:
                logger.warning(f"Configuration échouée: {e}")
                continue
                
        # Dernière tentative sans configuration
        ret, frame = self.cap.read()
        if ret and frame is not None:
            self.status_label.setText("Caméra détectée (configuration par défaut)")
            logger.info("Caméra fonctionne avec configuration par défaut")
            return True
            
        return False

    def start_camera(self):
        """Démarre la caméra avec détection automatique"""
        try:
            backends = self.get_available_backends()
            max_index = 5  # Teste jusqu'à 6 caméras
            
            for backend in backends:
                for index in range(max_index + 1):
                    try:
                        logger.info(f"Test caméra index {index}, backend {backend}")
                        self.cap = cv2.VideoCapture(index, backend)
                        
                        if self.cap.isOpened():
                            # Pause pour l'initialisation
                            time.sleep(0.1)
                            
                            # Vérifier si on peut lire une frame
                            ret, frame = self.cap.read()
                            if ret and frame is not None:
                                self.camera_backend = backend
                                self.camera_index = index
                                
                                if self.configure_camera():
                                    self.timer.start(100)  # vérification toutes les 100ms pour QR
                                    return True
                            
                            self.cap.release()
                            
                    except Exception as e:
                        logger.warning(f"Erreur caméra index {index}: {e}")
                        if self.cap:
                            self.cap.release()
                        continue
            
            # Si aucune caméra n'est trouvée
            self.status_label.setText("Aucune caméra détectée")
            self.video_label.setText("Caméra non disponible\nUtilisez 'Rechercher' pour sélectionner manuellement")
            self.video_label.setStyleSheet("border: 2px solid #2C5282; background-color: black; color: white; font-size: 14px;")
            logger.warning("Aucune caméra fonctionnelle trouvée")
            return False
            
        except Exception as e:
            logger.error(f"Erreur initialisation caméra: {e}")
            self.video_label.setText("Erreur d'initialisation de la caméra")
            return False

    def detect_qr(self):
        """Détecte les codes QR dans le flux vidéo"""
        if self.capturing or not self.cap or not self.cap.isOpened():
            return

        self.capturing = True
        try:
            ret, frame = self.cap.read()
            if not ret:
                self.status_label.setText("Erreur de lecture de la caméra")
                return

            # Affichage miroir pour l'utilisateur
            flipped = cv2.flip(frame, 1)

            # Conversion et affichage dans QLabel
            height, width, channel = flipped.shape
            bytes_per_line = 3 * width
            q_img = QImage(flipped.data, width, height, bytes_per_line, QImage.Format.Format_BGR888)
            pixmap = QPixmap.fromImage(q_img)
            self.video_label.setPixmap(pixmap.scaled(
                self.video_label.width(),
                self.video_label.height(),
                Qt.AspectRatioMode.KeepAspectRatio
            ))

            # Détection QR (sur frame non flipé pour fiabilité, mais on peut utiliser flipped également)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            decoded_objects = decode(gray)

            if decoded_objects:
                qr_data = decoded_objects[0].data.decode('utf-8')
                self.process_qr_data(qr_data)

        except Exception as e:
            logger.error(f"Erreur détection QR: {e}")
        finally:
            self.capturing = False

    def process_qr_data(self, qr_data):
        """Traite les données QR détectées: stop, set qr_data, accept"""
        try:
            self.qr_data = qr_data
            # Stopper et libérer la caméra
            if self.cap and self.cap.isOpened():
                try:
                    self.cap.release()
                except Exception:
                    pass
            if self.timer.isActive():
                self.timer.stop()
            # Accept pour que l'appelant récupère self.qr_data
            self.accept()
        except Exception as e:
            QMessageBox.warning(self, "QR invalide", f"Erreur traitement QR: {str(e)}")

    def get_qr_data(self):
        """Retourne les données QR scannées"""
        return self.qr_data

    def open_search_dialog(self):
        """Arrête la caméra et ouvre une fenêtre de recherche pour choisir un utilisateur manuellement"""
        # Arrêter la caméra avant d'ouvrir la recherche
        try:
            if self.cap and self.cap.isOpened():
                try:
                    self.cap.release()
                except Exception:
                    pass
                self.cap = None
            if self.timer.isActive():
                self.timer.stop()
        except Exception:
            pass

        # Définition d'une classe locale pour la recherche (modal)
        class SearchUserDialog(QDialog):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.setWindowTitle("Rechercher un utilisateur")
                self.setMinimumSize(700, 500)
                v = QVBoxLayout(self)

                # Barre de recherche avec style amélioré
                search_layout = QHBoxLayout()
                self.search_input = QLineEdit()
                self.search_input.setPlaceholderText("Rechercher par nom, prénom ou type...")
                self.search_input.setClearButtonEnabled(True)
                self.search_input.textChanged.connect(self.reload_results)
                
                # Icône de recherche
                search_icon = QLabel("🔍")
                search_layout.addWidget(search_icon)
                search_layout.addWidget(self.search_input)
                v.addLayout(search_layout)

                # Indicateur de résultats
                self.results_label = QLabel("Chargement...")
                self.results_label.setStyleSheet("color: #666; font-size: 12px; margin: 5px;")
                v.addWidget(self.results_label)

                # Table des résultats
                self.table = QTableWidget()
                self.table.setColumnCount(5)
                self.table.setHorizontalHeaderLabels(["Type", "ID", "Nom", "Prénom", "QR code"])
                self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
                self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
                self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
                self.table.doubleClicked.connect(self.on_double_click)
                v.addWidget(self.table)

                # Buttons
                h = QHBoxLayout()
                self.validate_btn = QPushButton("Valider la sélection")
                self.cancel_btn = QPushButton("Annuler")
                h.addStretch()
                h.addWidget(self.validate_btn)
                h.addWidget(self.cancel_btn)
                v.addLayout(h)

                self.all_users = []  # Cache tous les utilisateurs
                self.filtered_users = []  # Utilisateurs filtrés

                # Connexions
                self.cancel_btn.clicked.connect(self.reject)
                self.validate_btn.clicked.connect(self.on_validate)

                # Charger tous les utilisateurs au démarrage
                self.load_all_users()
                self.reload_results()

            def load_all_users(self):
                """Charge tous les utilisateurs une fois pour toute"""
                try:
                    conn = sqlite3.connect(DB_PATH)
                    conn.row_factory = sqlite3.Row
                    cur = conn.cursor()

                    query = """
                        SELECT 'éléve' as type, id_eleve as id, nom, prenom, statut_compte as statut, qr_code
                        FROM eleves
                        UNION ALL
                        SELECT 'utilisateur' as type, id_utilisateur as id, nom, prenom, statut_compte as statut, qr_code
                        FROM utilisateurs
                        UNION ALL
                        SELECT 'admin' as type, id_admin as id, nom, prenom, statut_compte as statut, qr_code
                        FROM admins
                        ORDER BY type, nom, prenom
                    """
                    cur.execute(query)
                    rows = cur.fetchall()
                    conn.close()

                    self.all_users = []
                    for r in rows:
                        rr = dict(r)
                        self.all_users.append({
                            'type': rr.get('type'),
                            'id': rr.get('id'),
                            'nom': rr.get('nom'),
                            'prenom': rr.get('prenom'),
                            'statut': rr.get('statut'),
                            'qr_code': rr.get('qr_code') or ""
                        })
                except Exception as e:
                    logger.error("Erreur chargement utilisateurs BDD:", e)
                    self.all_users = []

            def reload_results(self):
                """Filtre les résultats en mémoire (plus rapide)"""
                search_term = self.search_input.text().strip().lower()
                
                if not search_term:
                    self.filtered_users = self.all_users
                else:
                    self.filtered_users = [
                        user for user in self.all_users
                        if (search_term in user['nom'].lower() or 
                            search_term in user['prenom'].lower() or
                            search_term in user['type'].lower())
                    ]

                # Mettre à jour le tableau
                self.table.setRowCount(len(self.filtered_users))
                for row, user in enumerate(self.filtered_users):
                    self.table.setItem(row, 0, QTableWidgetItem(str(user.get('type', ''))))
                    self.table.setItem(row, 1, QTableWidgetItem(str(user.get('id', ''))))
                    self.table.setItem(row, 2, QTableWidgetItem(str(user.get('nom', ''))))
                    self.table.setItem(row, 3, QTableWidgetItem(str(user.get('prenom', ''))))
                    self.table.setItem(row, 4, QTableWidgetItem(str(user.get('qr_code', ''))))

                # Mettre à jour le label de résultats
                count = len(self.filtered_users)
                total = len(self.all_users)
                if search_term:
                    self.results_label.setText(f"{count} résultat(s) trouvé(s) sur {total} (recherche : '{search_term}')")
                else:
                    self.results_label.setText(f"{total} utilisateur(s) au total")

                # Sélectionner la première ligne si des résultats existent
                if count > 0:
                    self.table.selectRow(0)

            def on_double_click(self, index):
                """Permet de double-cliquer pour sélectionner"""
                self.on_validate()

            def on_validate(self):
                row = self.table.currentRow()
                if row < 0:
                    QMessageBox.warning(self, "Sélection", "Sélectionnez d'abord une ligne dans le tableau.")
                    return
                
                user = self.filtered_users[row]
                qr_val = user.get('qr_code', '').strip()
                
                if not qr_val:
                    QMessageBox.warning(self, "QR manquant", "L'utilisateur sélectionné n'a pas de QR code enregistré.")
                    return
                
                # Stocker le résultat et accepter
                self.selected_qr = qr_val
                self.selected_user_info = user  # Stocker aussi les infos utilisateur
                self.accept()

        # Exécuter la recherche (modal)
        search_dlg = SearchUserDialog(self)
        if search_dlg.exec() == QDialog.DialogCode.Accepted:
            # récupérer qr et accepter le CameraDialog (comportement identique à scan réussi)
            try:
                self.qr_data = getattr(search_dlg, "selected_qr", None)
                if self.qr_data:
                    self.accept()
                else:
                    QMessageBox.warning(self, "Aucun QR", "Aucun QR n'a été sélectionné.")
            except Exception as e:
                QMessageBox.warning(self, "Erreur", f"Impossible de récupérer le QR sélectionné: {e}")
        else:
            # si l'utilisateur annule la recherche, on peut relancer la caméra automatiquement
            try:
                self.start_camera()
            except Exception:
                pass
    
    def closeEvent(self, event):
        """Nettoyage à la fermeture du dialogue"""
        try:
            if self.cap and self.cap.isOpened():
                self.cap.release()
        except Exception:
            pass
        try:
            if self.timer.isActive():
                self.timer.stop()
        except Exception:
            pass
        event.accept()
