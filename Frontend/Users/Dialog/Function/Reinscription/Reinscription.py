# Reinscription.py
"""Dialogues de réinscription pour les élèves, personnel et administrateurs"""

import sys
import os
import shutil
import sqlite3
from datetime import datetime, date
from pathlib import Path

# PySide6 imports spécifiques
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QWidget, QScrollArea, QGroupBox,
    QLabel, QLineEdit, QComboBox, QPushButton,
    QMessageBox, QFileDialog, QDateEdit
)
from PySide6.QtCore import Qt, QRegularExpression, QDate
from PySide6.QtGui import QPixmap, QRegularExpressionValidator

# OpenCV for camera
import cv2
import platform
import time
# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

# Import des dialogues de caméra
from Frontend.Users.Dialog.Function.Reinscription.Camera_reinscription import CameraCaptureDialogELV, CameraCaptureDialogPER, CameraCaptureDialogADM

DB_PATH = get_database_path()

class ReinscriptionEleveDialog(QDialog):
    def __init__(self, eleve_info, parent=None):
        super().__init__(parent)
        self.eleve_info = eleve_info
        self.parent = parent
        self.user = getattr(parent, 'user', 'Système')
        self.new_photo_path = None
        self.setup_ui()
        self.load_eleve_data()
        
    def setup_ui(self):
        self.setWindowTitle(f"Réinscription - {self.eleve_info.get('prenom', '')} {self.eleve_info.get('nom', '')}")
        self.setFixedSize(600, 600)
        
        layout = QVBoxLayout()
        
        # Titre
        title = QLabel("RÉINSCRIPTION ÉLÈVE")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1A365D; margin: 10px;")
        layout.addWidget(title)
        
        # Scroll area pour le contenu
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        
        # Section photo et informations de base
        info_group = QGroupBox("Informations personnelles")
        info_layout = QHBoxLayout()
        
        # Photo de profil
        photo_layout = QVBoxLayout()
        self.photo_label = QLabel()
        self.photo_label.setFixedSize(150, 150)
        self.photo_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: white;")
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        btn_changer_photo = QPushButton("Changer photo")
        btn_changer_photo.clicked.connect(self.changer_photo)
        btn_supprimer_photo = QPushButton("Supprimer photo")
        btn_supprimer_photo.clicked.connect(self.supprimer_photo)
        
        photo_layout.addWidget(self.photo_label)
        photo_layout.addWidget(btn_changer_photo)
        photo_layout.addWidget(btn_supprimer_photo)
        info_layout.addLayout(photo_layout)
        
        # Informations non modifiables
        info_form_layout = QFormLayout()
        self.nom_label = QLabel()
        self.prenom_label = QLabel()
        self.sexe_label = QLabel()
        
        info_form_layout.addRow("Nom:", self.nom_label)
        info_form_layout.addRow("Prénom:", self.prenom_label)
        info_form_layout.addRow("Sexe:", self.sexe_label)
        
        info_layout.addLayout(info_form_layout)
        info_group.setLayout(info_layout)
        content_layout.addWidget(info_group)
        
        # Informations modifiables
        modifiable_group = QGroupBox("Informations à mettre à jour")
        modifiable_layout = QFormLayout()
        
        self.telephone_edit = QLineEdit()
        self.telephone_edit.setValidator(QRegularExpressionValidator(QRegularExpression("[0-9]*")))
        
        self.telephone_second_edit = QLineEdit()
        self.telephone_second_edit.setValidator(QRegularExpressionValidator(QRegularExpression("[0-9]*")))
        
        self.nom_parent_edit = QLineEdit()
        self.prenom_parent_edit = QLineEdit()
        
        self.telephone_parent_edit = QLineEdit()
        self.telephone_parent_edit.setValidator(QRegularExpressionValidator(QRegularExpression("[0-9]*")))
        
        self.telephone_parent_second_edit = QLineEdit()
        self.telephone_parent_second_edit.setValidator(QRegularExpressionValidator(QRegularExpression("[0-9]*")))
        
        self.inscrit_sur_combo = QComboBox()
        self.inscrit_sur_combo.addItems(["android", "ios", "carte physique"])
        
        main_levels = [
            "Maternelle", "CP", "CE", "CM",
            "6ème", "5ème", "4ème", "3ème",
            "2nde A2", "2nde C",
            "1ère A1", "1ère A2", "1ère C", "1ère D",
            "Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D",
            "Tles E", "Tles F", "Tles G", "Tles H", "BT Compta", "BT Electro", "BT Secretariat-bureau et compta"
        ]
        self.classe_combo = QComboBox()
        self.classe_combo.addItems(main_levels)
        
        self.numero_classe_combo = QComboBox()
        
        self.date_expiration = QDateEdit()
        self.date_expiration.setCalendarPopup(True)
        self.date_expiration.setDisplayFormat("dd/MM/yyyy")
        self.date_expiration.setEnabled(False)  # Bloqué par défaut
        
        modifiable_layout.addRow("Téléphone:", self.telephone_edit)
        modifiable_layout.addRow("Téléphone secondaire:", self.telephone_second_edit)
        modifiable_layout.addRow("Nom du parent:", self.nom_parent_edit)
        modifiable_layout.addRow("Prénom du parent:", self.prenom_parent_edit)
        modifiable_layout.addRow("Téléphone parent:", self.telephone_parent_edit)
        modifiable_layout.addRow("Téléphone parent secondaire:", self.telephone_parent_second_edit)
        modifiable_layout.addRow("Inscrit sur:", self.inscrit_sur_combo)
        modifiable_layout.addRow("Classe:", self.classe_combo)
        modifiable_layout.addRow("Numéro de classe:", self.numero_classe_combo)
        modifiable_layout.addRow("Date d'expiration:", self.date_expiration)
        
        modifiable_group.setLayout(modifiable_layout)
        content_layout.addWidget(modifiable_group)
        
        # Boutons
        button_layout = QHBoxLayout()
        self.btn_valider = QPushButton("Valider la réinscription")
        self.btn_annuler = QPushButton("Annuler")
        self.btn_generer_fiche = QPushButton("Générer fiche de réinscription")
        
        button_layout.addWidget(self.btn_valider)
        button_layout.addWidget(self.btn_generer_fiche)
        button_layout.addWidget(self.btn_annuler)
        content_layout.addLayout(button_layout)
        
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)
        self.setLayout(layout)
        
        # Connexions
        self.btn_valider.clicked.connect(self.valider_reinscription)
        self.btn_annuler.clicked.connect(self.reject)
        self.btn_generer_fiche.clicked.connect(self.generer_fiche_reinscription)
        self.classe_combo.currentTextChanged.connect(self.update_numero_classe_options)
        self.classe_combo.currentTextChanged.connect(lambda: self.update_expiration_date())
        
        # Initialisation
        self.update_numero_classe_options(self.classe_combo.currentText())
        self.update_expiration_date()
        
    def load_eleve_data(self):
        """Charge les données de l'élève"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT e.*, c.nom_classe, c.numero_classe
                FROM eleves e
                LEFT JOIN classes c ON c.id_utilisateur_second = e.id_eleve
                WHERE e.id_eleve = ?
            """, (self.eleve_info.get('id_eleve'),))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                eleve_data = dict(zip(columns, result))
                
                # Remplir les champs
                self.nom_label.setText(eleve_data.get('nom', ''))
                self.prenom_label.setText(eleve_data.get('prenom', ''))
                self.sexe_label.setText(eleve_data.get('sexe', ''))
                self.telephone_edit.setText(eleve_data.get('numero_telephone', ''))
                self.telephone_second_edit.setText(eleve_data.get('numero_telephone_second', ''))
                self.nom_parent_edit.setText(eleve_data.get('nom_parent', ''))
                self.prenom_parent_edit.setText(eleve_data.get('prenom_parent', ''))
                self.telephone_parent_edit.setText(eleve_data.get('numero_telephone_parent', ''))
                self.telephone_parent_second_edit.setText(eleve_data.get('numero_telephone_parent_second', ''))
                self.inscrit_sur_combo.setCurrentText(eleve_data.get('inscrit_sur', 'carte physique'))
                
                # Sélectionner la classe
                nom_classe = eleve_data.get('nom_classe', '')
                index_classe = self.classe_combo.findText(nom_classe)
                if index_classe >= 0:
                    self.classe_combo.setCurrentIndex(index_classe)
                
                # Mettre à jour les options de numéro de classe d'abord
                self.update_numero_classe_options(nom_classe)
                
                # Sélectionner le numéro de classe
                num_classe = str(eleve_data.get('numero_classe', ''))
                index_num = self.numero_classe_combo.findText(num_classe)
                if index_num >= 0:
                    self.numero_classe_combo.setCurrentIndex(index_num)
                
                # Charger la photo
                photo_path = eleve_data.get('photo_profil')
                if photo_path and os.path.exists(photo_path):
                    pixmap = QPixmap(photo_path)
                    self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
                else:
                    self.photo_label.setText("Pas de photo")
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement données élève: {e}")
    
    def load_classes(self):
        """Charge la liste des classes disponibles (Optionnel si on utilise la liste fixe)"""
        pass # On utilise la liste fixe main_levels dans setup_ui

    def update_numero_classe_options(self, classe_selectionnee):
        """Met à jour les options du numéro de classe en fonction de la classe sélectionnée"""
        self.numero_classe_combo.clear()
        
        if classe_selectionnee == "Maternelle":
            self.numero_classe_combo.addItems(["Petite section", "Moyenne section", "Grande section"])
        elif classe_selectionnee in ["CP", "CE", "CM"]:
            self.numero_classe_combo.addItems(["1", "2"])
        else:
            # Pour toutes les autres classes, afficher les nombres de 1 à 30
            self.numero_classe_combo.addItems([str(i) for i in range(1, 31)])

    def update_expiration_date(self, classe=None):
        """
        Met à jour la date d'expiration en fonction de la classe sélectionnée.
        """
        try:
            if isinstance(classe, int):
                nouvelle_classe = self.classe_combo.itemText(classe)
            elif classe is None:
                nouvelle_classe = self.classe_combo.currentText()
            else:
                nouvelle_classe = str(classe)
        except Exception:
            nouvelle_classe = self.classe_combo.currentText() if hasattr(self, "classe_combo") else ""

        nouvelle_classe = nouvelle_classe.strip()
        today = QDate.currentDate()
        year = today.year()

        # Groupes de classes
        primaire = {"Maternelle", "CP", "CE", "CM"}
        college = {"6ème", "5ème", "4ème", "3ème"}
        lycee_prefixes = (
            "2nde A2", "2nde C",
            "1ère A1", "1ère A2", "1ère C", "1ère D",
            "Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D",
            "Tles E", "Tles F", "Tles G", "Tles H", "BT Compta", "BT Electro", "BT Secretariat-bureau et compta"
        )

        if nouvelle_classe == "Maternelle":
            if datetime.now().month >= 6:
                expiration_date = QDate(year + 1, 5, 30)
            else:
                expiration_date = QDate(year, 5, 30)
        elif nouvelle_classe in {"CP", "CE", "CM"}:
            if datetime.now().month >= 7:
                expiration_date = QDate(year + 1, 6, 30)
            else:
                expiration_date = QDate(year, 6, 30)
        elif nouvelle_classe in college:
            if datetime.now().month >= 8:
                expiration_date = QDate(year + 1, 7, 31)
            else:
                expiration_date = QDate(year, 7, 31)
        elif any(nouvelle_classe.startswith(p) for p in lycee_prefixes):
            if datetime.now().month >= 9:
                expiration_date = QDate(year + 1, 8, 31)
            else:
                expiration_date = QDate(year, 8, 31)
        else:
            if datetime.now().month >= 9:
                expiration_date = QDate(year + 1, 8, 31)
            else:
                expiration_date = QDate(year, 8, 31)

        if expiration_date < today:
            expiration_date = expiration_date.addYears(1)

        try:
            self.date_expiration.setDate(expiration_date)
        except Exception as e:
            logger.error(f"update_expiration_date error: {e}")
    
    def changer_photo(self):
        """Permet de changer la photo de profil via caméra ou fichier"""
        # First choice: Use camera
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Source photo")
        msg_box.setText("Voulez-vous prendre une photo avec la caméra ?\n\n"
                        "Cliquez sur 'Oui' pour utiliser la caméra\n"
                        "Cliquez sur 'Non' pour choisir un fichier image")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        btn_annuler = msg_box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        msg_box.setDefaultButton(btn_oui)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.take_photo_with_camera()
        elif msg_box.clickedButton() == btn_non:
            self.choose_photo_from_file()

    def take_photo_with_camera(self):
        """Capture une photo avec la caméra"""
        # Find available camera with your logic
        camera_index = self.find_available_camera()
        
        if camera_index is None:
            QMessageBox.warning(self, "Aucune caméra", "Aucune caméra disponible trouvée.")
            return
        
        # Open camera dialog for photo capture
        self.camera_dialog = CameraCaptureDialogELV(camera_index, self)
        if self.camera_dialog.exec():
            captured_frame = self.camera_dialog.get_captured_frame()
            if captured_frame is not None:
                self.save_and_display_photo(captured_frame)
            else :
                return

    def find_available_camera(self):
        """Trouve une caméra disponible avec détection multi-backend et multi-index"""
        system = platform.system()
        
        # Définir les backends à essayer selon l'OS
        if system == "Windows":
            backends = [
                cv2.CAP_DSHOW,    # Meilleur pour Logitech sous Windows
                cv2.CAP_MSMF,     # Media Foundation (Windows 8+)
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
                camera = None
                try:
                    print(f"Test caméra index {index} avec backend {backend}")
                    camera = cv2.VideoCapture(index, backend)
                    
                    if camera.isOpened():
                        # Pause pour l'initialisation matérielle
                        time.sleep(0.1)
                        
                        # Tenter de lire une frame pour vérifier que la caméra fonctionne
                        ret, frame = camera.read()
                        if ret and frame is not None:
                            # Essayer de configurer la caméra pour compatibilité optimale
                            configs_to_try = [
                                (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),  # Logitech C270 optimal
                                (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),   # Générique
                                (-1, 640, 480),  # Codec par défaut
                                (-1, 320, 240),  # Basse résolution (compatibilité maximale)
                            ]
                            
                            for codec, width, height in configs_to_try:
                                try:
                                    if codec != -1:
                                        camera.set(cv2.CAP_PROP_FOURCC, codec)
                                    
                                    camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                                    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                                    
                                    # Vérifier si la configuration fonctionne
                                    for attempt in range(3):
                                        ret, frame = camera.read()
                                        if ret and frame is not None:
                                            actual_width = int(camera.get(cv2.CAP_PROP_FRAME_WIDTH))
                                            actual_height = int(camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
                                            print(f"Caméra trouvée: index={index}, backend={backend}, résolution={actual_width}x{actual_height}")
                                            
                                            # Libérer la caméra temporairement et retourner l'index
                                            camera.release()
                                            return index
                                        time.sleep(0.05)
                                except Exception:
                                    continue
                            
                            # Si on arrive ici, la caméra fonctionne mais la configuration a échoué
                            # On retourne quand même l'index avec configuration par défaut
                            camera.release()
                            print(f"Caméra trouvée (configuration par défaut): index={index}, backend={backend}")
                            return index
                    
                    if camera:
                        camera.release()
                        
                except Exception as e:
                    if camera:
                        camera.release()
                    print(f"Erreur avec index {index}, backend {backend}: {e}")
                    continue
        
        # Aucune caméra trouvée après tous les essais
        print("AUCUNE caméra détectée après tests exhaustifs")
        
        # Dernier recours: essayer l'index 0 avec backend par défaut
        try:
            camera = cv2.VideoCapture(0)
            if camera.isOpened():
                camera.release()
                print("Fallback: retourne index 0 par défaut")
                return 0
        except:
            pass
        
        print("Aucune caméra disponible")
        return None

    def choose_photo_from_file(self):
        """Ancienne méthode pour choisir un fichier (option secondaire)"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Choisir une photo", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self.copy_and_display_photo(file_path)

    def copy_and_display_photo(self, file_path):
        """Copie et affiche la photo depuis un fichier"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.eleve_info.get('nom', '')}_{self.eleve_info.get('prenom', '')}_{timestamp}.png"
        new_file_path = os.path.join("Data/Images/Eleves", filename)
        
        os.makedirs("Data/Images/Eleves", exist_ok=True)
        
        try:
            shutil.copy2(file_path, new_file_path)
            self.new_photo_path = new_file_path
            pixmap = QPixmap(new_file_path)
            self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du changement de photo: {e}")

    def save_and_display_photo(self, frame):
        """Sauvegarde et affiche la photo capturée"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.eleve_info.get('nom', '')}_{self.eleve_info.get('prenom', '')}_{timestamp}.png"
        new_file_path = os.path.join("Data/Images/Eleves", filename)
        
        os.makedirs("Data/Images/Eleves", exist_ok=True)
        
        try:
            # Save the captured frame
            cv2.imwrite(new_file_path, frame)
            self.new_photo_path = new_file_path
            
            # Display in the label
            pixmap = QPixmap(new_file_path)
            self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
            
            QMessageBox.information(self, "Succès", "Photo capturée avec succès !")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la sauvegarde: {e}")
        
    def supprimer_photo(self):
        """Supprime la photo de profil"""
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation")
        msg_box.setText("Voulez-vous vraiment supprimer la photo de profil ?")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.new_photo_path = ""  # Chaîne vide pour indiquer la suppression
            self.photo_label.clear()
            self.photo_label.setText("Pas de photo")
        
    def valider_reinscription(self):
        """Valide la réinscription et met à jour la base de données - VERSION CORRECTE"""
        try:
            # Récupérer les nouvelles valeurs
            nouveau_telephone = self.telephone_edit.text().strip()
            nouveau_telephone_second = self.telephone_second_edit.text().strip()
            nouveau_nom_parent = self.nom_parent_edit.text().strip()
            nouveau_prenom_parent = self.prenom_parent_edit.text().strip()
            nouveau_telephone_parent = self.telephone_parent_edit.text().strip()
            nouveau_telephone_parent_second = self.telephone_parent_second_edit.text().strip()
            nouveau_inscrit_sur = self.inscrit_sur_combo.currentText()
            nouvelle_classe = self.classe_combo.currentText()
            nouveau_numero_classe = self.numero_classe_combo.currentText()
            
            # Validation des champs obligatoires
            if not nouveau_telephone:
                QMessageBox.warning(self, "Champ manquant", "Le téléphone est obligatoire.")
                return
            
            if not nouveau_nom_parent or not nouveau_prenom_parent or not nouveau_telephone_parent:
                QMessageBox.warning(self, "Champ manquant", "Les informations parentales sont obligatoires.")
                return
            
            if not nouvelle_classe:
                QMessageBox.warning(self, "Champ manquant", "La classe est obligatoire.")
                return
            
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Définir les dates
            today = QDate.currentDate()
            expiration_date = self.date_expiration.date()
            
            # Vérification de sécurité supplémentaire (déjà faite théoriquement avant l'ouverture)
            # Mais on suit la demande de l'utilisateur
            # Note: On récupère l'ancienne date depuis eleve_info si possible
            ancienne_exp_str = self.eleve_info.get('date_expiration')
            if ancienne_exp_str:
                # Slicing [:10] pour ignorer l'horodatage éventuel (AAAA-MM-JJ HH:MM:SS)
                ancienne_exp = QDate.fromString(ancienne_exp_str[:10], "yyyy-MM-dd")
                if ancienne_exp.isValid() and today <= ancienne_exp and self.eleve_info.get('statut_compte') == 'actif':
                     QMessageBox.information(self, "Carte encore valide", "La carte de cet élève est encore valide. La réinscription n'est pas nécessaire.")
                     return
            
            # Mettre à jour la table eleves - Forcer date_inscription à aujourd'hui
            cursor.execute("""
                UPDATE eleves SET
                numero_telephone = ?,
                numero_telephone_second = ?,
                nom_parent = ?,
                prenom_parent = ?,
                numero_telephone_parent = ?,
                numero_telephone_parent_second = ?,
                date_inscription = ?,
                date_expiration = ?,
                statut_compte = 'actif',
                photo_profil = COALESCE(?, photo_profil),
                inscrit_sur = ?,
                traitee_par = ?
                WHERE id_eleve = ?
            """, (
                nouveau_telephone,
                nouveau_telephone_second,
                nouveau_nom_parent,
                nouveau_prenom_parent,
                nouveau_telephone_parent,
                nouveau_telephone_parent_second,
                today.toString("yyyy-MM-dd"),
                expiration_date.toString("yyyy-MM-dd"),
                self.new_photo_path if self.new_photo_path is not None else None,
                nouveau_inscrit_sur,
                getattr(self.parent, 'user', 'Système'),
                self.eleve_info.get('id_eleve')
            ))
            
            # Mettre à jour ou insérer la classe
            cursor.execute("SELECT id_classe FROM classes WHERE id_utilisateur_second = ?", 
                        (self.eleve_info.get('id_eleve'),))
            existing_class = cursor.fetchone()
            
            if existing_class:
                cursor.execute("""
                    UPDATE classes SET
                    nom_classe = ?,
                    numero_classe = ?
                    WHERE id_utilisateur_second = ?
                """, (nouvelle_classe, nouveau_numero_classe, self.eleve_info.get('id_eleve')))
            else:
                cursor.execute("""
                    INSERT INTO classes (id_utilisateur_second, nom_classe, numero_classe)
                    VALUES (?, ?, ?)
                """, (self.eleve_info.get('id_eleve'), nouvelle_classe, nouveau_numero_classe))
            
            conn.commit()
            conn.close()
            
            logger.info(f"Réinscription élève {self.eleve_info.get('nom')} {self.eleve_info.get('prenom')} réussie")
            QMessageBox.information(self, "Succès", "Réinscription effectuée avec succès !")
            
            # Vérifier si inscrit sur iOS ou Android
            if nouveau_inscrit_sur in ['carte physique', 'ios', 'android']:
                self.generer_et_afficher_fiche_eleve()
            else:
                self.accept()
                
        except Exception as e:
            logger.error(f"Erreur réinscription élève: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la réinscription: {e}")
    
    def generer_et_afficher_fiche_eleve(self):
        """Génère et affiche la fiche avec QR code pour les inscriptions iOS/Android"""
        try:
            # Récupérer les données mises à jour
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT e.*, c.nom_classe, c.numero_classe
                FROM eleves e
                LEFT JOIN classes c ON c.id_utilisateur_second = e.id_eleve
                WHERE e.id_eleve = ?
            """, (self.eleve_info.get('id_eleve'),))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                eleve_data = dict(zip(columns, result))
                
                # Préparer les données pour le JSON
                data_for_json = {
                    "nom": eleve_data.get('nom', ''),
                    "prenom": eleve_data.get('prenom', ''),
                    "sexe": eleve_data.get('sexe', ''),
                    "numero_telephone": eleve_data.get('numero_telephone', ''),
                    "numero_telephone_second": eleve_data.get('numero_telephone_second', ''),
                    "nom_parent": eleve_data.get('nom_parent', ''),
                    "prenom_parent": eleve_data.get('prenom_parent', ''),
                    "numero_telephone_parent": eleve_data.get('numero_telephone_parent', ''),
                    "numero_telephone_parent_second": eleve_data.get('numero_telephone_parent_second', ''),
                    "classe": eleve_data.get('nom_classe', ''),
                    "numero_classe": eleve_data.get('numero_classe', ''),
                    "date_inscription": eleve_data.get('date_inscription', ''),
                    "date_expiration": eleve_data.get('date_expiration', ''),
                    "traitee_par": eleve_data.get('traitee_par', ''),
                    "inscrit_sur": eleve_data.get('inscrit_sur', ''),
                    "type": "eleve"
                }
                
                # Générer JSON et QR code
                json_file, json_data = self.parent.generer_json_temporaire("eleve", data_for_json, self.eleve_info.get('id_eleve'))
                qr_code_file = self.parent.generer_qr_code_from_json(json_data)
                
                if json_file and qr_code_file:
                    # Afficher le dialogue avec QR code
                    self.parent.afficher_dialogue_fiche_inscription("eleve", self.eleve_info.get('id_eleve'), data_for_json, json_file, qr_code_file)
                
            conn.close()
            self.accept()
            
        except Exception as e:
            logger.error(f"Erreur génération fiche élève: {e}")
            self.accept()

    def generer_fiche_reinscription(self):
        """Génère la fiche de réinscription"""
        try:
            # Sauvegarder d'abord les modifications
            self.valider_reinscription()
            
            # Générer la fiche
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer la fiche de réinscription",
                f"reinscription_{self.eleve_info.get('nom')}_{self.eleve_info.get('prenom')}.pdf",
                "PDF Files (*.pdf)"
            )
            
            if file_path:
                self.parent.fiche_d_inscription_eleve(self.eleve_info.get('id_eleve'), file_path)
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur génération fiche: {e}")

