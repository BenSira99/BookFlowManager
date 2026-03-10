# Page_de_connexion.py
"""Page de connexion de l'application BookFlow Manager"""

import sys
import os
import re
import platform
import time
import sqlite3
from datetime import datetime
from pathlib import Path
import bcrypt
from bcrypt import *
import cv2
import numpy as np
# PySide6 imports spécifiques
from PySide6.QtGui import *
from PySide6.QtCore import *
from PySide6.QtWidgets import *

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = Path(__file__).resolve().parent.parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

class PagedeConnexion(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BookFlow Manager - Connexion")
        self.setFixedSize(900, 600)
        self.setSizeIncrement(900, 600)
        self.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), '../../Assets/Icon/bookflow_manager.ico')))

        # Central widget et layout principal
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Panneau gauche (logo, titre)
        self.left_panel = QFrame()
        self.left_panel.setFixedWidth(350)
        self.left_panel.setStyleSheet("""
            QFrame {
                background-color: #1A365D;
                border: none;
            }
        """)
        self.setup_left_panel()

        # Panneau droit (formulaires)
        self.right_panel = QFrame()
        self.right_panel.setStyleSheet("""
            QFrame {
                background-color: #F7FAFC;
                border: none;
            }
        """)
        self.right_panel_layout = QVBoxLayout(self.right_panel)
        self.right_panel_layout.setContentsMargins(50, 50, 50, 50)
        self.right_panel_layout.setSpacing(0)

        # QStackedWidget pour les formulaires
        self.stacked_widget = QStackedWidget()
        self.right_panel_layout.addWidget(self.stacked_widget)

        # Ajout des panneaux au layout principal
        self.main_layout.addWidget(self.left_panel)
        self.main_layout.addWidget(self.right_panel)

        # Création des pages du QStackedWidget
        self.page_connexion = self.create_connexion_page()
        self.page_inscription = self.create_inscription_page()
        self.stacked_widget.addWidget(self.page_connexion)
        self.stacked_widget.addWidget(self.page_inscription)

    def setup_left_panel(self):
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Logo
        bg_path = os.path.join(os.path.dirname(__file__), '../../Assets/Images/Logo/bookflow_manager.png')
        bg_path = os.path.normpath(bg_path).replace("\\", "/")
        self.logo_widget = QLabel()
        self.logo_widget.setFixedSize(200, 200)
        self.logo_widget.setStyleSheet("background-color: #1A365D; border-radius: 20px;")
        
        if os.path.exists(bg_path):
            pixmap = QPixmap(bg_path)
            if not pixmap.isNull():
                pixmap = pixmap.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.logo_widget.setPixmap(pixmap)
                self.logo_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Titre
        title_label = QLabel("BookFlow Manager")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("""
            QLabel {
                color: #F7FAFC;
                font-family: 'Montserrat';
                font-size: 28px;
                font-weight: bold;
                margin-top: 20px;
            }
        """)

        # Sous-titre
        subtitle_label = QLabel("Système de Gestion de Bibliothèque")
        subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle_label.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                font-family: 'Open Sans';
                font-size: 16px;
            }
        """)

        # Conteneur pour centrer le logo
        logo_container = QWidget()
        logo_layout = QHBoxLayout(logo_container)
        logo_layout.setContentsMargins(0, 0, 0, 0)
        logo_layout.addStretch()
        logo_layout.addWidget(self.logo_widget)
        logo_layout.addStretch()
        
        left_layout.addStretch(1)
        left_layout.addWidget(logo_container)
        left_layout.addWidget(title_label)
        left_layout.addWidget(subtitle_label)
        left_layout.addStretch(2)

    def create_connexion_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        # Titre du formulaire
        login_title = QLabel("Connexion")
        login_title.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Lato';
                font-size: 32px;
                font-weight: bold;
                margin-bottom: 30px;
            }
        """)

        # Message de bienvenue
        welcome_label = QLabel("Bienvenue ! Veuillez vous connecter pour accéder au système.")
        welcome_label.setWordWrap(True)
        welcome_label.setStyleSheet("""
            QLabel {
                color: #2C5282;
                font-family: 'Roboto';
                font-size: 16px;
                margin-bottom: 40px;
            }
        """)

        # Formulaire
        form_layout = QVBoxLayout()
        form_layout.setSpacing(15)

        # Champ Identifiant
        username_label = QLabel("Nom")
        username_label.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
            }
        """)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Entrez votre nom")
        self.username_input.setMinimumHeight(40)
        self.username_input.setStyleSheet("""
            QLineEdit {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 10px;
                background-color: white;
                font-family: 'Roboto';
                font-size: 14px;
                min-width: 300px;
                min-height: 30px;
            }
            QLineEdit:focus {
                border: 1px solid #2C5282;
            }
        """)

        # Champ Mot de passe
        password_label = QLabel("Mot de passe")
        password_label.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
            }
        """)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Entrez votre mot de passe")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMinimumHeight(40)
        self.password_input.setStyleSheet("""
            QLineEdit {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 10px;
                background-color: white;
                font-family: 'Roboto';
                font-size: 14px;
                min-width: 300px;
                min-height: 30px;
            }
            QLineEdit:focus {
                border: 1px solid #2C5282;
            }
        """)

        # Lien S'inscrire
        remember_layout = QHBoxLayout()
        self.remember_checkbox = QLabel("<a href='#' style='color: #2C5282; text-decoration: none;'>Vous n'avez pas de compte ?</a>")
        self.remember_checkbox.setOpenExternalLinks(False)
        self.remember_checkbox.linkActivated.connect(self.show_inscription)
        self.remember_checkbox.setStyleSheet("""
            QLabel {
                color: #2C5282;
                font-family: 'Roboto';
                font-size: 14px;
            }
        """)

        # Lien Mot de passe oublié
        forgot_password_link = QLabel("<a href='#' style='color: #2C5282; text-decoration: none;'>Mot de passe oublié ?</a>")
        forgot_password_link.setOpenExternalLinks(False)
        forgot_password_link.linkActivated.connect(self.forgot_password)

        remember_layout.addWidget(self.remember_checkbox)
        remember_layout.addStretch()
        remember_layout.addWidget(forgot_password_link)

        # Bouton de connexion
        self.login_button = QPushButton("Se connecter")
        self.login_button.setMinimumHeight(50)
        self.login_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_button.setStyleSheet("""
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
        """)
        self.login_button.clicked.connect(self.authenticate)

        # Message d'erreur (initialement caché)
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("""
            QLabel {
                color: #E53E3E;
                font-family: 'Roboto';
                font-size: 14px;
                margin-top: 10px;
            }
        """)
        self.error_label.setVisible(False)

        # Ajout des widgets au layout du formulaire
        form_layout.addWidget(username_label)
        form_layout.addWidget(self.username_input)
        form_layout.addWidget(password_label)
        form_layout.addWidget(self.password_input)
        form_layout.addLayout(remember_layout)
        form_layout.addWidget(self.login_button)
        form_layout.addWidget(self.error_label)

        # Ajout des widgets au layout principal
        layout.addWidget(login_title)
        layout.addWidget(welcome_label)
        layout.addLayout(form_layout)
        layout.addStretch()

        page.setLayout(layout)
        return page

    def create_inscription_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        # Titre de l'inscription
        signup_title = QLabel("Inscription")
        signup_title.setAlignment(Qt.AlignmentFlag.AlignTop)
        signup_title.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Lato';
                font-size: 32px;
                font-weight: bold;
                margin-bottom: 10px;
            }
        """)

        # Message de bienvenue
        welcome_label = QLabel("Bienvenue ! Veuillez vous s'inscrire pour accéder au système.")
        welcome_label.setWordWrap(True)
        welcome_label.setStyleSheet("""
            QLabel {
                color: #2C5282;
                font-family: 'Roboto';
                font-size: 16px;
                margin-bottom: 10px;
            }
        """)

        self.signup_stack = QStackedWidget()
        self.signup_stack.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
            }
            QLineEdit {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 5px;
                background-color: white;
                font-family: 'Roboto';
                font-size: 14px;
                min-height: 30px;
            }
            QLineEdit:focus {
                border: 1px solid #2C5282;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 16px;
                font-weight: bold;
                margin-top: 10px;
                min-height: 30px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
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
        """)
        
        # --- Etape 1 : nom, prénom, sexe ---
        step1 = QWidget()
        step1_layout = QVBoxLayout(step1)
        self.nom_input = QLineEdit()
        self.nom_input.setPlaceholderText("Entrez votre nom")
        self.prenom_input = QLineEdit()
        self.prenom_input.setPlaceholderText("Entrez votre prénom")
        self.sexe_combo = QComboBox()
        self.sexe_combo.addItems(["masculin", "féminin"])
        self.sexe_combo.setCurrentText("masculin")
        step1_layout.addWidget(QLabel("Nom"))
        step1_layout.addWidget(self.nom_input)
        step1_layout.addWidget(QLabel("Prénom"))
        step1_layout.addWidget(self.prenom_input)
        step1_layout.addWidget(QLabel("Sexe"))
        step1_layout.addWidget(self.sexe_combo)
        btn_next1 = QPushButton("Suivant")
        btn_next1.setMinimumHeight(40)
        btn_next1.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_next1.clicked.connect(self.niveau_suivant_1)
        step1_layout.addWidget(btn_next1)

        # --- Etape 2 : email (max 2) et mot de passe ---
        step2 = QWidget()
        step2_layout = QVBoxLayout(step2)
        # Premier email
        email1 = QLineEdit()
        email1.setPlaceholderText("Entrez votre email principal")
        email1.textChanged.connect(self.validate_email1)
        # Deuxième email (désactivé initialement)
        email2 = QLineEdit()
        email2.setPlaceholderText("Entrez votre email secondaire (optionnel)")
        email2.setEnabled(False)
        self.email_inputs = [email1, email2]
        # Mot de passe avec bouton d'affichage
        self.motdepasse = QLineEdit()
        self.motdepasse.setPlaceholderText("Entrez votre mot de passe")
        self.motdepasse.setEchoMode(QLineEdit.EchoMode.Password)
        self.motdepasse.textChanged.connect(self.validate_password)
        # Bouton pour afficher/masquer le mot de passe
        self.button = QPushButton("👁")
        self.button.setFixedSize(40, 40)
        self.button.setCheckable(True)
        self.button.clicked.connect(self.toggle_password_visibility)
        # Layout pour le mot de passe et le bouton
        motdepasse_layout = QHBoxLayout()
        motdepasse_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        motdepasse_layout.addWidget(self.motdepasse)
        motdepasse_layout.addWidget(self.button)
        # Ajout des widgets au layout principal
        step2_layout.addWidget(QLabel("Mot de passe"))
        step2_layout.addLayout(motdepasse_layout)
        step2_layout.addWidget(QLabel("Email principal"))
        step2_layout.addWidget(self.email_inputs[0])
        step2_layout.addWidget(QLabel("Email secondaire (optionnel)"))
        step2_layout.addWidget(self.email_inputs[1])
        # Boutons de navigation
        btn_layout2 = QHBoxLayout()
        btn_prev2 = QPushButton("Retour")
        btn_prev2.clicked.connect(lambda: self.signup_stack.setCurrentIndex(0))
        btn_next2 = QPushButton("Suivant")
        btn_next2.clicked.connect(self.niveau_suivant_2)  # On connecte à la méthode de validation
        btn_layout2.addWidget(btn_prev2)
        btn_layout2.addWidget(btn_next2)
        step2_layout.addLayout(btn_layout2)

        # --- Etape 3 : téléphone (max 2), CNI, NNI ---
        step3 = QWidget()
        step3_layout = QVBoxLayout(step3)
        # Configuration des validateurs
        phone_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        cni_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9]*"))
        nni_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        
        # Champs téléphone
        telephone1 = QLineEdit()
        telephone1.setPlaceholderText("Entrez votre numéro de téléphone principal")
        telephone1.setValidator(phone_validator)
        telephone1.textChanged.connect(self.validate_tel1)
        telephone2 = QLineEdit()
        telephone2.setPlaceholderText("Entrez votre numéro de téléphone secondaire (optionnel)")
        telephone2.setValidator(phone_validator)
        telephone2.setEnabled(False)  # Désactivé initialement
        telephone2.textChanged.connect(self.validate_tel2)
        self.tel_inputs = [telephone1, telephone2]
        step3_layout.addWidget(QLabel("Numéro de téléphone principal"))
        step3_layout.addWidget(self.tel_inputs[0])
        step3_layout.addWidget(QLabel("Numéro de téléphone secondaire (optionnel)"))
        step3_layout.addWidget(self.tel_inputs[1])
        # Champs CNI et NNI
        self.num_cni_input = QLineEdit()
        self.num_cni_input.setPlaceholderText("Entrez votre numéro CNI")
        self.num_cni_input.setValidator(cni_validator)
        self.num_cni_input.textChanged.connect(self.validate_cni)
        self.num_nni_input = QLineEdit()
        self.num_nni_input.setPlaceholderText("Entrez votre numéro NNI")
        self.num_nni_input.setValidator(nni_validator)
        self.num_nni_input.textChanged.connect(self.validate_nni)
        step3_layout.addWidget(QLabel("Numéro CNI"))
        step3_layout.addWidget(self.num_cni_input)
        step3_layout.addWidget(QLabel("Numéro NNI"))
        step3_layout.addWidget(self.num_nni_input)
        btn_layout3 = QHBoxLayout()
        btn_prev3 = QPushButton("Retour")
        btn_prev3.clicked.connect(lambda: self.signup_stack.setCurrentIndex(1))
        btn_next3 = QPushButton("Suivant")
        btn_next3.clicked.connect(self.niveau_suivant_3)  # On connecte à une méthode de validation
        btn_layout3.addWidget(btn_prev3)
        btn_layout3.addWidget(btn_next3)
        step3_layout.addLayout(btn_layout3)

        # --- Etape 4 : photo de profil ---
        step4 = QWidget()
        step4_layout = QVBoxLayout(step4)
        self.photo_label = QLabel("Aperçu photo")
        self.photo_label.setFixedSize(200, 200)
        self.photo_label.setStyleSheet("background-color: #E2E8F0; border: 1px solid #2C5282;")
        step4_layout.addWidget(self.photo_label, alignment=Qt.AlignmentFlag.AlignCenter)
        self.capture_btn = QPushButton("Capturer")
        self.capture_btn.clicked.connect(self.capture_photo)
        step4_layout.addWidget(self.capture_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        btn_layout4 = QHBoxLayout()
        btn_prev4 = QPushButton("Retour")
        btn_prev4.clicked.connect(lambda: self.signup_stack.setCurrentIndex(2))
        btn_signup = QPushButton("S'inscrire")
        btn_signup.clicked.connect(self.register)
        btn_layout4.addWidget(btn_prev4)
        btn_layout4.addWidget(btn_signup)
        step4_layout.addLayout(btn_layout4)
        
        # Formulaire d'inscription (exemple simplifié, à compléter selon tes besoins)
        form_layout = QVBoxLayout()
        form_layout.setAlignment(Qt.AlignmentFlag.AlignBottom)
        form_layout.setSpacing(20)

        # Lien vers la page de connexion
        self.switch_link = QLabel("<a href='#' style='color: #2C5282; text-decoration: none;'>J'ai déjà un compte</a>")
        self.switch_link.setOpenExternalLinks(False)
        self.switch_link.linkActivated.connect(self.show_connexion)
        self.switch_link.setStyleSheet("""
            QLabel {
                color: #2C5282;
                font-family: 'Roboto';
                font-size: 14px;
            }
        """)

        # Ajout des widgets au layout du formulaire
        form_layout.addWidget(self.switch_link)

        layout.addWidget(signup_title)
        layout.addWidget(welcome_label)
        layout.addWidget(self.signup_stack)
        self.signup_stack.setCurrentIndex(2)
        self.signup_stack.addWidget(step1)
        layout.addLayout(form_layout)
        self.signup_stack.addWidget(step2)
        self.signup_stack.addWidget(step3)
        self.signup_stack.addWidget(step4)
        layout.addStretch()

        page.setLayout(layout)
        return page
    
    def niveau_suivant_1(self) :
        nom1 = str(self.nom_input.text()).replace(" ", "")
        prenom1 = str(self.prenom_input.text()).replace(" ", "")
        sexe1 = str(self.sexe_combo.currentText()).strip()
        if (nom1 == "" or nom1.isalpha() == False) or (prenom1 == "" or prenom1.isalpha() == False) or (sexe1 == "") :
            QMessageBox.warning(self, "Avertissement", "Veuillez entrer vos données valides.")
        else :
            if nom1.isalpha() and prenom1.isalpha() and sexe1 != "" and sexe1 in ["masculin", "féminin"] :
                self.nom = nom1.lower().capitalize()
                self.prenom = self.prenom_input.text().lower().title()
                self.sexe = sexe1.lower()
                self.signup_stack.setCurrentIndex(1)

    def validate_email1(self, text):
        # Pattern regex pour validation email
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        # Validation avec regex
        is_valid_format = bool(re.match(pattern, text)) if text else False
        
        # Validation supplémentaire
        if is_valid_format:
            # Vérifications supplémentaires
            at_count = text.count('@')
            dot_count = text.count('.')
            at_position = text.find('@')
            domain_part = text[at_position + 1:]
            
            is_valid = (
                at_count == 1 and
                dot_count >= 1 and
                at_position > 0 and  # @ n'est pas le premier caractère
                len(domain_part) >= 4 and  # Domaine d'au moins 4 caractères
                not text.startswith('.') and
                not text.endswith('.')
            )
        else:
            is_valid = False
        
        # Activer/désactiver le deuxième champ
        self.email_inputs[1].setEnabled(is_valid)
        
        # Feedback visuel avec tooltip
        if text:
            if is_valid:
                self.email_inputs[0].setStyleSheet("border: 2px solid green;")
                self.email_inputs[0].setToolTip("Format d'email valide")
            else:
                self.email_inputs[0].setStyleSheet("border: 2px solid red;")
                self.email_inputs[0].setToolTip("Format d'email invalide")
        else:
            self.email_inputs[0].setStyleSheet("")
            self.email_inputs[0].setToolTip("")
        
        return is_valid

    def toggle_password_visibility(self):
        """Affiche ou masque le mot de passe"""
        if self.button.isChecked():
            self.motdepasse.setEchoMode(QLineEdit.EchoMode.Normal)
            self.button.setText("🔒")
        else:
            self.motdepasse.setEchoMode(QLineEdit.EchoMode.Password)
            self.button.setText("👁")

    def validate_password(self, text):
        """Valide le mot de passe et met à jour le tooltip"""
        # Critères de validation
        has_uppercase = len(text) > 0 and text[0].isupper()
        has_min_length = len(text) >= 10
        has_special_char = any(not c.isalnum() for c in text)
        has_digit = any(c.isdigit() for c in text)
        
        # Créer le contenu du tooltip avec codes couleurs
        tooltip_content = "<p style='white-space:pre'>"
        
        if has_uppercase:
            tooltip_content += "<span style='color:green'>✓ Première lettre en majuscule</span>\n"
        else:
            tooltip_content += "<span style='color:black'>✗ Première lettre en majuscule</span>\n"
        
        if has_min_length:
            tooltip_content += "<span style='color:green'>✓ Au moins 10 caractères</span>\n"
        else:
            tooltip_content += f"<span style='color:black'>✗ Au moins 10 caractères ({len(text)}/10)</span>\n"
        
        if has_special_char:
            tooltip_content += "<span style='color:green'>✓ Au moins un caractère spécial</span>\n"
        else:
            tooltip_content += "<span style='color:black'>✗ Au moins un caractère spécial</span>\n"
        
        if has_digit:
            tooltip_content += "<span style='color:green'>✓ Au moins un chiffre</span>\n"
        else:
            tooltip_content += "<span style='color:black'>✗ Au moins un chiffre</span>\n"
        
        # Vérifier si tous les critères sont remplis
        all_valid = has_uppercase and has_min_length and has_special_char and has_digit
        
        if all_valid:
            tooltip_content = "<span style='color:green'>✓ Mot de passe valide</span>"
            self.motdepasse.setStyleSheet("border: 2px solid green;")
        else:
            self.motdepasse.setStyleSheet("border: 2px solid red;")
        
        tooltip_content += "</p>"
        self.motdepasse.setToolTip(tooltip_content)
        
        return all_valid

    def niveau_suivant_2(self):
        # Liste des domaines valides
        liste_email = [
            # Fournisseurs internationaux majeurs
            "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "aol.com", 
            "protonmail.com", "icloud.com", "zoho.com", "mail.com", "yandex.com",
            # Fournisseurs européens
            "web.de", "gmx.de", "t-online.de",        # Allemagne
            "orange.fr", "free.fr", "sfr.fr",         # France
            "libero.it", "alice.it",                  # Italie
            "mail.ru", "rambler.ru",                  # Russie
            # Côte d'Ivoire (50+ domaines)
            "uvci.edu.ci", "univ-fhb.edu.ci",         # Universités
            "portautonome.ci", "apip.ci",             # Institutions publiques
            "cni.ci", "gouv.ci",                      # Gouvernement
            "orange.ci", "mtn.ci", "moov.ci",         # Télécoms
            "bni.ci", "bicici.com", "nsia.ci",        # Banques
            "sipra.ci", "total.ci", "shell.ci",       # Énergie
            "sonatel.ci", "africaonline.ci",          # Internet
            "cgrc.ci", "chumarhy.ci",                 # Santé
            "agridev.ci", "cnra.ci",                  # Agriculture
            "aircotedivoire.ci", "sitar.ci",          # Transport
            "rti.ci", "fratmat.info",                 # Médias
            "jeuneafrique.ci", "abidjan.net",         # Presse
            "aua.ci", "cesa.ci",                      # Éducation privée
            "investci.ci", "coteivoire.ci",           # Économie
            "aviso.ci", "comprendre.ci",              # Services
            "cicg.ci", "apdci.ci",                    # Commerce
            "agex.ci", "bourse.ci",                   # Finance
            "ena.ci", "inphb.ci",                     # Éducation
            "pasteur.ci", "chimie.ci",                # Recherche
            "crtv.ci", "culture.ci",                  # Culture
            "sports.ci", "fif.ci",                    # Sports
            "tourisme.ci", "hotel.ci",                # Tourisme
            "cacao.ci", "cafe.ci",                    # Agroalimentaire
            "minergy.ci", "energie.ci",               # Énergie
            "bti.ci", "logiciel.ci",                  # Technologie
            "juris.ci", "droit.ci",                   # Droit
            "archi.ci", "batiment.ci",                # Construction
            "mode.ci", "design.ci",                   # Design
            "medecin.ci", "pharma.ci",                # Santé privée
            "assurance.ci", "assur.ci",               # Assurances
            "export.ci", "import.ci",                 # Commerce international
            "logistique.ci", "transport.ci",          # Logistique
        ]
        
        # Validation du mot de passe
        password = self.motdepasse.text().strip()
        if not password:
            QMessageBox.warning(self, "Erreur", "Veuillez entrer un mot de passe.")
            return
        
        if not self.validate_password(password):
            QMessageBox.warning(self, "Erreur", "Le mot de passe ne respecte pas tous les critères de sécurité.")
            return
        
        # Vérifier si au moins un email est rempli et valide
        emails_remplis = []
        for email_widget in self.email_inputs:
            email_text = email_widget.text().strip()
            if email_text:
                is_valid = self.validate_email_format(email_text)
                if is_valid:
                    emails_remplis.append(email_widget)
                else:
                    QMessageBox.warning(self, "Erreur", f"L'email {email_text} n'a pas un format valide.")
                    return
        
        if not emails_remplis:
            QMessageBox.warning(self, "Erreur", "Veuillez remplir au moins un email valide.")
            return

        # Validation des domaines
        for email_widget in emails_remplis:
            email = email_widget.text().strip()
            domain = email.split('@')[-1].lower()
            
            if domain not in liste_email:
                QMessageBox.warning(self, "Erreur", f"Domaine {domain} non reconnu. Veuillez utiliser un domaine valide.")
                return

        # Passer à l'étape suivante
        self.email_valide = self.email_inputs
        self.motdepasse_valide = password
        self.signup_stack.setCurrentIndex(2)

    def validate_email_format(self, email_text):
        """Méthode utilitaire pour valider le format d'un email"""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        is_valid_format = bool(re.match(pattern, email_text)) if email_text else False
        
        if is_valid_format:
            at_count = email_text.count('@')
            dot_count = email_text.count('.')
            at_position = email_text.find('@')
            domain_part = email_text[at_position + 1:]
            
            return (
                at_count == 1 and
                dot_count >= 1 and
                at_position > 0 and
                len(domain_part) >= 4 and
                not email_text.startswith('.') and
                not email_text.endswith('.')
            )
        
        return False

    def validate_tel1(self, text):
        # Valider le format du téléphone (10 chiffres, commence par 01, 05 ou 07)
        is_valid = (
            len(text) == 10 and 
            text[:2] in ['01', '05', '07'] and 
            text.isdigit()
        )
        
        # Activer/désactiver le deuxième champ téléphone
        self.tel_inputs[1].setEnabled(is_valid)
        
        # Feedback visuel
        if text:
            self.tel_inputs[0].setStyleSheet(
                "border: 2px solid green;" if is_valid else "border: 2px solid red;"
            )
        else:
            self.tel_inputs[0].setStyleSheet("")

    def validate_tel2(self, text):
        # Valider le format du deuxième téléphone (mêmes règles)
        if text:  # Le champ n'est pas obligatoire, on valide seulement si rempli
            is_valid = (
                len(text) == 10 and 
                text[:2] in ['01', '05', '07'] and 
                text.isdigit()
            )
            self.tel_inputs[1].setStyleSheet(
                "border: 2px solid green;" if is_valid else "border: 2px solid red;"
            )
        else:
            self.tel_inputs[1].setStyleSheet("")

    def validate_cni(self, text):
        # Valider le format CNI (commence par "ci" + 9 chiffres)
        if text:
            is_valid = (
                text.lower().startswith('ci') and 
                len(text) == 11 and 
                text[2:].isdigit()
            )
            self.num_cni_input.setStyleSheet(
                "border: 2px solid green;" if is_valid else "border: 2px solid red;"
            )
        else:
            self.num_cni_input.setStyleSheet("")

    def validate_nni(self, text):
        # Valider le format NNI (11 chiffres exactement)
        if text:
            is_valid = (len(text) == 11 and text.isdigit())
            self.num_nni_input.setStyleSheet(
                "border: 2px solid green;" if is_valid else "border: 2px solid red;"
            )
        else:
            self.num_nni_input.setStyleSheet("")

    def niveau_suivant_3(self):
        # Validation des téléphones
        tel1 = self.tel_inputs[0].text().strip()
        tel2 = self.tel_inputs[1].text().strip()
        
        # Vérifier qu'au moins un téléphone est rempli et valide
        tel1_valid = (
            len(tel1) == 10 and 
            tel1[:2] in ['01', '05', '07'] and 
            tel1.isdigit()
        )
        
        tel2_valid = (
            not tel2 or  # Soit vide (optionnel)
            (len(tel2) == 10 and tel2[:2] in ['01', '05', '07'] and tel2.isdigit())
        )
        
        if not tel1_valid:
            QMessageBox.warning(self, "Erreur", "Le numéro de téléphone principal est invalide.")
            return
        
        if not tel2_valid:
            QMessageBox.warning(self, "Erreur", "Le numéro de téléphone secondaire est invalide.")
            return
        
        # Validation CNI
        self.cni = self.num_cni_input.text().strip()
        cni_valid = (
            self.cni.lower().startswith('ci') and 
            len(self.cni) == 11 and 
            self.cni[2:].isdigit()
        )
        
        if not cni_valid:
            QMessageBox.warning(self, "Erreur", "Le numéro CNI est invalide. Il doit commencer par 'CI' suivi de 9 chiffres.")
            return
        
        # Validation NNI
        self.nni = self.num_nni_input.text().strip()
        nni_valid = (len(self.nni) == 11 and self.nni.isdigit())
        
        if not nni_valid:
            QMessageBox.warning(self, "Erreur", "Le numéro NNI est invalide. Il doit contenir exactement 11 chiffres.")
            return
        
        # Si toutes les validations passent, aller à l'étape suivante
        self.tel = [tel1, tel2]
        self.signup_stack.setCurrentIndex(3)

    def capture_photo(self):
        if self.capture_btn.text() == "Capturer":
            cam_win = CameraWindow(self)
            if cam_win.exec():
                frame = cam_win.image
                if frame is not None:
                    rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_image.shape
                    bytes_per_line = ch * w
                    qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                    pixmap = QPixmap.fromImage(qt_image).scaled(self.photo_label.size(), Qt.AspectRatioMode.KeepAspectRatio)
                    self.photo_label.setPixmap(pixmap)
                    self.photo_label.setText("")
                    self.capture_btn.setText("Reprendre")
                    # Sauvegarder l'image capturée
                    self.captured_image = frame
        else:
            self.photo_label.setPixmap(QPixmap())
            self.photo_label.setText("Aperçu photo")
            self.capture_btn.setText("Capturer")
            self.captured_image = None

    def authenticate(self):
        username = self.username_input.text().strip()
        password = self.password_input.text()
        
        if not username or not password:
            self.error_label.setText("Veuillez remplir tous les champs.")
            self.error_label.setVisible(True)
            return
        
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Recherche de l'utilisateur par nom
            cursor.execute("SELECT nom, mot_de_passe_hash, photo_profil FROM bibliothecaires WHERE nom = ? AND date_suppression IS NULL", (username,))
            result = cursor.fetchone()
            
            conn.close()
            
            if result:
                # Vérification du mot de passe hashé
                mot_de_passe_hash = result[1]
                photo_profil = result[2]
                
                if checkpw(password.encode('utf-8'), mot_de_passe_hash) and username == result[0]:
                    self.error_label.setVisible(False)
                    
                    # Stocker le chemin de la photo pour l'utiliser ailleurs
                    self.current_user_photo_path = photo_profil
                    self.current_user_name = username

                    QMessageBox.information(self, "Connexion réussie", f"Bienvenue {username}!")
                    self.open_main_interface(username)
                else:
                    self.error_label.setText("Identifiant ou mot de passe incorrect.")
                    self.error_label.setVisible(True)
            else:
                self.error_label.setText("Identifiant ou mot de passe incorrect.")
                self.error_label.setVisible(True)
                
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur", f"Erreur de connexion à la base de données: {str(e)}")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Une erreur s'est produite: {str(e)}")

    def register(self):
        # Récupère toutes les données du formulaire
        self.Nom = self.nom
        prenom = self.prenom
        sexe = self.sexe
        if len(self.email_valide) == 1 :
            email1 = self.email_valide[0].text()
            email2 = None
        else :
            email1 = self.email_valide[0].text()
            email2 = self.email_valide[1].text()
        
        if len(self.tel) == 1 :
            tel1 = self.tel[0]
            tel2 = None
        else :
            tel1 = self.tel[0]
            tel2 = self.tel[1]
        motdepasse = self.motdepasse_valide
        
        num_cni = self.cni
        num_nni = self.nni

        # Vérification que tous les champs obligatoires sont remplis
        if not all([self.Nom, prenom, sexe, email1, tel1, motdepasse, num_cni, num_nni]):
            QMessageBox.warning(self, "Erreur", "Veuillez remplir tous les champs obligatoires.")
            return
        
        # Vérifier si un bibliothécaire avec ce nom ET ce mot de passe existe déjà (et non supprimé)
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id_bibliothecaire, mot_de_passe_hash FROM bibliothecaires WHERE nom = ? AND date_suppression IS NULL",
                (self.Nom,)
            )
            existing = cursor.fetchone()
            conn.close()
            
            if existing:
                stored_hash = existing[1]
                # Vérifier si le mot de passe correspond aussi
                if stored_hash:
                    if isinstance(stored_hash, str):
                        stored_hash = stored_hash.encode('utf-8')
                    if checkpw(motdepasse.encode('utf-8'), stored_hash):
                        QMessageBox.warning(
                            self, 
                            "Compte existant", 
                            f"Un compte avec le nom \"{self.Nom}\" et ce mot de passe existe déjà.\nVeuillez vous connecter."
                        )
                        # Revenir à la page de connexion (index 0)
                        self.signup_stack.setCurrentIndex(0)
                        return
        except Exception as e:
            logger.error(f"Erreur vérification compte existant: {e}")
        
        # Hash du mot de passe
        self.mot_de_passe_hash = hashpw(motdepasse.encode('utf-8'), gensalt())
        
        # Date d'inscription
        date_inscription = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Gestion de la photo de profil (Optionnel)
        photo_profil = "" # Par défaut chaîne vide (et non None)
        if hasattr(self, 'captured_image') and self.captured_image is not None:
            # Fonction de normalisation des noms de fichier
            def normalize_filename(name):
                """Normalise un nom pour le nom de fichier"""
                if not name:
                    return ""
                
                import unicodedata
                import re
                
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
                
                # Normalisation Unicode (NFKD) pour séparer les accents des lettres
                normalized = unicodedata.normalize('NFKD', name)
                
                # Remplacer les caractères accentués
                for accented, replacement in accent_replacements.items():
                    normalized = normalized.replace(accented, replacement)
                
                # Convertir en ASCII en ignorant les caractères non-ASCII
                ascii_text = normalized.encode('ascii', 'ignore').decode('ascii')
                
                # Remplacer les apostrophes et tirets par des underscores
                ascii_text = ascii_text.replace("'", "_").replace("-", "_")
                
                # Remplacer les espaces par underscore
                ascii_text = ascii_text.replace(" ", "_")
                
                # Ne garder que les lettres, chiffres et underscores
                ascii_text = re.sub(r'[^a-zA-Z0-9_]', '_', ascii_text)
                
                # Remplacer les underscores multiples par un seul
                ascii_text = re.sub(r'_+', '_', ascii_text)
                
                # Supprimer les underscores au début et à la fin
                ascii_text = ascii_text.strip('_')
                
                # Convertir en minuscules
                ascii_text = ascii_text.lower()
                
                return ascii_text
            
            # Normaliser le nom et prénom
            nom_normalise = normalize_filename(self.Nom.strip()) if hasattr(self, 'Nom') and self.Nom else "nom"
            prenom_normalise = normalize_filename(prenom.strip()) if prenom else "prenom"
            
            # Créer le dossier s'il n'existe pas - utiliser chemins centralisés
            from Backend.Utils.paths import get_user_images_path
            bibliothecaires_folder = get_user_images_path() / "Bibliothecaires"
            os.makedirs(bibliothecaires_folder, exist_ok=True)
            
            # Générer le nom de fichier normalisé
            nom_fichier = f"{nom_normalise}_{prenom_normalise}.jpg"
            
            # Vérifier si le fichier existe déjà et ajouter un numéro si nécessaire
            base_chemin = bibliothecaires_folder / nom_fichier
            counter = 1
            chemin_photo = base_chemin
            
            while chemin_photo.exists():
                # Ajouter un suffixe numérique
                chemin_photo = bibliothecaires_folder / f"{base_chemin.stem}_{counter}{base_chemin.suffix}"
                counter += 1
            
            # Sauvegarder l'image (convertir Path en str pour cv2)
            cv2.imwrite(str(chemin_photo), self.captured_image)
            photo_profil = str(chemin_photo)

        # Connexion à la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Insertion dans la table bibliothecaires
            cursor.execute('''
                INSERT INTO bibliothecaires 
                (nom, prenom, sexe, email, email_second, numero_telephone, numero_telephone_second, mot_de_passe_hash, date_inscription, num_cni, num_nni, photo_profil)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (self.Nom, prenom, sexe, email1, email2, tel1, tel2, self.mot_de_passe_hash, date_inscription, num_cni, num_nni, photo_profil))
            
            conn.commit()
            conn.close()

            # Stocker le chemin de la photo pour l'utiliser ailleurs
            self.current_user_photo_path = photo_profil
            self.current_user_name = self.Nom
            
            QMessageBox.information(self, "Inscription réussie", f"Votre compte a été créé avec succès. {self.Nom} {prenom}.")
            self.open_main_interface(self.Nom)

        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Une erreur s'est produite lors de l'inscription: {str(e)}")

    def forgot_password(self):
        dialog = ForgetPasswordDialog(self)
        dialog.exec()

    def open_main_interface(self, nom):
        try:
            from PySide6.QtWidgets import QApplication
            
            # Vérifier si l'utilisateur a les droits admin
            has_admin = QApplication.instance().property('has_admin_rights')
            
            if has_admin:
                # Afficher DateHeureMiseaJour pour modifier l'heure
                from Frontend.Views.Main.DateHeureMiseaJour import DateHeureMiseaJour
                self.date_update_interface = DateHeureMiseaJour(user_name=nom)
                self.date_update_interface.show()
                self.close()
            else:
                # Sauter DateHeureMiseaJour et aller directement à Interface
                from Frontend.Views.Main.Interface import Interface
                self.main_interface = Interface(nom)
                self.main_interface.show()
                self.close()
        except Exception as e:
            import traceback
            print(f"Erreur lors de l'ouverture de l'interface : {e}")
            traceback.print_exc()

    def show_inscription(self):
        # Vérification de sécurité : Seul le premier bibliothécaire (Doyen) peut autoriser une inscription
        # S'il existe au moins un bibliothécaire dans la base
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                # Récupérer le hash du mot de passe du premier bibliothécaire (ID minimum)
                cursor.execute("SELECT mot_de_passe_hash FROM bibliothecaires WHERE date_suppression IS NULL ORDER BY id_bibliothecaire ASC LIMIT 1")
                result = cursor.fetchone()
                
                if result:
                    # Des bibliothécaires existent, il faut une autorisation
                    stored_hash = result[0]
                    
                    # Demander le mot de passe via une boîte de dialogue
                    password, ok = QInputDialog.getText(
                        self, 
                        "Sécurité Requise", 
                        "Veuillez saisir le mot de passe du Premier Bibliothécaire (Doyen) pour autoriser cette inscription :", 
                        QLineEdit.EchoMode.Password
                    )
                    
                    if ok and password:
                        # Vérification du mot de passe
                        if checkpw(password.encode('utf-8'), stored_hash):
                            # Mot de passe correct, on procède
                            pass
                        else:
                            # Mot de passe incorrect
                            QMessageBox.warning(self, "Accès Refusé", "Mot de passe incorrect. L'accès à l'inscription est restreint.")
                            return
                    else:
                        # L'utilisateur a annulé ou n'a rien entré
                        return
                # Sinon (result est None), c'est la toute première inscription, on laisse passer librement
                
        except sqlite3.Error as e:
            logger.error(f"Erreur lors de la vérification de sécurité pour l'inscription: {e}")
            QMessageBox.critical(self, "Erreur Système", f"Impossible de vérifier les autorisations : {e}")
            return

        # Animation de glissement vers le bas
        self.animate_stack_transition(1, direction="down")

    def show_connexion(self):
        # Animation de glissement vers le haut
        self.animate_stack_transition(0, direction="up")

    def animate_stack_transition(self, target_index, direction="down" ):
        # Animation sur le QStackedWidget
        start_rect = self.stacked_widget.geometry()
        offset = 60  # pixels de déplacement
        if direction == "down":
            end_rect = QRect(start_rect.x(), start_rect.y() + offset, start_rect.width(), start_rect.height())
        else:
            end_rect = QRect(start_rect.x(), start_rect.y() - offset, start_rect.width(), start_rect.height())

        anim = QPropertyAnimation(self.stacked_widget, b"geometry")
        anim.setDuration(1000)
        anim.setStartValue(start_rect)
        anim.setEndValue(end_rect)
        anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        def on_finished():
            self.stacked_widget.setCurrentIndex(target_index)
            # Remet la géométrie à la position initiale
            self.stacked_widget.setGeometry(start_rect)

        anim.finished.connect(on_finished)
        anim.start()
        # Pour éviter que l'animation soit supprimée trop tôt
        self._current_anim = anim

class CameraWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Capture photo")
        self.setFixedSize(350, 450)
        self.image = None
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)
        
        self.video_label = QLabel(self)
        self.video_label.setFixedSize(330, 350)
        self.video_label.setStyleSheet("background-color: #222; border-radius: 8px;")
        layout.addWidget(self.video_label)

        button_layout = QHBoxLayout()
        
        self.capture_btn = QPushButton("Prise", self)
        self.capture_btn.setFixedSize(100, 40)
        self.capture_btn.clicked.connect(self.capture_image)
        button_layout.addWidget(self.capture_btn)

        self.select_btn = QPushButton("Sélectionner", self)
        self.select_btn.setFixedSize(100, 40)
        self.select_btn.clicked.connect(self.select_image)
        button_layout.addWidget(self.select_btn)

        layout.addLayout(button_layout)

        # ============ NOUVELLE INITIALISATION ROBUSTE ============
        self.cap = None
        self.initialize_camera()
        
        if self.cap:
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.update_frame)
            self.timer.start(30)
        else:
            # Mode secours : affiche un message si pas de caméra
            self.video_label.setText("Aucune caméra détectée\nUtilisez 'Sélectionner'")
            self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.capture_btn.setEnabled(False)

    def initialize_camera(self):
        """Méthode robuste pour initialiser n'importe quelle caméra"""
        import platform
        
        # Liste des backends à essayer (priorité selon l'OS)
        backends_to_try = []
        if platform.system() == "Windows":
            backends_to_try = [
                cv2.CAP_DSHOW,    # Meilleur pour Windows, surtout Logitech
                cv2.CAP_MSMF,     # Media Foundation (Windows 8+)
                cv2.CAP_ANY       # Dernier recours
            ]
        elif platform.system() == "Darwin":  # macOS
            backends_to_try = [cv2.CAP_AVFOUNDATION]
        else:  # Linux
            backends_to_try = [cv2.CAP_V4L2, cv2.CAP_ANY]
        
        # Essayer plusieurs indices (0-10 couvre la plupart des cas)
        max_camera_index = 10
        
        for backend in backends_to_try:
            for index in range(max_camera_index + 1):
                try:
                    logger.info(f"Essai caméra index {index} avec backend {backend}")
                    cap = cv2.VideoCapture(index, backend)
                    
                    # Donner un peu de temps à l'initialisation
                    for _ in range(5):
                        if cap.isOpened():
                            ret, frame = cap.read()
                            if ret and frame is not None:
                                # Configuration optimale pour la caméra
                                self.configure_camera(cap)
                                self.cap = cap
                                logger.info(f"Caméra trouvée : index={index}, backend={backend}")
                                return
                        time.sleep(0.1)
                    
                    cap.release()
                except Exception as e:
                    logger.warning(f"Erreur index {index}, backend {backend}: {e}")
                    if 'cap' in locals():
                        cap.release()
        
        logger.error("Aucune caméra fonctionnelle trouvée")
        self.cap = None

    def configure_camera(self, cap):
        """Configure les paramètres pour compatibilité maximale"""
        try:
            # 1. Essayer différents codecs (MJPG est meilleur pour Logitech)
            codecs_to_try = [
                cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'),  # Meilleur pour Logitech
                cv2.VideoWriter_fourcc('Y', 'U', 'Y', 'V'),
                -1  # Codec par défaut
            ]
            
            # 2. Essayer différentes résolutions (commencer par 640x480)
            resolutions = [
                (640, 480),   # VGA - très compatible
                (1280, 720),  # HD 720p
                (1920, 1080), # Full HD
                (800, 600),
                (320, 240)    # QVGA - dernier recours
            ]
            
            for codec in codecs_to_try:
                for width, height in resolutions:
                    try:
                        if codec != -1:
                            cap.set(cv2.CAP_PROP_FOURCC, codec)
                        
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                        
                        # Vérifier si la configuration fonctionne
                        ret, frame = cap.read()
                        if ret and frame is not None:
                            actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                            actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                            logger.info(f"Caméra configurée : {actual_width}x{actual_height}")
                            return
                    except:
                        continue
            
            logger.info("Configuration par défaut utilisée")
            
        except Exception as e:
            logger.error(f"Erreur configuration caméra: {e}")

    def update_frame(self):
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                frame = cv2.flip(frame, 1)  # Inversion horizontale
                rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb_image.shape
                bytes_per_line = ch * w
                qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                pixmap = QPixmap.fromImage(qt_image).scaled(
                    self.video_label.size(), 
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                self.video_label.setPixmap(pixmap)
            else:
                logger.warning("Erreur lecture frame")

    def capture_image(self):
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                frame = cv2.flip(frame, 1)
                self.image = frame
                self.accept()
        else:
            QMessageBox.warning(self, "Erreur", "Caméra non disponible")

    def select_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "Sélectionner une image", 
            "", 
            "Images (*.png *.jpg *.jpeg *.bmp *.tif *.webp)"
        )
        
        if file_path:
            image = cv2.imread(file_path)
            if image is not None:
                self.image = image
                self.accept()
            else:
                QMessageBox.warning(self, "Erreur", "Impossible de charger l'image sélectionnée.")

    def closeEvent(self, event):
        if hasattr(self, 'timer'):
            self.timer.stop()
        if self.cap:
            self.cap.release()
        event.accept()

class ForgetPasswordDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Récupération de mot de passe")
        self.setFixedSize(400, 500)
        self.setStyleSheet("""
            QLineEdit {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 10px;
                background-color: white;
                font-family: 'Roboto';
                font-size: 14px;
                min-width: 300px;
                min-height: 30px;
            }
            QLineEdit:focus {
                border: 1px solid #2C5282;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 16px;
                font-weight: bold;
                min-width: 300px;
                min-height: 40px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
                min-width: 300px;
                min-height: 25px;
            }
        """)
        self.user_id = None
        
        # Création du stacked widget pour les différentes étapes
        self.stacked_widget = QStackedWidget()
        
        # Étape 1: Vérification de l'identité
        self.verification_page = self.create_verification_page()
        
        # Étape 2: Nouveau mot de passe
        self.password_page = self.create_password_page()
        
        # Ajout des pages au stacked widget
        self.stacked_widget.addWidget(self.verification_page)
        self.stacked_widget.addWidget(self.password_page)
        
        # Layout principal
        layout = QVBoxLayout()
        layout.addWidget(self.stacked_widget)
        self.setLayout(layout)
    
    def create_verification_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        phone_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        cni_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9]*"))
        nom_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z ]*"))
        
        # Champs de vérification
        self.nom_input = QLineEdit()
        self.nom_input.setPlaceholderText("Nom")
        self.nom_input.setValidator(nom_validator)
        self.prenom_input = QLineEdit()
        self.prenom_input.setPlaceholderText("Prénom")
        self.prenom_input.setValidator(nom_validator)
        self.telephone_input = QLineEdit()
        self.telephone_input.setPlaceholderText("Numéro de téléphone")
        self.telephone_input.setValidator(phone_validator)
        self.telephone_input.textChanged.connect(self.validate_tel)
        self.cni_input = QLineEdit()
        self.cni_input.setPlaceholderText("Numéro CNI")
        self.cni_input.setValidator(cni_validator)
        self.cni_input.textChanged.connect(self.validate_cni)
        
        # Ajout des champs au layout
        layout.addWidget(QLabel("Vérification d'identité"))
        layout.addWidget(QLabel("Nom:"))
        layout.addWidget(self.nom_input)
        layout.addWidget(QLabel("Prénom:"))
        layout.addWidget(self.prenom_input)
        layout.addWidget(QLabel("Téléphone:"))
        layout.addWidget(self.telephone_input)
        layout.addWidget(QLabel("CNI:"))
        layout.addWidget(self.cni_input)
        
        # Bouton de validation
        btn_verify = QPushButton("Vérifier")
        btn_verify.clicked.connect(self.verify_identity)
        layout.addWidget(btn_verify)
        
        return page
    
    def create_password_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        # Champs pour le nouveau mot de passe
        self.new_password_input = QLineEdit()
        self.new_password_input.setPlaceholderText("Nouveau mot de passe")
        self.new_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_password_input.textChanged.connect(self.validate_password)
        
        self.confirm_password_input = QLineEdit()
        self.confirm_password_input.setPlaceholderText("Confirmer le mot de passe")
        self.confirm_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_password_input.textChanged.connect(self.validate_password)
        
        # Bouton pour afficher/masquer les mots de passe
        self.toggle_btn = QPushButton("Afficher")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.clicked.connect(self.toggle_password_visibility)
        
        # Bouton de validation
        btn_validate = QPushButton("Valider")
        btn_validate.clicked.connect(self.update_password)
        
        # Ajout au layout
        layout.addWidget(QLabel("Nouveau mot de passe"))
        layout.addWidget(self.new_password_input)
        layout.addWidget(self.confirm_password_input)
        layout.addWidget(self.toggle_btn)
        layout.addWidget(btn_validate)
        
        return page
    
    def verify_identity(self):
        nom = self.nom_input.text().strip()
        prenom = self.prenom_input.text().strip()
        telephone = self.telephone_input.text().strip()
        cni = self.cni_input.text().strip()

        if not all([nom, prenom, telephone, cni]):
            QMessageBox.warning(self, "Erreur", "Veuillez remplir tous les champs.")
            return

        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT id_bibliothecaire FROM bibliothecaires 
                    WHERE nom = ?
                    AND prenom = ?
                    AND (numero_telephone = ? OR numero_telephone_second = ?) 
                    AND num_cni = ? AND date_suppression IS NULL
                ''', (nom, prenom, telephone, telephone, cni))

                result = cursor.fetchone()

                if result:
                    self.user_id = result[0]
                    self.stacked_widget.setCurrentIndex(1)
                else:
                    QMessageBox.warning(self, "Erreur", "Identifiants invalides.")

        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur", f"Erreur de base de données: {str(e)}")
    
    def toggle_password_visibility(self):
        if self.toggle_btn.isChecked():
            self.new_password_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.confirm_password_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.toggle_btn.setText("Masquer")
        else:
            self.new_password_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.confirm_password_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.toggle_btn.setText("Afficher")
    
    def validate_password(self, text):
        # Critères de validation (identique à votre système d'inscription)
        has_uppercase = len(text) > 0 and text[0].isupper()
        has_min_length = len(text) >= 10
        has_special_char = any(not c.isalnum() for c in text)
        has_digit = any(c.isdigit() for c in text)
        
        # Mise à jour du tooltip
        tooltip_content = "<p style='white-space:pre'>"
        
        if has_uppercase:
            tooltip_content += "<span style='color:green'>✓ Première lettre en majuscule</span>\n"
        else:
            tooltip_content += "<span style='color:black'>✗ Première lettre en majuscule</span>\n"
        
        if has_min_length:
            tooltip_content += "<span style='color:green'>✓ Au moins 10 caractères</span>\n"
        else:
            tooltip_content += f"<span style='color:black'>✗ Au moins 10 caractères ({len(text)}/10)</span>\n"
        
        if has_special_char:
            tooltip_content += "<span style='color:green'>✓ Au moins un caractère spécial</span>\n"
        else:
            tooltip_content += "<span style='color:black'>✗ Au moins un caractère spécial</span>\n"
        
        if has_digit:
            tooltip_content += "<span style='color:green'>✓ Au moins un chiffre</span>\n"
        else:
            tooltip_content += "<span style='color:black'>✗ Au moins un chiffre</span>\n"
        
        tooltip_content += "</p>"
        self.new_password_input.setToolTip(tooltip_content)
    
    def update_password(self):
        # Récupération des mots de passe
        new_password = self.new_password_input.text()
        confirm_password = self.confirm_password_input.text()
        
        # Validation
        if not new_password or not confirm_password:
            QMessageBox.warning(self, "Erreur", "Veuillez remplir tous les champs.")
            return
        
        if new_password != confirm_password:
            QMessageBox.warning(self, "Erreur", "Les mots de passe ne correspondent pas.")
            return
        
        # Vérification des critères de sécurité
        has_uppercase = len(new_password) > 0 and new_password[0].isupper()
        has_min_length = len(new_password) >= 10
        has_special_char = any(not c.isalnum() for c in new_password)
        has_digit = any(c.isdigit() for c in new_password)
        
        if not all([has_uppercase, has_min_length, has_special_char, has_digit]):
            QMessageBox.warning(self, "Erreur", "Le mot de passe ne respecte pas tous les critères de sécurité.")
            return
        
        # Hash du nouveau mot de passe
        password_hash = hashpw(new_password.encode('utf-8'), gensalt())

        
        # Mise à jour dans la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE bibliothecaires 
                SET mot_de_passe_hash = ? 
                WHERE id_bibliothecaire = ?
            ''', (password_hash, self.user_id))
            
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "Succès", "Votre mot de passe a été modifié avec succès.")
            self.accept()
            
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur", f"Erreur de base de données: {str(e)}")

    def validate_tel(self, text):
        # Valider le format du téléphone (10 chiffres, commence par 01, 05 ou 07)
        is_valid = (
            len(text) == 10 and 
            text[:2] in ['01', '05', '07'] and 
            text.isdigit()
        )
        
        # Feedback visuel
        if text:
            self.telephone_input.setStyleSheet(
                "border: 2px solid green;" if is_valid else "border: 2px solid red;"
            )
        else:
            self.telephone_input.setStyleSheet("")

    def validate_cni(self, text):
        # Valider le format CNI (commence par "ci" + 9 chiffres)
        if text:
            is_valid = (
                text.lower().startswith('ci') and 
                len(text) == 11 and 
                text[2:].isdigit()
            )
            self.cni_input.setStyleSheet(
                "border: 2px solid green;" if is_valid else "border: 2px solid red;"
            )
        else:
            self.cni_input.setStyleSheet("")

