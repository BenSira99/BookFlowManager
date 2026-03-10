# CatalogueQRDialog.py
"""Dialogue pour afficher le catalogue de la bibliothèque sous forme de QR codes paginés"""

import sys
import os
import json
import sqlite3
import socket
import threading
from io import BytesIO
from datetime import datetime

# Ajouter le chemin racine pour les imports
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# PySide6 imports
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# External libraries
import qrcode
from PIL import Image

# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()

# Taille maximale du JSON par page (en caractères)
MAX_JSON_SIZE = 1500

class CatalogueQRDialog(QDialog):
    """Dialogue affichant le catalogue sous forme de QR codes paginés"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Catalogue - Codes QR & Transfert")
        self.setMinimumSize(700, 900)
        self.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
            QLabel {
                color: #1A365D;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
                min-height: 35px;
                padding: 5px 15px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:disabled {
                background-color: #A0AEC0;
            }
            QPushButton#transfer_btn {
                background-color: #38A169;
            }
            QPushButton#transfer_btn:hover {
                background-color: #2F855A;
            }
            QPushButton#transfer_btn:checked {
                background-color: #C53030;
            }
            QPushButton#transfer_btn:checked:hover {
                background-color: #9B2C2C;
            }
        """)
        
        # Variables de pagination
        self.current_page = 0
        self.pages_data = []
        self.qr_images = []
        
        # Charger les données du catalogue
        self.load_catalogue_data()
        
        # Créer l'interface
        self.setup_ui()
        
        # Afficher la première page
        self.display_page(0)
    
    def load_catalogue_data(self):
        """Charge les données du catalogue depuis la base de données"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête pour obtenir le catalogue avec le nombre total et disponible
            cursor.execute("""
                SELECT 
                    titre,
                    auteur,
                    type_ressource AS type,
                    genre,
                    COALESCE(SUM(CASE WHEN statut_general = 'disponible' THEN 1 ELSE 0 END), 0) AS disponible
                FROM ressources
                WHERE desherbage IS NULL
                GROUP BY titre, auteur, type_ressource, genre
                ORDER BY titre ASC
            """)
            
            rows = cursor.fetchall()
            conn.close()
            
            # Convertir en liste de dictionnaires
            catalogue = []
            for row in rows:
                catalogue.append({
                    "titre": row[0] or "",
                    "auteur": row[1] or "",
                    "type": row[2] or "",
                    "genre": row[3] or "",
                    "disponible": row[4] or 0
                })
            
            # Paginer les données pour les QR codes
            self.paginate_catalogue(catalogue)
            
            logger.info(f"Catalogue chargé: {len(catalogue)} titres, {len(self.pages_data)} pages")
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement du catalogue: {e}")
            self.pages_data = []
            self.catalogue_full = {}
    
    def paginate_catalogue(self, catalogue):
        """Divise le catalogue en pages de moins de MAX_JSON_SIZE caractères"""
        self.pages_data = []
        current_page = []
        current_size = 0
        
        # Date de génération
        date_generation = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        for item in catalogue:
            # Calculer la taille de l'item en JSON avec les mêmes séparateurs
            item_json = json.dumps(item, ensure_ascii=False, separators=(',', ':'))
            item_size = len(item_json) + 1  # +1 pour la virgule
            
            # Si ajouter cet item dépasse la limite, créer une nouvelle page
            if current_size + item_size > MAX_JSON_SIZE - 150 and current_page:  # -150 pour les métadonnées
                # Sauvegarder la page actuelle
                page_data = {
                    "page": len(self.pages_data) + 1,
                    "date": date_generation,
                    "items": current_page
                }
                self.pages_data.append(page_data)
                current_page = []
                current_size = 0
            
            current_page.append(item)
            current_size += item_size
        
        # Ajouter la dernière page si elle contient des données
        if current_page:
            page_data = {
                "page": len(self.pages_data) + 1,
                "date": date_generation,
                "items": current_page
            }
            self.pages_data.append(page_data)
        
        # Ajouter le nombre total de pages à chaque page
        total_pages = len(self.pages_data)
        for page in self.pages_data:
            page["total_pages"] = total_pages
        
        # Générer les QR codes pour chaque page
        self.generate_qr_codes()
    
    def generate_qr_codes(self):
        """Génère les QR codes pour toutes les pages"""
        self.qr_images = []
        
        for page_data in self.pages_data:
            # Convertir en JSON
            json_data = json.dumps(page_data, ensure_ascii=False, separators=(',', ':'))
            
            # Créer le QR code
            qr = qrcode.QRCode(
                version=None,  # Auto-déterminer la version
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=2,
            )
            qr.add_data(json_data)
            qr.make(fit=True)
            
            # Créer l'image
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Convertir en QPixmap
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)
            
            pixmap = QPixmap()
            pixmap.loadFromData(buffer.getvalue())
            
            self.qr_images.append(pixmap)
    
    def setup_ui(self):
        """Configure l'interface utilisateur"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Créer le scroll area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #F7FAFC;
            }
            QScrollBar:vertical {
                width: 12px;
                background: #F7FAFC;
            }
            QScrollBar::handle:vertical {
                background: #CBD5E0;
                border-radius: 6px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #A0AEC0;
            }
        """)
        
        # Widget conteneur pour le contenu
        content_widget = QWidget()
        content_widget.setObjectName("scroll_content")
        content_widget.setStyleSheet("#scroll_content { background-color: #F7FAFC; }")
        layout = QVBoxLayout(content_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Titre
        title = QLabel("Catalogue de la Bibliothèque")
        title.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
            color: #1A365D;
        """)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # Sous-titre avec info de pagination
        self.info_label = QLabel()
        self.info_label.setStyleSheet("font-size: 14px; color: #4A5568;")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.info_label)
        
        # Conteneur pour le QR code
        qr_frame = QFrame()
        qr_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 2px solid #E2E8F0;
                border-radius: 10px;
            }
        """)
        qr_layout = QVBoxLayout(qr_frame)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Label pour afficher le QR code
        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setMinimumSize(400, 400)
        qr_layout.addWidget(self.qr_label)
        
        layout.addWidget(qr_frame)
        
        # Label d'instruction
        instruction = QLabel("Scannez ce code QR pour obtenir le catalogue (format JSON)")
        instruction.setStyleSheet("font-size: 12px; color: #718096; font-style: italic;")
        instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(instruction)
        
        # Boutons de navigation
        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(10)
        
        self.prev_btn = QPushButton("< Précédent")
        self.prev_btn.clicked.connect(self.previous_page)
        nav_layout.addWidget(self.prev_btn)
        
        nav_layout.addStretch()
        
        # Indicateur de page
        self.page_label = QLabel()
        self.page_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        nav_layout.addWidget(self.page_label)
        
        nav_layout.addStretch()
        
        self.next_btn = QPushButton("Suivant >")
        self.next_btn.clicked.connect(self.next_page)
        nav_layout.addWidget(self.next_btn)
        
        layout.addLayout(nav_layout)
        
        # Bouton fermer
        close_btn = QPushButton("Fermer")
        close_btn.clicked.connect(self.close_dialog)
        layout.addWidget(close_btn)
        
        # Ajouter le widget au scroll area
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area)
    
    def display_page(self, page_index):
        """Affiche une page spécifique"""
        if not self.pages_data:
            self.qr_label.setText("Aucune donnée dans le catalogue")
            self.info_label.setText("Le catalogue est vide")
            self.page_label.setText("0 / 0")
            self.prev_btn.setEnabled(False)
            self.next_btn.setEnabled(False)
            return
        
        # S'assurer que l'index est valide
        page_index = max(0, min(page_index, len(self.pages_data) - 1))
        self.current_page = page_index
        
        # Afficher le QR code
        if page_index < len(self.qr_images):
            pixmap = self.qr_images[page_index]
            scaled_pixmap = pixmap.scaled(
                380, 380,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.qr_label.setPixmap(scaled_pixmap)
        
        # Mettre à jour les labels
        page_data = self.pages_data[page_index]
        total_pages = len(self.pages_data)
        items_count = len(page_data.get("items", []))
        
        self.page_label.setText(f"Page {page_index + 1} / {total_pages}")
        self.info_label.setText(f"{items_count} titre(s) sur cette page - Scannez tous les codes pour le catalogue complet")
        
        # Mettre à jour l'état des boutons
        self.prev_btn.setEnabled(page_index > 0)
        self.next_btn.setEnabled(page_index < total_pages - 1)
    
    def previous_page(self):
        """Affiche la page précédente"""
        if self.current_page > 0:
            self.display_page(self.current_page - 1)
    
    def next_page(self):
        """Affiche la page suivante"""
        if self.current_page < len(self.pages_data) - 1:
            self.display_page(self.current_page + 1)
   
    def close_dialog(self):
        """Ferme le dialogue"""
        self.accept()
    
    def closeEvent(self, event):
        """Gère l'événement de fermeture de la fenêtre"""
        event.accept()