class ReinscriptionPersonnelDialog(QDialog):
    def __init__(self, personnel_info, parent=None):
        super().__init__(parent)
        self.personnel_info = personnel_info
        self.parent = parent
        self.user = getattr(parent, 'user', 'Système')
        self.new_photo_path = None
        self.setup_ui()
        self.load_personnel_data()
        
    def setup_ui(self):
        user_type = self.personnel_info.get('type_utilisateur', 'personnel').capitalize()
        self.setWindowTitle(f"Réinscription - {user_type}")
        self.setFixedSize(600, 600)
        
        layout = QVBoxLayout()
        
        # Titre
        title = QLabel(f"RÉINSCRIPTION {user_type.upper()}")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1A365D; margin: 10px;")
        layout.addWidget(title)
        
        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        
        # Section photo et informations de base
        info_group = QGroupBox("Informations personnelles")
        info_layout = QHBoxLayout()
        
        # Photo de profil
        photo_layout = QVBoxLayout()
        self.photo_label = QLabel()
        self.photo_label.setFixedSize(150, 150)
        self.photo_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: white;")
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        btn_changer_photo = QPushButton("Changer photo")
        btn_changer_photo.clicked.connect(self.changer_photo)
        btn_supprimer_photo = QPushButton("Supprimer photo")
        btn_supprimer_photo.clicked.connect(self.supprimer_photo)
        
        photo_layout.addWidget(self.photo_label)
        photo_layout.addWidget(btn_changer_photo)
        photo_layout.addWidget(btn_supprimer_photo)
        info_layout.addLayout(photo_layout)
        
        # Informations non modifiables
        info_form_layout = QFormLayout()
        self.nom_label = QLabel()
        self.prenom_label = QLabel()
        self.sexe_label = QLabel()
        self.type_label = QLabel()
        
        info_form_layout.addRow("Nom:", self.nom_label)
        info_form_layout.addRow("Prénom:", self.prenom_label)
        info_form_layout.addRow("Sexe:", self.sexe_label)
        info_form_layout.addRow("Type:", self.type_label)
        
        info_layout.addLayout(info_form_layout)
        info_group.setLayout(info_layout)
        content_layout.addWidget(info_group)
        
        # Informations modifiables
        modifiable_group = QGroupBox("Informations à mettre à jour")
        modifiable_layout = QFormLayout()
        
        self.telephone_edit = QLineEdit()
        self.telephone_second_edit = QLineEdit()
        
        self.nom_proche_edit = QLineEdit()
        self.telephone_proche_edit = QLineEdit()
        self.telephone_proche_second_edit = QLineEdit()
        
        self.inscrit_sur_combo = QComboBox()
        self.inscrit_sur_combo.addItems(["android", "ios", "carte physique"])
        
        self.role_admin_edit = QLineEdit()
        
        self.date_expiration = QDateEdit()
        self.date_expiration.setCalendarPopup(True)
        self.date_expiration.setDisplayFormat("dd/MM/yyyy")
        self.date_expiration.setEnabled(False)
        
        modifiable_layout.addRow("Téléphone:", self.telephone_edit)
        modifiable_layout.addRow("Téléphone secondaire:", self.telephone_second_edit)
        modifiable_layout.addRow("Nom du proche (urgence):", self.nom_proche_edit)
        modifiable_layout.addRow("Téléphone du proche:", self.telephone_proche_edit)
        modifiable_layout.addRow("Téléphone secondaire du proche:", self.telephone_proche_second_edit)
        modifiable_layout.addRow("Inscrit sur:", self.inscrit_sur_combo)
        modifiable_layout.addRow("Rôle administratif:", self.role_admin_edit)
        modifiable_layout.addRow("Date d'expiration:", self.date_expiration)
        
        modifiable_group.setLayout(modifiable_layout)
        content_layout.addWidget(modifiable_group)
        
        # Boutons
        button_layout = QHBoxLayout()
        self.btn_valider = QPushButton("Valider la réinscription")
        self.btn_annuler = QPushButton("Annuler")
        self.btn_generer_fiche = QPushButton("Générer fiche de réinscription")
        
        button_layout.addWidget(self.btn_valider)
        button_layout.addWidget(self.btn_generer_fiche)
        button_layout.addWidget(self.btn_annuler)
        content_layout.addLayout(button_layout)
        
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)
        self.setLayout(layout)
        
        # Connexions
        self.btn_valider.clicked.connect(self.valider_reinscription)
        self.btn_annuler.clicked.connect(self.reject)
        self.btn_generer_fiche.clicked.connect(self.generer_fiche_reinscription)
    
    def load_personnel_data(self):
        """Charge les données du personnel"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT u.*, d.role_administrative
                FROM utilisateurs u
                LEFT JOIN departements d ON d.id_personnel = u.id_utilisateur
                WHERE u.id_utilisateur = ?
            """, (self.personnel_info.get('id_utilisateur'),))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                personnel_data = dict(zip(columns, result))
                
                # Remplir les champs
                self.nom_label.setText(personnel_data.get('nom', ''))
                self.prenom_label.setText(personnel_data.get('prenom', ''))
                self.sexe_label.setText(personnel_data.get('sexe', ''))
                self.type_label.setText(personnel_data.get('type_utilisateur', ''))
                self.telephone_edit.setText(personnel_data.get('numero_telephone', ''))
                self.telephone_second_edit.setText(personnel_data.get('numero_telephone_second', ''))
                self.nom_proche_edit.setText(personnel_data.get('nom_proche_urgence', ''))
                self.telephone_proche_edit.setText(personnel_data.get('numero_telephone_proche', ''))
                self.telephone_proche_second_edit.setText(personnel_data.get('numero_telephone_proche_second', ''))
                self.inscrit_sur_combo.setCurrentText(personnel_data.get('inscrit_sur', 'carte physique'))
                self.role_admin_edit.setText(personnel_data.get('role_administrative', ''))
                
                # Charger la photo
                photo_path = personnel_data.get('photo_profil')
                if photo_path and os.path.exists(photo_path):
                    pixmap = QPixmap(photo_path)
                    self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
                else:
                    self.photo_label.setText("Pas de photo")
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement données personnel: {e}")
    
    def changer_photo(self):
        """Permet de changer la photo de profil via caméra ou fichier"""
        # First choice: Use camera
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Source photo")
        msg_box.setText("Voulez-vous prendre une photo avec la caméra ?\n\n"
                        "Cliquez sur 'Oui' pour utiliser la caméra\n"
                        "Cliquez sur 'Non' pour choisir un fichier image")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        btn_annuler = msg_box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        msg_box.setDefaultButton(btn_oui)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.take_photo_with_camera()
        elif msg_box.clickedButton() == btn_non:
            self.choose_photo_from_file()

    def take_photo_with_camera(self):
        """Capture une photo avec la caméra"""
        # Find available camera with your logic
        camera_index = self.find_available_camera()
        
        if camera_index is None:
            QMessageBox.warning(self, "Aucune caméra", "Aucune caméra disponible trouvée.")
            return
        
        # Open camera dialog for photo capture
        self.camera_dialog = CameraCaptureDialogPER(camera_index, self)
        if self.camera_dialog.exec():
            captured_frame = self.camera_dialog.get_captured_frame()
            if captured_frame is not None:
                self.save_and_display_photo(captured_frame)
            else :
                return

    def find_available_camera(self):
        """Trouve une caméra disponible en utilisant votre logique"""
        # Votre logique existante pour trouver la caméra externe
        for i in range(4):
            camera = cv2.VideoCapture(i)
            if camera.isOpened():
                camera.release()
                return i
        # Fallback to default camera
        camera = cv2.VideoCapture(0)
        if camera.isOpened():
            camera.release()
            return 0
        return None

    def choose_photo_from_file(self):
        """Ancienne méthode pour choisir un fichier (option secondaire)"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Choisir une photo", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self.copy_and_display_photo(file_path)

    def copy_and_display_photo(self, file_path):
        """Copie et affiche la photo depuis un fichier"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.personnel_info.get('nom', '')}_{self.personnel_info.get('prenom', '')}_{timestamp}.png"
        new_file_path = os.path.join("Data/Images/Personnels", filename)
        
        os.makedirs("Data/Images/Personnels", exist_ok=True)
        
        try:
            shutil.copy2(file_path, new_file_path)
            self.new_photo_path = new_file_path
            pixmap = QPixmap(new_file_path)
            self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du changement de photo: {e}")

    def save_and_display_photo(self, frame):
        """Sauvegarde et affiche la photo capturée"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.personnel_info.get('nom', '')}_{self.personnel_info.get('prenom', '')}_{timestamp}.png"
        new_file_path = os.path.join("Data/Images/Personnels", filename)
        
        os.makedirs("Data/Images/Personnels", exist_ok=True)
        
        try:
            # Save the captured frame
            cv2.imwrite(new_file_path, frame)
            self.new_photo_path = new_file_path
            
            # Display in the label
            pixmap = QPixmap(new_file_path)
            self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
            
            QMessageBox.information(self, "Succès", "Photo capturée avec succès !")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la sauvegarde: {e}")
            
    def supprimer_photo(self):
        """Supprime la photo de profil"""
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation")
        msg_box.setText("Voulez-vous vraiment supprimer la photo de profil ?")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.new_photo_path = ""
            self.photo_label.clear()
            self.photo_label.setText("Pas de photo")
    
    def valider_reinscription(self):
        """Valide la réinscription et met à jour la base de données"""
        try:
            # Récupérer les nouvelles valeurs
            nouveau_telephone = self.telephone_edit.text().strip()
            nouveau_telephone_second = self.telephone_second_edit.text().strip()
            nouveau_nom_proche = self.nom_proche_edit.text().strip()
            nouveau_telephone_proche = self.telephone_proche_edit.text().strip()
            nouveau_telephone_proche_second = self.telephone_proche_second_edit.text().strip()
            nouveau_inscrit_sur = self.inscrit_sur_combo.currentText()
            nouveau_role = self.role_admin_edit.text().strip()
            
            # Validation des champs obligatoires
            if not nouveau_telephone:
                QMessageBox.warning(self, "Champ manquant", "Le téléphone est obligatoire.")
                return
            
            # Définir les dates
            today = QDate.currentDate()
            expiration_date = self.date_expiration.date()
            
            # Vérification de sécurité (déjà faite avant l'ouverture)
            ancienne_exp_str = self.personnel_info.get('date_expiration')
            if ancienne_exp_str:
                # Slicing [:10] pour ignorer l'horodatage éventuel (AAAA-MM-JJ HH:MM:SS)
                ancienne_exp = QDate.fromString(ancienne_exp_str[:10], "yyyy-MM-dd")
                if ancienne_exp.isValid() and today <= ancienne_exp and self.personnel_info.get('statut_compte') == 'actif':
                     QMessageBox.information(self, "Carte encore valide", "La carte est encore valide. La réinscription n'est pas nécessaire.")
                     return

            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Mettre à jour la table utilisateurs - Forcer date_inscription à aujourd'hui
            cursor.execute("""
                UPDATE utilisateurs SET
                numero_telephone = ?,
                numero_telephone_second = ?,
                nom_proche_urgence = ?,
                numero_telephone_proche = ?,
                numero_telephone_proche_second = ?,
                date_inscription = ?,
                date_expiration = ?,
                statut_compte = 'actif',
                photo_profil = COALESCE(?, photo_profil),
                inscrit_sur = ?,
                traitee_par = ?
                WHERE id_utilisateur = ?
            """, (
                nouveau_telephone,
                nouveau_telephone_second,
                nouveau_nom_proche,
                nouveau_telephone_proche,
                nouveau_telephone_proche_second,
                today.toString("yyyy-MM-dd"),
                expiration_date.toString("yyyy-MM-dd"),
                self.new_photo_path if self.new_photo_path is not None else None,
                nouveau_inscrit_sur,
                getattr(self.parent, 'user', 'Système'),
                self.personnel_info.get('id_utilisateur')
            ))
            
            # Mettre à jour le rôle si département existant
            cursor.execute("SELECT id_departement FROM departements WHERE id_personnel = ?", 
                        (self.personnel_info.get('id_utilisateur'),))
            
            if cursor.fetchone():
                cursor.execute("UPDATE departements SET role_administrative = ? WHERE id_personnel = ?", 
                            (nouveau_role, self.personnel_info.get('id_utilisateur')))
            
            conn.commit()
            conn.close()
            
            logger.info(f"Réinscription personnel {self.personnel_info.get('nom')} réussie")
            QMessageBox.information(self, "Succès", "Réinscription effectuée avec succès !")
            # Vérifier si inscrit sur iOS ou Android
            if nouveau_inscrit_sur in ['carte physique', 'ios', 'android']:
                self.generer_et_afficher_fiche_personnel()
            else:
                self.accept()
            
        except Exception as e:
            logger.error(f"Erreur réinscription personnel: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la réinscription: {e}")
    
    def generer_et_afficher_fiche_personnel(self):
        """Génère et affiche la fiche avec QR code pour les inscriptions iOS/Android"""
        try:
            # Récupérer les données mises à jour
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT u.*, d.role_administrative
                FROM utilisateurs u
                LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel
                WHERE u.id_utilisateur = ?
            """, (self.personnel_info.get('id_utilisateur'),))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                personnel_data = dict(zip(columns, result))
                
                # Préparer les données pour le JSON
                data_for_json = {
                    "nom": personnel_data.get('nom', ''),
                    "prenom": personnel_data.get('prenom', ''),
                    "sexe": personnel_data.get('sexe', ''),
                    "numero_telephone": personnel_data.get('numero_telephone', ''),
                    "numero_telephone_second": personnel_data.get('numero_telephone_second', ''),
                    "nom_proche_urgence": personnel_data.get('nom_proche_urgence', ''),
                    "numero_telephone_proche": personnel_data.get('numero_telephone_proche', ''),
                    "numero_telephone_proche_second": personnel_data.get('numero_telephone_proche_second', ''),
                    "role_administrative": personnel_data.get('role_administrative', ''),
                    "date_inscription": personnel_data.get('date_inscription', ''),
                    "date_expiration": personnel_data.get('date_expiration', ''),
                    "traitee_par": personnel_data.get('traitee_par', ''),
                    "inscrit_sur": personnel_data.get('inscrit_sur', ''),
                    "type": personnel_data.get('type_utilisateur', 'personnel')
                }
                
                # Générer JSON et QR code
                json_file, json_data = self.parent.generer_json_temporaire("personnel", data_for_json, self.personnel_info.get('id_utilisateur'))
                qr_code_file = self.parent.generer_qr_code_from_json(json_data)
                
                if json_file and qr_code_file:
                    # Afficher le dialogue avec QR code
                    self.parent.afficher_dialogue_fiche_inscription("personnel", self.personnel_info.get('id_utilisateur'), data_for_json, json_file, qr_code_file)
                
            conn.close()
            self.accept()

        except Exception as e:
            logger.error(f"Erreur génération fiche personnel: {e}")
            self.accept()
        
    def generer_fiche_reinscription(self):
        """Génère la fiche de réinscription"""
        try:
            self.valider_reinscription()
            
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer la fiche de réinscription",
                f"reinscription_{self.personnel_info.get('nom')}_{self.personnel_info.get('prenom')}.pdf",
                "PDF Files (*.pdf)"
            )
            
            if file_path:
                self.parent.fiche_d_inscription_personnel(self.personnel_info.get('id_utilisateur'), file_path)
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur génération fiche: {e}")

