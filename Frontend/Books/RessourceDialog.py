# RessourceDialog.py
"""Dialogues pour la gestion des ressources (livres, périodiques, etc.)"""

import sys
import os
import sqlite3
import tempfile
import datetime
from pathlib import Path
import platform
import time
# Ajouter le chemin racine pour les imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# External libraries
import qrcode
from PIL import Image
import cv2
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path


DB_PATH = get_database_path()

class RessourceDialog(QDialog):
    def __init__(self, parent=None, data=None, user=""):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("Gestion de Ressource")
        self.setMinimumWidth(800)
        self.setMinimumHeight(600)
        self.showMaximized()
        self.setStyleSheet("""
            QLabel {
                color: #1A365D;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
                min-height: 25px;
                border: none;
            }
            QLineEdit {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 10px;
                background-color: white;
                font-family: 'Roboto';
                font-size: 14px;
                min-height: 30px;
            }
            QLineEdit:focus {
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
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
            .icon-button {
                max-height : 30px;
                max-width : 30px;
                background-color : #2a4365
                border-radius : 10px;
            }
            QScrollArea {
                background-color :#ffffff;
                border-radius: 5px;
            }
            QScrollBar:vertical {
                width: 12px;
            }
        """)
        alpha_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z ]*"))
        alnum_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9 ]*"))
        num_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        alphaall_validator = QRegularExpressionValidator(QRegularExpression(r"^[\p{L}\s'\-]+$"))

        # Layout principal
        main_layout = QHBoxLayout(self)
        main_layout.setSpacing(5)
        main_layout.setContentsMargins(5, 5, 5, 5)
        # Liste pour stocker les widgets dupliqués
        self.duplicated_widgets = []
        
        # === CADRE GAUCHE (240px) ===
        left_frame = QFrame()
        left_frame.setFixedWidth(240)
        left_frame.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border-radius: 5px;
                border: 1px solid #E2E8F0;
            }
        """)
        
        left_layout = QVBoxLayout(left_frame)
        left_layout.setSpacing(5)
        left_layout.setContentsMargins(5, 5, 5, 10)
        
        # Cadre carré pour image/photo
        self.image_frame = QFrame()
        self.image_frame.setFixedSize(230, 330)
        self.image_frame.setStyleSheet("""
            QFrame {
                background-color: #F0F0F0;
                border: 2px dashed #C0C0C0;
                border-radius: 5px;
            }
        """)
        
        # Bouton pour prendre une photo
        self.capture_btn = QPushButton("Prendre une photo")
        self.capture_btn.clicked.connect(self.capture_photo)
        
        left_layout.addWidget(self.image_frame, alignment=Qt.AlignmentFlag.AlignCenter)
        left_layout.addWidget(self.capture_btn)
        left_layout.addStretch()
        
        # === CADRE DROIT (445px) avec défilement ===
        right_frame = QFrame()
        right_frame.setMinimumWidth(445)
        right_frame.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border-radius: 5px;
                border: 1px solid #E2E8F0;
            }
        """)
        
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(15, 15, 15, 15)
        
        # Zone de défilement pour le formulaire
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("QScrollArea { border: none; background-color: #ffffff;}")
        
        # Widget pour contenir les champs du formulaire
        form_widget = QWidget()
        self.form_layout = QVBoxLayout(form_widget)
        self.form_layout.setSpacing(10)
        
        # === CHAMPS DU FORMULAIRE (adaptés à votre base de données) ===
        
        # Titre (obligatoire)
        self.titre = QLineEdit(data["titre"] if data and "titre" in data else "")
        self.titre.setValidator(alnum_validator)
        self.form_layout.addWidget(QLabel("Titre"))
        self.form_layout.addWidget(self.titre)

        self.titre.textChanged.connect(self.check_capture_button)
        
        # Auteur (obligatoire)
        self.auteur = QLineEdit(data["auteur"] if data and "auteur" in data else "")
        self.auteur.setValidator(alphaall_validator)
        self.form_layout.addWidget(QLabel("Auteur"))
        self.form_layout.addWidget(self.auteur)
        
        # Type de ressource (obligatoire)
        self.type_ressource = QComboBox()
        self.type_ressource.addItems(["Livre", "Periodique", "DVD", "CD", "Ressource numérique"])
        self.type_ressource.setEditable(False)
        if data and "type_ressource" in data: 
            self.type_ressource.setCurrentText(data["type_ressource"])
        self.form_layout.addWidget(QLabel("Type de ressource"))
        self.form_layout.addWidget(self.type_ressource)
        
        
        # 1. Récupérer les genres depuis la base de données
        try:
            conn = sqlite3.connect(DB_PATH)  # Remplacez DB_PATH par votre chemin
            cursor = conn.cursor()
            
            # Requête pour obtenir tous les genres distincts
            cursor.execute("SELECT DISTINCT genre FROM ressources WHERE genre IS NOT NULL AND genre != '' ORDER BY genre")
            
            # Récupérer tous les résultats
            genres_existants = cursor.fetchall()
            conn.close()
            
            # Extraire les valeurs des tuples (fetchall retourne une liste de tuples)
            liste_genres = [genre[0] for genre in genres_existants]
            
        except sqlite3.Error as e:
            logger.error(f"Erreur lors de la récupération des genres : {e}")
            liste_genres = []  # Liste vide en cas d'erreur

        # 2. Créer et configurer le QComboBox
        self.combo_genre = QComboBox()

        # Rendre le ComboBox éditable
        self.combo_genre.setEditable(True)

        # Ajouter les genres récupérés à la liste déroulante
        if liste_genres:
            self.combo_genre.addItems(liste_genres)

        # 3. Ajouter le ComboBox à votre interface
        self.form_layout.addWidget(QLabel("Genre"))
        self.form_layout.addWidget(self.combo_genre)
        
        # Public cible (obligatoire)
        self.public_cible = QComboBox()
        self.public_cible.addItems(["Tout le monde", "Adulte", "Adolescent", "Enfant"])
        self.public_cible.setEditable(False)
        if data and "public_cible" in data: 
            self.public_cible.setCurrentText(data["public_cible"])
        else:
            self.public_cible.setCurrentText("Tous le monde")
        self.form_layout.addWidget(QLabel("Public cible"))
        self.form_layout.addWidget(self.public_cible)
        
        # Date d'enregistrement
        self.date_enregistrement = QDateEdit()
        self.date_enregistrement.setCalendarPopup(True)
        if data and "date_enregistrement" in data and data["date_enregistrement"]:
            self.date_enregistrement.setDate(QDate.fromString(data["date_enregistrement"], "yyyy-MM-dd"))
        else:
            self.date_enregistrement.setDate(QDate.currentDate())
        self.form_layout.addWidget(QLabel("Date d'enregistrement"))
        self.form_layout.addWidget(self.date_enregistrement)

        # Date de mise en circulation
        self.date_mise_en_circulation = QDateEdit()
        self.date_mise_en_circulation.setCalendarPopup(True)
        if data and "date_mise_en_circulation" in data :
            self.date_mise_en_circulation.setDate(QDate.fromString(data["date_mise_en_circulation"], "yyyy-MM-dd"))
        else:
            self.date_mise_en_circulation.setDate(QDate.currentDate())
        self.form_layout.addWidget(QLabel("Date de mise en circulation"))
        self.form_layout.addWidget(self.date_mise_en_circulation)
        
        # Description
        self.description = QTextEdit(data["description"] if data and "description" in data else "")
        self.description.setMaximumHeight(100)
        self.form_layout.addWidget(QLabel("Description"))
        self.form_layout.addWidget(self.description)
        
        # URL Cover (obligatoire)
        self.Url_cover = QLineEdit()
        self.Url_cover.setPlaceholderText("Généré automatiquement à la prise d'image")
        self.Url_cover.setMinimumHeight(30)
        self.Url_cover.setDisabled(True)
        self.form_layout.addWidget(QLabel("image de couverture (URL)"))
        self.form_layout.addWidget(self.Url_cover)
        
        # Prix
        self.prix = QLineEdit(str(data["prix"]) if data and "prix" in data else "")
        self.prix.setValidator(num_validator)
        self.form_layout.addWidget(QLabel("Prix"))
        self.form_layout.addWidget(self.prix)

        # === PREMIER GROUPBOX (ORIGINAL) ===
        self.original_group = self.create_widget_group(data)
        self.form_layout.addWidget(self.original_group)

        # Ajouter les widgets dupliqués s'il y a des données multiples
        if data and "duplicates" in data:
            for duplicate_data in data["duplicates"]:
                duplicated_group = self.create_widget_group(duplicate_data)
                self.form_layout.addWidget(duplicated_group)
                self.duplicated_widgets.append(duplicated_group)
        
        self.form_layout.addStretch()
        
        # Ajoutez ces connexions après avoir créé les champs
        self.titre.textChanged.connect(self.check_fields)
        self.titre.textChanged.connect(self.check_capture_button)  # Ajoutez cette ligne
        self.auteur.textChanged.connect(self.check_fields)
        self.combo_genre.currentTextChanged.connect(self.check_fields)
        self.prix.textChanged.connect(self.check_fields)
        self.Url_cover.textChanged.connect(self.check_fields)  # Activer bouton si URL remplie

        # Définir le widget de défilement
        scroll_area.setWidget(form_widget)
        right_layout.addWidget(scroll_area)
        
        # === BOUTONS EN BAS ===
        buttons_layout = QHBoxLayout()
        
        self.generate_qr_btn = QPushButton("Générer Code QR")
        self.generate_qr_btn.clicked.connect(self.show_save_dialog)
        self.generate_qr_btn.setMaximumWidth(150)
        
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.clicked.connect(self.reject)
        self.cancel_btn.setMaximumWidth(110)
        
        buttons_layout.addWidget(self.generate_qr_btn)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_btn)
        
        right_layout.addLayout(buttons_layout)
        
        # Ajouter les cadres gauche et droit au layout principal
        main_layout.addWidget(left_frame)
        main_layout.addWidget(right_frame)
        
        # Initialiser l'image si des données sont fournies
        if data and "url_cover" in data and data["url_cover"]:
            self.load_image_from_url(data["url_cover"])

        self.check_fields()
        self.check_capture_button()  # Vérifier l'état du bouton capture au démarrage


        self.current_image_path = ""

    def show_save_dialog(self) :
        if not self.validate_form():
            return
        data = self.get_data()
        # on passe maintenant l'objet data complet (dict) pour que le dialog dispose de qr_code, localisation, etat_physique
        dial = QRCodeDialog(self, self.titre.text().capitalize().strip(), data, self.user)
        dial.exec()
        self.accept()

    def capture_photo(self):
        """Ouvre un dialogue pour capturer une photo"""
        # Vérification de sécurité
        if not self.titre.text().strip():
            QMessageBox.warning(self, "Titre manquant", "Veuillez d'abord saisir le titre du livre.")
            return
        
        # Vérifier si une image existe déjà pour cette œuvre
        if hasattr(self, 'current_image_path') and self.current_image_path:
            # Demander confirmation pour remplacer l'image
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Confirmation")
            msg_box.setText("Une image existe déjà pour cette œuvre. Voulez-vous la remplacer?")
            msg_box.setIcon(QMessageBox.Icon.Question)
            btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
            btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
            msg_box.setDefaultButton(btn_non)
            msg_box.exec()
            
            if msg_box.clickedButton() == btn_non:
                return
        
        # Ouvrir le dialogue de capture
        dialog = CameraDialog(self, self.titre.text())
        dialog.exec()
    
    def check_capture_button(self):
        """Vérifie si le bouton de capture doit être activé ou désactivé"""
        titre_rempli = self.titre.text().strip() != ""
        self.capture_btn.setEnabled(titre_rempli)
        
        # Ajouter un tooltip informatif
        if titre_rempli:
            self.capture_btn.setToolTip("Cliquez pour prendre une photo de la couverture")
        else:
            self.capture_btn.setToolTip("Veuillez d'abord saisir le titre du livre")
        
        # Optionnel: changer le style pour indiquer l'état désactivé
        if titre_rempli:
            self.capture_btn.setStyleSheet("""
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
            """)
        else:
            self.capture_btn.setStyleSheet("""
                QPushButton {
                    background-color: #A0AEC0;
                    color: #E2E8F0;
                    border: none;
                    border-radius: 5px;
                    font-family: 'Roboto';
                    font-size: 16px;
                    font-weight: bold;
                    padding: 10px;
                    min-height: 30px;
                }
            """)
    
    def update_image_path(self, image_path):
        """Met à jour le chemin de l'image et l'affichage"""
        # Stocker le chemin de l'image
        self.current_image_path = image_path
        
        # Mettre à jour le champ URL
        self.Url_cover.setText(image_path)
        
        # Afficher l'image dans le cadre
        self.display_image(image_path)

    def display_image(self, image_path):
        """Affiche l'image dans le cadre"""
        if os.path.exists(image_path):
            pixmap = QPixmap(image_path)
            # Créer un label pour afficher l'image
            image_label = QLabel()
            image_label.setPixmap(pixmap.scaled(
                220, 330, Qt.AspectRatioMode.KeepAspectRatio, 
                Qt.TransformationMode.SmoothTransformation))
            image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            # Supprimer les anciens widgets du cadre
            for child in self.image_frame.children():
                if isinstance(child, QLabel):
                    child.deleteLater()
            
            # Ajouter le label au cadre
            layout = self.image_frame.layout()
            if layout is None:
                layout = QVBoxLayout()
                self.image_frame.setLayout(layout)
            layout.addWidget(image_label)
        else:
            # Afficher un message si l'image n'existe pas
            for child in self.image_frame.children():
                if isinstance(child, QLabel):
                    child.deleteLater()
            
            error_label = QLabel("Image non trouvée")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            layout = self.image_frame.layout()
            if layout is None:
                layout = QVBoxLayout()
                self.image_frame.setLayout(layout)
            layout.addWidget(error_label)
    
    def duplicate_widgets(self):
        """Duplique le groupe de widgets"""
        # Créer un nouveau groupe avec des champs vides
        new_group = self.create_widget_group()
        
        # Ajouter le nouveau groupe après le dernier groupe
        self.form_layout.insertWidget(self.form_layout.count() - 1, new_group)
        
        # Ajouter à la liste des widgets dupliqués
        self.duplicated_widgets.append(new_group)
        
        # Activer tous les boutons de suppression
        for group in [self.original_group] + self.duplicated_widgets:
            remove_btn = group.findChild(QPushButton, "remove_btn")
            if remove_btn:
                remove_btn.setEnabled(True)
    
    def remove_widget_group(self, group):
        """Supprime un groupe de widgets dupliqué"""
        if group in self.duplicated_widgets:
            # Retirer de la layout
            self.form_layout.removeWidget(group)
            
            # Retirer de la liste
            self.duplicated_widgets.remove(group)
            
            # Supprimer le widget
            group.deleteLater()
            # Désactiver les boutons de suppression s'il ne reste que l'original
            if len(self.duplicated_widgets) == 0:
                remove_btn = self.original_group.findChild(QPushButton, "remove_btn")
                if remove_btn:
                    remove_btn.setEnabled(False)
    
    def check_fields(self):
        # Liste des champs obligatoires
        required_fields = [
            self.titre.text().strip(),
            self.auteur.text().strip(),
            self.combo_genre.currentText().strip(),
            self.prix.text().strip()
            # self.Url_cover.text().strip()  # URL de couverture plus obligatoire
        ]
        
        # Vérifie si tous les champs sont remplis
        all_filled = all(field != "" for field in required_fields)
        
        # Active/désactive le bouton
        self.generate_qr_btn.setEnabled(all_filled)
    
    def validate_form(self):
        """Valide les champs obligatoires, y compris les champs dynamiques (localisation, état physique, quantité)"""
        # 1. Validation des champs principaux
        required_fields = [
            (self.titre.text().strip(), "titre"),
            (self.auteur.text().strip(), "auteur"),
            (self.combo_genre.currentText().strip(), "genre"),
            (self.public_cible.currentText().strip(), "public cible")
        ]
        
        for value, field_name in required_fields:
            if not value :
                QMessageBox.warning(self, "Champ obligatoire", 
                                  f"Le champ '{field_name}' est obligatoire.")
                return False
        
        # Validation du prix
        try:
            prix_val = float(self.prix.text()) if self.prix.text() else 0.0
            if prix_val < 0:
                QMessageBox.warning(self, "Prix invalide", "Le prix ne peut pas être négatif.")
                self.prix.setFocus()
                return False
        except ValueError:
            QMessageBox.warning(self, "Prix invalide", "Veuillez entrer un prix valide (nombre).")
            self.prix.setFocus()
            return False
            
        # 2. Validation des groupes dynamiques (exemplaires)
        # On rassemble tous les groupes (l'original + les dupliqués)
        all_groups = [self.original_group] + self.duplicated_widgets
        
        for i, group in enumerate(all_groups):
            widgets = getattr(group, 'widgets', None)
            if not widgets:
                continue
            
            # Localisation
            loc = widgets['localisation'].text().strip()
            if not loc:
                QMessageBox.warning(self, "Champ incomplet", 
                                    f"La localisation est obligatoire pour l'exemplaire n°{i+1}.")
                widgets['localisation'].setFocus()
                return False
            
            # État physique
            etat = widgets['etat_physique'].currentText().strip()
            if not etat:
                QMessageBox.warning(self, "Champ incomplet", 
                                    f"L'état physique est obligatoire pour l'exemplaire n°{i+1}.")
                widgets['etat_physique'].setFocus()
                return False
                
            # Quantité
            quantite_text = widgets["quantite"].text().strip()
            if not quantite_text:
                QMessageBox.warning(self, "Champ incomplet", 
                                    f"La quantité est obligatoire pour l'exemplaire n°{i+1}.")
                widgets["quantite"].setFocus()
                return False
                
            try:
                q = int(quantite_text)
                if q <= 0:
                    QMessageBox.warning(self, "Quantité invalide", 
                                        f"La quantité doit être supérieure à 0 pour l'exemplaire n°{i+1}.")
                    widgets["quantite"].setFocus()
                    return False
            except ValueError:
                QMessageBox.warning(self, "Quantité invalide", 
                                    f"La quantité doit être un nombre entier valide pour l'exemplaire n°{i+1}.")
                widgets["quantite"].setFocus()
                return False

        return True
    
    def create_widget_group(self, data=None):
        """Crée un groupe de widgets avec boutons + et - (widgets locaux, pas d'attribut self.* pour la localisation)"""
        group = QGroupBox("Exemplaire de Ressource")
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                border: 2px solid #2C5282;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox:title {
                font-weight : bold;
                color: #2C5282;
            }
        """)

        # validators
        alpha_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z]*"))
        alnum_validator = QRegularExpressionValidator(QRegularExpression("[a-zA-Z0-9]*"))
        num_validator = QRegularExpressionValidator(QRegularExpression("[0-9]*"))
        alphaall_validator = QRegularExpressionValidator(QRegularExpression(r"^[\p{L}\s'\-]+$"))

        # Layout principal du groupe
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(10)
        group_layout.setContentsMargins(15, 20, 15, 15)

        # === WIDGETS À L'INTÉRIEUR DU GROUPBOX ===

        # Quantité
        quantite_layout = QHBoxLayout()
        quantite = QLineEdit(str(data["quantite"]) if data and "quantite" in data else "1")
        quantite.setValidator(num_validator)
        quantite.setMaximumWidth(100)
        quantite_layout.addWidget(QLabel("Quantité"))
        quantite_layout.addWidget(quantite)
        group_layout.addLayout(quantite_layout)

        # État physique
        etat_layout = QHBoxLayout()
        etat_physique = QComboBox()
        etat_physique.addItems(["Neuf", "Bon", "Moyen", "Mauvais"])
        etat_physique.setEditable(False)
        if data and "etat_physique" in data:
            etat_physique.setCurrentText(data["etat_physique"])
        else:
            etat_physique.setCurrentText("Neuf")
        etat_layout.addWidget(QLabel("État physique"))
        etat_layout.addWidget(etat_physique)
        group_layout.addLayout(etat_layout)

        # Statut par exemplaire (ajouté pour éviter KeyError)
        statut_layout = QHBoxLayout()
        statut_general = QLineEdit("Disponible")
        statut_general.setEnabled(False)
        statut_layout.addWidget(QLabel("Statut"))
        statut_layout.addWidget(statut_general)
        group_layout.addLayout(statut_layout)

        # Localisation (local variable, pas self.localisation)
        localisation_layout = QHBoxLayout()
        localisation = QLineEdit(data["localisation"] if data and "localisation" in data else "")
        # si tu veux autoriser accents/espaces : utiliser alphaall_validator ou une regex adaptée
        localisation.setValidator(alnum_validator)  # tu peux remplacer par alphaall_validator si tu veux accents
        localisation_layout.addWidget(QLabel("Localisation"))
        localisation_layout.addWidget(localisation)
        group_layout.addLayout(localisation_layout)

        # Boutons + et - en bas à droite
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        add_btn = QPushButton("+")
        add_btn.setFixedSize(30, 30)
        add_btn.setObjectName("add_btn")
        add_btn.setProperty("class", "icon-button")
        add_btn.clicked.connect(self.duplicate_widgets)

        remove_btn = QPushButton("-")
        remove_btn.setFixedSize(30, 30)
        remove_btn.setObjectName("remove_btn")
        remove_btn.setProperty("class", "icon-button")
        remove_btn.setEnabled(False)
        remove_btn.clicked.connect(lambda: self.remove_widget_group(group))

        button_layout.addWidget(add_btn)
        button_layout.addWidget(remove_btn)

        group_layout.addLayout(button_layout)

        # Stocker les références aux widgets DANS le groupe (PAS self)
        group.widgets = {
            "quantite": quantite,
            "etat_physique": etat_physique,
            "statut_general": statut_general,
            "localisation": localisation,
            "remove_btn": remove_btn
        }

        return group

    def get_data(self):
        """Récupère les données du formulaire pour la base de données"""
        # Données de base
        base_data = {
            "titre": self.titre.text().capitalize(),
            "auteur": self.auteur.text().title(),
            "type_ressource": self.type_ressource.currentText().lower(),
            "genre": self.combo_genre.currentText().capitalize(),
            "public_cible": self.public_cible.currentText(),
            "date_enregistrement": self.date_enregistrement.date().toString("yyyy-MM-dd"),
            "description": self.description.toPlainText(),
            "url_cover": self.Url_cover.text().strip(),
            "date_mise_en_circulation": self.date_mise_en_circulation.date().toString("yyyy-MM-dd"),
            "prix": int(self.prix.text()) if self.prix.text() else 0
        }
        
        # Récupérer les données de tous les groupes
        all_groups_data = []
        
        # Données du groupe original
        original_data = self.get_widget_data(self.original_group)
        all_groups_data.append(original_data)

        # Données des groupes dupliqués
        for group in self.duplicated_widgets:
            group_data = self.get_widget_data(group)
            all_groups_data.append(group_data)
        
        # Calculer la quantité totale
        total_quantite = sum(group_data["quantite"] for group_data in all_groups_data)
        
        # Générer les codes QR pour chaque exemplaire
        qr_codes = []
        statuts = []
        etats = []
        localisations = []
        
        exemplaire_num = 1
        for group_data in all_groups_data:
            quantite = group_data["quantite"]
            for i in range(quantite):
                # Créer un code QR unique pour chaque exemplaire
                qr_code = f"{base_data['titre'].replace(' ', '')}_{base_data['date_enregistrement']}_{group_data['localisation'].replace(' ', '')}_{group_data['etat_physique']}_{exemplaire_num}"
                qr_codes.append(qr_code)
                statuts.append(group_data.get("statut_general", "Disponible"))
                etats.append(group_data["etat_physique"])
                localisations.append(group_data["localisation"])
                exemplaire_num += 1
        
        # Ajouter les listes aux données de base
        base_data.update({
            "statut_general": statuts,
            "quantite": total_quantite,  # Quantité totale (somme de toutes les quantités)
            "qr_code": qr_codes,         # Liste de tous les codes QR générés
            "etat_physique": etats,
            "localisation": localisations
        })
        
        return base_data
    
    def get_widget_data(self, group):
        """Récupère les données d'un groupe spécifique (conversion robuste de la quantité)"""
        widgets = group.widgets

        # quantité : conversion sûre
        quant_text = widgets["quantite"].text().strip()
        try:
            quant = int(quant_text)
            if quant < 1:
                quant = 1
        except Exception:
            quant = 1

        statut = ""
        try:
            statut = widgets["statut_general"].text().lower()
        except Exception:
            # fallback si pour une raison quelconque le widget n'existe pas
            statut = "disponible"

        return {
            "quantite": quant,
            "etat_physique": widgets["etat_physique"].currentText().lower(),
            "localisation": widgets["localisation"].text().strip(),
            "statut_general": statut
        }

    def accept(self):
        """Valide le formulaire avant d'accepter et enregistre en base de données"""
        # Si tout s'est bien passé, accepter le dialogue
        super().accept()

