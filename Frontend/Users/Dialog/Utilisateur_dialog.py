# Utilisateur_dialog.py
"""Dialogue principal de gestion des utilisateurs"""

import sys
import os
import re
import shutil
import json
import sqlite3
import tempfile
from datetime import datetime, date
from pathlib import Path
# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
# Import du logger
from Backend.Utils.logger import logger

# Document libraries
# Document libraries
# from docx import Document (Remanié pour utiliser reportlab)
# from docx.shared import Inches, Pt
# from docx.enum.text import WD_ALIGN_PARAGRAPH

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# External libraries
import qrcode
import cv2

from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()

class UtilisateurDialog(QDialog):
    def __init__(self, parent=None, data=None, user=""):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("Gestion des Utilisateurs")
        self.setMinimumWidth(1024)
        self.setMinimumHeight(700)
        self.showMaximized()
        # Variables pour stocker les images
        self.photo_path = ""
        self.qr_code_path = ""
        
        # Layout principal
        main_layout = QHBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        # === CADRE GAUCHE (250px) pour la photo ===
        left_frame = QFrame()
        left_frame.setFixedWidth(250)
        left_frame.setObjectName("photoFrame")
        left_layout = QVBoxLayout(left_frame)
        left_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        left_layout.setSpacing(10)
        
        # Label pour l'image de profil (ratio 2:3)
        self.photo_label = QLabel()
        self.photo_label.setStyleSheet("""
            QLabel {
                background-color: #F0F0F0;
                border: 2px dashed #C0C0C0;
                border-radius: 5px;
                min-height: 330px;
                min-width: 220px
            }
        """)
        self.photo_label.setFixedSize(220, 330)
        left_layout.addWidget(self.photo_label)
        
        # Bouton pour prendre une photo
        self.capture_btn = QPushButton("Prendre une photo")
        self.capture_btn.setEnabled(False)
        self.capture_btn.clicked.connect(self.capture_photo)
        left_layout.addWidget(self.capture_btn)
        
        # === CADRE DROIT (250px) pour le QR code ===
        right_frame = QFrame()
        right_frame.setFixedWidth(250)
        right_frame.setObjectName("qrFrame")
        right_layout = QVBoxLayout(right_frame)
        
        # Label pour le QR code
        self.qr_label = QLabel()
        self.qr_label.setFixedSize(230, 230)
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setStyleSheet("""
            QLabel {
                background-color: #F0F0F0;
                border: 2px dashed #C0C0C0;
                border-radius: 5px;
            }
        """)
        right_layout.addWidget(self.qr_label)
        
        # === CADRE CENTRAL (500px) pour le formulaire ===
        mid_frame = QFrame()
        mid_frame.setMinimumWidth(500)
        center_layout = QVBoxLayout(mid_frame)
        center_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        
        # Groupe de boutons pour sélectionner le type d'utilisateur
        self.type_group = QButtonGroup(self)
        self.eleve_btn = QPushButton("Élèves")
        self.eleve_btn.setCheckable(True)
        self.eleve_btn.setStyleSheet("""
            QPushButton {
                max-height: 19px;
                min-width: 50px;
                max-width: 70px;
                background-color : #ffffff;
                color: #000000;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #A0D9B0;
                color : #ffffff;
            }
            QPushButton:checked {
                background-color: #38A169;
                color: #ffffff;
            }
        """)
        self.eleve_btn.setMaximumWidth(70)
        self.personnel_btn = QPushButton("Personnel")
        self.personnel_btn.setCheckable(True)
        self.personnel_btn.setStyleSheet("""
            QPushButton {
                max-height: 19px;
                min-width: 50px;
                max-width: 70px;
                background-color : #ffffff;
                color: #000000;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #F6AD55;
                color : #ffffff;
            }
            QPushButton:checked {
                background-color: #DD6B20;
                color: #ffffff;
            }
        """)
        self.personnel_btn.setMaximumWidth(70)
        self.admin_btn = QPushButton("Admins")
        self.admin_btn.setCheckable(True)
        self.admin_btn.setStyleSheet("""
            QPushButton {
                max-height: 19px;
                background-color : #ffffff;
                min-width: 50px;
                max-width: 70px;
                color: #000000;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #FC8181;
                color : #ffffff;
            }
            QPushButton:checked {
                background-color: #E53E3E;
                color: #ffffff;
            }
        """)
        self.admin_btn.setMaximumWidth(70)
        self.type_group.addButton(self.eleve_btn, 0)
        self.type_group.addButton(self.personnel_btn, 1)
        self.type_group.addButton(self.admin_btn, 2)
        self.type_group.setExclusive(True)
        
        # Layout pour les boutons
        button_layout = QHBoxLayout()
        button_layout.addWidget(self.eleve_btn)
        button_layout.addWidget(self.personnel_btn)
        button_layout.addWidget(self.admin_btn)
        center_layout.addLayout(button_layout)
        
        # Stacked widget pour les différents formulaires
        self.stacked_widget = QStackedWidget()
        center_layout.addWidget(self.stacked_widget)
        
        # Créer les différents formulaires
        self.create_eleve_form()
        self.create_personnel_form()
        self.create_admin_form()
        
        # Boutons de validation
        btn_layout = QHBoxLayout()
        self.validate_btn = QPushButton("Valider")
        self.validate_btn.clicked.connect(self.validate_and_save)
        
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(self.validate_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self.cancel_btn)
        center_layout.addLayout(btn_layout)
        
        # Ajouter les cadres au layout principal
        main_layout.addWidget(left_frame)
        main_layout.addWidget(mid_frame)
        main_layout.addWidget(right_frame)
        
        # Connecter les signaux
        self.type_group.buttonClicked.connect(self.change_form)
        self.eleve_btn.click()
        
        # Appliquer le style
        self.apply_styles()
        
    def apply_styles(self):
        """Applique les styles CSS aux différents éléments"""
        self.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
                min-height: 25px;
                border: none;
            }
            QLineEdit, QDateEdit {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 10px;
                background-color: white;
                font-family: 'Roboto';
                font-size: 14px;
                min-height: 30px;
            }
            QLineEdit:focus, QDateEdit:focus {
                border: 1px solid #2C5282;
            }
            QComboBox {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 5px;
                background-color: white;
                font-family: 'Roboto';
                min-height: 30px;
                font-size: 16px;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 16px;
                font-weight: bold;
                min-height: 40px;
                padding: 5px 15px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
            QPushButton:checked {
                background-color: #1A365D;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #2C5282;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 15px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QScrollArea {
                background-color: #ffffff;
                border-radius: 5px;
                border: none;
            }
            QScrollBar:vertical {
                width: 12px;
            }
        """)
        
    def create_eleve_form(self):
        """Crée le formulaire pour les élèves"""
        num_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        alpha_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z ]*"))
        alnum_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9 ]*"))
        alphaall_validator = QRegularExpressionValidator(QRegularExpression(r"^[\p{L}\s'\-]+$"))
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        form_widget = QWidget()
        form_layout = QVBoxLayout(form_widget)

        # Informations personnelles
        perso_group = QGroupBox("Informations Personnelles")
        perso_layout = QVBoxLayout(perso_group)

        self.eleve_nom = QLineEdit()
        self.eleve_prenom = QLineEdit()
        self.eleve_nom.setValidator(alpha_validator)
        self.eleve_prenom.setValidator(alpha_validator)

        # Sexe
        sexe_layout = QHBoxLayout()
        sexe_layout.addWidget(QLabel("Sexe"))
        self.eleve_sexe = QComboBox()
        self.eleve_sexe.addItems(["masculin", "féminin"])
        self.eleve_sexe.setEditable(False)
        sexe_layout.addWidget(self.eleve_sexe)
        perso_layout.addLayout(sexe_layout)

        # Téléphones
        self.eleve_tel = QLineEdit()
        self.eleve_tel.setPlaceholderText("Numéro de téléphone principal")
        self.eleve_tel.setValidator(num_validator)
        self.eleve_tel_second = QLineEdit()
        self.eleve_tel_second.setPlaceholderText("Numéro de téléphone secondaire (optionnel)")
        self.eleve_tel_second.setValidator(num_validator)

        perso_layout.addWidget(QLabel("Nom"))
        perso_layout.addWidget(self.eleve_nom)
        perso_layout.addWidget(QLabel("Prénom"))
        perso_layout.addWidget(self.eleve_prenom)
        perso_layout.addWidget(QLabel("Téléphone"))
        perso_layout.addWidget(self.eleve_tel)
        perso_layout.addWidget(QLabel("Téléphone secondaire"))
        perso_layout.addWidget(self.eleve_tel_second)

        # Informations parentales
        parent_group = QGroupBox("Informations Parentales")
        parent_layout = QVBoxLayout(parent_group)

        self.parent_nom = QLineEdit()
        self.parent_nom.setValidator(alphaall_validator)
        self.parent_prenom = QLineEdit()
        self.parent_prenom.setValidator(alphaall_validator)
        self.parent_tel = QLineEdit()
        self.parent_tel.setValidator(num_validator)
        self.parent_tel_second = QLineEdit()
        self.parent_tel_second.setValidator(num_validator)
        self.parent_tel_second.setPlaceholderText("Numéro secondaire (optionnel)")

        parent_layout.addWidget(QLabel("Nom du parent"))
        parent_layout.addWidget(self.parent_nom)
        parent_layout.addWidget(QLabel("Prénom du parent"))
        parent_layout.addWidget(self.parent_prenom)
        parent_layout.addWidget(QLabel("Téléphone du parent"))
        parent_layout.addWidget(self.parent_tel)
        parent_layout.addWidget(QLabel("Téléphone secondaire"))
        parent_layout.addWidget(self.parent_tel_second)

        # Informations scolaires
        scolaire_group = QGroupBox("Informations Scolaires")
        scolaire_layout = QVBoxLayout(scolaire_group)
        # --- Combo pour le niveau principal (ex : Maternelle, CP, CE, ...) ---
        self.classe = QComboBox()
        main_levels = [
            "Maternelle", "CP", "CE", "CM",
            "6ème", "5ème", "4ème", "3ème",
            "2nde A2", "2nde C",
            "1ère A1", "1ère A2", "1ère C", "1ère D",
            "Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D",
            "Tles E", "Tles F", "Tles G", "Tles H", "BT Compta", "BT Electro", "BT Secretariat-bureau et compta"
        ]
        self.classe.addItems(main_levels)
        #Valeur par defaut
        self.classe.setCurrentIndex(0)
        self.classe.setEditable(True)

        self.classe = QComboBox()
        self.classe.addItems(main_levels)
        self.classe.setEditable(False)

        # Connecter les signaux
        self.classe.currentTextChanged.connect(self.update_expiration_date)
        self.classe.currentTextChanged.connect(self.update_numero_classe_options)

        self.date_inscription = QDateEdit()
        self.date_inscription.setDate(QDate.currentDate())
        self.date_expiration = QDateEdit()

        self.numero_classe = QComboBox()
        self.numero_classe.setEditable(True)
        self.numero_classe.addItems(["Petite section", "Moyenne section", "Grande section"])
        self.numero_classe.setCurrentIndex(0)

        # Initialiser avec les options par défaut
        self.update_numero_classe_options(self.classe.currentText())

        # Définir la date d'expiration initiale
        self.update_expiration_date(self.classe.currentText())

        self.date_inscription = QDateEdit()
        self.date_inscription.setDate(QDate.currentDate())
        self.date_expiration = QDateEdit()
        self.inscription_eleve = QComboBox()
        self.inscription_eleve.addItems(["Android", "Ios", "Carte Physique"])
        self.inscription_eleve.setEditable(False)
        # Définir la date d'expiration initiale
        self.update_expiration_date(self.classe.currentText())

        scolaire_layout.addWidget(QLabel("Classe"))
        scolaire_layout.addWidget(self.classe)
        scolaire_layout.addWidget(QLabel("Numéro de classe"))
        scolaire_layout.addWidget(self.numero_classe)
        scolaire_layout.addWidget(QLabel("Date d'inscription"))
        scolaire_layout.addWidget(self.date_inscription)
        scolaire_layout.addWidget(QLabel("Date d'expiration"))
        scolaire_layout.addWidget(self.date_expiration)
        scolaire_layout.addWidget(QLabel("Inscrit sur"))
        scolaire_layout.addWidget(self.inscription_eleve)

        # Ajouter les groupes au layout
        form_layout.addWidget(perso_group)
        form_layout.addWidget(parent_group)
        form_layout.addWidget(scolaire_group)
        form_layout.addStretch()

        scroll_area.setWidget(form_widget)
        self.stacked_widget.addWidget(scroll_area)

        # Connecter les signaux pour la validation - CORRECTION ICI
        fields_lineedit = [self.eleve_nom, self.eleve_prenom, self.eleve_tel, 
                        self.parent_nom, self.parent_prenom, self.parent_tel]
        fields_combobox = [self.classe, self.numero_classe]

        # Pour les QLineEdit, utiliser textChanged
        for field in fields_lineedit:
            field.textChanged.connect(self.validate_eleve_form)

        # Pour les QComboBox, utiliser currentTextChanged
        for field in fields_combobox:
            field.currentTextChanged.connect(self.validate_eleve_form)
        
    # Ajouter cette méthode à votre classe
    def update_numero_classe_options(self, classe_selectionnee):
        """Met à jour les options du numéro de classe en fonction de la classe sélectionnée"""
        self.numero_classe.clear()
        
        if classe_selectionnee == "Maternelle":
            self.numero_classe.addItems(["Petite section", "Moyenne section", "Grande section"])
        elif classe_selectionnee in ["CP", "CE", "CM"]:
            self.numero_classe.addItems(["1", "2"])
        else:
            # Pour toutes les autres classes, afficher les nombres de 1 à 30
            self.numero_classe.addItems([str(i) for i in range(1, 31)])
    
    def create_personnel_form(self):
        """Crée le formulaire pour le personnel"""
        alpha_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z ]*"))
        alnum_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9 ]*"))
        num_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        alphaall_validator = QRegularExpressionValidator(QRegularExpression(r"^[\p{L}\s'\-]+$"))
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        form_widget = QWidget()
        form_layout = QVBoxLayout(form_widget)
        
        # Informations personnelles
        perso_group = QGroupBox("Informations Personnelles")
        perso_layout = QVBoxLayout(perso_group)
        
        self.personnel_nom = QLineEdit()
        self.personnel_nom.setValidator(alpha_validator)
        self.personnel_prenom = QLineEdit()
        self.personnel_prenom.setValidator(alpha_validator)
        
        # Sexe
        sexe_layout = QHBoxLayout()
        sexe_layout.addWidget(QLabel("Sexe"))
        self.personnel_sexe = QComboBox()
        self.personnel_sexe.addItems(["masculin", "féminin"])
        self.personnel_sexe.setEditable(False)
        sexe_layout.addWidget(self.personnel_sexe)
        perso_layout.addLayout(sexe_layout)
        
        # Téléphones
        self.personnel_tel = QLineEdit()
        self.personnel_tel.setValidator(num_validator)
        self.personnel_tel.setPlaceholderText("Numéro de téléphone principal")
        self.personnel_tel_second = QLineEdit()
        self.personnel_tel_second.setValidator(num_validator)
        self.personnel_tel_second.setPlaceholderText("Numéro de téléphone secondaire (optionnel)")
        
        perso_layout.addWidget(QLabel("Nom"))
        perso_layout.addWidget(self.personnel_nom)
        perso_layout.addWidget(QLabel("Prénom"))
        perso_layout.addWidget(self.personnel_prenom)
        perso_layout.addWidget(QLabel("Téléphone"))
        perso_layout.addWidget(self.personnel_tel)
        perso_layout.addWidget(QLabel("Téléphone secondaire"))
        perso_layout.addWidget(self.personnel_tel_second)
        
        # Contact d'urgence
        urgence_group = QGroupBox("Contact d'Urgence")
        urgence_layout = QVBoxLayout(urgence_group)
        
        self.urgence_nom = QLineEdit()
        self.urgence_nom.setPlaceholderText("Nom du contact d'urgence")
        self.urgence_nom.setValidator(alphaall_validator)
        self.urgence_tel = QLineEdit()
        self.urgence_tel.setValidator(num_validator)
        self.urgence_tel.setPlaceholderText("Téléphone principal")
        self.urgence_tel_second = QLineEdit()
        self.urgence_tel_second.setValidator(num_validator)
        self.urgence_tel_second.setPlaceholderText("Téléphone secondaire (optionnel)")
        
        urgence_layout.addWidget(QLabel("Nom du contact"))
        urgence_layout.addWidget(self.urgence_nom)
        urgence_layout.addWidget(QLabel("Téléphone"))
        urgence_layout.addWidget(self.urgence_tel)
        urgence_layout.addWidget(QLabel("Téléphone secondaire"))
        urgence_layout.addWidget(self.urgence_tel_second)
        
        # Informations professionnelles
        pro_group = QGroupBox("Informations Professionnelles")
        pro_layout = QVBoxLayout(pro_group)
        
        self.type_personnel = QComboBox()
        self.type_personnel.addItems(["enseignant", "personnel"])
        self.type_personnel.setEditable(False)
        self.role = QLineEdit()
        self.role.setValidator(alphaall_validator)
        self.role.setPlaceholderText("Rôle administratif")
        
        self.date_inscription_p = QDateEdit()
        self.date_inscription_p.setDate(QDate.currentDate())
        self.date_expiration_p = QDateEdit()
        # Lycée: expiration le 1er août de l'année suivante
        self.date_expiration_p.setDate(self.expiration_date())
        self.date_expiration_p.setEnabled(False)
        self.inscription_personnel = QComboBox()
        self.inscription_personnel.addItems(["Android", "Ios", "Carte Physique"])
        self.inscription_personnel.setEditable(False)
        
        pro_layout.addWidget(QLabel("Type de personnel"))
        pro_layout.addWidget(self.type_personnel)
        pro_layout.addWidget(QLabel("Rôle administratif"))
        pro_layout.addWidget(self.role)
        pro_layout.addWidget(QLabel("Date d'inscription"))
        pro_layout.addWidget(self.date_inscription_p)
        pro_layout.addWidget(QLabel("Date d'expiration"))
        pro_layout.addWidget(self.date_expiration_p)
        pro_layout.addWidget(QLabel("Inscrit sur"))
        pro_layout.addWidget(self.inscription_personnel)
        
        # Ajouter les groupes au layout
        form_layout.addWidget(perso_group)
        form_layout.addWidget(urgence_group)
        form_layout.addWidget(pro_group)
        form_layout.addStretch()
        
        scroll_area.setWidget(form_widget)
        self.stacked_widget.addWidget(scroll_area)
        
        # Connecter les signaux pour la validation
        fields = [self.personnel_nom, self.personnel_prenom, self.personnel_tel, 
                 self.urgence_nom, self.urgence_tel, self.role]
        for field in fields:
            field.textChanged.connect(self.validate_personnel_form)
        
    def create_admin_form(self):
        """Crée le formulaire pour les administrateurs"""
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        alpha_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z ]*"))
        alnum_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9 ]*"))
        num_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        alphaall_validator = QRegularExpressionValidator(QRegularExpression(r"^[\p{L}\s'\-]+$"))
        
        form_widget = QWidget()
        form_layout = QVBoxLayout(form_widget)
        
        # Informations personnelles
        perso_group = QGroupBox("Informations Personnelles")
        perso_layout = QVBoxLayout(perso_group)
        
        self.admin_nom = QLineEdit()
        self.admin_nom.setValidator(alpha_validator)
        self.admin_prenom = QLineEdit()
        self.admin_prenom.setValidator(alpha_validator)
        
        # Sexe
        sexe_layout = QHBoxLayout()
        sexe_layout.addWidget(QLabel("Sexe"))
        self.admin_sexe = QComboBox()
        self.admin_sexe.addItems(["masculin", "féminin"])
        self.admin_sexe.setEditable(False)
        sexe_layout.addWidget(self.admin_sexe)
        perso_layout.addLayout(sexe_layout)
        
        # Coordonnées
        self.admin_email = QLineEdit()
        self.admin_email.setPlaceholderText("Email principal")
        self.admin_email_second = QLineEdit()
        self.admin_email_second.setPlaceholderText("Email secondaire (optionnel)")
        
        self.admin_tel = QLineEdit()
        self.admin_tel.setPlaceholderText("Numéro de téléphone principal")
        self.admin_tel_second = QLineEdit()
        self.admin_email_second.setValidator(num_validator)
        self.admin_tel_second.setPlaceholderText("Numéro de téléphone secondaire (optionnel)")
        
        perso_layout.addWidget(QLabel("Nom"))
        perso_layout.addWidget(self.admin_nom)
        perso_layout.addWidget(QLabel("Prénom"))
        perso_layout.addWidget(self.admin_prenom)
        perso_layout.addWidget(QLabel("Email"))
        perso_layout.addWidget(self.admin_email)
        perso_layout.addWidget(QLabel("Email secondaire"))
        perso_layout.addWidget(self.admin_email_second)
        perso_layout.addWidget(QLabel("Téléphone"))
        perso_layout.addWidget(self.admin_tel)
        perso_layout.addWidget(QLabel("Téléphone secondaire"))
        perso_layout.addWidget(self.admin_tel_second)
        
        # Informations administratives
        admin_group = QGroupBox("Informations Administratives")
        admin_layout = QVBoxLayout(admin_group)
        
        self.num_cni = QLineEdit()
        self.num_cni.setValidator(alnum_validator)
        self.num_nni = QLineEdit()
        self.num_nni.setValidator(num_validator)
        
        self.date_inscription_a = QDateEdit()
        self.date_inscription_a.setDate(QDate.currentDate())
        self.date_expiration_a = QDateEdit()
        self.date_expiration_a.setDate(self.expiration_date())
        self.date_expiration_a.setEnabled(False)
        
        admin_layout.addWidget(QLabel("Numéro CNI"))
        admin_layout.addWidget(self.num_cni)
        admin_layout.addWidget(QLabel("Numéro NNI"))
        admin_layout.addWidget(self.num_nni)
        admin_layout.addWidget(QLabel("Date d'inscription"))
        admin_layout.addWidget(self.date_inscription_a)
        admin_layout.addWidget(QLabel("Date d'expiration"))
        admin_layout.addWidget(self.date_expiration_a)

        self.inscription_admin = QComboBox()
        self.inscription_admin.addItems(["Android", "Ios", "Carte Physique"])
        self.inscription_admin.setEditable(False)
        admin_layout.addWidget(QLabel("Inscrit sur"))
        admin_layout.addWidget(self.inscription_admin)
        
        # Ajouter les groupes au layout
        form_layout.addWidget(perso_group)
        form_layout.addWidget(admin_group)
        form_layout.addStretch()
        
        scroll_area.setWidget(form_widget)
        self.stacked_widget.addWidget(scroll_area)
        
        # Connecter les signaux pour la validation
        fields = [self.admin_nom, self.admin_prenom, self.admin_email, 
                 self.admin_tel, self.num_cni, self.num_nni]
        for field in fields:
            field.textChanged.connect(self.validate_admin_form)
        
    def change_form(self, button):
        """Change le formulaire affiché en fonction du bouton sélectionné"""
        index = self.type_group.id(button)
        self.stacked_widget.setCurrentIndex(index)
        
        # Changer la couleur des cadres
        if index == 0:  # Élève
            self.apply_frame_style("#38A169", "#A0D9B0")
        elif index == 1:  # Personnel
            self.apply_frame_style("#DD6B20", "#F6AD55")
        else:  # Admin
            self.apply_frame_style("#E53E3E", "#FC8181")
            
        # Réinitialiser les images
        self.photo_path = ""
        self.qr_code_path = ""
        self.photo_label.clear()
        self.qr_label.clear()
        self.capture_btn.setEnabled(False)
        self.validate_btn.setEnabled(False)
        
    def apply_frame_style(self, color1, color2):
        """Applique un dégradé de couleur aux cadres photo et QR"""
        style = f"""
            QFrame#photoFrame, QFrame#qrFrame {{
                border: 2px solid {color1};
                border-radius: 10px;
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 {color1}, stop: 1 {color2}
                );
            }}
        """
        self.findChild(QFrame, "photoFrame").setStyleSheet(style)
        self.findChild(QFrame, "qrFrame").setStyleSheet(style)
        
    def capture_photo(self):
        """Ouvre un dialogue pour capturer une photo avec la caméra ou sélectionner une image existante,
        puis l'enregistre dans le dossier approprié avec un nom normalisé."""
        
        # --- Nouvelle fonction de détection robuste de caméra ---
        def open_camera_robust():
            """Trouve et ouvre une caméra avec détection multi-backend et multi-index"""
            import platform
            import time
            
            system = platform.system()
            
            # Définir les backends selon l'OS
            if system == "Windows":
                backends = [
                    cv2.CAP_DSHOW,    # DirectShow - excellent pour Logitech
                    cv2.CAP_MSMF,     # Media Foundation
                    cv2.CAP_ANY       # Dernier recours
                ]
            elif system == "Darwin":  # macOS
                backends = [cv2.CAP_AVFOUNDATION]
            else:  # Linux
                backends = [
                    cv2.CAP_V4L2,     # Video4Linux2
                    cv2.CAP_GSTREAMER,# GStreamer
                    cv2.CAP_ANY
                ]
            
            max_index = 5  # Teste jusqu'à 6 caméras (0-5)
            
            for backend in backends:
                for index in range(max_index + 1):
                    cap = None
                    try:
                        logger.info(f"Test caméra index {index}, backend {backend}")
                        cap = cv2.VideoCapture(index, backend)
                        
                        if cap.isOpened():
                            # Pause pour l'initialisation matérielle
                            time.sleep(0.1)
                            
                            # Tenter de lire une frame pour vérifier
                            ret, frame = cap.read()
                            if ret and frame is not None:
                                # Essayer de configurer la caméra
                                configs_to_try = [
                                    (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),  # Logitech C270 optimal
                                    (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),   # Générique
                                    (-1, 640, 480),  # Codec par défaut
                                ]
                                
                                for codec, width, height in configs_to_try:
                                    try:
                                        if codec != -1:
                                            cap.set(cv2.CAP_PROP_FOURCC, codec)
                                        
                                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                                        
                                        # Vérifier si la configuration fonctionne
                                        for attempt in range(3):
                                            ret, frame = cap.read()
                                            if ret and frame is not None:
                                                actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                                                actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                                                logger.info(f"Caméra trouvée: index={index}, backend={backend}, résolution={actual_width}x{actual_height}")
                                                return cap
                                            time.sleep(0.05)
                                    except Exception:
                                        continue
                                
                                # Si on arrive ici, la caméra fonctionne mais la configuration a échoué
                                logger.info(f"Caméra trouvée (configuration par défaut): index={index}, backend={backend}")
                                return cap
                        
                        if cap:
                            cap.release()
                            
                    except Exception as e:
                        if cap:
                            cap.release()
                        logger.warning(f"Erreur avec index {index}, backend {backend}: {e}")
                        continue
            
            # Aucune caméra trouvée
            logger.warning("AUCUNE caméra détectée après tests exhaustifs")
            return None
        
        # --- Utilisation de la nouvelle fonction de détection ---
        cap = open_camera_robust()
        
        # --- Si aucune caméra détectée, fallback vers sélection de fichier ---
        if cap is None or not cap.isOpened():
            self.file_path, _ = QFileDialog.getOpenFileName(
                self, "Sélectionner une photo", "",
                "Images (*.png *.jpg *.jpeg *.bmp *.tif *.webp)"
            )
            if not self.file_path:
                return  # Annulation
            self._save_selected_or_captured_image(self.file_path, None)
            return

        # --- Création de la fenêtre de capture ---
        capture_window = QDialog(self)
        capture_window.setWindowTitle("Capture Photo")
        capture_window.setFixedSize(400, 650)

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Label pour le flux vidéo (ratio 2:3 portrait)
        video_label = QLabel()
        video_label.setFixedSize(350, 525)
        video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        video_label.setStyleSheet("border: 2px solid gray; background-color: black;")
        layout.addWidget(video_label)

        # Boutons
        button_layout = QHBoxLayout()
        capture_btn = QPushButton("Prendre la photo")
        select_btn = QPushButton("Sélectionner une photo")
        for btn in (capture_btn, select_btn):
            btn.setStyleSheet("QPushButton { padding: 10px; font-size: 14px; }")
            button_layout.addWidget(btn)
        layout.addLayout(button_layout)
        capture_window.setLayout(layout)

        captured_image = None
        selected_image_path = None
        current_frame = [None]  # Liste pour stocker le frame recadré

        # --- Fonction de mise à jour du flux vidéo avec recadrage 2:3 ---
        def update_frame():
            nonlocal cap, video_label
            ret, frame = cap.read()
            if ret:
                frame = cv2.flip(frame, 1)
                
                # Recadrer l'image au ratio 2:3 portrait (pour les photos d'identité)
                h, w = frame.shape[:2]
                
                # Ratio cible: 2:3 (largeur:hauteur), donc hauteur = largeur * 1.5
                target_ratio = 2 / 3  # largeur / hauteur
                current_ratio = w / h
                
                if current_ratio > target_ratio:
                    # L'image est trop large, on recadre horizontalement
                    new_width = int(h * target_ratio)
                    start_x = (w - new_width) // 2
                    frame = frame[:, start_x:start_x + new_width]
                else:
                    # L'image est trop haute, on recadre verticalement
                    new_height = int(w / target_ratio)
                    start_y = (h - new_height) // 2
                    frame = frame[start_y:start_y + new_height, :]
                
                # Stocker le frame recadré pour la capture
                current_frame[0] = frame.copy()
                
                rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb_image.shape
                qt_image = QImage(rgb_image.data, w, h, ch * w, QImage.Format.Format_RGB888)
                pixmap = QPixmap.fromImage(qt_image)
                video_label.setPixmap(pixmap.scaled(
                    350, 525, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))

        # --- Capture directe (utilise le frame recadré) ---
        def capture_photo():
            nonlocal captured_image, cap
            # Utiliser le frame déjà recadré si disponible
            if current_frame[0] is not None:
                captured_image = current_frame[0].copy()
            else:
                # Sinon, lire et recadrer manuellement
                ret, frame = cap.read()
                if ret:
                    frame = cv2.flip(frame, 1)
                    # Recadrer au ratio 2:3
                    h, w = frame.shape[:2]
                    target_ratio = 2 / 3
                    current_ratio = w / h
                    if current_ratio > target_ratio:
                        new_width = int(h * target_ratio)
                        start_x = (w - new_width) // 2
                        frame = frame[:, start_x:start_x + new_width]
                    else:
                        new_height = int(w / target_ratio)
                        start_y = (h - new_height) // 2
                        frame = frame[start_y:start_y + new_height, :]
                    captured_image = frame
            
            if cap and cap.isOpened():
                cap.release()
            capture_window.accept()

        # --- Sélection depuis disque ---
        def select_photo():
            nonlocal selected_image_path, captured_image, cap
            file_path, _ = QFileDialog.getOpenFileName(
                capture_window, "Sélectionner une photo", "",
                "Images (*.png *.jpg *.jpeg *.bmp *.tif *.webp)"
            )
            if file_path:
                img = cv2.imread(file_path)
                if img is not None:
                    captured_image = img
                    selected_image_path = file_path
                    if cap and cap.isOpened():
                        cap.release()
                    capture_window.accept()
                else:
                    QMessageBox.warning(capture_window, "Erreur", "Impossible de charger l'image sélectionnée.")

        def close_camera():
            nonlocal cap
            if cap and cap.isOpened():
                cap.release()

        # Connexions
        timer = QTimer()
        timer.timeout.connect(update_frame)
        timer.start(30)

        capture_btn.clicked.connect(capture_photo)
        select_btn.clicked.connect(select_photo)
        capture_window.finished.connect(close_camera)

        # --- Exécution du dialogue ---
        if capture_window.exec() == QDialog.DialogCode.Accepted and captured_image is not None:
            # Sauvegarde et affichage
            self._save_selected_or_captured_image(selected_image_path, captured_image)

        if cap and cap.isOpened():
            cap.release()
        
    # --- Nouvelle méthode factorisée pour enregistrer proprement ---
    def _save_selected_or_captured_image(self, selected_image_path, captured_image):
        
        # --- Déterminer le dossier cible selon le type d'utilisateur ---
        user_type = self.get_current_user_type()
        
        # Utiliser les chemins centralisés de paths.py
        from Backend.Utils.paths import get_user_images_path
        base_images_path = get_user_images_path()
        
        folder_map = {
            "élève": base_images_path / "Eleves",
            "personnel": base_images_path / "Personnels",
            "enseignant": base_images_path / "Personnels",
            "utilisateur": base_images_path / "Personnels",
            "admin": base_images_path / "Admins",
        }
        folder = folder_map.get(user_type, base_images_path / "Autres")
        os.makedirs(folder, exist_ok=True)

        # --- Construire le nom du fichier ---
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Fonction de normalisation des noms
        def normalize_name(name):
            """Normalise un nom pour le nom de fichier"""
            if not name:
                return ""
            
            import unicodedata
            
            # Dictionnaire de remplacement pour les caractères accentués
            accent_replacements = {
                'é': 'e', 'è': 'e', 'ê': 'e', 'ë': 'e',
                'à': 'a', 'â': 'a', 'ä': 'a',
                'î': 'i', 'ï': 'i',
                'ô': 'o', 'ö': 'o',
                'ù': 'u', 'û': 'u', 'ü': 'u',
                'ç': 'c',
                'É': 'E', 'È': 'E', 'Ê': 'E', 'Ë': 'E',
                'À': 'A', 'Â': 'A', 'Ä': 'A',
                'Î': 'I', 'Ï': 'I',
                'Ô': 'O', 'Ö': 'O',
                'Ù': 'U', 'Û': 'U', 'Ü': 'U',
                'Ç': 'C'
            }
            
            # Normalisation Unicode
            normalized = unicodedata.normalize('NFKD', name)
            
            # Remplacer les caractères accentués
            for accented, replacement in accent_replacements.items():
                normalized = normalized.replace(accented, replacement)
            
            # Convertir en ASCII
            ascii_text = normalized.encode('ascii', 'ignore').decode('ascii')
            
            # Remplacer les apostrophes et tirets par des underscores
            ascii_text = ascii_text.replace("'", "_").replace("-", "_")
            
            # Supprimer les caractères non alphanumériques (sauf underscore)
            import re
            # Remplacer les espaces par underscore
            ascii_text = ascii_text.replace(" ", "_")
            # Ne garder que les lettres, chiffres et underscores
            ascii_text = re.sub(r'[^a-zA-Z0-9_]', '_', ascii_text)
            
            # Remplacer les underscores multiples par un seul
            ascii_text = re.sub(r'_+', '_', ascii_text)
            
            # Supprimer les underscores au début et à la fin
            ascii_text = ascii_text.strip('_')
            
            return ascii_text

        # Récupérer et normaliser les noms selon le type d'utilisateur
        if self.eleve_nom.text() and self.eleve_prenom.text():
            nom_normalise = normalize_name(self.eleve_nom.text().strip())
            prenom_normalise = normalize_name(self.eleve_prenom.text().strip())
            if nom_normalise and prenom_normalise:
                name = f"{nom_normalise}_{prenom_normalise}"
            elif nom_normalise:
                name = nom_normalise
            elif prenom_normalise:
                name = prenom_normalise
            else:
                name = "photo"
        elif self.personnel_nom.text() and self.personnel_prenom.text():
            nom_normalise = normalize_name(self.personnel_nom.text().strip())
            prenom_normalise = normalize_name(self.personnel_prenom.text().strip())
            if nom_normalise and prenom_normalise:
                name = f"{nom_normalise}_{prenom_normalise}"
            elif nom_normalise:
                name = nom_normalise
            elif prenom_normalise:
                name = prenom_normalise
            else:
                name = "photo"
        elif self.admin_nom.text() and self.admin_prenom.text():
            nom_normalise = normalize_name(self.admin_nom.text().strip())
            prenom_normalise = normalize_name(self.admin_prenom.text().strip())
            if nom_normalise and prenom_normalise:
                name = f"{nom_normalise}_{prenom_normalise}"
            elif nom_normalise:
                name = nom_normalise
            elif prenom_normalise:
                name = prenom_normalise
            else:
                name = "photo"
        else:
            name = "photo"

        # Ajouter un timestamp pour éviter les collisions
        name = f"{name}_{timestamp}"

        # --- Extension ---
        ext = ".png"
        if selected_image_path:
            _, e = os.path.splitext(selected_image_path)
            ext = e.lower() if e else ".png"
            if ext == ".jpeg":
                ext = ".jpg"

        filename = f"{name}_{timestamp}{ext}"
        dest_path = Path(folder) / filename

        # --- Sauvegarde ---
        try:
            if selected_image_path:
                shutil.copy2(selected_image_path, dest_path)
            else:
                cv2.imwrite(str(dest_path), captured_image)

            # --- Affichage dans le label principal (ratio 2:3) ---
            pixmap = QPixmap(str(dest_path))
            self.photo_label.setPixmap(pixmap.scaled(
                220, 330, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
            self.photo_path = str(dest_path)

            # --- Génération du QR code ---
            self.generate_qr_code()

            logger.info(f"Photo enregistrée: {dest_path.name}")
            QMessageBox.information(self, "Succès", f"✅ Photo enregistrée : {dest_path.name}")
        except Exception as e:
            logger.error(f"Erreur sauvegarde photo: {e}")
            QMessageBox.critical(self, "Erreur", f"❌ Impossible de sauvegarder l'image : {e}")

    def get_current_user_type(self):
        """Retourne le type d'utilisateur actuellement sélectionné"""
        id = self.stacked_widget.currentIndex()
        if id == 0 :
            return "élève"
        elif id == 1 :
            return "personnel"
        elif id == 2 :
            return "admin"
        else:
            return "inconnu"
    
    def validate_eleve_form(self):
        """Valide le formulaire élève"""
        try:
            # Validation des numéros de téléphone
            tel_eleve_valid = (
                self.eleve_tel.text() and 
                len(self.eleve_tel.text()) == 10 and 
                self.eleve_tel.text()[:2] in ['01', '05', '07']  # Ajout d'autres préfixes courants
            )
            
            tel_parent_valid = (
                self.parent_tel.text() and 
                len(self.parent_tel.text()) == 10 and 
                self.parent_tel.text()[:2] in ['01', '05', '07']
            )
            
            # Vérifier si numero_classe est un QComboBox ou QLineEdit
            try:
                numero_classe_valid = bool(self.numero_classe.currentText())  # Si QComboBox
            except AttributeError:
                numero_classe_valid = bool(self.numero_classe.text())  # Si QLineEdit
            
            required_fields = [
                bool(self.eleve_nom.text().strip()),
                bool(self.eleve_prenom.text().strip()),
                tel_eleve_valid,
                bool(self.parent_nom.text().strip()),
                bool(self.parent_prenom.text().strip()),
                tel_parent_valid,
                bool(self.classe.currentText()),
                numero_classe_valid
            ]
            
            is_valid = all(required_fields)
            # enable capture button when form fields are valid
            self.capture_btn.setEnabled(is_valid)
            # only enable validate button if form valid (photo optional)
            # photo_present = bool(getattr(self, 'photo_label', None)) and (self.photo_label.pixmap() is not None)
            self.validate_btn.setEnabled(is_valid)
            
            # Générer ou supprimer le QR code
            if is_valid:
                self.generate_qr_code()
            else:
                self.qr_label.clear()
                self.qr_code_path = ""
                
        except Exception as e:
            logger.error(f"Erreur validation élève: {e}")
            self.capture_btn.setEnabled(False)
            self.validate_btn.setEnabled(False)

    def validate_personnel_form(self):
        """Valide le formulaire personnel"""
        try:
            # Validation des numéros de téléphone
            tel_personnel_valid = (
                self.personnel_tel.text() and 
                len(self.personnel_tel.text()) == 10 and 
                self.personnel_tel.text()[:2] in ['01', '05', '07']
            )
            
            tel_urgence_valid = (
                self.urgence_tel.text() and 
                len(self.urgence_tel.text()) == 10 and 
                self.urgence_tel.text()[:2] in ['01', '05', '07']
            )
            
            required_fields = [
                bool(self.personnel_nom.text().strip()),
                bool(self.personnel_prenom.text().strip()),
                tel_personnel_valid,
                bool(self.urgence_nom.text().strip()),  # Rendre optionnel? Si oui, enlever de required
                tel_urgence_valid,  # Rendre optionnel? Si oui, enlever de required
                bool(self.role.text().strip())
            ]
            
            is_valid = all(required_fields)
            # enable capture button when form fields are valid
            self.capture_btn.setEnabled(is_valid)
            # require a photo to enable final validation (Désactivé : photo optionnelle)
            # photo_present = bool(getattr(self, 'photo_label', None)) and (self.photo_label.pixmap() is not None)
            self.validate_btn.setEnabled(is_valid)
            
            # Générer ou supprimer le QR code
            if is_valid:
                self.generate_qr_code()
            else:
                self.qr_label.clear()
                self.qr_code_path = ""
                
        except Exception as e:
            logger.error(f"Erreur validation personnel: {e}")
            self.capture_btn.setEnabled(False)
            self.validate_btn.setEnabled(False)

    def validate_admin_form(self):
        """Valide le formulaire admin"""
        try:
            # Pattern regex pour validation email (version améliorée)
            pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            
            # Validation email
            email_valid = False
            if self.admin_email.text():
                email_match = re.match(pattern, self.admin_email.text())
                if email_match:
                    email_parts = self.admin_email.text().split('@')
                    if len(email_parts) == 2:
                        local_part, domain_part = email_parts
                        email_valid = (
                            len(local_part) > 0 and
                            len(domain_part) >= 4 and
                            '.' in domain_part and
                            not self.admin_email.text().startswith('.') and
                            not self.admin_email.text().endswith('.')
                        )
            
            # Validation téléphone
            tel_admin_valid = (
                self.admin_tel.text() and 
                len(self.admin_tel.text()) == 10 and 
                self.admin_tel.text()[:2] in ['01', '05', '07']
            )
            
            # Validation CNI
            cni_valid = False
            if self.num_cni.text():
                cni_text = self.num_cni.text().lower().strip()
                cni_valid = (
                    cni_text.startswith('ci') and 
                    len(cni_text) == 11 and 
                    cni_text[2:].isdigit()
                )
            
            # Validation NNI
            nni_valid = (
                self.num_nni.text() and 
                len(self.num_nni.text()) == 11 and
                self.num_nni.text().isdigit()  # S'assurer que c'est numérique
            )
            
            required_fields = [
                bool(self.admin_nom.text().strip()),
                bool(self.admin_prenom.text().strip()),
                email_valid,
                tel_admin_valid,
                cni_valid,
                nni_valid
            ]
            
            is_valid = all(required_fields)
            # enable capture button when form fields are valid
            self.capture_btn.setEnabled(is_valid)
            # require photo presence before allowing final validation (Désactivé : photo optionnelle)
            # photo_present = bool(getattr(self, 'photo_label', None)) and (self.photo_label.pixmap() is not None)
            self.validate_btn.setEnabled(is_valid)
            
            # Générer ou supprimer le QR code
            if is_valid:
                self.generate_qr_code()
            else:
                self.qr_label.clear()
                self.qr_code_path = ""
                
        except Exception as e:
            logger.error(f"Erreur validation admin: {e}")
            self.capture_btn.setEnabled(False)
            self.validate_btn.setEnabled(False)
    
    def generate_qr_code(self):
        """Génère le code QR en fonction du type d'utilisateur"""
        current_index = self.stacked_widget.currentIndex()
        self.qr_data = ""
        
        if current_index == 0:  # Élève
            nom = self.eleve_nom.text().replace(" ", "_").lower()
            prenom = self.eleve_prenom.text().replace(" ", "_").lower()
            date_inscription = self.date_inscription.date().toString("yyyy-MM-dd")
            classe = self.classe.currentText().replace(" ", "_").lower()
            numero = self.numero_classe.currentText().replace(" ", "_")
            self.qr_data = f"{nom}_{prenom}_{date_inscription}_{classe}_{numero}_ELV"
            
        elif current_index == 1:  # Personnel
            nom = self.personnel_nom.text().replace(" ", "_").lower()
            prenom = self.personnel_prenom.text().replace(" ", "_").lower()
            date_inscription = self.date_inscription_p.date().toString("yyyy-MM-dd")
            role = self.role.text().replace(" ", "_")
            self.qr_data = f"{nom}_{prenom}_{date_inscription}_{role}_PER"
            
        else:  # Admin
            nom = self.admin_nom.text().replace(" ", "_").lower()
            prenom = self.admin_prenom.text().replace(" ", "_").lower()
            date_inscription = self.date_inscription_a.date().toString("yyyy-MM-dd")
            num_cni = self.num_cni.text().replace(" ", "_")
            self.qr_data = f"{nom}_{prenom}_{date_inscription}_{num_cni}_ADM"
        
        # Générer le code QR
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=15,
            border=4,
        )
        qr.add_data(self.qr_data)
        qr.make(fit=True)
        
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        # Sauvegarder temporairement
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            qr_img.save(tmp.name)
            self.qr_code_path = tmp.name
            
        # Afficher le QR code
        pixmap = QPixmap(self.qr_code_path)
        self.qr_label.setPixmap(pixmap.scaled(
            220, 220, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))
        
    def validate_and_save(self):
        if self.stacked_widget.currentIndex() == 0:
            """Valide les données et les enregistre dans la base de données"""
            try:
                # Récupérer les données du formulaire
                data = self.get_data()
                
                # Vérifier que tous les champs obligatoires sont remplis
                required_fields = [
                    data["nom"], data["prenom"], data["sexe"], 
                    data["numero_telephone"], data["nom_parent"],
                    data["prenom_parent"], data["numero_telephone_parent"],
                    data["classe"]
                ]
                
                if not all(required_fields):
                    QMessageBox.warning(self, "Champs manquants", "Veuillez remplir tous les champs obligatoires.")
                    return
                
                # Connexion à la base de données
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                
                # ── VÉRIFICATION DOUBLONS HOMONYMES (adapté Côte d'Ivoire) ──
                # Étape 1 : Chercher tous les élèves avec le même nom+prénom+classe
                cursor.execute("""
                    SELECT e.id_eleve, e.date_expiration, e.statut_compte,
                           e.numero_telephone, e.numero_telephone_parent
                    FROM eleves e
                    INNER JOIN classes c ON c.id_utilisateur_second = e.id_eleve
                    WHERE e.nom = ? AND e.prenom = ? AND c.nom_classe = ?
                """, (data["nom"], data["prenom"], data["classe"]))

                homonymes = cursor.fetchall()

                if homonymes:
                    # Déterminer le discriminant : tel_eleve si non vide, sinon tel_parent
                    tel_discriminant = data["numero_telephone"].strip() if data.get("numero_telephone", "").strip() else None
                    tel_parent_discriminant = data["numero_telephone_parent"].strip() if data.get("numero_telephone_parent", "").strip() else None

                    # Chercher un doublon exact (même personne)
                    doublon_exact = None
                    for row in homonymes:
                        eleve_id, date_exp, statut, tel_existant, tel_parent_existant = row
                        tel_existant = (tel_existant or "").strip()
                        tel_parent_existant = (tel_parent_existant or "").strip()

                        # Correspondance par tel_eleve (prioritaire si non vide)
                        if tel_discriminant and tel_existant and tel_discriminant == tel_existant:
                            doublon_exact = row
                            break
                        # Sinon correspondance par tel_parent
                        if tel_parent_discriminant and tel_parent_existant and tel_parent_discriminant == tel_parent_existant:
                            doublon_exact = row
                            break

                    if doublon_exact:
                        # ── Doublon exact trouvé : proposer réinscription ou bloquer ──
                        eleve_id, date_expiration, statut_compte, _, _ = doublon_exact

                        annee_actuelle = datetime.now().year
                        date_limite = date(annee_actuelle, 8, 1)

                        if date_expiration:
                            if isinstance(date_expiration, str):
                                date_expiration = datetime.strptime(date_expiration, '%Y-%m-%d').date()

                            if date_expiration < date_limite:
                                reply = self.show_reinscription_dialog_eleve(
                                    data["nom"], data["prenom"], data["classe"], date_expiration)
                                conn.close()
                                return
                            else:
                                QMessageBox.warning(
                                    self, "Élève existant",
                                    "Un élève avec le même nom, prénom, classe et numéro de téléphone "
                                    "existe déjà et son inscription est encore valide.")
                                conn.close()
                                return
                        else:
                            QMessageBox.warning(
                                self, "Élève existant",
                                "Un élève avec le même nom, prénom et classe existe déjà "
                                "dans la base de données.")
                            conn.close()
                            return
                    else:
                        # ── Homonymes trouvés mais numéros différents : demander confirmation ──
                        nb_homonymes = len(homonymes)
                        msg_box = QMessageBox(self)
                        msg_box.setWindowTitle("Homonyme détecté")
                        msg_box.setIcon(QMessageBox.Icon.Question)
                        msg_box.setText(
                            f"{nb_homonymes} élève(s) avec le nom « {data['nom'].title()} "
                            f"{data['prenom'].title()} » existe(nt) déjà dans la classe "
                            f"« {data['classe']} », mais avec un numéro de téléphone différent.\n\n"
                            "S'agit-il d'un nouvel élève (homonyme) ?")
                        btn_oui = msg_box.addButton("Oui, nouvel élève", QMessageBox.ButtonRole.YesRole)
                        btn_non = msg_box.addButton("Non, annuler", QMessageBox.ButtonRole.NoRole)
                        msg_box.setDefaultButton(btn_non)
                        msg_box.exec()

                        if msg_box.clickedButton() == btn_non:
                            conn.close()
                            return
                        # Si "Oui" → on continue l'inscription normalement
                
                # Générer le code QR
                qr_data = {
                    "nom": data["nom"],
                    "prenom": data["prenom"],
                    "classe": data["classe"],
                    "telephone": data["numero_telephone"],
                    "telephone_parent": data["numero_telephone_parent"],
                    "date_inscription": data["date_inscription"]
                }
                
                qr_code_path = self.qr_data if len(self.qr_data) > 0 else None
                
                # CORRECTION : Insérer d'abord l'élève, puis créer la classe
                cursor.execute("""
                    INSERT INTO eleves 
                    (nom, prenom, sexe, numero_telephone, numero_telephone_second, 
                    nom_parent, prenom_parent, numero_telephone_parent, numero_telephone_parent_second,
                    date_inscription, date_expiration, statut_compte, photo_profil, qr_code,
                    traitee_par, inscrit_sur)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    data["nom"], data["prenom"], data["sexe"], 
                    data["numero_telephone"], data.get("numero_telephone_second", ""),
                    data["nom_parent"], data["prenom_parent"], 
                    data["numero_telephone_parent"], data.get("numero_telephone_parent_second", ""),
                    data["date_inscription"], data["date_expiration"],
                    "actif", data.get("photo_profil", ""), qr_code_path,
                    self.user, data["inscrit_sur"]
                ))
                
                user_id = cursor.lastrowid
                
                # CORRECTION : Créer la classe APRÈS avoir l'id_eleve
                cursor.execute("""
                    INSERT INTO classes (id_utilisateur_second, nom_classe, numero_classe)
                    VALUES (?, ?, ?)
                """, (user_id, data["classe"], data["numero_classe"]))
                

                conn.commit()

                # Générer le JSON temporaire et QR code
                json_file, json_data = self.generer_json_temporaire("eleve", data, user_id)
                qr_code_file = self.generer_qr_code_from_json(json_data) if json_data else None

                conn.close()

                # Afficher le dialogue de fiche d'inscription
                self.afficher_dialogue_fiche_inscription("eleve", user_id, data, json_file, qr_code_file)
                
                logger.info(f"Élève enregistré avec succès: {data['nom']} {data['prenom']} (ID: {user_id})")
                self.accept()
                
            except Exception as e:
                logger.error(f"Erreur enregistrement élève: {e}")
                QMessageBox.critical(self, "Erreur", f"Erreur lors de l'enregistrement : {str(e)}")
        
        elif self.stacked_widget.currentIndex() == 1:
            """Valide les données du personnel et les enregistre dans la base de données"""
            try:
                # Récupérer les données du formulaire
                data = self.get_data()
                
                # Vérifier que tous les champs obligatoires sont remplis
                required_fields = [
                    data["nom"], data["prenom"], data["sexe"], 
                    data["numero_telephone"], data["role_administrative"],
                    data["type"]
                ]
                
                if not all(required_fields):
                    QMessageBox.warning(self, "Champs manquants", "Veuillez remplir tous les champs obligatoires.")
                    return
                
                # Connexion à la base de données
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                
                # ── VÉRIFICATION DOUBLONS HOMONYMES PERSONNEL (adapté Côte d'Ivoire) ──
                cursor.execute("""
                    SELECT id_utilisateur, date_expiration, statut_compte, numero_telephone
                    FROM utilisateurs 
                    WHERE nom = ? AND prenom = ? AND type_utilisateur = ?
                """, (data["nom"], data["prenom"], data["type"]))

                homonymes_personnel = cursor.fetchall()

                if homonymes_personnel:
                    tel_discriminant = data["numero_telephone"].strip() if data.get("numero_telephone", "").strip() else None

                    # Chercher un doublon exact (même personne via tel)
                    doublon_exact = None
                    for row in homonymes_personnel:
                        personnel_id, date_exp, statut, tel_existant = row
                        tel_existant = (tel_existant or "").strip()

                        if tel_discriminant and tel_existant and tel_discriminant == tel_existant:
                            doublon_exact = row
                            break

                    if doublon_exact:
                        # ── Doublon exact : proposer réinscription ou bloquer ──
                        personnel_id, date_expiration, statut_compte, _ = doublon_exact

                        annee_actuelle = datetime.now().year
                        date_limite = date(annee_actuelle, 8, 1)

                        if date_expiration:
                            if isinstance(date_expiration, str):
                                date_expiration = datetime.strptime(date_expiration, '%Y-%m-%d').date()

                            if date_expiration < date_limite:
                                reply = self.show_reinscription_dialog_personnel(
                                    data["nom"], data["prenom"], data["type"], date_expiration)
                                conn.close()
                                return
                            else:
                                QMessageBox.warning(
                                    self, "Personnel existant",
                                    f"Un {data['type']} avec le même nom, prénom et numéro de téléphone "
                                    f"existe déjà et son inscription est encore valide.")
                                conn.close()
                                return
                        else:
                            QMessageBox.warning(
                                self, "Personnel existant",
                                f"Un {data['type']} avec le même nom et prénom existe déjà "
                                f"dans la base de données.")
                            conn.close()
                            return
                    else:
                        # ── Homonymes trouvés mais numéros différents : demander confirmation ──
                        nb_homonymes = len(homonymes_personnel)
                        msg_box = QMessageBox(self)
                        msg_box.setWindowTitle("Homonyme détecté")
                        msg_box.setIcon(QMessageBox.Icon.Question)
                        msg_box.setText(
                            f"{nb_homonymes} {data['type']}(s) avec le nom « {data['nom'].title()} "
                            f"{data['prenom'].title()} » existe(nt) déjà, "
                            f"mais avec un numéro de téléphone différent.\n\n"
                            "S'agit-il d'une nouvelle personne (homonyme) ?")
                        btn_oui = msg_box.addButton("Oui, nouvelle personne", QMessageBox.ButtonRole.YesRole)
                        btn_non = msg_box.addButton("Non, annuler", QMessageBox.ButtonRole.NoRole)
                        msg_box.setDefaultButton(btn_non)
                        msg_box.exec()

                        if msg_box.clickedButton() == btn_non:
                            conn.close()
                            return
                        # Si "Oui" → on continue l'inscription normalement
                
                # Générer le code QR
                qr_data = {
                    "nom": data["nom"],
                    "prenom": data["prenom"],
                    "type_utilisateur": data["type"],
                    "role": data["role_administrative"],
                    "telephone": data["numero_telephone"],
                    "telephone_proche": data.get("numero_telephone_proche", ""),
                    "date_inscription": data["date_inscription"]
                }
                
                qr_code_path = self.qr_data if len(self.qr_data) > 0 else None

                # CORRECTION : Assurer que numero_telephone_second n'est pas null
                numero_telephone_second = data.get("numero_telephone_second", "")
                if not numero_telephone_second:
                    numero_telephone_second = ""  # Valeur par défaut pour respecter NOT NULL
                
                # Insérer dans la table utilisateurs
                cursor.execute("""
                    INSERT INTO utilisateurs 
                    (nom, prenom, sexe, numero_telephone, numero_telephone_second, 
                    nom_proche_urgence, numero_telephone_proche, numero_telephone_proche_second,
                    type_utilisateur, date_inscription, date_expiration, statut_compte, photo_profil, qr_code,
                    traitee_par, inscrit_sur)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    data["nom"], data["prenom"], data["sexe"], 
                    data["numero_telephone"], numero_telephone_second,
                    data.get("nom_proche_urgence", ""), 
                    data.get("numero_telephone_proche", ""), 
                    data.get("numero_telephone_proche_second", ""),
                    data["type"], data["date_inscription"], data["date_expiration"],
                    "actif", data.get("photo_profil", ""), qr_code_path,
                    self.user, data["inscrit_sur"]
                ))
                
                user_id = cursor.lastrowid
                
                # Insérer dans la table départements
                cursor.execute("""
                    INSERT INTO departements (id_personnel, role_administrative)
                    VALUES (?, ?)
                """, (user_id, data["role_administrative"]))
                
                
                # Par ceci :
                conn.commit()

                # Générer le JSON temporaire et QR code
                json_file, json_data = self.generer_json_temporaire("personnel", data, user_id)
                qr_code_file = self.generer_qr_code_from_json(json_data) if json_data else None

                conn.close()

                # Afficher le dialogue de fiche d'inscription
                self.afficher_dialogue_fiche_inscription("personnel", user_id, data, json_file, qr_code_file)
                
                logger.info(f"Personnel enregistré avec succès: {data['nom']} {data['prenom']} (ID: {user_id})")
                self.accept()
                
            except Exception as e:
                logger.error(f"Erreur enregistrement personnel: {e}")
                QMessageBox.critical(self, "Erreur", f"Erreur lors de l'enregistrement du personnel : {str(e)}")
    
        else:  # Admin
            """Valide les données de l'admin et les enregistre dans la base de données"""
            try:
                # Récupérer les données du formulaire
                data = self.get_data()
                
                # Vérifier que tous les champs obligatoires sont remplis
                required_fields = [
                    data["nom"], data["prenom"], data["sexe"], 
                    data["email"], data["numero_telephone"],
                    data["num_cni"], data["num_nni"], data["inscrit_sur"]
                ]
                
                if not all(required_fields):
                    QMessageBox.warning(self, "Champs manquants", "Veuillez remplir tous les champs obligatoires.")
                    return
                
                # Connexion à la base de données
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                
                # Remplacer la vérification existante des administrateurs par ce code :
                # VÉRIFICATION AMÉLIORÉE : Vérifier si un admin existe déjà avec vérification de la date d'expiration
                cursor.execute("""
                    SELECT id_admin, date_expiration, statut_compte 
                    FROM admins 
                    WHERE nom = ? AND prenom = ?
                """, (data["nom"], data["prenom"]))

                existing_admin = cursor.fetchone()

                if existing_admin:
                    admin_id, date_expiration, statut_compte = existing_admin
                    
                    # Vérifier si la date d'expiration est dépassée (après le 1er août de l'année actuelle)
                    annee_actuelle = datetime.now().year
                    date_limite = date(annee_actuelle, 8, 1)  # 1er août de l'année actuelle
                    
                    if date_expiration:
                        # Convertir la date string en objet date si nécessaire
                        if isinstance(date_expiration, str):
                            date_expiration = datetime.strptime(date_expiration, '%Y-%m-%d').date()
                        
                        # Vérifier si l'admin est expiré (date d'expiration avant le 1er août)
                        if date_expiration < date_limite:
                            # Remplacer l'appel existant par :
                            reply = self.show_reinscription_dialog_admin(data["nom"], data["prenom"], date_expiration)

                            if reply == QDialog.DialogCode.Accepted:
                                # La réinscription a été traitée dans la fonction
                                conn.close()
                                return
                            else:
                                conn.close()
                                return
                        else:
                            # L'admin existe et n'est pas expiré
                            QMessageBox.warning(self, "Admin existant", 
                                            "Un administrateur avec le même nom et prénom existe déjà et son inscription est encore valide.")
                            conn.close()
                            return
                    else:
                        # Pas de date d'expiration définie, considérer comme existant
                        QMessageBox.warning(self, "Admin existant", 
                                        "Un administrateur avec le même nom et prénom existe déjà dans la base de données.")
                        conn.close()
                        return

                # Vérifier si l'email existe déjà
                cursor.execute("SELECT id_admin FROM admins WHERE email = ?", (data["email"],))
                if cursor.fetchone():
                    QMessageBox.warning(self, "Email existant", 
                                    "Un administrateur avec cet email existe déjà.")
                    conn.close()
                    return
                
                # Vérifier si le numéro CNI existe déjà
                cursor.execute("SELECT id_admin FROM admins WHERE num_cni = ?", (data["num_cni"],))
                if cursor.fetchone():
                    QMessageBox.warning(self, "CNI existant", 
                                    "Un administrateur avec ce numéro de CNI existe déjà.")
                    conn.close()
                    return
                
                # Vérifier si le numéro NNI existe déjà
                cursor.execute("SELECT id_admin FROM admins WHERE num_nni = ?", (data["num_nni"],))
                if cursor.fetchone():
                    QMessageBox.warning(self, "NNI existant", 
                                    "Un administrateur avec ce numéro de NNI existe déjà.")
                    conn.close()
                    return
                
                # Générer le code QR
                qr_data = {
                    "nom": data["nom"],
                    "prenom": data["prenom"],
                    "type": "admin",
                    "email": data["email"],
                    "telephone": data["numero_telephone"],
                    "cni": data["num_cni"],
                    "nni": data["num_nni"],
                    "date_inscription": data["date_inscription"]
                }
                
                qr_code_path = self.qr_data if len(self.qr_data) > 0 else None

                # Insérer dans la table admins
                cursor.execute("""
                    INSERT INTO admins 
                    (nom, prenom, sexe, email, email_second, numero_telephone, numero_telephone_second,
                    date_inscription, date_expiration, num_cni, num_nni, statut_compte, photo_profil,
                    traitee_par, inscrit_sur, qr_code)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    data["nom"], data["prenom"], data["sexe"], 
                    data["email"], data.get("email_second", ""),
                    data["numero_telephone"], data.get("numero_telephone_second", ""),
                    data["date_inscription"], data["date_expiration"],
                    data["num_cni"], data["num_nni"], "actif", 
                    data["photo_profil"], self.user, 
                    data["inscrit_sur"], qr_code_path
                ))
                
                # Par ceci :
                conn.commit()

                QMessageBox.information(self, "Succès", "Administrateur inscrit avec succès.")
                self.accept()

                # Générer le JSON temporaire et QR code
                json_file, json_data = self.generer_json_temporaire("admin", data, cursor.lastrowid)
                qr_code_file = self.generer_qr_code_from_json(json_data) if json_data else None

                # Afficher le dialogue de fiche d'inscription
                self.afficher_dialogue_fiche_inscription("admin", cursor.lastrowid, data, json_file, qr_code_file)

                conn.close()
                logger.info(f"Admin enregistré avec succès: {data['nom']} {data['prenom']}")
                self.accept()
            except Exception as e:
                logger.error(f"Erreur enregistrement admin: {e}")
                QMessageBox.critical(self, "Erreur", f"Erreur lors de l'enregistrement de l'administrateur : {str(e)}")
        
    def get_data(self):
        """Récupère les données du formulaire en fonction du type d'utilisateur"""
        current_index = self.stacked_widget.currentIndex()
        
        if current_index == 0:  # Élève
            # Générer le QR code data
            nom = self.eleve_nom.text().replace(" ", "_").lower()
            prenom = self.eleve_prenom.text().replace(" ", "_").lower()
            date_inscription = self.date_inscription.date().toString("yyyy-MM-dd")
            classe = self.classe.currentText().replace(" ", "_").lower()
            numero = self.numero_classe.currentText().replace(" ", "_")
            self.qr_data = f"{nom}_{prenom}_{date_inscription}_{classe}_{numero}_ELV"
            
            return {
                "type": "élève",
                "nom": self.eleve_nom.text().lower(),
                "prenom": self.eleve_prenom.text().lower(),
                "sexe": self.eleve_sexe.currentText(),
                "numero_telephone": self.eleve_tel.text(),
                "numero_telephone_second": self.eleve_tel_second.text(),
                "nom_parent": self.parent_nom.text(),
                "prenom_parent": self.parent_prenom.text(),
                "numero_telephone_parent": self.parent_tel.text(),
                "numero_telephone_parent_second": self.parent_tel_second.text(),
                "classe": self.classe.currentText(),
                "numero_classe": self.numero_classe.currentText(),
                "date_inscription": self.date_inscription.dateTime().toString("yyyy-MM-dd"),
                "date_expiration": self.date_expiration.dateTime().toString("yyyy-MM-dd"),
                "photo_profil": self.photo_path,
                "qr_code": self.qr_data,
                "user": self.user,
                "inscrit_sur": self.inscription_eleve.currentText().lower()
            }
            
        elif current_index == 1:  # Personnel
            # Générer le QR code data
            nom = self.personnel_nom.text().replace(" ", "_").lower()
            prenom = self.personnel_prenom.text().replace(" ", "_").lower()
            date_inscription = self.date_inscription_p.date().toString("yyyy-MM-dd")
            role = self.role.text().replace(" ", "_")
            self.qr_data = f"{nom}_{prenom}_{date_inscription}_{role}_PER"
            
            return {
                "type": self.type_personnel.currentText(),
                "nom": self.personnel_nom.text().lower(),
                "prenom": self.personnel_prenom.text().lower(),
                "sexe": self.personnel_sexe.currentText(),
                "numero_telephone": self.personnel_tel.text(),
                "numero_telephone_second": self.personnel_tel_second.text(),
                "nom_proche_urgence": self.urgence_nom.text(),
                "numero_telephone_proche": self.urgence_tel.text(),
                "numero_telephone_proche_second": self.urgence_tel_second.text(),
                "date_inscription": self.date_inscription_p.dateTime().toString("yyyy-MM-dd"),
                "date_expiration": self.date_expiration_p.dateTime().toString("yyyy-MM-dd"),
                "role_administrative": self.role.text(),
                "photo_profil": self.photo_path,
                "qr_code": self.qr_data,
                "user": self.user,
                "inscrit_sur": self.inscription_personnel.currentText().lower()
            }
            
        else:  # Admin
            # Générer le QR code data
            nom = self.admin_nom.text().replace(" ", "_").lower()
            prenom = self.admin_prenom.text().replace(" ", "_").lower()
            date_inscription = self.date_inscription_a.date().toString("yyyy-MM-dd")
            num_cni = self.num_cni.text().replace(" ", "_")
            self.qr_data = f"{nom}_{prenom}_{date_inscription}_{num_cni}_ADM"
            
            return {
                "type": "admin",
                "nom": self.admin_nom.text().lower(),
                "prenom": self.admin_prenom.text().lower(),
                "sexe": self.admin_sexe.currentText(),
                "email": self.admin_email.text(),
                "email_second": self.admin_email_second.text(),
                "numero_telephone": self.admin_tel.text(),
                "numero_telephone_second": self.admin_tel_second.text(),
                "date_inscription": self.date_inscription_a.dateTime().toString("yyyy-MM-dd"),
                "date_expiration": self.date_expiration_a.dateTime().toString("yyyy-MM-dd"),
                "num_cni": self.num_cni.text(),
                "num_nni": self.num_nni.text(),
                "photo_profil": self.photo_path,
                "qr_code": self.qr_data,
                "user": self.user,
                "inscrit_sur": self.inscription_admin.currentText().lower()
            }

    def update_expiration_date(self, classe=None):
        """
        Met à jour la date d'expiration en fonction de la classe sélectionnée.

        Accepts:
        - classe: soit le texte de la classe (ex: "Maternelle"), soit l'index (int),
                    soit None (dans ce cas on lit self.classe.currentText()).
        """
        # Récupérer le texte de la classe de manière robuste
        try:
            if isinstance(classe, int):
                # Si on reçoit un index
                nouvelle_classe = self.classe.itemText(classe)
            elif classe is None:
                nouvelle_classe = self.classe.currentText()
            else:
                nouvelle_classe = str(classe)
        except Exception:
            nouvelle_classe = self.classe.currentText() if hasattr(self, "classe") else ""

        nouvelle_classe = nouvelle_classe.strip()

        # Date courante
        today = QDate.currentDate()
        year = today.year()

        # Groupes de classes
        primaire = {"Maternelle", "CP", "CE", "CM"}  # inclut Maternelle ici
        college = {"6ème", "5ème", "4ème", "3ème"}
        # Lycée détecté si le texte commence par "2nde", "1ère" ou "Tles"/"Tle" (tolérance orthographique)
        lycee_prefixes = ("2nde A2", "2nde C",
            "1ère A1", "1ère A2", "1ère C", "1ère D",
            "Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D",
            "Tles E", "Tles F", "Tles G", "Tles H", "BT Compta", "BT Electro", "BT Secretariat-bureau et compta")

        # Choix de la date d'expiration en fonction du niveau
        if nouvelle_classe == "Maternelle":
            if datetime.now().month >= 6:
                expiration_date = QDate(year + 1, 5, 30)
            else :
                expiration_date = QDate(year, 5, 30)
        elif nouvelle_classe in {"CP", "CE", "CM"}:
            # Primaire : 30 juin
            if datetime.now().month >= 7:
                expiration_date = QDate(year + 1, 6, 30)
            else:
                expiration_date = QDate(year, 6, 30)
        elif nouvelle_classe in college:
            # Collège : 31 juillet
            if datetime.now().month >= 8:
                expiration_date = QDate(year + 1, 7, 31)
            else:
                expiration_date = QDate(year, 7, 31)
        elif any(nouvelle_classe.startswith(p) for p in lycee_prefixes) or any(p in nouvelle_classe for p in ("2nde A2", "2nde C","1ère A1", "1ère A2", "1ère C", "1ère D","Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D", "Tles E", "Tles F", "Tles G", "Tles H", "BT Compta", "BT Electro", "BT Secretariat-bureau et compta")):
            # Lycée : 31 août
            if datetime.now().month >= 9:
                expiration_date = QDate(year + 1, 8, 31)
            else:
                expiration_date = QDate(year, 8, 31)
        else:
            # Par défaut : 31 août (sécurité)
            if datetime.now().month >= 9:
                expiration_date = QDate(year + 1, 8, 31)
            else:
                expiration_date = QDate(year, 8, 31)

        # Si la date calculée est antérieure à aujourd'hui, ajouter une année
        if expiration_date < today:
            expiration_date = expiration_date.addYears(1)

        # Appliquer la date et bloquer la modification manuelle
        try:
            self.date_expiration.setDate(expiration_date)
            self.date_expiration.setEnabled(False)
        except Exception as e:
            # En cas de problème (widget absent), on log et on ignore
            logger.error("update_expiration_date error:", e)

    def expiration_date(self):
        """Retourne la date d'expiration"""
        # Par défaut : 31 août (sécurité)
        if datetime.now().month >= 9:
            expiration_date = QDate(QDate.currentDate().year() + 1, 8, 31)
        else:
            expiration_date = QDate(QDate.currentDate().year(), 8, 31)

        return expiration_date

    def afficher_code_json_reinscription(self, dialog):
        """Affiche le QR code du JSON pour l'inscription Android"""
        # Préparer les données pour le JSON
        json_data = {
            "eleve": {
                "id_eleve": dialog.eleve_id,
                "nom": dialog.eleve_dict['nom'],
                "prenom": dialog.eleve_dict['prenom'],
                "sexe": dialog.eleve_dict['sexe'],
                "numero_telephone": self.tel_edit.text(),
                "numero_telephone_second": self.tel_second_edit.text(),
                "nom_parent": self.parent_nom_edit.text(),
                "prenom_parent": self.parent_prenom_edit.text(),
                "numero_telephone_parent": self.parent_tel_edit.text(),
                "numero_telephone_parent_second": self.parent_tel_second_edit.text(),
                "date_inscription": self.date_inscription_edit.date().toString("yyyy-MM-dd"),
                "date_expiration": self.date_expiration_edit.date().toString("yyyy-MM-dd"),
                "statut_compte": "actif",
                "photo_profil": dialog.eleve_dict.get('photo_profil', ''),
                "traitee_par": self.user,
                "inscrit_sur": self.inscrit_sur_combo.currentText()
            },
            "classe": {
                "nom_classe": self.classe_combo.currentText(),
                "numero_classe": int(self.numero_classe_edit.text()) if self.numero_classe_edit.text() else None
            }
        }
        
        # Convertir le JSON en string
        json_string = json.dumps(json_data, ensure_ascii=False)
        
        # Afficher le QR code dans un dialogue
        qr_dialog = QDialog(self)
        qr_dialog.setWindowTitle("QR Code pour Android")
        qr_dialog.setMinimumSize(400, 500)
        
        layout = QVBoxLayout()
        
        label = QLabel("Scannez ce QR code avec l'application Android:")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        
        # Générer le QR code
        try:
            import qrcode
            from io import BytesIO
            from PIL.ImageQt import ImageQt
            
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(json_string)
            qr.make(fit=True)
            
            qr_img = qr.make_image(fill_color="black", back_color="white")
            
            # Convertir PIL Image to QPixmap
            qimage = ImageQt(qr_img)
            pixmap = QPixmap.fromImage(qimage)
            
            # Afficher le QR code
            qr_label = QLabel()
            qr_label.setPixmap(pixmap.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio))
            qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(qr_label)
            
        except ImportError:
            error_label = QLabel("Erreur: La bibliothèque qrcode n'est pas installée")
            error_label.setStyleSheet("color: red;")
            layout.addWidget(error_label)
        
        # Informations résumées
        info_label = QLabel(
            f"Élève: {dialog.eleve_dict['nom']} {dialog.eleve_dict['prenom']}\n"
            f"Classe: {self.classe_combo.currentText()}\n"
            f"Téléphone: {self.tel_edit.text()}\n"
            f"Date expiration: {self.date_expiration_edit.date().toString('dd/MM/yyyy')}"
        )
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info_label)
        
        btn_layout = QHBoxLayout()
        btn_continuer = QPushButton("Continuer vers la fiche d'inscription")
        btn_annuler = QPushButton("Annuler")
        
        btn_layout.addWidget(btn_continuer)
        btn_layout.addWidget(btn_annuler)
        layout.addLayout(btn_layout)
        
        qr_dialog.setLayout(layout)
        
        def continuer_vers_fiche():
            qr_dialog.accept()
            self.proceder_reinscription(dialog)
        
        def annuler_qr():
            qr_dialog.reject()
        
        btn_continuer.clicked.connect(continuer_vers_fiche)
        btn_annuler.clicked.connect(annuler_qr)
        
        qr_dialog.exec()

    def generer_json_temporaire(self, type_utilisateur, data, user_id):
        """Génère un fichier JSON temporaire avec toutes les données de l'utilisateur"""
        try:
            # Créer la structure JSON selon le type d'utilisateur
            if type_utilisateur == "eleve":
                json_data = {
                    "type": "eleve",
                    "id": user_id,
                    "nom": data["nom"],
                    "prenom": data["prenom"],
                    "sexe": data["sexe"],
                    "telephone": data["numero_telephone"],
                    "telephone_secondaire": data.get("numero_telephone_second", ""),
                    "nom_parent": data["nom_parent"],
                    "prenom_parent": data["prenom_parent"],
                    "telephone_parent": data["numero_telephone_parent"],
                    "telephone_parent_secondaire": data.get("numero_telephone_parent_second", ""),
                    "classe": data["classe"],
                    "numero_classe": data["numero_classe"],
                    "date_inscription": data["date_inscription"],
                    "date_expiration": data["date_expiration"],
                    "statut": "actif",
                    "inscrit_sur": data["inscrit_sur"],
                    "qr_code": data["qr_code"],
                    "traite_par": self.user,
                    "date_generation": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            elif type_utilisateur == "personnel":
                json_data = {
                    "type": data["type"],
                    "id": user_id,
                    "nom": data["nom"],
                    "prenom": data["prenom"],
                    "sexe": data["sexe"],
                    "telephone": data["numero_telephone"],
                    "telephone_secondaire": data.get("numero_telephone_second", ""),
                    "nom_proche": data.get("nom_proche_urgence", ""),
                    "telephone_proche": data.get("numero_telephone_proche", ""),
                    "telephone_proche_secondaire": data.get("numero_telephone_proche_second", ""),
                    "role_administratif": data["role_administrative"],
                    "date_inscription": data["date_inscription"],
                    "date_expiration": data["date_expiration"],
                    "statut": "actif",
                    "inscrit_sur": data["inscrit_sur"],
                    "qr_code" : data["qr_code"],
                    "traite_par": self.user,
                    "date_generation": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            else:  # admin
                json_data = {
                    "type": "admin",
                    "id": user_id,
                    "nom": data["nom"],
                    "prenom": data["prenom"],
                    "sexe": data["sexe"],
                    "email": data["email"],
                    "email_secondaire": data.get("email_second", ""),
                    "telephone": data["numero_telephone"],
                    "telephone_secondaire": data.get("numero_telephone_second", ""),
                    "cni": data["num_cni"],
                    "nni": data["num_nni"],
                    "date_inscription": data["date_inscription"],
                    "date_expiration": data["date_expiration"],
                    "statut": "actif",
                    "inscrit_sur": data["inscrit_sur"],
                    "qr_code" : data["qr_code"],
                    "traite_par": self.user,
                    "date_generation": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
            
            # Créer un fichier temporaire
            temp_dir = tempfile.gettempdir()
            temp_file = os.path.join(temp_dir, f"inscription_{type_utilisateur}_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
            
            # Sauvegarder le JSON
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, indent=2, ensure_ascii=False)
            
            return temp_file, json_data
            
        except Exception as e:
            logger.error(f"Erreur génération JSON: {e}")
            return None, None

    def generer_qr_code_from_json(self, json_data):
        """Génère un QR code à partir des données JSON"""
        try:
            import qrcode
            
            # Convertir le JSON en string
            json_string = json.dumps(json_data, ensure_ascii=False)
            
            # Générer le QR code
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(json_string)
            qr.make(fit=True)
            
            qr_img = qr.make_image(fill_color="black", back_color="white")
            
            # Sauvegarder temporairement
            temp_dir = tempfile.gettempdir()
            temp_qr_file = os.path.join(temp_dir, f"qr_code_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            qr_img.save(temp_qr_file)
            
            return temp_qr_file
            
        except ImportError:
            logger.warning("Bibliothèque qrcode non installée")
            return None
        except Exception as e:
            logger.error(f"Erreur génération QR code: {e}")
            return None

    def afficher_dialogue_fiche_inscription(self, type_utilisateur, user_id, data, json_file_path, qr_code_path):
        """Affiche un dialogue avec le QR code et un bouton pour télécharger la fiche d'inscription"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Inscription réussie - Fiche d'inscription")
        dialog.setMinimumSize(550, 750)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
            QPushButton {
                border-radius: 8px;
                font-weight: bold;
                min-height: 40px;
            }
        """)
        
        # Layout principal
        main_layout = QVBoxLayout(dialog)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # En-tête fixe
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38A169, stop:1 #2F855A);
                border-bottom: 3px solid #276749;
            }
        """)
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        titre = QLabel("✅ INSCRIPTION EFFECTUÉE AVEC SUCCÈS")
        titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titre.setStyleSheet("font-size: 18px; font-weight: bold; color: white; letter-spacing: 1px;")
        header_layout.addWidget(titre)
        
        main_layout.addWidget(header_frame)
        
        # Scroll Area pour le contenu
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #F7FAFC;
            }
            QScrollBar:vertical {
                width: 10px;
                background: #F7FAFC;
            }
            QScrollBar::handle:vertical {
                background: #CBD5E0;
                border-radius: 5px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #A0AEC0;
            }
        """)
        
        # Widget conteneur du scroll
        content_widget = QWidget()
        content_widget.setObjectName("content_widget")
        content_widget.setStyleSheet("#content_widget { background-color: #F7FAFC; }")
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(15)
        
        # === Section Informations ===
        info_group = QGroupBox("Informations de l'utilisateur")
        info_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 13px;
                color: #2C5282;
                border: 2px solid #E2E8F0;
                border-radius: 10px;
                margin-top: 15px;
                padding-top: 10px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 8px;
                background-color: white;
            }
        """)
        info_layout = QVBoxLayout(info_group)
        info_layout.setContentsMargins(15, 20, 15, 15)
        
        info_label = QLabel(
            f"<b>Type:</b> {type_utilisateur.capitalize()}<br>"
            f"<b>Nom:</b> {data['nom'].upper()} {data['prenom'].capitalize()}<br>"
            f"<b>ID:</b> {user_id}<br>"
            f"<b>Date:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}"
        )
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info_label.setStyleSheet("font-size: 14px; color: #2D3748;")
        info_layout.addWidget(info_label)
        
        content_layout.addWidget(info_group)
        
        # === Section QR Code ===
        qr_group = QGroupBox("Code QR")
        qr_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 13px;
                color: #2C5282;
                border: 2px solid #E2E8F0;
                border-radius: 10px;
                margin-top: 15px;
                padding-top: 10px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 8px;
                background-color: white;
            }
        """)
        qr_layout = QVBoxLayout(qr_group)
        qr_layout.setContentsMargins(15, 20, 15, 15)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        if qr_code_path and os.path.exists(qr_code_path):
            qr_frame = QFrame()
            qr_frame.setStyleSheet("""
                QFrame {
                    background-color: white;
                    border: 3px solid #38A169;
                    border-radius: 15px;
                    padding: 10px;
                }
            """)
            qr_frame.setFixedSize(320, 320)
            qr_frame_layout = QVBoxLayout(qr_frame)
            qr_frame_layout.setContentsMargins(0, 0, 0, 0)
            
            qr_label = QLabel()
            pixmap = QPixmap(qr_code_path)
            qr_label.setPixmap(pixmap.scaled(280, 280, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_frame_layout.addWidget(qr_label)
            
            qr_layout.addWidget(qr_frame, alignment=Qt.AlignmentFlag.AlignCenter)
            
            qr_info = QLabel("📱 Scannez ce code avec l'application BookFlow")
            qr_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_info.setStyleSheet("color: #4A5568; font-style: italic; font-size: 12px; margin-top: 10px;")
            qr_layout.addWidget(qr_info)
        else:
            qr_error = QLabel("❌ QR Code non généré")
            qr_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_error.setStyleSheet("color: #C53030; font-weight: bold; font-size: 14px; padding: 20px;")
            qr_layout.addWidget(qr_error)
        
        content_layout.addWidget(qr_group)
        
        # Spacer
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area, 1)
        
        # === Footer avec boutons ===
        footer_frame = QFrame()
        footer_frame.setStyleSheet("background-color: white; border-top: 2px solid #E2E8F0;")
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(20, 15, 20, 15)
        footer_layout.setSpacing(10)
        
        btn_fiche = QPushButton("📄 Télécharger fiche")
        btn_fiche.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
            }
            QPushButton:hover {
                background-color: #388E3C;
            }
        """)
        footer_layout.addWidget(btn_fiche)
        
        btn_json = QPushButton("🔍 Voir JSON")
        btn_json.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        footer_layout.addWidget(btn_json)
        
        btn_fermer = QPushButton("✕ Fermer")
        btn_fermer.setStyleSheet("""
            QPushButton {
                background-color: #718096;
                color: white;
            }
            QPushButton:hover {
                background-color: #4A5568;
            }
        """)
        footer_layout.addWidget(btn_fermer)
        
        main_layout.addWidget(footer_frame)
        
        def telecharger_fiche():
            try:
                if type_utilisateur == "eleve":
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog, "Enregistrer la fiche d'inscription", 
                        f"fiche_inscription_eleve_{data['nom']}_{data['prenom']}.pdf", 
                        "PDF Files (*.pdf)"
                    )
                    if file_path:
                        self.fiche_d_inscription_eleve(user_id, file_path)
                elif type_utilisateur == "personnel":
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog, "Enregistrer la fiche d'inscription", 
                        f"fiche_inscription_{data['type']}_{data['nom']}_{data['prenom']}.pdf", 
                        "PDF Files (*.pdf)"
                    )
                    if file_path:
                        self.fiche_d_inscription_personnel(user_id, file_path)
                else:  # admin
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog, "Enregistrer la fiche d'inscription", 
                        f"fiche_inscription_admin_{data['nom']}_{data['prenom']}.pdf", 
                        "PDF Files (*.pdf)"
                    )
                    if file_path:
                        self.fiche_d_inscription_admin(user_id, file_path)
            except Exception as e:
                QMessageBox.critical(dialog, "Erreur", f"Erreur lors de la génération de la fiche: {str(e)}")
        
        def voir_json():
            try:
                if json_file_path and os.path.exists(json_file_path):
                    with open(json_file_path, 'r', encoding='utf-8') as f:
                        json_content = f.read()
                    
                    json_dialog = QDialog(dialog)
                    json_dialog.setWindowTitle("Données JSON")
                    json_dialog.setMinimumSize(600, 500)
                    json_dialog.setStyleSheet("background-color: #1A202C;")
                    
                    layout_json = QVBoxLayout(json_dialog)
                    layout_json.setContentsMargins(15, 15, 15, 15)
                    
                    text_edit = QTextEdit()
                    text_edit.setPlainText(json_content)
                    text_edit.setReadOnly(True)
                    text_edit.setStyleSheet("""
                        QTextEdit {
                            font-family: 'Consolas', 'Monaco', monospace;
                            font-size: 12px;
                            background-color: #2D3748;
                            color: #68D391;
                            border: none;
                            border-radius: 8px;
                            padding: 15px;
                        }
                    """)
                    layout_json.addWidget(text_edit)
                    
                    btn_fermer_json = QPushButton("Fermer")
                    btn_fermer_json.setStyleSheet("""
                        QPushButton {
                            background-color: #4299E1;
                            color: white;
                            padding: 10px;
                            border-radius: 5px;
                            font-weight: bold;
                        }
                    """)
                    btn_fermer_json.clicked.connect(json_dialog.accept)
                    layout_json.addWidget(btn_fermer_json)
                    
                    json_dialog.exec()
            except Exception as e:
                QMessageBox.warning(dialog, "Erreur", f"Impossible d'afficher le JSON: {str(e)}")
        
        
        def fermer():
            dialog.accept()
        
        btn_fiche.clicked.connect(telecharger_fiche)
        btn_json.clicked.connect(voir_json)
        btn_fermer.clicked.connect(fermer)
        
        return dialog.exec()

    def generate_professional_fiche_pdf(self, user_data, user_type, file_path):
        """
        Génère une fiche d'inscription professionnelle et artistique au format PDF.
        Inspiré du design 'Facture Amende' avec header coloré et blocs arrondis.
        """
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.colors import HexColor
        from reportlab.pdfgen import canvas
        from reportlab.lib import colors
        from reportlab.lib.utils import ImageReader
        import textwrap
        
        try:
            c = canvas.Canvas(file_path, pagesize=A4)
            width, height = A4
            
            # === DÉFINITION DES COULEURS ===
            if user_type == 'eleve':
                primary_color = HexColor("#2F855A")      # Vert Forêt
                accent_color = HexColor("#48BB78")       # Vert Clair
                light_bg = HexColor("#F0FFF4")           # Vert très pâle
            elif user_type in ('personnel', 'enseignant'):
                primary_color = HexColor("#DD6B20")      # Orange Brûlé
                accent_color = HexColor("#ED8936")       # Orange Vif
                light_bg = HexColor("#FFFAF0")           # Orange très pâle
            else: # admin ou défaut
                primary_color = HexColor("#C53030")      # Rouge Profond
                accent_color = HexColor("#F56565")       # Rouge Clair
                light_bg = HexColor("#FFF5F5")           # Rouge très pâle

            text_dark = HexColor("#2D3748")
            text_muted = HexColor("#718096")
            white = colors.white

            # --- FONCTIONS UTILITAIRES DESSIN ---
            def draw_header(title, subtitle):
                # Bande supérieure
                c.setFillColor(primary_color)
                c.rect(0, height - 120, width, 120, fill=True, stroke=False)
                
                # Accent coloré en bas du header
                c.setFillColor(accent_color)
                c.rect(0, height - 125, width, 8, fill=True, stroke=False)
                
                # Titre
                c.setFillColor(white)
                c.setFont("Times-Bold", 28)
                c.drawString(50, height - 55, title)
                
                # Sous-titre
                c.setFont("Times-Roman", 14)
                c.drawString(50, height - 80, subtitle)
                
                # Logo/Date à droite
                c.setFont("Times-Bold", 12)
                today = datetime.now().strftime("%d/%m/%Y")
                c.drawRightString(width - 50, height - 70, f"Date: {today}")

            def draw_footer(page_num):
                # Ligne séparation
                c.setStrokeColor(light_bg)
                c.setLineWidth(1)
                c.line(50, 60, width - 50, 60)
                
                # Texte
                c.setFillColor(text_muted)
                c.setFont("Times-Roman", 8)
                c.drawCentredString(width / 2, 45, "BookFlow Manager • Système de Gestion Bibliothécaire")
                c.drawCentredString(width / 2, 35, "Ce document est une fiche officielle d'inscription. Merci de le conserver.")
                
                # Pagination
                c.drawRightString(width - 50, 45, f"Page {page_num}/2")

            # ================= PAGE 1 =================
            
            type_label = "ÉLÈVE" if user_type == 'eleve' else user_type.upper()
            draw_header("FICHE D'INSCRIPTION", f"Profil : {type_label}")
            
            y_pos = height - 180
            
            # --- BLOC : IDENTITÉ (Gauche) ---
            # Hauteur adaptée selon le type (plus d'infos pour eleve)
            box_height = 220 if user_type == 'eleve' else (220 if user_type == 'admin' else 190)
            # Le y du roundRect est le bas du rectangle
            # On veut garder le sommet aligné à y_pos - 10 (marge)
            # y_rect_top = y_pos + 10 => y_rect_bottom = y_rect_top - box_height
            
            # Cadre arrondi
            c.setFillColor(light_bg)
            # Ajustement dynamique du bas du cadre
            rect_y = (y_pos + 10) - box_height
            c.roundRect(50, rect_y, 320, box_height, 10, fill=True, stroke=False)
            
            c.setFillColor(primary_color)
            c.setFont("Times-Bold", 12)
            c.drawString(70, y_pos - 15, "INFORMATIONS PERSONNELLES")
            
            # Contenu Identité
            c.setFillColor(text_dark)
            c.setFont("Times-Roman", 11)
            
            # Construction dynamique selon le type (aligné sur la base de données)
            info_lines = [
                ("Nom", user_data.get('nom', '').upper()),
                ("Prénom", user_data.get('prenom', '').title()),
                ("Sexe", user_data.get('sexe', '')),
            ]
            
            if user_type == 'admin':
                # Admins : email, email_second, téléphone, CNI, NNI
                info_lines.append(("Email", user_data.get('email', '')))
                if user_data.get('email_second'):
                    info_lines.append(("Email 2", user_data.get('email_second', '')))
                info_lines.append(("Téléphone", user_data.get('numero_telephone', '')))
                if user_data.get('numero_telephone_second'):
                    info_lines.append(("Tél. 2", user_data.get('numero_telephone_second', '')))
                info_lines.append(("CNI", user_data.get('num_cni', '')))
                if user_data.get('num_nni'):
                    info_lines.append(("NNI", str(user_data.get('num_nni', ''))))
            elif user_type == 'eleve':
                # Élèves : téléphone, classe (pas d'email ni date_naissance en BD)
                info_lines.append(("Téléphone", user_data.get('numero_telephone', '')))
                if user_data.get('numero_telephone_second'):
                    info_lines.append(("Tél. 2", user_data.get('numero_telephone_second', '')))
                info_lines.append(("Classe", f"{user_data.get('nom_classe', '')} {user_data.get('numero_classe', '')}"))
            else:
                # Personnel/Enseignant : téléphone, type, rôle (pas d'email en BD)
                info_lines.append(("Téléphone", user_data.get('numero_telephone', '')))
                if user_data.get('numero_telephone_second'):
                    info_lines.append(("Tél. 2", user_data.get('numero_telephone_second', '')))
                info_lines.append(("Type", user_data.get('type_utilisateur', '').title()))
                if user_data.get('role_administrative'):
                    info_lines.append(("Rôle", user_data.get('role_administrative', '')))

            iy = y_pos - 45
            for label, val in info_lines:
                c.setFillColor(text_muted)
                c.setFont("Times-Roman", 10)
                c.drawString(70, iy, f"{label}:")
                
                c.setFillColor(text_dark)
                c.setFont("Times-Bold", 11)
                # Gestion texte long
                val_disp = str(val)[:30] + "..." if len(str(val)) > 30 else str(val)
                c.drawString(150, iy, val_disp)
                iy -= 20

            # --- BLOC : PHOTO (Droite) ---
            # Cadre photo
            c.setStrokeColor(primary_color)
            c.setLineWidth(2)
            c.rect(width - 200, y_pos - 140, 130, 150, stroke=True, fill=False)
            
            # Image
            photo_path = user_data.get('photo_profil')
            if photo_path and os.path.exists(photo_path):
                try:
                    # Charger image et garder ratio
                    img = ImageReader(photo_path)
                    iw, ih = img.getSize()
                    aspect = ih / float(iw)
                    
                    display_w = 126
                    display_h = 146
                    
                    # Centrer l'image dans le cadre
                    c.drawImage(img, width - 198, y_pos - 138, width=display_w, height=display_h, preserveAspectRatio=True, anchor='c')
                except Exception:
                    c.drawCentredString(width - 135, y_pos - 70, "Erreur Image")
            else:
                c.setFillColor(text_muted)
                c.setFont("Times-Roman", 10)
                c.drawCentredString(width - 135, y_pos - 70, "PHOTO")
                c.drawCentredString(width - 135, y_pos - 85, "NON DISPONIBLE")

            # --- BLOC : DÉTAILS COMPLÉMENTAIRES / PARENT ---
            # Ajustement si le bloc identité est plus grand, on descend le bloc suivant
            # Différence de hauteur = box_height - 170 (standard)
            # Offset standard = 200. On ajoute la différence.
            height_diff = box_height - 170
            y_pos -= (200 + height_diff) # Descendre dynamiquement
            
            c.setFillColor(light_bg)
            c.roundRect(50, y_pos - 150, width - 100, 160, 10, fill=True, stroke=False)
            
            c.setFillColor(primary_color)
            c.setFont("Times-Bold", 12)
            
            title_comp = "CONTACTS & PARENTS" if user_type == 'eleve' else "CONTACT URGENCE & STATUT"
            c.drawString(70, y_pos - 15, title_comp)
            
            c.setFillColor(text_dark)
            comp_lines = []
            
            if user_type == 'eleve':
                prenom_p = user_data.get('prenom_parent', '')
                initiale_prenom_p = f"{prenom_p.split()[0][0]}." if prenom_p.strip() else ""
                comp_lines = [
                    ("Parent/Tuteur", f"{user_data.get('nom_parent', '')} {initiale_prenom_p}"),
                    ("Tél. Parent", user_data.get('numero_telephone_parent', '')),
                ]
                if user_data.get('numero_telephone_parent_second'):
                    comp_lines.append(("Tél. Parent 2", user_data.get('numero_telephone_parent_second', '')))
            elif user_type in ('personnel', 'enseignant'):
                comp_lines = [
                    ("Proche (Urgence)", user_data.get('nom_proche_urgence', '')),
                    ("Tél. Proche", user_data.get('numero_telephone_proche', '')),
                ]
                if user_data.get('numero_telephone_proche_second'):
                    comp_lines.append(("Tél. Proche 2", user_data.get('numero_telephone_proche_second', '')))
            
            # Infos système (pour tous les types)
            comp_lines.append(("Date Inscription", str(user_data.get('date_inscription', ''))))
            comp_lines.append(("Expiration", str(user_data.get('date_expiration', ''))))
            comp_lines.append(("Statut Compte", user_data.get('statut_compte', '')))
            comp_lines.append(("Inscrit sur", user_data.get('inscrit_sur', '').title()))
            comp_lines.append(("Traité par", user_data.get('traitee_par', '')))
            
            iy = y_pos - 45
            x_left = 70
            x_right = 300
            
            for i, (label, val) in enumerate(comp_lines):
                # Colonne gauche ou droite
                current_x = x_left if i < 3 else x_right
                current_y = iy if i < 3 else iy + ((i-3)*20) # Reset Y pour 2eme colonne si besoin
                if i == 3: current_y = iy # Reset Y pour début colonne droite
                elif i > 3: current_y = iy - ((i-3)*20)
                else: current_y = iy - (i*20)

                c.setFillColor(text_muted)
                c.setFont("Times-Roman", 10)
                c.drawString(current_x, current_y, f"{label}:")
                
                c.setFillColor(text_dark)
                c.setFont("Times-Bold", 11)
                c.drawString(current_x + 90, current_y, str(val))

            # --- SECTION QR CODE (Bas de page) ---
            # On remonte légèrement y_qr mais on descend le contenu
            y_qr = 180 
            
            c.setStrokeColor(text_muted)
            c.setLineWidth(1)
            c.setDash(4, 4) # Ligne pointillée
            c.line(0, y_qr + 60, width, y_qr + 60) # Note: Ligne de découpe fixe
            c.setDash([], 0) # Reset dash
            
            c.setFillColor(text_dark)
            c.setFont("Times-Roman", 8)
            c.drawCentredString(width/2, y_qr + 65, "✂ -- Découper ici pour la carte provisoire -- ✂")
            
            # Contenu Carte SANS CADRE
            # QR Code Image AGRANDI + DESCENDU
            qr_y_offset = -20 # Décalage vers le bas demandé
            qr_img_y = y_qr - 80 + qr_y_offset # 100 - 20 = 80
            
            if user_data.get('qr_code'):
                try:
                    qr = qrcode.QRCode(box_size=10, border=1)
                    qr.add_data(user_data['qr_code'])
                    qr.make(fit=True)
                    qr_img = qr.make_image(fill_color="black", back_color="white")
                    temp_qr = "temp_qr_artistic.png"
                    qr_img.save(temp_qr)
                    
                    # Taille augmentée : 150x150
                    c.drawImage(temp_qr, 50, qr_img_y, width=150, height=150)
                    if os.path.exists(temp_qr): os.remove(temp_qr)
                except:
                    pass
            
            # Texte Carte Décalé (Aussi vers le bas pour aligner avec QR)
            text_y_base = y_qr + qr_y_offset
            
            c.setFillColor(primary_color)
            c.setFont("Times-Bold", 20) # Plus gros
            c.drawString(220, text_y_base + 30, f"{user_data.get('nom', '').upper()} {user_data.get('prenom', '').title()}")
            
            c.setFillColor(accent_color)
            c.setFont("Times-Bold", 16)
            c.drawString(220, text_y_base + 5, type_label)
            
            c.setFillColor(text_muted)
            c.setFont("Times-Roman", 12)
            c.drawString(220, text_y_base - 20, f"ID: {str(user_data.get('qr_code', 'N/A')[0: 35] + '_') if user_data.get('qr_code', 'N/A') != 'N/A' else 'N/A'}")
            c.drawString(220, text_y_base - 40, "Carte strictement personnelle.")
            
            draw_footer(1)
            c.showPage() # Fin Page 1

            # ================= PAGE 2 =================
            
            draw_header("CONDITIONS & SIGNATURES", "Règlement Intérieur et Validation")
            
            y_pos = height - 160
            
            # --- BLOC : RÈGLEMENT ---
            c.setFillColor(light_bg)  # Fond coloré léger
            c.rect(50, y_pos - 350, width - 100, 350, fill=True, stroke=False)
            
            c.setFillColor(primary_color)
            c.setFont("Times-Bold", 14)
            c.drawCentredString(width/2, y_pos - 30, "ENGAGEMENT DE L'USAGER")
            
            c.setFillColor(text_dark)
            c.setFont("Times-Roman", 11)
            
            rules = [
                "1. La carte de lecteur est strictement personnelle et obligatoire pour tout emprunt.",
                "2. L'usager est responsable des documents empruntés sous son nom jusqu'à leur retour.",
                "3. Tout document perdu ou détérioré devra être remplacé ou remboursé.",
                "4. Le respect du silence et des lieux est impératif au sein de la bibliothèque.",
                "5. Les délais de prêt doivent être respectés sous peine de pénalités de retard.",
                "6. Il est interdit de manger, boire ou téléphoner dans les salles de lecture."
            ]
            
            ry = y_pos - 70
            for rule in rules:
                lines = textwrap.wrap(rule, width=90) 
                for line in lines:
                    c.drawString(80, ry, line)
                    ry -= 15 # Espacement réduit
                ry -= 8 # Espacement entre paragraphes réduit
            
            c.setFont("Times-Italic", 10)
            c.drawCentredString(width/2, ry - 20, "En signant ce document, je déclare accepter ce règlement sans réserve.")

            # --- BLOC : SIGNATURES (Remonté) ---
            # Doit être au dessus de la zone de découpe (y=240 env). 
            # On remonte tout le bloc.
            y_sig = 400 # Remonté significativement (était 250)
            
            c.setFillColor(primary_color)
            c.setFont("Times-Bold", 12)
            c.drawString(50, y_sig, f"Fait à Saint-Exupéry, le {datetime.now().strftime('%d/%m/%Y')}")
            
            y_sig -= 40
            
            # Cadres signatures
            c.setStrokeColor(text_muted)
            c.setLineWidth(1)
            c.setDash(1, 0)
            
            # Cadre gauche (Usager)
            c.rect(50, y_sig - 100, 220, 100)
            c.setFillColor(text_dark)
            c.setFont("Times-Bold", 10)
            c.drawString(60, y_sig - 15, f"Signature {type_label.title()}")
            c.setFont("Times-Italic", 8)
            c.drawString(60, y_sig - 25, "(Précédée de la mention 'Lu et approuvé')")

            # Cadre droite (Admin)
            c.rect(width - 270, y_sig - 100, 220, 100)
            c.setFillColor(text_dark)
            c.setFont("Times-Bold", 10)
            c.drawString(width - 260, y_sig - 15, "Visa du Bibliothécaire")
            c.setFont("Times-Italic", 8)
            c.drawString(width - 260, y_sig - 25, "(Cachet et Signature)")

            draw_footer(2)
            c.save()
            
            # Enregistrer le chemin (optionnel, selon besoin log)
            logger.info(f"PDF Fiche généré: {file_path}")
            
             # Message de succès (si appelé par l'UI, pas par le test automatique silencieux)
            if self.isVisible(): 
                QMessageBox.information(self, "Succès", f"Fiche PDF générée :\n{file_path}\n(Design Artistique Appliqué)")
            
            # Ouvrir le fichier
            if os.name == 'nt' and os.path.exists(file_path):
                try:
                    os.startfile(file_path)
                except:
                    pass
                
        except Exception as e:
            logger.error(f"Erreur build PDF Artistique: {e}")
            import traceback
            traceback.print_exc()
            if self.isVisible():
                QMessageBox.critical(self, "Erreur", f"Erreur génération PDF : {e}")

    def fiche_d_inscription_eleve(self, eleve_id, file_path):
        """Wrapper pour élève"""
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT e.*, c.nom_classe, c.numero_classe 
                FROM eleves e
                LEFT JOIN classes c ON c.id_utilisateur_second = e.id_eleve
                WHERE e.id_eleve = ?
            """, (eleve_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                self.generate_professional_fiche_pdf(dict(row), 'eleve', file_path)
        except Exception as e:
             QMessageBox.critical(self, "Erreur", f"Erreur génération fiche élève : {str(e)}")

    def fiche_d_inscription_personnel(self, personnel_id, file_path):
        """Wrapper pour personnel/enseignant"""
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT u.*, d.role_administrative
                FROM utilisateurs u
                LEFT JOIN departements d ON d.id_personnel = u.id_utilisateur
                WHERE u.id_utilisateur = ?
            """, (personnel_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                user_type = row['type_utilisateur'] # 'personnel' ou 'enseignant'
                self.generate_professional_fiche_pdf(dict(row), user_type, file_path)
        except Exception as e:
             QMessageBox.critical(self, "Erreur", f"Erreur génération fiche personnel : {str(e)}")

    def fiche_d_inscription_admin(self, admin_id, file_path):
        """Wrapper pour admin"""
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM admins WHERE id_admin = ?", (admin_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                self.generate_professional_fiche_pdf(dict(row), 'admin', file_path)
        except Exception as e:
             QMessageBox.critical(self, "Erreur", f"Erreur génération fiche admin : {str(e)}")