class ReinscriptionAdminDialog(QDialog):
    def __init__(self, admin_info, parent=None):
        super().__init__(parent)
        self.admin_info = admin_info
        self.parent = parent
        self.user = getattr(parent, 'user', 'Système')
        self.new_photo_path = None
        self.setup_ui()
        self.load_admin_data()
        
    def setup_ui(self):
        self.setWindowTitle(f"Réinscription - Admin {self.admin_info.get('prenom', '')} {self.admin_info.get('nom', '')}")
        self.setFixedSize(600, 600)
        
        layout = QVBoxLayout()
        
        # Titre
        title = QLabel("RÉINSCRIPTION ADMINISTRATEUR")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1A365D; margin: 10px;")
        layout.addWidget(title)
        
        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        
        # Section photo et informations de base
        info_group = QGroupBox("Informations personnelles")
        info_layout = QHBoxLayout()
        
        # Photo de profil
        photo_layout = QVBoxLayout()
        self.photo_label = QLabel()
        self.photo_label.setFixedSize(150, 150)
        self.photo_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: white;")
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        btn_changer_photo = QPushButton("Changer photo")
        btn_changer_photo.clicked.connect(self.changer_photo)
        btn_supprimer_photo = QPushButton("Supprimer photo")
        btn_supprimer_photo.clicked.connect(self.supprimer_photo)
        
        photo_layout.addWidget(self.photo_label)
        photo_layout.addWidget(btn_changer_photo)
        photo_layout.addWidget(btn_supprimer_photo)
        info_layout.addLayout(photo_layout)
        
        # Informations non modifiables
        info_form_layout = QFormLayout()
        self.nom_label = QLabel()
        self.prenom_label = QLabel()
        
        info_form_layout.addRow("Nom:", self.nom_label)
        info_form_layout.addRow("Prénom:", self.prenom_label)
        
        info_layout.addLayout(info_form_layout)
        info_group.setLayout(info_layout)
        content_layout.addWidget(info_group)
        
        # Informations modifiables
        modifiable_group = QGroupBox("Informations à mettre à jour")
        modifiable_layout = QFormLayout()
        
        self.email_edit = QLineEdit()
        self.email_second_edit = QLineEdit()
        
        self.telephone_edit = QLineEdit()
        self.telephone_second_edit = QLineEdit()
        
        self.cni_edit = QLineEdit()
        self.nni_edit = QLineEdit()

        self.inscrit_sur_combo = QComboBox()
        self.inscrit_sur_combo.addItems(["android", "ios", "carte physique"])
        
        self.date_expiration = QDateEdit()
        self.date_expiration.setCalendarPopup(True)
        self.date_expiration.setDisplayFormat("dd/MM/yyyy")
        self.date_expiration.setEnabled(False)
        
        modifiable_layout.addRow("Email:", self.email_edit)
        modifiable_layout.addRow("Email secondaire:", self.email_second_edit)
        modifiable_layout.addRow("Téléphone:", self.telephone_edit)
        modifiable_layout.addRow("Téléphone secondaire:", self.telephone_second_edit)
        modifiable_layout.addRow("Numéro CNI:", self.cni_edit)
        modifiable_layout.addRow("Numéro NNI:", self.nni_edit)
        modifiable_layout.addRow("Inscrit sur :", self.inscrit_sur_combo)
        modifiable_layout.addRow("Date d'expiration:", self.date_expiration)
        
        modifiable_group.setLayout(modifiable_layout)
        content_layout.addWidget(modifiable_group)
        
        # Boutons
        button_layout = QHBoxLayout()
        self.btn_valider = QPushButton("Valider la réinscription")
        self.btn_annuler = QPushButton("Annuler")
        self.btn_generer_fiche = QPushButton("Générer fiche de réinscription")
        
        button_layout.addWidget(self.btn_valider)
        button_layout.addWidget(self.btn_generer_fiche)
        button_layout.addWidget(self.btn_annuler)
        content_layout.addLayout(button_layout)
        
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)
        self.setLayout(layout)
        
        # Connexions
        self.btn_valider.clicked.connect(self.valider_reinscription)
        self.btn_annuler.clicked.connect(self.reject)
        self.btn_generer_fiche.clicked.connect(self.generer_fiche_reinscription)
        
        # Initialisation de la date d'expiration
        self.update_expiration_date()

    def update_expiration_date(self):
        """Met à jour la date d'expiration (par défaut 31 août pour admin)"""
        today = QDate.currentDate()
        year = today.year()
        
        if datetime.now().month >= 9:
            expiration_date = QDate(year + 1, 8, 31)
        else:
            expiration_date = QDate(year, 8, 31)
            
        if expiration_date < today:
            expiration_date = expiration_date.addYears(1)
            
        self.date_expiration.setDate(expiration_date)

    def load_admin_data(self):
        """Charge les données de l'admin"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM admins WHERE id_admin = ?", (self.admin_info.get('id_admin'),))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                admin_data = dict(zip(columns, result))
                
                # Remplir les champs
                self.nom_label.setText(admin_data.get('nom', ''))
                self.prenom_label.setText(admin_data.get('prenom', ''))
                self.email_edit.setText(admin_data.get('email', ''))
                self.email_second_edit.setText(admin_data.get('email_second', ''))
                self.telephone_edit.setText(admin_data.get('numero_telephone', ''))
                self.telephone_second_edit.setText(admin_data.get('numero_telephone_second', ''))
                self.cni_edit.setText(admin_data.get('numero_cni', ''))
                self.nni_edit.setText(admin_data.get('numero_nni', ''))
                
                # Charger la photo
                photo_path = admin_data.get('photo_profil')
                if photo_path and os.path.exists(photo_path):
                    pixmap = QPixmap(photo_path)
                    self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
                else:
                    self.photo_label.setText("Pas de photo")
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement données admin: {e}")
    
    def changer_photo(self):
        """Permet de changer la photo de profil via caméra ou fichier"""
        # First choice: Use camera
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Source photo")
        msg_box.setText("Voulez-vous prendre une photo avec la caméra ?\n\n"
                        "Cliquez sur 'Oui' pour utiliser la caméra\n"
                        "Cliquez sur 'Non' pour choisir un fichier image")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        btn_annuler = msg_box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        msg_box.setDefaultButton(btn_oui)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.take_photo_with_camera()
        elif msg_box.clickedButton() == btn_non:
            self.choose_photo_from_file()

    def take_photo_with_camera(self):
        """Capture une photo avec la caméra"""
        # Find available camera with your logic
        camera_index = self.find_available_camera()
        
        if camera_index is None:
            QMessageBox.warning(self, "Aucune caméra", "Aucune caméra disponible trouvée.")
            return
        
        # Open camera dialog for photo capture
        self.camera_dialog = CameraCaptureDialogADM(camera_index, self)
        if self.camera_dialog.exec():
            captured_frame = self.camera_dialog.get_captured_frame()
            if captured_frame is not None:
                self.save_and_display_photo(captured_frame)
            else :
                return

    def find_available_camera(self):
        """Trouve une caméra disponible en utilisant votre logique"""
        # Votre logique existante pour trouver la caméra externe
        for i in range(4):
            camera = cv2.VideoCapture(i)
            if camera.isOpened():
                camera.release()
                return i
        # Fallback to default camera
        camera = cv2.VideoCapture(0)
        if camera.isOpened():
            camera.release()
            return 0
        return None

    def choose_photo_from_file(self):
        """Ancienne méthode pour choisir un fichier (option secondaire)"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Choisir une photo", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self.copy_and_display_photo(file_path)

    def copy_and_display_photo(self, file_path):
        """Copie et affiche la photo depuis un fichier"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.admin_info.get('nom', '')}_{self.admin_info.get('prenom', '')}_{timestamp}.png"
        new_file_path = os.path.join("Data/Images/Admins", filename)
        
        os.makedirs("Data/Images/Admins", exist_ok=True)
        
        try:
            shutil.copy2(file_path, new_file_path)
            self.new_photo_path = new_file_path
            pixmap = QPixmap(new_file_path)
            self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du changement de photo: {e}")

    def save_and_display_photo(self, frame):
        """Sauvegarde et affiche la photo capturée"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.admin_info.get('nom', '')}_{self.admin_info.get('prenom', '')}_{timestamp}.png"
        new_file_path = os.path.join("Data/Images/Admins", filename)
        
        os.makedirs("Data/Images/Admins", exist_ok=True)
        
        try:
            # Save the captured frame
            cv2.imwrite(new_file_path, frame)
            self.new_photo_path = new_file_path
            
            # Display in the label
            pixmap = QPixmap(new_file_path)
            self.photo_label.setPixmap(pixmap.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio))
            
            QMessageBox.information(self, "Succès", "Photo capturée avec succès !")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la sauvegarde: {e}")
            
    def supprimer_photo(self):
        """Supprime la photo de profil"""
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation")
        msg_box.setText("Voulez-vous vraiment supprimer la photo de profil ?")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.new_photo_path = ""
            self.photo_label.clear()
            self.photo_label.setText("Pas de photo")
        
    def valider_reinscription(self):
        """Valide la réinscription"""
        try:
            nouvel_email = self.email_edit.text().strip()
            nouveau_telephone = self.telephone_edit.text().strip()
            
            if not nouvel_email:
                QMessageBox.warning(self, "Champ manquant", "L'email est obligatoire.")
                return
            
            if not nouveau_telephone:
                QMessageBox.warning(self, "Champ manquant", "Le téléphone est obligatoire.")
                return
            
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            years = datetime.now().year
            
            if datetime.now().month >= 9:
                expiration_date = date(years + 1, 8, 31)
            else:
                expiration_date = date(years, 8, 31)
            
            # Définir les dates
            today = QDate.currentDate()
            expiration_date = self.date_expiration.date()
            
            # Vérification de sécurité supplémentaire
            ancienne_exp_str = self.admin_info.get('date_expiration')
            if ancienne_exp_str:
                # Slicing [:10] pour ignorer l'horodatage éventuel (AAAA-MM-JJ HH:MM:SS)
                ancienne_exp = QDate.fromString(ancienne_exp_str[:10], "yyyy-MM-dd")
                if ancienne_exp.isValid() and today <= ancienne_exp and self.admin_info.get('statut_compte') == 'actif':
                     QMessageBox.information(self, "Carte encore valide", "La carte de ce compte administrateur est encore valide.")
                     return

            # Mettre à jour la table admins - Forcer date_inscription à aujourd'hui
            cursor.execute("""
                UPDATE admins SET
                email = ?,
                email_second = ?,
                numero_telephone = ?,
                numero_telephone_second = ?,
                numero_cni = ?,
                numero_nni = ?,
                date_inscription = ?,
                date_expiration = ?,
                statut_compte = 'actif',
                photo_profil = COALESCE(?, photo_profil),
                traitee_par = ?,
                inscrit_sur = ?
                WHERE id_admin = ?
            """, (
                nouvel_email,
                self.email_second_edit.text().strip(),
                nouveau_telephone,
                self.telephone_second_edit.text().strip(),
                self.cni_edit.text().strip(),
                self.nni_edit.text().strip(),
                today.toString("yyyy-MM-dd"),
                expiration_date.toString("yyyy-MM-dd"),
                self.new_photo_path if self.new_photo_path is not None else None,
                getattr(self.parent, 'user', 'Système'),
                self.inscrit_sur_combo.currentText(),
                self.admin_info.get('id_admin')
            ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"Réinscription admin {self.admin_info.get('nom')} {self.admin_info.get('prenom')} réussie")
            QMessageBox.information(self, "Succès", "Réinscription effectuée avec succès !")
            
            # Vérifier si inscrit sur iOS ou Android
            inscrit_sur = self.inscrit_sur_combo.currentText()
            if inscrit_sur in ['ios', 'android', 'carte physique']:
                self.generer_et_afficher_fiche_admin()
            else:
                self.accept()
                
        except Exception as e:
            logger.error(f"Erreur réinscription admin: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la réinscription: {e}")
        
    def generer_fiche_reinscription(self):
        """Génère la fiche de réinscription"""
        try:
            self.valider_reinscription()
            
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer la fiche de réinscription",
                f"reinscription_{self.admin_info.get('nom')}_{self.admin_info.get('prenom')}.pdf",
                "PDF Files (*.pdf)"
            )
            
            if file_path:
                self.parent.fiche_d_inscription_admin(self.admin_info.get('id_admin'), file_path)
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur génération fiche: {e}")

    def generer_et_afficher_fiche_admin(self):
        """Génère et affiche la fiche avec QR code pour les inscriptions iOS/Android"""
        try:
            # Récupérer les données mises à jour
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM admins WHERE id_admin = ?", (self.admin_info.get('id_admin'),))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                admin_data = dict(zip(columns, result))
                
                # Préparer les données pour le JSON
                data_for_json = {
                    "nom": admin_data.get('nom', ''),
                    "prenom": admin_data.get('prenom', ''),
                    "sexe": admin_data.get('sexe', ''),
                    "email": admin_data.get('email', ''),
                    "email_second": admin_data.get('email_second', ''),
                    "numero_telephone": admin_data.get('numero_telephone', ''),
                    "numero_telephone_second": admin_data.get('numero_telephone_second', ''),
                    "num_cni": admin_data.get('numero_cni', ''),
                    "num_nni": admin_data.get('numero_nni', ''),
                    "date_inscription": admin_data.get('date_inscription', ''),
                    "date_expiration": admin_data.get('date_expiration', ''),
                    "inscrit_sur": admin_data.get('inscrit_sur', ''),
                    "type": "admin"
                }
                
                # Générer JSON et QR code
                json_file, json_data = self.parent.generer_json_temporaire("admin", data_for_json, self.admin_info.get('id_admin'))
                qr_code_file = self.parent.generer_qr_code_from_json(json_data)
                
                if json_file and qr_code_file:
                    # Afficher le dialogue avec QR code
                    self.parent.afficher_dialogue_fiche_inscription("admin", self.admin_info.get('id_admin'), data_for_json, json_file, qr_code_file)
                
            conn.close()
            self.accept()
            
        except Exception as e:
            logger.error(f"Erreur génération fiche admin: {e}")
            self.accept()