class QRCodeDialog(QDialog):
    def __init__(self, parent, titre, data, user):
        super().__init__(parent)
        self.original_input = data  # peut être dict (base_data) ou list
        self.titre = titre
        self.user = user
        self.qr_images = []  # contiendra des tuples (img_path, localisation, etat)
        
        self.setup_ui()
        # Préparer self.qr_data_list en structure uniforme [(data, loc, etat), ...]
        self._prepare_qr_data_list()
        # Générer images QR
        self.generate_qr_codes()

    def setup_ui(self):
        self.setWindowTitle("Gestion des codes QR")
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)

        # Cadre de prévisualisation
        preview_frame = QFrame()
        preview_frame.setStyleSheet("border: 1px solid #ccc; background-color: white;")
        preview_layout = QVBoxLayout(preview_frame)

        self.preview_label = QLabel("Aperçu des codes QR générés")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(self.preview_label)

        self.info_label = QLabel("0 codes QR à générer")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(self.info_label)

        layout.addWidget(preview_frame)

        # Cadre des boutons
        button_frame = QFrame()
        button_layout = QHBoxLayout(button_frame)

        self.save_btn = QPushButton("Générer PDF")
        self.save_btn.clicked.connect(self.generate_pdf)

        cancel_btn = QPushButton("Annuler")
        cancel_btn.clicked.connect(self.reject)

        button_layout.addWidget(self.save_btn)
        button_layout.addStretch()
        button_layout.addWidget(cancel_btn)

        layout.addWidget(button_frame)

    def _prepare_qr_data_list(self):
        """
        Standardise self.qr_data_list en une liste de tuples (data_str, localisation, etat)
        Accepté en entrée :
        - un dict (base_data) contenant 'qr_code' (list) + optionnel 'localisation' et 'etat_physique'
        - une list d'éléments (str) ou (tuple/list)
        """
        inp = self.original_input
        qr_list = []

        if isinstance(inp, dict):
            codes = inp.get("qr_code", []) or []
            locs = inp.get("localisation", []) or []
            etats = inp.get("etat_physique", []) or []
            # si locs/etats sont des strings uniques, essayer de les rendre lists
            if isinstance(locs, str):
                locs = [locs] * len(codes)
            if isinstance(etats, str):
                etats = [etats] * len(codes)

            for i, code in enumerate(codes):
                loc = locs[i] if i < len(locs) else ""
                et = etats[i] if i < len(etats) else ""
                qr_list.append((str(code), str(loc), str(et)))

        elif isinstance(inp, (list, tuple)):
            for item in inp:
                if isinstance(item, (list, tuple)):
                    if len(item) >= 3:
                        qr_list.append((str(item[0]), str(item[1]), str(item[2])))
                    elif len(item) == 2:
                        qr_list.append((str(item[0]), str(item[1]), ""))
                    elif len(item) == 1:
                        qr_list.append((str(item[0]), "", ""))
                else:
                    # élément simple (string)
                    qr_list.append((str(item), "", ""))
        else:
            # fallback : rien
            qr_list = []

        self.qr_data_list = qr_list
        self.info_label.setText(f"{len(self.qr_data_list)} codes QR à générer pour '{self.titre}'")

    def save_to_database(self, file_path):
        """Enregistre les exemplaires (issus de data) et le PDF (file_path) dans la base de données."""
        conn = None
        try:
            # --- Récupérer data de façon robuste ---
            # 1) si on a déjà un dict complet en entrée -> l'utiliser
            if isinstance(self.original_input, dict):
                data = self.original_input
            else:
                # 2) sinon essayer d'appeler get_data() sur le parent (RessourceDialog)
                parent = self.parent()
                if parent is not None and hasattr(parent, "get_data"):
                    try:
                        data = parent.get_data()
                    except Exception as e:
                        # fallback minimal si parent.get_data échoue
                        logger.error("parent.get_data() a échoué :", e)
                        data = {"qr_code": []}
                else:
                    data = {"qr_code": []}

            # Normaliser les listes (pour éviter IndexError)
            codes = data.get("qr_code", []) or []
            locs = data.get("localisation", []) or []
            etats = data.get("etat_physique", []) or []
            statuts = data.get("statut_general", []) or []

            # Si locs/etats/statuts sont des chaînes simples, dupliquer leur valeur pour chaque code
            if isinstance(locs, str):
                locs = [locs] * len(codes)
            if isinstance(etats, str):
                etats = [etats] * len(codes)
            if isinstance(statuts, str):
                statuts = [statuts] * len(codes)

            # S'assurer qu'on a des listes de la bonne longueur (remplir par chaînes vides si nécessaire)
            def pad_list(lst, length):
                lst = list(lst)
                if len(lst) < length:
                    lst.extend([""] * (length - len(lst)))
                return lst

            codes = list(codes)
            n = len(codes)
            locs = pad_list(locs, n)
            etats = pad_list(etats, n)
            statuts = pad_list(statuts, n)

            # --- Connexion à la DB et insertion des exemplaires ---
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # ── VÉRIFICATION DOUBLONS RESSOURCES ──
            titre_verif = data.get("titre", "").strip()
            auteur_verif = data.get("auteur", "").strip()

            if titre_verif and auteur_verif:
                cursor.execute("""
                    SELECT id_ressource, titre, auteur, localisation 
                    FROM ressources 
                    WHERE LOWER(titre) = LOWER(?) AND LOWER(auteur) = LOWER(?)
                    LIMIT 5
                """, (titre_verif, auteur_verif))

                doublons_existants = cursor.fetchall()

                if doublons_existants:
                    # Construire le message avec la liste des doublons
                    details_doublons = "\n".join(
                        f"  • ID {row[0]} — {row[1]} par {row[2]} (localisation: {row[3] or 'N/A'})"
                        for row in doublons_existants
                    )
                    nb_doublons = len(doublons_existants)
                    suffixe = "s" if nb_doublons > 1 else ""

                    msg_box = QMessageBox(self)
                    msg_box.setWindowTitle("Ressource existante")
                    msg_box.setIcon(QMessageBox.Icon.Warning)
                    msg_box.setText(
                        f"{nb_doublons} ressource{suffixe} avec le même titre et auteur "
                        f"existe{suffixe} déjà :\n\n{details_doublons}\n\n"
                        "Voulez-vous continuer l'enregistrement ?")
                    btn_oui = msg_box.addButton("Oui, continuer", QMessageBox.ButtonRole.YesRole)
                    btn_non = msg_box.addButton("Non, annuler", QMessageBox.ButtonRole.NoRole)
                    msg_box.setDefaultButton(btn_non)
                    msg_box.exec()

                    if msg_box.clickedButton() == btn_non:
                        conn.close()
                        return

            for i in range(n):
                exemplaire_data = {
                    "titre": data.get("titre", ""),
                    "auteur": data.get("auteur", ""),
                    "type_ressource": data.get("type_ressource", ""),
                    "genre": data.get("genre", ""),
                    "public_cible": data.get("public_cible", ""),
                    "date_enregistrement": data.get("date_enregistrement", ""),
                    "description": data.get("description", ""),
                    "url_cover": data.get("url_cover", ""),
                    "statut_general": statuts[i] if i < len(statuts) else "Disponible",
                    "qr_code": codes[i],
                    "etat_physique": etats[i] if i < len(etats) else "",
                    "date_mise_en_circulation": data.get("date_mise_en_circulation", ""),
                    "localisation": locs[i] if i < len(locs) else "",
                    "prix": float(data.get("prix", 0) or 0)
                }

                cursor.execute("""
                    INSERT INTO ressources 
                    (titre, auteur, type_ressource, genre, public_cible, date_enregistrement, 
                    description, url_cover, statut_general, qr_code, etat_physique, 
                    date_mise_en_circulation, localisation, traitee_par, prix)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    exemplaire_data["titre"],
                    exemplaire_data["auteur"],
                    exemplaire_data["type_ressource"],
                    exemplaire_data["genre"],
                    exemplaire_data["public_cible"],
                    exemplaire_data["date_enregistrement"],
                    exemplaire_data["description"],
                    exemplaire_data["url_cover"],
                    exemplaire_data["statut_general"],
                    exemplaire_data["qr_code"],
                    exemplaire_data["etat_physique"],
                    exemplaire_data["date_mise_en_circulation"],
                    exemplaire_data["localisation"],
                    self.user,
                    exemplaire_data["prix"]
                ))

            conn.commit()
            logger.info(f"Ressources enregistrées avec succès en base de données")

            # --- Enregistrer le PDF dans la table 'fichiers' ---
            try:
                from datetime import datetime
                titre = data.get("titre", self.titre or "codes_qr")
                cursor.execute(
                    "INSERT INTO fichiers (nom_fichier, chemin_fichier, type_de_fichier, date_ajout, traitee_par, utilite) VALUES (?, ?, ?, ?, ?, ?)",
                    (titre, file_path, "fichier pdf", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.user, "ressources")
                )
                conn.commit()
                logger.info(f"Fichier PDF enregistré: {titre}")
            except Exception as e:
                # si l'enregistrement du fichier échoue, on log et on continue (les exemplaires ont déjà été insérés)
                logger.error("Erreur insertion table fichiers :", e)

        except Exception as e:
            # rollback si une connexion a été ouverte
            if conn:
                try:
                    conn.rollback()
                except Exception:
                    pass
            # Afficher l'erreur à l'utilisateur
            QMessageBox.critical(self, "Erreur", f"Erreur lors de l'enregistrement en base: {e}")
            logger.error("Détail erreur save_to_database:", e)
        finally:
            # fermer la connexion seulement si elle existe
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def generate_qr_codes(self):
        """Génère les images des codes QR avec informations de localisation et état"""
        self.qr_images = []
        for data_str, localisation, etat in self.qr_data_list:
            qr = qrcode.QRCode(
                version=2,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=18,
                border=4,
            )
            qr.add_data(data_str)
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")

            # Sauvegarder l'image temporairement
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                img.save(tmp.name)
                self.qr_images.append((tmp.name, localisation, etat))

        # Afficher le premier code QR en aperçu (si existe)
        if self.qr_images:
            img_path, localisation, etat = self.qr_images[0]
            pixmap = QPixmap(img_path)
            qr_preview = QLabel()
            qr_preview.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
            qr_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            # Ajouter l'aperçu à l'UI (sous le preview_label)
            parent_layout = self.preview_label.parent().layout()
            parent_layout.addWidget(qr_preview)

    def generate_pdf(self):
        """Génère le PDF avec tous les codes QR groupés par localisation et état"""
        # Nom du fichier avec titre et heure
        filename = f"{self.titre}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath, _ = QFileDialog.getSaveFileName(self, "Enregistrer le PDF", filename, "PDF Files (*.pdf)")

        if not filepath:
            return

        try:
            # Récupérer le dernier ID de ressource pour la numérotation
            dernier_id = self.get_dernier_id_ressource()
            
            self.generated_pdf_path = filepath
            # Création du PDF
            c = canvas.Canvas(filepath, pagesize=A4)
            width, height = A4

            margin = 0.5 * cm
            qr_size = 3.6 * cm  # Ajusté pour 5 par ligne
            text_height = 0.5 * cm
            spacing = 0.5 * cm
            header_height = 1.0 * cm

            usable_width = width - 2 * margin
            num_per_line = max(1, int(usable_width // (qr_size + spacing)))

            usable_height = height - 2 * margin
            num_lines = max(1, int(usable_height // (qr_size + spacing + header_height + text_height)))

            # Grouper les codes QR par localisation et état
            grouped_qr = {}
            for img_path, localisation, etat in self.qr_images:
                key = (localisation or "Indéterminé", etat or "Indéterminé")
                grouped_qr.setdefault(key, []).append(img_path)

            current_y = height - margin
            page_num = 1
            compteur_id = dernier_id + 1  # Commencer à partir du prochain ID disponible

            # Titre principal
            c.setFont("Helvetica-Bold", 16)
            c.drawCentredString(width / 2, current_y, f"{self.titre} - Codes QR")
            current_y -= header_height + 10

            for (localisation, etat), img_paths in grouped_qr.items():
                lines_needed = (len(img_paths) + num_per_line - 1) // num_per_line
                space_needed = lines_needed * (qr_size + spacing + text_height) + header_height

                if current_y - space_needed < margin:
                    c.showPage()
                    current_y = height - margin
                    page_num += 1
                    # Afficher l'en-tête de page sans réinitialiser le compteur
                    c.setFont("Helvetica-Bold", 16)
                    c.drawCentredString(width / 2, current_y, f"{self.titre} - Codes QR (Page {page_num})")
                    current_y -= header_height

                # En-tête du groupe
                current_y -= header_height
                c.setFont("Helvetica-Bold", 12)
                c.drawString(margin, current_y, f"Localisation: {localisation} - État: {etat}")
                current_y -= spacing

                # Ajouter les codes QR du groupe avec leurs numéros
                for i, img_path in enumerate(img_paths):
                    if i % num_per_line == 0 and i != 0:
                        current_y -= (qr_size + spacing + text_height)
                        if current_y - (qr_size + text_height) < margin:
                            c.showPage()
                            current_y = height - margin
                            page_num += 1
                            # Afficher l'en-tête de page sans réinitialiser le compteur
                            c.setFont("Helvetica-Bold", 16)
                            c.drawCentredString(width / 2, current_y, f"{self.titre} - Codes QR (Page {page_num})")
                            current_y = height - margin - header_height
                            # Réajouter en-tête de groupe
                            current_y -= header_height
                            c.setFont("Helvetica-Bold", 12)
                            c.drawString(margin, current_y, f"Localisation: {localisation} - État: {etat} (suite)")
                            current_y -= spacing

                    col = i % num_per_line
                    x = margin + col * (qr_size + spacing)
                    
                    # Afficher le numéro de ressource au-dessus du QR code
                    c.setFont("Helvetica", 8)
                    c.drawCentredString(x + qr_size/2, current_y, f"Ressource #{compteur_id}")
                    
                    # Afficher le code QR
                    c.drawImage(img_path, x, current_y - qr_size - text_height, width=qr_size, height=qr_size)
                    
                    compteur_id += 1  # Incrémenter pour le prochain QR code

                current_y -= (qr_size + spacing + text_height)

            c.save()

            # Enregistrement dans la base de données (on passe le chemin du PDF)
            self.save_to_database(self.generated_pdf_path)

            QMessageBox.information(self, "Succès", f"PDF généré avec succès et enregistré: {self.generated_pdf_path}")
            self.accept()
            # Ne pas fermer automatiquement, laisse l'utilisateur choisir
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération du PDF: {str(e)}")

    def get_dernier_id_ressource(self):
        """Récupère le dernier ID de ressource depuis la base de données"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT MAX(id_ressource) FROM ressources")
            result = cursor.fetchone()
            conn.close()
            
            if result and result[0] is not None:
                return result[0]
            else:
                return 0  # Si la table est vide, commencer à 1
        except Exception as e:
            logger.error(f"Erreur récupération dernier ID ressource: {e}")
            return 0

    def afficher_en_tete_page(self, c, width, height, current_y, page_num):
        """Affiche l'en-tête de page et retourne le compteur ID"""
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(width / 2, current_y, f"{self.titre} - Codes QR (Page {page_num})")
    
    def cleanup(self):
        """Nettoie les fichiers temporaires (images QR)"""
        for item in self.qr_images:
            try:
                img_path = item[0] if isinstance(item, (list, tuple)) else item
                if os.path.exists(img_path):
                    os.unlink(img_path)
            except Exception:
                pass

    def reject(self):
        self.cleanup()
        super().reject()

    def accept(self):
        """
        Nettoie les fichiers temporaires (images QR) et ferme le dialogue
        """
        self.cleanup()
        super().accept()

