# UserDetailsDialog.py
"""Dialogue affichant tous les détails d'un utilisateur avec photo et QR code"""

import sys
import os
import sqlite3
import json
import io
from datetime import datetime
from pathlib import Path

# Ajouter le chemin racine pour les imports
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# PySide6 imports
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# External libraries
import qrcode
from PIL import Image

# Logger et paths
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()


class UserDetailsDialog(QDialog):
    """Dialogue affichant toutes les informations d'un utilisateur"""
    
    def __init__(self, user_type: str, nom: str, prenom: str, extra_filter: str = None, parent=None):
        """
        Args:
            user_type: 'eleve', 'personnel', 'enseignant', ou 'admin'
            nom: Nom de l'utilisateur
            prenom: Prénom de l'utilisateur
            extra_filter: Filtre supplémentaire (ex: classe pour élève)
            parent: Widget parent
        """
        super().__init__(parent)
        self.user_type = user_type
        self.nom = nom
        self.prenom = prenom
        self.extra_filter = extra_filter
        self.user_data = {}
        
        self.setWindowTitle(f"Détails - {str(nom).capitalize()} {str(prenom).capitalize()}")
        self.setMinimumSize(750, 800)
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
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                color: #2C5282;
                border: 2px solid #CBD5E0;
                border-radius: 8px;
                margin-top: 15px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
        """)
        
        # Charger les données utilisateur
        self.load_user_data()
        
        # Créer l'interface
        self.setup_ui()
    
    def load_user_data(self):
        """Charge les données complètes de l'utilisateur depuis la base"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            if self.user_type == 'eleve':
                cursor.execute("""
                    SELECT e.*, c.nom_classe, c.numero_classe
                    FROM eleves e
                    LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                    WHERE e.nom = ? AND e.prenom = ?
                    LIMIT 1
                """, (self.nom, self.prenom))
            elif self.user_type in ('personnel', 'enseignant'):
                cursor.execute("""
                    SELECT u.*, d.role_administrative
                    FROM utilisateurs u
                    LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel
                    WHERE u.nom = ? AND u.prenom = ? AND u.type_utilisateur = ?
                    LIMIT 1
                """, (self.nom, self.prenom, self.user_type))
            elif self.user_type == 'admin':
                cursor.execute("""
                    SELECT *
                    FROM admins
                    WHERE nom = ? AND prenom = ?
                    LIMIT 1
                """, (self.nom, self.prenom))
            
            row = cursor.fetchone()
            if row:
                columns = [desc[0] for desc in cursor.description]
                self.user_data = dict(zip(columns, row))
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement données utilisateur: {e}")
            self.user_data = {}
    
    def setup_ui(self):
        """Configure l'interface utilisateur"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Scroll Area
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
        """)
        
        # Widget conteneur
        content_widget = QWidget()
        content_widget.setObjectName("content_widget")
        content_widget.setStyleSheet("#content_widget { background-color: #F7FAFC; }")
        layout = QVBoxLayout(content_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # === EN-TÊTE AVEC PHOTO ET QR CODE ===
        header_layout = QHBoxLayout()
        header_layout.setSpacing(30)
        
        # Photo de profil
        photo_frame = QFrame()
        photo_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 3px solid #2C5282;
                border-radius: 10px;
            }
        """)
        photo_frame.setFixedSize(180, 200)
        photo_layout = QVBoxLayout(photo_frame)
        photo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.photo_label = QLabel()
        self.photo_label.setFixedSize(150, 150)
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label.setStyleSheet("border: none; background-color: #EDF2F7; border-radius: 5px;")
        self.load_photo()
        photo_layout.addWidget(self.photo_label)
        
        photo_title = QLabel("Photo")
        photo_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo_title.setStyleSheet("font-size: 12px; color: #718096; border: none;")
        photo_layout.addWidget(photo_title)
        
        header_layout.addWidget(photo_frame)
        
        # Infos principales
        info_frame = QFrame()
        info_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 2px solid #E2E8F0;
                border-radius: 10px;
            }
        """)
        info_layout = QVBoxLayout(info_frame)
        info_layout.setContentsMargins(15, 15, 15, 15)
        
        # Nom complet
        name_label = QLabel(f"{str(self.nom).capitalize()} {str(self.prenom).capitalize()}")
        name_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #1A365D; border: none;")
        info_layout.addWidget(name_label)
        
        # Type utilisateur
        type_labels = {
            'eleve': 'Élève',
            'personnel': 'Personnel',
            'enseignant': 'Enseignant',
            'admin': 'Administrateur'
        }
        type_label = QLabel(f"Type: {type_labels.get(self.user_type, self.user_type)}")
        type_label.setStyleSheet("font-size: 14px; color: #4A5568; border: none;")
        info_layout.addWidget(type_label)
        
        # Statut
        statut = self.user_data.get('statut_compte', 'N/A')
        statut_color = "#38A169" if statut == 'actif' else "#E53E3E"
        statut_label = QLabel(f"Statut: <span style='color: {statut_color}; font-weight: bold;'>{statut.upper()}</span>")
        statut_label.setStyleSheet("font-size: 14px; border: none;")
        info_layout.addWidget(statut_label)
        

        # Date expiration
        date_exp_raw = self.user_data.get('date_expiration')
        date_exp = self.format_date(date_exp_raw)
        
        exp_label = QLabel(f"Expiration: {date_exp}")
        exp_label.setStyleSheet("font-size: 13px; color: #718096; border: none;")
        info_layout.addWidget(exp_label)
        
        info_layout.addStretch()
        header_layout.addWidget(info_frame, 1)
        
        # QR Code
        qr_frame = QFrame()
        qr_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 3px solid #38A169;
                border-radius: 10px;
            }
        """)
        qr_frame.setFixedSize(180, 200)
        qr_layout = QVBoxLayout(qr_frame)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.qr_label = QLabel()
        self.qr_label.setFixedSize(150, 150)
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setStyleSheet("border: none;")
        self.generate_qr_code()
        qr_layout.addWidget(self.qr_label)
        
        qr_title = QLabel("QR Code")
        qr_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_title.setStyleSheet("font-size: 12px; color: #718096; border: none;")
        qr_layout.addWidget(qr_title)
        
        header_layout.addWidget(qr_frame)
        layout.addLayout(header_layout)
        
        # === INFORMATIONS PERSONNELLES ===
        personal_group = QGroupBox("Informations personnelles")
        personal_layout = QGridLayout(personal_group)
        personal_layout.setSpacing(10)
        
        row = 0
        personal_fields = self.get_personal_fields()
        for label, value in personal_fields:
            lbl = QLabel(f"{label}:")
            lbl.setStyleSheet("font-weight: bold; color: #4A5568;")
            val = QLabel(str(value) if value else "N/A")
            val.setStyleSheet("color: #1A365D;")
            val.setWordWrap(True)
            personal_layout.addWidget(lbl, row, 0)
            personal_layout.addWidget(val, row, 1)
            row += 1
        
        layout.addWidget(personal_group)
        
        # === INFORMATIONS CONTACT ===
        contact_group = QGroupBox("Contact")
        contact_layout = QGridLayout(contact_group)
        contact_layout.setSpacing(10)
        
        row = 0
        contact_fields = self.get_contact_fields()
        for label, value in contact_fields:
            lbl = QLabel(f"{label}:")
            lbl.setStyleSheet("font-weight: bold; color: #4A5568;")
            val = QLabel(str(value) if value else "N/A")
            val.setStyleSheet("color: #1A365D;")
            contact_layout.addWidget(lbl, row, 0)
            contact_layout.addWidget(val, row, 1)
            row += 1
        
        layout.addWidget(contact_group)
        
        # === INFORMATIONS COMPLÉMENTAIRES ===
        if self.user_type == 'eleve':
            parent_group = QGroupBox("Informations parent/tuteur")
            parent_layout = QGridLayout(parent_group)
            parent_layout.setSpacing(10)
            
            parent_fields = [
                ("Nom parent", self.user_data.get('nom_parent')),
                ("Prénom parent", self.user_data.get('prenom_parent')),
                ("Téléphone parent", self.user_data.get('numero_telephone_parent')),
                ("Téléphone 2", self.user_data.get('numero_telephone_parent_second')),
            ]
            
            for row, (label, value) in enumerate(parent_fields):
                lbl = QLabel(f"{label}:")
                lbl.setStyleSheet("font-weight: bold; color: #4A5568;")
                val = QLabel(str(value) if value else "N/A")
                val.setStyleSheet("color: #1A365D;")
                parent_layout.addWidget(lbl, row, 0)
                parent_layout.addWidget(val, row, 1)
            
            layout.addWidget(parent_group)
        
        # === INFORMATIONS INSCRIPTION ===
        inscription_group = QGroupBox("Inscription")
        inscription_layout = QGridLayout(inscription_group)
        inscription_layout.setSpacing(10)
        
        inscription_fields = [
            ("Date inscription", self.format_date(self.user_data.get('date_inscription'))),
            ("Date expiration", self.format_date(self.user_data.get('date_expiration'))),
            ("Inscrit sur", self.user_data.get('inscrit_sur')),
            ("Traité par", self.user_data.get('traitee_par')),
            ("QR Code", self.user_data.get('qr_code')),
        ]
        
        for row, (label, value) in enumerate(inscription_fields):
            lbl = QLabel(f"{label}:")
            lbl.setStyleSheet("font-weight: bold; color: #4A5568;")
            val = QLabel(str(value) if value else "N/A")
            val.setStyleSheet("color: #1A365D;")
            val.setWordWrap(True)
            inscription_layout.addWidget(lbl, row, 0)
            inscription_layout.addWidget(val, row, 1)
        
        layout.addWidget(inscription_group)
        
        # === BOUTONS ===
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        
        close_btn = QPushButton("Fermer")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #718096;
            }
            QPushButton:hover {
                background-color: #4A5568;
            }
        """)
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        
        layout.addLayout(btn_layout)
        
        # Finir la configuration
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area)
    
    def get_personal_fields(self):
        """Retourne les champs personnels selon le type d'utilisateur"""
        fields = [
            ("Nom", self.user_data.get('nom')),
            ("Prénom", self.user_data.get('prenom')),
            ("Sexe", self.user_data.get('sexe')),
        ]
        
        if self.user_type == 'eleve':
            classe = ""
            if self.user_data.get('nom_classe') and self.user_data.get('numero_classe'):
                classe = f"{self.user_data.get('nom_classe')} {self.user_data.get('numero_classe')}"
            fields.append(("Classe", classe))
        elif self.user_type in ('personnel', 'enseignant'):
            fields.append(("Rôle", self.user_data.get('role_administrative')))
            fields.append(("Type", self.user_data.get('type_utilisateur')))
        elif self.user_type == 'admin':
            fields.append(("Email", self.user_data.get('email')))
            fields.append(("N° CNI", self.user_data.get('num_cni')))
            fields.append(("N° NNI", self.user_data.get('num_nni')))
        
        return fields
    
    def get_contact_fields(self):
        """Retourne les champs de contact selon le type d'utilisateur"""
        fields = [
            ("Téléphone", self.user_data.get('numero_telephone')),
            ("Téléphone 2", self.user_data.get('numero_telephone_second')),
        ]
        
        if self.user_type in ('personnel', 'enseignant'):
            fields.extend([
                ("Proche urgence", self.user_data.get('nom_proche_urgence')),
                ("Tél. proche", self.user_data.get('numero_telephone_proche')),
                ("Tél. proche 2", self.user_data.get('numero_telephone_proche_second')),
            ])
        elif self.user_type == 'admin':
            fields.extend([
                ("Email", self.user_data.get('email')),
                ("Email 2", self.user_data.get('email_second')),
            ])
        
        return fields
    
    def format_date(self, date_raw):
        """Formate une date en JJ/MM/AAAA"""
        if not date_raw:
            return "N/A"
            
        date_str = str(date_raw)
        if date_str.lower() == 'none' or date_str == 'N/A':
            return "N/A"
            
        try:
            # Gestion format "YYYY-MM-DD HH:MM:SS" ou "YYYY-MM-DD"
            clean_date = date_str.split(" ")[0]
            dt = datetime.strptime(clean_date, "%Y-%m-%d")
            return dt.strftime("%d/%m/%Y")
        except ValueError:
            return date_str
        except Exception as e:
            logger.warning(f"Erreur formatage date: {e}")
            return date_str

    def load_photo(self):
        """Charge la photo de profil de l'utilisateur"""
        photo_path = self.user_data.get('photo_profil')
        
        if photo_path and os.path.exists(photo_path):
            pixmap = QPixmap(photo_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    140, 140,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self.photo_label.setPixmap(scaled)
                return
        
        # Photo par défaut
        self.photo_label.setText("👤")
        self.photo_label.setStyleSheet("""
            border: none;
            background-color: #EDF2F7;
            border-radius: 5px;
            font-size: 60px;
        """)
    
    def generate_qr_code(self):
        """Génère et affiche le QR code de l'utilisateur"""
        qr_data = self.user_data.get('qr_code')
        
        if not qr_data:
            self.qr_label.setText("Pas de\nQR Code")
            self.qr_label.setStyleSheet("font-size: 12px; color: #718096; border: none;")
            return
        
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=8,
                border=2,
            )
            qr.add_data(qr_data)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            img_resized = img.resize((140, 140), Image.Resampling.LANCZOS)
            
            buffer = io.BytesIO()
            img_resized.save(buffer, format="PNG")
            
            pixmap = QPixmap()
            pixmap.loadFromData(buffer.getvalue())
            self.qr_label.setPixmap(pixmap)
            
        except Exception as e:
            logger.error(f"Erreur génération QR code: {e}")
            self.qr_label.setText("Erreur QR")
