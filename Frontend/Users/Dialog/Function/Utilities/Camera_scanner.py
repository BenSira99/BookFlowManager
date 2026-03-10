# Camera_scanner.py
"""Dialogue de scanner QR code pour les livres"""

import sys
import os
import sqlite3
from pathlib import Path

# PySide6 imports spécifiques
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap

# OpenCV and QR code detection
import cv2
import numpy as np
from pyzbar.pyzbar import decode

# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

# Import des dialogues
from Frontend.Users.Dialog.Reservation import ReservationDialog
from Frontend.Users.Dialog.Function.Utilities.SaisieManuelleDialog import SaisieManuelleDialog


DB_PATH = get_database_path()

import platform
import time

class CameraScannerDialog(QDialog):
    qr_detected = Signal(str)  # Signal émis quand un QR code est détecté
    
    def __init__(self, parent=None, user="", nom="", prenom=""):
        super().__init__(parent)
        self.parent = parent
        self.user = user
        self.nom = nom
        self.prenom = prenom
        self.camera = None
        self.camera_backend = None
        self.camera_index = None
        self.setup_ui()
        self.apply_styles()
        self.start_camera()
        
    def setup_ui(self):
        self.setWindowTitle("Scanner QR Code du Livre")
        self.setFixedSize(800, 600)
        
        layout = QVBoxLayout()
        
        # Titre
        title = QLabel("SCANNER LE QR CODE DU LIVRE")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1A365D; margin: 15px;")
        layout.addWidget(title)
        
        # Affichage de la caméra
        self.camera_label = QLabel()
        self.camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_label.setStyleSheet("border: 2px solid #2C5282; background-color: black;")
        self.camera_label.setMinimumSize(640, 480)
        layout.addWidget(self.camera_label)
        
        # Label d'état de la caméra
        self.status_label = QLabel("Initialisation de la caméra...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 12px; color: #666;")
        layout.addWidget(self.status_label)
        
        # Instructions
        instructions = QLabel("Placez le QR code du livre devant la caméra")
        instructions.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instructions.setStyleSheet("font-size: 14px; color: #4A5568; margin: 10px;")
        layout.addWidget(instructions)
        
        # Boutons
        button_layout = QHBoxLayout()
        self.btn_annuler = QPushButton("Annuler")
        self.btn_manuel = QPushButton("Saisie manuelle")
        
        button_layout.addWidget(self.btn_annuler)
        button_layout.addWidget(self.btn_manuel)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
        # Timer pour la mise à jour de la caméra
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        
        # Connexions
        self.btn_annuler.clicked.connect(self.close_camera_and_reject)
        self.btn_manuel.clicked.connect(self.open_manuel_dialog)
        self.qr_detected.connect(self.on_qr_detected)
        
    def apply_styles(self):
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
                min-height: 30px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
        """)
    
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
        if not self.camera or not self.camera.isOpened():
            return False
            
        # Configurations à essayer (codec, largeur, hauteur)
        # Pour la détection QR, on privilégie une bonne qualité
        configs_to_try = [
            # Logitech C270 optimal
            (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),
            # Bonne résolution pour QR codes
            (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),
            # Codec par défaut
            (-1, 640, 480),
            # Basse résolution si nécessaire
            (-1, 320, 240),
        ]
        
        for codec, width, height in configs_to_try:
            try:
                if codec != -1:
                    self.camera.set(cv2.CAP_PROP_FOURCC, codec)
                
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                
                # Vérifier si la configuration fonctionne
                for attempt in range(3):
                    ret, frame = self.camera.read()
                    if ret and frame is not None:
                        actual_width = int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH))
                        actual_height = int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        
                        backend_name = "DSHOW" if self.camera_backend == cv2.CAP_DSHOW else "MSMF" if self.camera_backend == cv2.CAP_MSMF else "AUTRE"
                        self.status_label.setText(f"Caméra active: {actual_width}x{actual_height} ({backend_name})")
                        logger.info(f"Caméra configurée: index={self.camera_index}, backend={backend_name}, résolution={actual_width}x{actual_height}")
                        return True
                    time.sleep(0.05)
                    
            except Exception as e:
                logger.warning(f"Configuration échouée: {e}")
                continue
                
        # Dernière tentative sans configuration
        ret, frame = self.camera.read()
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
                        self.camera = cv2.VideoCapture(index, backend)
                        
                        if self.camera.isOpened():
                            # Pause pour l'initialisation
                            time.sleep(0.1)
                            
                            # Vérifier si on peut lire une frame
                            ret, frame = self.camera.read()
                            if ret and frame is not None:
                                self.camera_backend = backend
                                self.camera_index = index
                                
                                if self.configure_camera():
                                    self.timer.start(30)
                                    return True
                            
                            self.camera.release()
                            
                    except Exception as e:
                        logger.warning(f"Erreur caméra index {index}: {e}")
                        if self.camera:
                            self.camera.release()
                        continue
            
            # Si aucune caméra n'est trouvée
            self.status_label.setText("Aucune caméra détectée")
            self.camera_label.setText("Caméra non disponible\nUtilisez 'Saisie manuelle'")
            self.camera_label.setStyleSheet("border: 2px solid #2C5282; background-color: black; color: white; font-size: 14px;")
            logger.warning("Aucune caméra fonctionnelle trouvée")
            return False
            
        except Exception as e:
            logger.error(f"Erreur initialisation caméra: {e}")
            QMessageBox.warning(self, "Erreur", f"Erreur d'accès à la caméra: {str(e)}")
            return False
            
    def update_frame(self):
        """Met à jour l'affichage de la caméra et détecte les QR codes"""
        if self.camera and self.camera.isOpened():
            try:
                ret, frame = self.camera.read()
                if ret:
                    frame = cv2.flip(frame, 1)
                    
                    # Détection des QR codes
                    decoded_objects = decode(frame)
                    
                    for obj in decoded_objects:
                        qr_data = obj.data.decode('utf-8')
                        # Dessiner un rectangle autour du QR code
                        points = obj.polygon
                        if len(points) > 4:
                            hull = cv2.convexHull(np.array([point for point in points], dtype=np.float32))
                            hull = list(map(tuple, np.squeeze(hull)))
                        else:
                            hull = points
                        
                        # Dessiner le contour
                        n = len(hull)
                        for j in range(0, n):
                            cv2.line(frame, hull[j], hull[(j+1) % n], (0, 255, 0), 3)
                        
                        # Émettre le signal avec les données du QR code
                        self.qr_detected.emit(qr_data)
                    
                    # Convertir l'image OpenCV en QImage
                    rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_image.shape
                    bytes_per_line = ch * w
                    qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                    
                    # Redimensionner et afficher
                    pixmap = QPixmap.fromImage(qt_image)
                    self.camera_label.setPixmap(pixmap.scaled(640, 480, Qt.AspectRatioMode.KeepAspectRatio))
                else:
                    self.status_label.setText("Erreur de lecture de la caméra")
                    logger.warning("Échec lecture frame caméra")
                    
            except Exception as e:
                logger.error(f"Erreur update_frame: {e}")
                self.status_label.setText("Erreur caméra")
                
    def on_qr_detected(self, qr_data):
        """Traite les données du QR code détecté"""
        self.timer.stop()
        if self.camera:
            self.camera.release()
            logger.info("Caméra libérée après détection QR")
            
        # Vérifier si le livre existe dans la base
        livre_info = self.verifier_livre(qr_data)
        if livre_info:
            self.verifier_disponibilite(livre_info)
        else:
            QMessageBox.warning(self, "Livre non trouvé", "Le QR code scanné ne correspond à aucun livre.")
            self.start_camera()
            
    def verifier_livre(self, qr_data):
        """Vérifie si le livre existe dans la base de données"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id_ressource, titre, auteur, type_ressource, statut_general, localisation
                FROM ressources 
                WHERE qr_code = ? AND desherbage IS NULL
            """, (qr_data,))
            
            result = cursor.fetchone()
            conn.close()
            
            if result:
                columns = ['id_ressource', 'titre', 'auteur', 'type_ressource', 'statut_general', "localisation"]
                return dict(zip(columns, result))
            return None
            
        except Exception as e:
            logger.error(f"Erreur vérification livre: {e}")
            return None
            
    def verifier_disponibilite(self, livre_info):
        """Vérifie si le livre est disponible"""
        if livre_info['statut_general'] in ['emprunté', 'reservé']:
            # Vérifier qui a emprunté/réservé le livre
            emprunteur = self.get_emprunteur_info(livre_info['id_ressource'])
            if emprunteur:
                QMessageBox.information(self, "Livre indisponible", 
                                      f"Ce livre est actuellement {livre_info['statut_general']} par {emprunteur}.")
            else:
                QMessageBox.information(self, "Livre indisponible", 
                                      f"Ce livre est actuellement {livre_info['statut_general']}.")
            self.start_camera()
        else:
            # Livre disponible, ouvrir le dialogue de réservation
            self.open_reservation_dialog(livre_info)
            
    def get_emprunteur_info(self, ressource_id):
        """Récupère les informations de l'emprunteur/reservateur"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Vérifier les emprunts
            cursor.execute("""
                SELECT u.nom, u.prenom, u.type_utilisateur
                FROM emprunts e
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                WHERE e.ressource_id = ? AND e.statut = 'actif'
                UNION
                SELECT el.nom, el.prenom, 'eleve' as type_utilisateur
                FROM emprunts e
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                WHERE e.ressource_id = ? AND e.statut = 'actif'
                UNION
                SELECT a.nom, a.prenom, 'admin' as type_utilisateur
                FROM emprunts e
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.ressource_id = ? AND e.statut = 'actif'
            """, (ressource_id, ressource_id, ressource_id))
            
            result = cursor.fetchone()
            conn.close()
            
            if result:
                return f"{result[1]} {result[0]} ({result[2]})"
            return None
            
        except Exception as e:
            logger.error(f"Erreur récupération emprunteur: {e}")
            return None
            
    def open_reservation_dialog(self, livre_info):
        """Ouvre le dialogue de réservation"""
        dialog = ReservationDialog(livre_info, self.parent, self.nom, self.prenom, self.user)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()  # Fermer le scanner si réservation réussie
        else:
            self.start_camera()  # Redémarrer la caméra
            
    def open_manuel_dialog(self):
        """Ouvre le dialogue de saisie manuelle"""
        self.timer.stop()
        if self.camera:
            self.camera.release()
            logger.info("Caméra libérée pour saisie manuelle")
            
        dialog = SaisieManuelleDialog(self.parent, self.user, self.nom, self.prenom)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.accept()
        else:
            self.start_camera()  # Redémarrer la caméra après saisie manuelle
            
    def close_camera_and_reject(self):
        """Ferme la caméra et rejette le dialogue"""
        self.timer.stop()
        if self.camera:
            self.camera.release()
            logger.info("Caméra libérée (rejet)")
        self.reject()
        
    def closeEvent(self, event):
        """Gère la fermeture de la fenêtre"""
        self.close_camera_and_reject()
        event.accept()