class CameraDialog(QDialog):
    def __init__(self, parent=None, titre_oeuvre=""):
        super().__init__(parent)
        self.parent = parent
        self.titre_oeuvre = titre_oeuvre or ""
        self.camera = None
        self.camera_backend = None
        self.camera_index = None
        self.setWindowTitle("Capture d'image")
        self.setFixedSize(400, 650)

        # Layout principal
        layout = QVBoxLayout()

        # Label pour l'affichage de la caméra
        self.camera_label = QLabel()
        self.camera_label.setFixedSize(350, 500)
        self.camera_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_label.setStyleSheet("border: 1px solid #ccc; background-color: #f0f0f0;")
        layout.addWidget(self.camera_label, alignment=Qt.AlignmentFlag.AlignCenter)

        # Layout pour les boutons
        button_layout = QHBoxLayout()

        # Bouton pour sélectionner une image
        self.select_btn = QPushButton("Sélectionner une image")
        self.select_btn.clicked.connect(self.select_image)
        button_layout.addWidget(self.select_btn)

        # Bouton pour prendre une photo
        self.capture_btn = QPushButton("Prendre une photo")
        self.capture_btn.clicked.connect(self.capture_image)
        button_layout.addWidget(self.capture_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

        # Initialiser la caméra
        self.init_camera()

    def get_supported_backends(self):
        """Retourne les backends à essayer selon l'OS"""
        system = platform.system()
        
        if system == "Windows":
            # Windows: DSHOW pour Logitech, MSMF pour moderne, ANY pour dernier recours
            return [
                cv2.CAP_DSHOW,    # DirectShow - excellent pour Logitech
                cv2.CAP_MSMF,     # Media Foundation (Windows 8+)
                cv2.CAP_ANY       # Dernier recours
            ]
        elif system == "Darwin":  # macOS
            return [cv2.CAP_AVFOUNDATION]  # Apple AVFoundation
        else:  # Linux et autres
            return [
                cv2.CAP_V4L2,     # Video4Linux2
                cv2.CAP_GSTREAMER,# GStreamer
                cv2.CAP_ANY       # Dernier recours
            ]

    def configure_camera(self, camera):
        """Configure la caméra pour une compatibilité maximale"""
        if not camera or not camera.isOpened():
            return False
        
        try:
            # Liste des configurations à essayer (codec, largeur, hauteur)
            configurations = [
                # Logitech C270 optimal: MJPG, 1280x720
                (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),
                # Configuration générique 1
                (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),
                # Configuration générique 2
                (-1, 640, 480),  # Codec par défaut
                # Dernier recours: basse résolution
                (-1, 320, 240),
            ]
            
            for codec, width, height in configurations:
                try:
                    if codec != -1:
                        camera.set(cv2.CAP_PROP_FOURCC, codec)
                    
                    camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                    
                    # Vérifier si la configuration fonctionne
                    for _ in range(3):  # Plusieurs tentatives
                        ret, frame = camera.read()
                        if ret and frame is not None:
                            actual_width = int(camera.get(cv2.CAP_PROP_FRAME_WIDTH))
                            actual_height = int(camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
                            logger.info(f"Caméra configurée: {actual_width}x{actual_height}, codec: {codec}")
                            return True
                        time.sleep(0.05)
                        
                except Exception as e:
                    logger.warning(f"Configuration échouée: {e}")
                    continue
            
            # Si aucune configuration ne marche, essayer de lire quand même
            ret, frame = camera.read()
            if ret and frame is not None:
                logger.info("Caméra fonctionne avec configuration par défaut")
                return True
                
        except Exception as e:
            logger.error(f"Erreur configuration caméra: {e}")
        
        return False

    def init_camera(self):
        """Initialise la caméra avec détection universelle"""
        try:
            backends = self.get_supported_backends()
            max_index = 5  # Teste jusqu'à 6 caméras (0-5)
            
            for backend in backends:
                for index in range(max_index + 1):
                    try:
                        logger.info(f"Test caméra index {index}, backend {backend}")
                        camera = cv2.VideoCapture(index, backend)
                        
                        if camera.isOpened():
                            # Donner du temps d'initialisation
                            time.sleep(0.1)
                            
                            # Tenter de lire une frame
                            ret, frame = camera.read()
                            if ret and frame is not None:
                                # Configuration de la caméra
                                if self.configure_camera(camera):
                                    self.camera = camera
                                    self.camera_backend = backend
                                    self.camera_index = index
                                    logger.info(f"Caméra initialisée: index={index}, backend={backend}")
                                    
                                    # Démarrer le timer d'actualisation
                                    self.timer = QTimer()
                                    self.timer.timeout.connect(self.update_frame)
                                    self.timer.start(30)
                                    return
                            
                            camera.release()
                            
                    except Exception as e:
                        logger.warning(f"Erreur caméra index {index}: {e}")
                        if 'camera' in locals():
                            camera.release()
            
            # Si aucune caméra trouvée
            self.camera_label.setText("Caméra non disponible\nUtilisez 'Sélectionner une image'")
            self.capture_btn.setEnabled(False)
            logger.warning("Aucune caméra fonctionnelle trouvée")
            
        except Exception as e:
            QMessageBox.warning(self, "Erreur", f"Impossible d'accéder à la caméra: {str(e)}")
            logger.error(f"Erreur initialisation caméra: {e}")

    @Slot()
    def update_frame(self):
        """Met à jour l'affichage de la caméra avec recadrage en ratio 2:3 portrait"""
        if self.camera and self.camera.isOpened():
            try:
                ret, frame = self.camera.read()
                if ret and frame is not None:
                    # Afficher miroir pour UX
                    frame = cv2.flip(frame, 1)
                    
                    # Recadrer l'image au ratio 2:3 portrait (pour les couvertures de livres)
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
                    self.current_frame = frame.copy()
                    
                    rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_image.shape
                    bytes_per_line = ch * w
                    qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)

                    pixmap = QPixmap.fromImage(qt_image)
                    self.camera_label.setPixmap(pixmap.scaled(
                        350, 525, Qt.AspectRatioMode.KeepAspectRatio, 
                        Qt.TransformationMode.SmoothTransformation))
                else:
                    logger.warning("Échec lecture frame caméra")
                    
            except Exception as e:
                logger.error(f"Erreur update_frame: {e}")

    def select_image(self):
        """Ouvre un dialogue pour sélectionner une image"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Sélectionner une image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.tif *.webp)")
        if file_path:
            self.process_image(file_path)

    def capture_image(self):
        """Capture une image depuis la caméra (utilise le frame recadré en ratio 2:3)"""
        if self.camera and self.camera.isOpened():
            # Utiliser le frame déjà recadré si disponible
            if hasattr(self, 'current_frame') and self.current_frame is not None:
                frame = self.current_frame.copy()
            else:
                # Sinon, lire et recadrer manuellement
                ret, frame = self.camera.read()
                if ret and frame is not None:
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
                else:
                    QMessageBox.warning(self, "Erreur", "Impossible de capturer l'image.")
                    return
            
            # Sauvegarder temporairement
            temp_dir = Path(os.getenv("TMPDIR") or os.getenv("TMP") or os.getenv("TEMP") or ".")
            temp = int(datetime.datetime.now().timestamp())
            temp_path = temp_dir / f"temp_capture_{temp}.jpg"
            cv2.imwrite(str(temp_path), frame)
            self.process_image(str(temp_path))
        else:
            QMessageBox.warning(self, "Caméra indisponible", 
                              "La caméra n'est pas accessible. Veuillez sélectionner une image.")

    def find_resources_dir(self) -> Path:
        """
        Retourne le dossier 'Images/Ressources' en utilisant les chemins centralisés.
        Fonctionne en mode développement et packagé.
        """
        from Backend.Utils.paths import get_user_images_path
        
        # Utiliser le chemin centralisé qui fonctionne en dev et en production
        resources_dir = get_user_images_path() / "Ressources"
        resources_dir.mkdir(parents=True, exist_ok=True)
        return resources_dir

    def _get_title_for_filename(self) -> str:
        """Détermine un titre utile pour nommer le fichier : priorise self.titre_oeuvre puis parent.titre.text()"""
        title = ""
        # 1) titre passé au dialog
        if self.titre_oeuvre and str(self.titre_oeuvre).strip():
            title = str(self.titre_oeuvre).strip()
        # 2) sinon essayer de récupérer depuis le parent (QLineEdit)
        elif hasattr(self.parent, "titre") and callable(getattr(self.parent.titre, "text", None)):
            title = self.parent.titre.text().strip()
        # 3) sinon fallback resource_data titre si dispo
        elif hasattr(self.parent, "resource_data") and isinstance(self.parent.resource_data, dict):
            title = self.parent.resource_data.get("titre", "").strip()
        
        # Normalisation des caractères spéciaux et accentués
        return self._normalize_filename(title)

    def _normalize_filename(self, text: str) -> str:
        """
        Normalise le texte pour le nom de fichier :
        - Remplace les apostrophes et tirets par _
        - Convertit les caractères accentués en non-accentués
        - Supprime les autres caractères spéciaux
        """
        if not text:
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
        
        # Normalisation Unicode (NFKD) pour séparer les accents des lettres
        normalized = unicodedata.normalize('NFKD', text)
        
        # Remplacer les caractères accentués
        for accented, replacement in accent_replacements.items():
            normalized = normalized.replace(accented, replacement)
        
        # Convertir en ASCII en ignorant les caractères non-ASCII (reste des accents non couverts)
        ascii_text = normalized.encode('ascii', 'ignore').decode('ascii')
        
        # Remplacer les apostrophes et tirets par des underscores
        ascii_text = ascii_text.replace("'", "_").replace("-", "_")
        
        # Supprimer les caractères non alphanumériques (sauf underscore)
        # et remplacer les espaces par underscore
        import re
        # Remplacer les espaces par underscore
        ascii_text = ascii_text.replace(" ", "_")
        # Ne garder que les lettres, chiffres et underscores
        ascii_text = re.sub(r'[^a-zA-Z0-9_]', '_', ascii_text)
        
        # Remplacer les underscores multiples par un seul
        ascii_text = re.sub(r'_+', '_', ascii_text)
        
        # Supprimer les underscores au début et à la fin
        ascii_text = ascii_text.strip('_')
        
        # Si vide après nettoyage, retourner un nom générique
        if not ascii_text:
            from datetime import datetime
            return f"cover_{int(datetime.now().timestamp())}"
        
        return ascii_text

    def process_image(self, image_path):
        """Traite l'image capturée ou sélectionnée et la sauvegarde dans Data/Images/Ressources (racine projet)"""
        try:
            # Trouver le dossier de ressources (recherche ascendante)
            dest_dir = self.find_resources_dir()

            # Obtenir un titre valide
            title = self._get_title_for_filename()

            filename = f"{title}.jpg"
            dest_path = dest_dir / filename

            # Vérifier si le fichier existe déjà et ajouter un suffixe si nécessaire
            counter = 1
            original_dest_path = dest_path
            while dest_path.exists():
                dest_path = original_dest_path.parent / f"{original_dest_path.stem}_{counter}{original_dest_path.suffix}"
                counter += 1

            # Lire l'image source
            img = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
            if img is None:
                raise ValueError(f"Impossible de charger l'image depuis {image_path}")

            # Si image a canal alpha, convertir en BGR
            if img.ndim == 3 and img.shape[2] == 4:
                # Convert RGBA -> BGR
                img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

            # Écrire en JPEG (qualité raisonnable)
            cv2.imwrite(str(dest_path), img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])

            # Supprimer le fichier temporaire si on l'a créé dans le temp dir
            if Path(image_path).name.startswith("temp_capture_") and Path(image_path).exists():
                try:
                    Path(image_path).unlink()
                except Exception:
                    pass

            # Mettre à jour le parent : on envoie le chemin absolu pour éviter les problèmes d'os.path.exists
            abs_path = str(dest_path.resolve())
            if hasattr(self.parent, "update_image_path"):
                self.parent.update_image_path(abs_path)

            # Fermer le dialogue
            self.accept()

        except Exception as e:
            logger.error(str(e))
            QMessageBox.critical(self, "Erreur", f"Erreur lors du traitement de l'image: {str(e)}")

    def closeEvent(self, event):
        """Nettoyer à la fermeture du dialogue"""
        if self.camera and self.camera.isOpened():
            self.camera.release()
            logger.info("Caméra libérée")
        if hasattr(self, 'timer'):
            self.timer.stop()
        super().closeEvent(event)

