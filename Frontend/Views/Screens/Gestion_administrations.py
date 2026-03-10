# Gestion_administrations.py
"""Gestion administrative: données, fichiers et base de données"""

import os
import sys
import sqlite3
import shutil
from datetime import datetime
from pathlib import Path
import re

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# External libraries
import secrets
import pyzipper
import bcrypt

# Logger
from Backend.Utils.logger import logger, setup_file_logging

# Local imports avec vérification
try:
    from Frontend.Admin.Authentification_dialog import AuthentificationDialog
    logger.info("Gestion_administrations.py: Dialogue d'authentification importé avec succès")
except ImportError as e:
    logger.error(f"Gestion_administrations.py: Erreur d'importation du dialogue d'authentification: {e}")
    raise

from Backend.Utils.paths import get_database_path, get_user_images_path, get_app_data_root, _packaged_base

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

# =================================================================================
# DICTIONNAIRE DE LABELS PERSONNALISÉS
# =================================================================================
COLUMN_LABELS = {
    # Colonnes communes
    "nom": "Nom",
    "prenom": "Prénom",
    "sexe": "Sexe",
    "numero_telephone": "Téléphone",
    "numero_telephone_second": "Téléphone 2",
    "date_inscription": "Date Inscription",
    "date_expiration": "Date Expiration",
    "statut_compte": "Statut Compte",
    "photo_profil": "Photo Profil",
    "traitee_par": "Traité Par",
    "inscrit_sur": "Inscrit Sur",
    "qr_code": "QR Code",
    
    # Colonnes élèves
    "nom_parent": "Nom Parent",
    "prenom_parent": "Prénom Parent",
    "numero_telephone_parent": "Tél. Parent",
    "numero_telephone_parent_second": "Tél. Parent 2",
    
    # Colonnes classes
    "nom_classe": "Classe",
    "numero_classe": "N° Classe",
    "id_utilisateur_second": "ID Utilisateur Lié",
    
    # Colonnes utilisateurs
    "type_utilisateur": "Type",
    "nom_proche_urgence": "Proche Urgence",
    "numero_telephone_proche": "Tél. Proche",
    "numero_telephone_proche_second": "Tél. Proche 2",
    
    # Colonnes départements
    "role_administrative": "Rôle Administratif",
    "id_personnel": "ID Personnel",
    
    # Colonnes admins & bibliothécaires
    "email": "Email",
    "email_second": "Email 2",
    "num_cni": "N° CNI",
    "num_nni": "N° NNI",
    "mot_de_passe_hash": "Mot de Passe",
    "date_suppression": "Date Suppression",
    
    # Colonnes ressources
    "titre": "Titre",
    "auteur": "Auteur",
    "type_ressource": "Type Ressource",
    "genre": "Genre",
    "public_cible": "Public Cible",
    "date_enregistrement": "Date Enregistrement",
    "description": "Description",
    "url_cover": "Couverture (URL)",
    "statut_general": "Statut Général",
    "etat_physique": "État Physique",
    "date_mise_en_circulation": "Date Mise en Circulation",
    "localisation": "Localisation",
    "desherbage": "Désherbage",
    "prix": "Prix (FCFA)",
    
    # Colonnes emprunts
    "ressource_id": "ID Ressource",
    "utilisateur_id": "ID Utilisateur",
    "eleve_id": "ID Élève",
    "admin_id": "ID Admin",
    "date_emprunt": "Date Emprunt",
    "date_retour_prevue": "Retour Prévu",
    "date_retour_effective": "Retour Effectif",
    "date_de_remboursement": "Date Remboursement",
    "statut": "Statut",
    "prolongations_effectuees": "Prolongations",
    
    # Colonnes réservations
    "date_reservation": "Date Réservation",
    "date_expiration_reservation": "Expiration Réservation",
    "date_annulation_reservation": "Date Annulation",
    "date_validation_reservation": "Date Validation",
    "position_file": "Position File",
    
    # Colonnes amendes
    "emprunt_id": "ID Emprunt",
    "ressource": "Ressource",
    "montant": "Montant (FCFA)",
    "date_emission": "Date Émission",
    "date_paiement": "Date Paiement",
    "motif": "Motif",
    
    # Colonnes fichiers
    "nom_fichier": "Nom Fichier",
    "chemin_fichier": "Chemin Fichier",
    "type_de_fichier": "Type de Fichier",
    "date_ajout": "Date Ajout",
    "utilite": "Utilité",
    
    # Colonnes ajoutées (alignement DB)
    "est_anonymise": "Anonymisé",
    "date_d_amende": "Date Amende",
    "donnee_scannee": "Donnée Scannée",
    "prolongations_effectuees": "Nbre Prolongations",
}

# =================================================================================
# CONSTANTES CLASSES ET CHAMPS REQUIS
# =================================================================================
NIVEAUX_CLASSES = [
    "Maternelle", "CP", "CE", "CM",
    "6ème", "5ème", "4ème", "3ème",
    "2nde A2", "2nde C",
    "1ère A1", "1ère A2", "1ère C", "1ère D",
    "Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D",
    "Tles E", "Tles F", "Tles G", "Tles H",
    "BT Compta", "BT Electro", "BT Secretariat-bureau et compta"
]

CHAMPS_REQUIS = {
    "eleves": ["nom", "prenom", "sexe", "numero_telephone", "nom_parent", "prenom_parent", "numero_telephone_parent"],
    "enseignants": ["nom", "prenom", "sexe", "numero_telephone"],
    "personnels": ["nom", "prenom", "sexe", "numero_telephone"],
    "admins": ["nom", "prenom", "sexe", "email", "numero_telephone"],
    "bibliothecaires": ["nom", "prenom", "sexe", "email"],
    "ressources": ["titre", "auteur", "type_ressource", "genre", "public_cible", "localisation"],
}

def obtenir_noms_bibliothecaires():
    """Récupère la liste des noms de bibliothécaires actifs depuis la DB"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT nom FROM bibliothecaires WHERE date_suppression IS NULL ORDER BY nom")
        noms = [row[0] for row in cursor.fetchall()]
        conn.close()
        return noms
    except Exception as e:
        logger.error(f"Erreur récupération noms bibliothécaires: {e}")
        return []


class ModernEditDialog(QDialog):
    """Dialogue modal moderne pour modifier une ligne"""
    def __init__(self, parent, data_dict, metadata, user_is_super_admin=False):
        super().__init__(parent)
        self.data = data_dict
        self.metadata = metadata
        self.is_super_admin = user_is_super_admin
        self.modified_data = {}
        self.est_anonymise = self.data.get('est_anonymise', 'Non') == 'Oui'
        
        self.setup_ui()
        self.setup_drag_behavior()
        
    def setup_ui(self):
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(500, 800)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Effet d'ombre
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(30)
        self.shadow.setColor(QColor(0, 0, 0, 80))
        self.shadow.setOffset(0, 5)
        
        # Container principal
        self.container = QFrame()
        self.container.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 15px;
            }
        """)
        self.container.setGraphicsEffect(self.shadow)
        layout.addWidget(self.container)
        
        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(20, 20, 20, 20)
        container_layout.setSpacing(15)
        
        # En-tête avec bouton fermer
        header_layout = QHBoxLayout()
        title = QLabel(f"Modifier {self._get_display_name()}")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2D3748;")
        
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(30, 30)
        close_btn.setStyleSheet("""
            QPushButton {
                background: transparent; color: #718096; border: none; font-size: 16px; font-weight: bold;
            }
            QPushButton:hover { color: #E53E3E; }
        """)
        close_btn.clicked.connect(self.reject)
        
        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(close_btn)
        container_layout.addLayout(header_layout)
        
        # Zone de contenu défilable
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollBar:vertical { width: 8px; }")
        
        content_widget = QWidget()
        content_widget.setStyleSheet("background-color: white;")
        self.form_layout = QFormLayout(content_widget)
        self.form_layout.setSpacing(15)
        self.form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        
        # Génération dynamique des champs
        self.inputs = {}
        self.create_fields()
        
        scroll.setWidget(content_widget)
        container_layout.addWidget(scroll)
        
        # Boutones d'action
        btn_layout = QHBoxLayout()
        btn_cancel = QPushButton("Annuler")
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #E2E8F0; color: #4A5568; border: none; padding: 10px 20px;
                border-radius: 8px; font-weight: bold;
            }
            QPushButton:hover { background-color: #CBD5E0; }
        """)
        btn_cancel.clicked.connect(self.reject)
        
        btn_save = QPushButton("Enregistrer")
        btn_save.setStyleSheet("""
            QPushButton {
                background-color: #3182CE; color: white; border: none; padding: 10px 20px;
                border-radius: 8px; font-weight: bold;
            }
            QPushButton:hover { background-color: #2B6CB0; }
        """)
        btn_save.clicked.connect(self.validate_and_accept)
        
        btn_layout.addStretch()
        btn_layout.addWidget(btn_cancel)
        btn_layout.addWidget(btn_save)
        container_layout.addLayout(btn_layout)
        
        # Zone pour déplacer la fenêtre
        self.header_area = header_layout

    def _get_display_name(self):
        """Récupère un nom d'affichage propre"""
        table_type = self.metadata.get("type", "élément")
        return table_type.replace("_", " ").title()

    def setup_drag_behavior(self):
        self.old_pos = None
        
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.old_pos = event.globalPos()

    def mouseMoveEvent(self, event):
        if self.old_pos is not None:
            delta = event.globalPos() - self.old_pos
            self.move(self.pos() + delta)
            self.old_pos = event.globalPos()

    def mouseReleaseEvent(self, event):
        self.old_pos = None

    def create_fields(self):
        """Crée les champs en fonction des données et des métadonnées"""
        non_editable = self.metadata.get("non_editable", [])
        editable_columns = self.metadata.get("editable_columns", [])
        
        # Bandeau si utilisateur anonymisé
        if self.est_anonymise:
            bandeau = QLabel("⚠️ Utilisateur anonymisé — Modification interdite")
            bandeau.setStyleSheet(
                "background-color: #FED7D7; color: #9B2C2C; padding: 8px; "
                "border-radius: 6px; font-weight: bold; font-size: 13px;"
            )
            bandeau.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.form_layout.addRow(bandeau)
        
        keys = list(self.data.keys())
        
        for key in keys:
            value = self.data[key]
            
            # Déterminer si le champ est éditable
            is_editable = True
            
            # RÈGLE 0: Ligne anonymisée → TOUT est non éditable
            if self.est_anonymise:
                is_editable = False
            
            # RÈGLE 1: Si liste explicite de colonnes éditables
            if editable_columns:
                if key not in editable_columns:
                    is_editable = False
            
            # RÈGLE 2: Si dans liste non_editable explicite
            if key in non_editable:
                is_editable = False
                
            # RÈGLE 3: IDs, FKs, QR code, est_anonymise toujours cachés/non éditables
            if key.startswith("id_") or key.endswith("_id") or key == "qr_code":
                is_editable = False
                continue
            
            # RÈGLE 4: est_anonymise jamais éditable
            if key == "est_anonymise":
                is_editable = False
            
            # RÈGLE 5: mot_de_passe_hash jamais éditable (sauf par le dialog)
            if key == "mot_de_passe_hash" and not self.is_super_admin:
                is_editable = False
            
            # Permissions spéciales Bibliothécaires
            if self.metadata.get("type") == "bibliothecaires":
                if not self.is_super_admin:
                    is_editable = False
            
            # Obtenir le label personnalisé ou générer automatiquement
            label_text = COLUMN_LABELS.get(key, key.replace("_", " ").title()) + " :"
            label = QLabel(label_text)
            label.setStyleSheet("font-weight: bold; color: #4A5568;")
            
            widget = self.create_widget_for_field(key, value, is_editable)
            self.inputs[key] = widget
            self.form_layout.addRow(label, widget)

    def create_widget_for_field(self, key, value, is_editable):
        """Crée le widget approprié pour le champ"""
        from PySide6.QtGui import QRegularExpressionValidator
        from PySide6.QtCore import QRegularExpression
        
        str_val = str(value) if value is not None else ""
        table_type = self.metadata.get("type", "")
        
        style_readonly = "background-color: #F7FAFC; color: #718096; border: 1px solid #E2E8F0;"
        
        # =====================================================================
        # COMBOBOX POUR CONTRAINTES CHECK
        # =====================================================================
        
        # SEXE
        if key == "sexe":
            widget = QComboBox()
            widget.addItems(["masculin", "féminin"])
            widget.setCurrentText(str_val.lower())
            widget.setEnabled(is_editable)
            return widget
        
        # INSCRIT SUR
        if key == "inscrit_sur":
            widget = QComboBox()
            widget.addItems(["android", "ios", "carte physique"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # TYPE UTILISATEUR
        if key == "type_utilisateur":
            widget = QComboBox()
            widget.addItems(["enseignant", "personnel"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # STATUT COMPTE
        if key == "statut_compte":
            widget = QComboBox()
            widget.addItems(["actif", "suspendu", "inactif"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # STATUT GENERAL (ressources)
        if key == "statut_general":
            widget = QComboBox()
            widget.addItems(["disponible", "emprunté", "hors usage", "reservé"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # STATUT (emprunts / réservations)
        if key == "statut":
            widget = QComboBox()
            if table_type in ("emprunts", "emprunt"):
                widget.addItems(["actif", "retourné", "en retard", "remboursé", "amendé"])
            elif table_type in ("reservations", "reservation"):
                widget.addItems(["en cours", "annulée", "expirée", "validée"])
            elif table_type in ("amendes", "amende"):
                widget.addItems(["impayée", "payée", "pas payant"])
            else:
                widget.addItem(str_val)
            idx = widget.findText(str_val)
            if idx >= 0:
                widget.setCurrentIndex(idx)
            widget.setEnabled(is_editable)
            return widget
        
        # ETAT PHYSIQUE (ressources)
        if key == "etat_physique":
            widget = QComboBox()
            widget.addItems(["neuf", "bon", "moyen", "mauvais"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # TYPE RESSOURCE
        if key == "type_ressource":
            widget = QComboBox()
            widget.addItems(["livre", "periodique", "DVD", "CD", "ressource numérique"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # PUBLIC CIBLE
        if key == "public_cible":
            widget = QComboBox()
            widget.addItems(["Tous le monde", "Adulte", "Adolescent", "Enfant"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # MOTIF (amendes)
        if key == "motif":
            widget = QComboBox()
            widget.addItems(["retard de livre", "perte de livre", "degat quasi du livre", "degat total du livre"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # DONNEE SCANNEE
        if key == "donnee_scannee":
            widget = QComboBox()
            widget.addItems(["", "oui", "non"])
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # EST ANONYMISE (toujours non éditable)
        if key == "est_anonymise":
            widget = QComboBox()
            widget.addItems(["Non", "Oui"])
            widget.setCurrentText(str_val)
            widget.setEnabled(False)
            return widget
        
        # =====================================================================
        # TRAITEE PAR → ComboBox des noms de bibliothécaires
        # =====================================================================
        if key == "traitee_par":
            widget = QComboBox()
            noms_biblio = obtenir_noms_bibliothecaires()
            widget.addItems(noms_biblio)
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            return widget
        
        # =====================================================================
        # CLASSES ET NUMÉRO DE CLASSE (ComboBox dynamiques)
        # =====================================================================
        if key == "nom_classe":
            widget = QComboBox()
            widget.addItems(NIVEAUX_CLASSES)
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            # Connecter le changement de classe pour mettre à jour numero_classe + expiration
            widget.currentTextChanged.connect(self._on_classe_changed)
            self._combo_classe = widget
            return widget
        
        if key == "numero_classe":
            widget = QComboBox()
            # Remplir selon la classe actuelle
            classe_actuelle = self.data.get("nom_classe", "")
            self._remplir_numero_classe(widget, classe_actuelle)
            widget.setCurrentText(str_val)
            widget.setEnabled(is_editable)
            self._combo_numero_classe = widget
            return widget
        
        # =====================================================================
        # MOT DE PASSE (Bibliothécaires) — seul super admin peut modifier
        # =====================================================================
        if key == "mot_de_passe_hash":
            widget = QLineEdit()
            widget.setPlaceholderText("Laisser vide pour ne pas changer")
            if is_editable:
                widget.setEchoMode(QLineEdit.EchoMode.Password)
                widget.textChanged.connect(lambda text, w=widget: self.validate_password_realtime(text, w))
            widget.setEnabled(is_editable)
            return widget
        
        # =====================================================================
        # DATES → QDateEdit avec CalendarPopup
        # =====================================================================
        if key.startswith("date_"):
            widget = QDateEdit()
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("dd/MM/yyyy")
            
            # Tenter de parser la date existante
            if str_val:
                parsed_date = None
                for fmt in ["yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd", "dd/MM/yyyy", "dd-MM-yyyy"]:
                    parsed_date = QDate.fromString(str_val.split(" ")[0] if " " in str_val else str_val,
                                                   fmt.split(" ")[0] if " " in fmt else fmt)
                    if parsed_date.isValid():
                        break
                if parsed_date and parsed_date.isValid():
                    widget.setDate(parsed_date)
                else:
                    widget.setDate(QDate.currentDate())
            else:
                widget.setDate(QDate.currentDate())
            
            # date_inscription, date_enregistrement → non modifiable
            if "inscription" in key or "enregistrement" in key:
                widget.setEnabled(False)
            # date_expiration → auto-calculée, non modifiable
            elif key == "date_expiration":
                widget.setEnabled(False)
                self._date_expiration_widget = widget
            # date_suppression → non modifiable
            elif key == "date_suppression":
                widget.setEnabled(False)
            else:
                widget.setEnabled(is_editable)
            
            return widget
        
        # =====================================================================
        # CHAMPS TEXTE STANDARD AVEC VALIDATEURS
        # =====================================================================
        widget = QLineEdit(str_val)
        widget.setEnabled(is_editable)
        
        if not is_editable:
            widget.setStyleSheet(style_readonly)
        
        if is_editable:
            # Numéros de téléphone
            if "telephone" in key:
                regex = QRegularExpression(r"^\d{0,15}$")
                widget.setValidator(QRegularExpressionValidator(regex, widget))
                widget.setPlaceholderText("Ex: 0700000000")
            
            # Prix / Montants (entier ou décimal)
            elif key in ["prix", "montant"]:
                regex = QRegularExpression(r"^\d+\.?\d{0,2}$")
                widget.setValidator(QRegularExpressionValidator(regex, widget))
                widget.setPlaceholderText("Ex: 2500 ou 2500.50")
            
            # Prolongations effectuées → lecture seule
            elif key == "prolongations_effectuees":
                widget.setReadOnly(True)
                widget.setStyleSheet(style_readonly)
            
            # Email
            elif "email" in key:
                regex = QRegularExpression(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
                widget.setValidator(QRegularExpressionValidator(regex, widget))
                widget.setPlaceholderText("Ex: example@email.com")
            
            # NNI (entier)
            elif key == "num_nni":
                regex = QRegularExpression(r"^\d{0,15}$")
                widget.setValidator(QRegularExpressionValidator(regex, widget))
                widget.setPlaceholderText("Ex: 123456789")
        
        return widget
    
    def _on_classe_changed(self, nouvelle_classe):
        """Met à jour le numéro de classe et la date d'expiration quand la classe change"""
        if hasattr(self, '_combo_numero_classe'):
            self._remplir_numero_classe(self._combo_numero_classe, nouvelle_classe)
        self.update_expiration_date(nouvelle_classe)
    
    def _remplir_numero_classe(self, combo, classe_selectionnee):
        """Met à jour les options du numéro de classe en fonction de la classe sélectionnée"""
        combo.clear()
        if classe_selectionnee == "Maternelle":
            combo.addItems(["Petite section", "Moyenne section", "Grande section"])
        elif classe_selectionnee in ["CP", "CE", "CM"]:
            combo.addItems(["1", "2"])
        else:
            combo.addItems([str(i) for i in range(1, 31)])
    
    def update_expiration_date(self, classe=None):
        """Met à jour la date d'expiration automatiquement en fonction de la classe"""
        if not hasattr(self, '_date_expiration_widget'):
            return
        
        try:
            if isinstance(classe, int):
                nouvelle_classe = self._combo_classe.itemText(classe) if hasattr(self, '_combo_classe') else ""
            elif classe is None:
                nouvelle_classe = self._combo_classe.currentText() if hasattr(self, '_combo_classe') else ""
            else:
                nouvelle_classe = str(classe)
        except Exception:
            nouvelle_classe = ""
        
        nouvelle_classe = nouvelle_classe.strip()
        today = QDate.currentDate()
        year = today.year()
        
        primaire = {"Maternelle", "CP", "CE", "CM"}
        college = {"6ème", "5ème", "4ème", "3ème"}
        lycee_prefixes = (
            "2nde A2", "2nde C",
            "1ère A1", "1ère A2", "1ère C", "1ère D",
            "Tles A1", "Tles A2", "Tles B", "Tles C", "Tles D",
            "Tles E", "Tles F", "Tles G", "Tles H",
            "BT Compta", "BT Electro", "BT Secretariat-bureau et compta"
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
        elif any(nouvelle_classe.startswith(p) for p in lycee_prefixes) or nouvelle_classe in lycee_prefixes:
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
            self._date_expiration_widget.setDate(expiration_date)
            self._date_expiration_widget.setEnabled(False)
        except Exception as e:
            logger.error(f"update_expiration_date error: {e}")

    def validate_password_realtime(self, text, widget):
        """Validation temps réel du mot de passe (copié de Page_de_connexion)"""
        if not text:
            widget.setStyleSheet("")
            widget.setToolTip("")
            return

        has_uppercase = len(text) > 0 and text[0].isupper()
        has_min_length = len(text) >= 10
        has_special_char = any(not c.isalnum() for c in text)
        has_digit = any(c.isdigit() for c in text)
        
        tooltip = "<p style='white-space:pre'>"
        tooltip += f"<span style='color:{'green' if has_uppercase else 'red'}'>{'✓' if has_uppercase else '✗'} Première majuscule</span><br>"
        tooltip += f"<span style='color:{'green' if has_min_length else 'red'}'>{'✓' if has_min_length else '✗'} Min 10 caractères</span><br>"
        tooltip += f"<span style='color:{'green' if has_special_char else 'red'}'>{'✓' if has_special_char else '✗'} Caractère spécial</span><br>"
        tooltip += f"<span style='color:{'green' if has_digit else 'red'}'>{'✓' if has_digit else '✗'} Chiffre</span>"
        tooltip += "</p>"
        
        widget.setToolTip(tooltip)
        
        valid = has_uppercase and has_min_length and has_special_char and has_digit
        if valid:
            widget.setStyleSheet("border: 2px solid green;")
        else:
            widget.setStyleSheet("border: 2px solid red;")

    def validate_and_accept(self):
        """Valide les champs requis et prépare les données modifiées"""
        # Vérification NOT NULL pour les champs requis
        table_type = self.metadata.get("type", "")
        champs_obligatoires = CHAMPS_REQUIS.get(table_type, [])
        
        champs_vides = []
        for champ in champs_obligatoires:
            widget = self.inputs.get(champ)
            if widget and widget.isEnabled():
                valeur = ""
                if isinstance(widget, QComboBox):
                    valeur = widget.currentText()
                elif isinstance(widget, QLineEdit):
                    valeur = widget.text()
                if not valeur.strip():
                    label = COLUMN_LABELS.get(champ, champ.replace('_', ' ').title())
                    champs_vides.append(label)
        
        if champs_vides:
            QMessageBox.warning(
                self, "Champs obligatoires",
                f"Les champs suivants sont obligatoires :\n• " + "\n• ".join(champs_vides)
            )
            return
        
        for key, widget in self.inputs.items():
            if not widget.isEnabled():
                continue
            
            val = None
            if isinstance(widget, QComboBox):
                val = widget.currentText()
            elif isinstance(widget, QDateEdit):
                val = widget.date().toString("yyyy-MM-dd")
            elif isinstance(widget, QLineEdit):
                # Cas spécial Mot de passe
                if key == "mot_de_passe_hash":
                    raw_pass = widget.text()
                    if raw_pass:
                        has_uppercase = len(raw_pass) > 0 and raw_pass[0].isupper()
                        has_min_length = len(raw_pass) >= 10
                        has_special_char = any(not c.isalnum() for c in raw_pass)
                        has_digit = any(c.isdigit() for c in raw_pass)
                        
                        if not (has_uppercase and has_min_length and has_special_char and has_digit):
                            QMessageBox.warning(self, "Erreur", "Mot de passe invalide (survolez le champ pour voir les critères).")
                            return
                        
                        hashed = bcrypt.hashpw(raw_pass.encode('utf-8'), bcrypt.gensalt())
                        val = hashed.decode('utf-8')  # Stocker en str, pas en bytes
                    else:
                        continue
                else:
                    val = widget.text()
            
            # Si valeur différente de l'originale, on stocke
            original = self.data.get(key)
            if str(val) != str(original) and val is not None:
                self.modified_data[key] = val
                
        self.accept()

class GestionAdministrations(QWidget):
    def __init__(self, user_name = "Ligban", db_path = DB_PATH):
        super().__init__()
        self.user_name = user_name
        self.db_path = db_path
        
        # Initialisation de l'authentification
        self.auth_dialog = AuthentificationDialog(self)
        self.is_authenticated = False
        
        self.setup_ui()
        
        # Afficher la page de verrouillage au démarrage
        self.show_lock_screen()
    
    def setup_ui(self):
        """Configure l'interface utilisateur"""
        main_layout = QVBoxLayout(self)
        
        # Créer le stacked widget principal pour gérer page de verrouillage et contenu
        self.main_stacked_widget = QStackedWidget()
        main_layout.addWidget(self.main_stacked_widget)
        
        # Page de verrouillage
        self.lock_page = self.create_lock_page()
        self.main_stacked_widget.addWidget(self.lock_page)
        
        # Page de contenu (administration)
        self.content_page = QWidget()
        self.setup_content_page()
        self.main_stacked_widget.addWidget(self.content_page)
    
    def create_lock_page(self):
        """Crée la page de verrouillage avec mot de passe"""
        lock_widget = QWidget()
        lock_widget.setStyleSheet("""
            QWidget {
                background-color: white;
            }
        """)
        
        lock_layout = QVBoxLayout(lock_widget)
        lock_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Conteneur central
        center_container = QFrame()
        center_container.setFixedWidth(400)
        center_container.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 15px;
                border: 2px solid #E2E8F0;
            }
        """)
        
        center_layout = QVBoxLayout(center_container)
        center_layout.setContentsMargins(40, 40, 40, 40)
        center_layout.setSpacing(20)
        
        # Icône de verrou
        lock_icon_label = QLabel("🔒")
        lock_icon_label.setStyleSheet("""
            font-size: 48px;
            color: #2C5282;
            border: 1px solid white;
        """)
        lock_icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Titre
        title_label = QLabel("Administration verrouillée")
        title_label.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
            color: #1A365D;
            border: 1px solid white;
            font-family: 'Roboto';
        """)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Message d'information
        info_label = QLabel(f"Connecté en tant que : {self.user_name}")
        info_label.setStyleSheet("""
            font-size: 14px;
            color: #718096;
            font-family: 'Roboto';
            border: 1px solid white;
        """)
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Champ de mot de passe
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Entrez votre mot de passe")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #E2E8F0;
                border-radius: 8px;
                padding: 12px 15px;
                font-size: 14px;
                background-color: #F7FAFC;
            }
            QLineEdit:focus {
                border: 2px solid #2C5282;
                background-color: white;
            }
        """)
        self.password_input.returnPressed.connect(self.unlock_admin_page)
        
        # Bouton Déverrouiller
        self.unlock_btn = QPushButton("Déverrouiller")
        self.unlock_btn.setStyleSheet("""
            QPushButton {
                background-color: #38A169;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 20px;
                font-size: 16px;
                font-weight: bold;
                font-family: 'Roboto';
            }
            QPushButton:hover {
                background-color: #2F855A;
            }
            QPushButton:pressed {
                background-color: #276749;
            }
        """)
        self.unlock_btn.clicked.connect(self.unlock_admin_page)
        
        # Ajouter les widgets au layout
        center_layout.addWidget(lock_icon_label)
        center_layout.addWidget(title_label)
        center_layout.addWidget(info_label)
        center_layout.addSpacing(10)
        center_layout.addWidget(self.password_input)
        center_layout.addWidget(self.unlock_btn)
        
        lock_layout.addWidget(center_container)
        
        return lock_widget
    
    def show_lock_screen(self):
        """Affiche la page de verrouillage"""
        self.is_authenticated = False
        self.password_input.clear()
        self.main_stacked_widget.setCurrentIndex(0)
        self.password_input.setFocus()
    
    def unlock_admin_page(self):
        """Tente de déverrouiller la page d'administration"""
        password = self.password_input.text()
        
        if not password:
            QMessageBox.warning(self, "Mot de passe requis", "Veuillez entrer votre mot de passe.")
            return
        
        # Vérifier le mot de passe dans la table bibliothecaires
        if self.verify_password(self.user_name, password):
            self.is_authenticated = True
            self.main_stacked_widget.setCurrentIndex(1)
            self.password_input.clear()
        else:
            QMessageBox.critical(self, "Accès refusé", "Mot de passe incorrect.")
            self.password_input.clear()
            self.password_input.setFocus()
    
    def verify_password(self, nom, password):
        """Vérifie le mot de passe dans la table bibliothecaires"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT mot_de_passe_hash 
                FROM bibliothecaires 
                WHERE nom = ? AND date_suppression IS NULL
            """, (nom,))
            
            result = cursor.fetchone()
            conn.close()
            
            if result and result[0]:
                stored = result[0]
                if isinstance(stored, str):
                    stored_bytes = stored.encode('utf-8')
                else:
                    stored_bytes = stored

                try:
                    return bcrypt.checkpw(password.encode('utf-8'), stored_bytes)
                except ValueError as e:
                    logger.error(f"Erreur de format de hash bcrypt: {e}")
                    return False
            
            return False
            
        except Exception as e:
            logger.error(f"Erreur vérification mot de passe: {e}")
            return False
    
    def setup_content_page(self):
        """Configure la page de contenu d'administration"""
        content_layout = QVBoxLayout(self.content_page)
        
        # Cadre en haut avec les boutons
        top_frame = QFrame()
        top_frame.setStyleSheet("""
            QFrame {
                background-color: #2C5282;
                border-radius: 8px;
                padding: 10px;
            }
            QPushButton {
                background-color: #FFFFFF;
                color: #2C5282;
                border: 2px solid #FFFFFF;
                border-radius: 5px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 14px;
                margin: 0 5px;
            }
            QPushButton:hover {
                background-color: #E2E8F0;
                color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #CBD5E0;
            }
            QPushButton:checked {
                background-color: #1A365D;
                color: #FFFFFF;
            }
        """)
        
        top_layout = QHBoxLayout(top_frame)
        
        self.btn_donnees = QPushButton("Données")
        self.btn_donnees.setCheckable(True)
        self.btn_donnees.setChecked(True)
        self.btn_systeme = QPushButton("Système")
        self.btn_systeme.setCheckable(True)
        
        top_layout.addWidget(self.btn_donnees)
        top_layout.addWidget(self.btn_systeme)
        top_layout.addStretch()
        
        user_label = QLabel(f"Connecté en tant que : {self.user_name}")
        user_label.setStyleSheet("color: white; font-weight: bold;")
        top_layout.addWidget(user_label)
        
        # Bouton de suppression de compte (poubelle rouge)
        self.delete_account_btn = QPushButton("Supprimer mon compte")
        self.delete_account_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_account_btn.setToolTip("Supprimer mon compte")
        self.delete_account_btn.setStyleSheet("""
            QPushButton {
                background-color: #E53E3E;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #C53030;
            }
            QPushButton:pressed {
                background-color: #9B2C2C;
            }
        """)
        self.delete_account_btn.clicked.connect(self.on_delete_account_clicked)
        top_layout.addWidget(self.delete_account_btn)
        
        content_layout.addWidget(top_frame)
        
        self.stacked_widget = QStackedWidget()
        self.stacked_widget.setStyleSheet("""
            QWidget { font-family: 'Roboto'; }
            QLabel { color: #1A365D; font-weight: bold; }
            QLineEdit { border: 3px solid #E2E8F0; border-radius: 5px; padding: 8px; font-size: 14px; }
            QTabWidget::pane { border: 2px solid #1A365D; border-radius: 10px; background: white; }
            QTabBar::tab { background: #E2E8F0; color: #1A365D; border: 1px solid #CBD5E0; border-top-left-radius: 8px; border-top-right-radius: 8px; padding: 8px 16px; margin-right: 2px; }
            QTabBar::tab:selected { background: #1A365D; color: white; border-bottom-color: #1A365D; }
            QTabBar::tab:hover:!selected { background: #CBD5E0; }
            QTableWidget { border: 2px solid #1A365D; border-radius: 10px; background-color: white; gridline-color: #A0AEC0; alternate-background-color: #EBF4FF; }
            QTableWidget::item:selected { background-color: #1A365D; color: white; }
            QHeaderView::section { background-color: #1A365D; color: white; padding: 8px; border: 1px solid #2C5282; font-weight: bold; }
        """)
        content_layout.addWidget(self.stacked_widget)
        
        self.page_donnees = QWidget()
        self.setup_page_donnees()
        self.stacked_widget.addWidget(self.page_donnees)
        
        self.page_systeme = QWidget()
        self.setup_page_systeme()
        self.stacked_widget.addWidget(self.page_systeme)
        
        self.btn_donnees.clicked.connect(self.show_donnees)
        self.btn_systeme.clicked.connect(self.show_systeme)
    
    # -------------------------------------------------------------------------
    # RESTUCTURATION DE LA PAGE DONNÉES
    # -------------------------------------------------------------------------
    def setup_page_donnees(self):
        """Configure la page des données avec boutons et onglets personnalisés"""
        old_layout = self.page_donnees.layout()
        if old_layout:
            QWidget().setLayout(old_layout)
        
        layout = QVBoxLayout(self.page_donnees)
        
        # Frame pour les boutons Modifier et Supprimer
        buttons_frame = QFrame()
        buttons_frame.setStyleSheet("QFrame { background-color: transparent; }")
        buttons_layout = QHBoxLayout(buttons_frame)
        buttons_layout.setContentsMargins(0, 0, 0, 10)
        
        self.btn_modifier = QPushButton("✏️ Modifier")
        self.btn_modifier.setStyleSheet("""
            QPushButton { background-color: #2C5282; color: white; border: none;
                border-radius: 8px; padding: 10px 20px; font-weight: bold; font-size: 14px; }
            QPushButton:hover { background-color: #1A365D; }
        """)
        self.btn_modifier.clicked.connect(self.on_modify_clicked)
        
        self.btn_supprimer = QPushButton("🗑️ Supprimer")
        self.btn_supprimer.setStyleSheet("""
            QPushButton { background-color: #E53E3E; color: white; border: none;
                border-radius: 8px; padding: 10px 20px; font-weight: bold; font-size: 14px; }
            QPushButton:hover { background-color: #C53030; }
        """)
        self.btn_supprimer.clicked.connect(self.on_delete_clicked)
        
        buttons_layout.addWidget(self.btn_modifier)
        buttons_layout.addWidget(self.btn_supprimer)
        buttons_layout.addStretch()
        layout.addWidget(buttons_frame)
        
        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)
        
        # Métadonnées pour gérer les onglets
        self.tab_metadata = {}
        
        # Initialisation des onglets
        self.create_custom_tabs()
    
    def create_custom_tabs(self):
        self.create_eleves_tab()
        self.create_enseignants_tab()
        self.create_personnels_tab()
        self.create_simple_table_tab("admins", "👔 Admins")
        self.create_bibliothecaires_tab()
        self.create_ressources_tab()
        self.create_simple_table_tab("emprunts", "📤 Emprunts")
        self.create_simple_table_tab("reservations", "📅 Réservations")
        self.create_simple_table_tab("amendes", "💰 Amendes")
        self.create_simple_table_tab("fichiers", "📁 Fichiers")

    def _create_and_fill_table(self, query, column_names, tab_name, meta=None):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(query)
            data = cursor.fetchall()
            conn.close()
            
            table = QTableWidget()
            table.setRowCount(len(data))
            table.setColumnCount(len(column_names))
            
            # Prettify headers for display
            pretty_headers = [name.replace("_", " ").title() for name in column_names]
            table.setHorizontalHeaderLabels(pretty_headers)
            
            for row, record in enumerate(data):
                for col, val in enumerate(record):
                    item = QTableWidgetItem(str(val) if val is not None else "")
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    table.setItem(row, col, item)
            
            # Hide ID columns only (keep QR Code visible)
            for i, name in enumerate(column_names):
                if name.lower().startswith("id_") or name.lower().endswith("_id"):
                    table.setColumnHidden(i, True)
            
            table.setAlternatingRowColors(True)
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            # Mode de sélection par défaut Single, sauf pour Ressources
            if meta and meta.get("multi_select"):
                table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            else:
                table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
                
            table.horizontalHeader().setStretchLastSection(True)
            
            # Activer le tri et trier par la première colonne visible (alphabétique)
            table.setSortingEnabled(True)
            # Trouver la première colonne visible (pas un ID)
            first_visible_col = 0
            for i, name in enumerate(column_names):
                if not (name.lower().startswith("id_") or name.lower().endswith("_id")):
                    first_visible_col = i
                    break
            table.sortItems(first_visible_col, Qt.SortOrder.AscendingOrder)
            
            self.tab_widget.addTab(table, tab_name)
            if meta:
                # Ajout de data cachée pour le mapping colonnes
                meta["column_names"] = column_names
                self.tab_metadata[tab_name] = meta
                
        except Exception as e:
            logger.error(f"Erreur création tab {tab_name}: {e}")

    def create_eleves_tab(self):
        query = """
            SELECT e.id_eleve, e.nom, e.prenom, e.sexe, e.numero_telephone, 
                   e.numero_telephone_second, e.nom_parent, e.prenom_parent,
                   e.numero_telephone_parent, e.numero_telephone_parent_second,
                   e.date_inscription, e.date_expiration, e.statut_compte,
                   e.photo_profil, e.traitee_par, e.inscrit_sur, e.qr_code,
                   e.est_anonymise,
                   c.nom_classe, c.numero_classe
            FROM eleves e
            LEFT JOIN classes c ON c.id_utilisateur_second = e.id_eleve
        """
        cols = ["id_eleve", "nom", "prenom", "sexe", "numero_telephone", 
                "numero_telephone_second", "nom_parent", "prenom_parent",
                "numero_telephone_parent", "numero_telephone_parent_second",
                "date_inscription", "date_expiration", "statut_compte",
                "photo_profil", "traitee_par", "inscrit_sur", "qr_code",
                "est_anonymise",
                "nom_classe", "numero_classe"]
        
        meta = {
            "type": "eleves",
            "pk_column": "id_eleve",
            "non_editable": ["id_eleve", "qr_code", "date_inscription", "traitee_par", "nom_classe", "numero_classe", "est_anonymise", "photo_profil"]
        }
        self._create_and_fill_table(query, cols, "📚 Élèves", meta)

    def create_enseignants_tab(self):
        # Combinaison Utilisateurs (enseignant) + Departements (role_administrative)
        query = """
            SELECT u.*, d.role_administrative
            FROM utilisateurs u
            LEFT JOIN departements d ON d.id_personnel = u.id_utilisateur
            WHERE u.type_utilisateur = 'enseignant'
        """
        # Récup colonnes dynamiquement
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        conn.close()
        
        meta = {
            "type": "enseignants",  # Type spécial pour gérer utilisateurs + departements
            "pk_column": "id_utilisateur",
            "non_editable": ["id_utilisateur", "qr_code", "date_inscription", "traitee_par", "type_utilisateur", "photo_profil", "est_anonymise"]
        }
        self._create_and_fill_table(query, cols, "👨‍🏫 Enseignants", meta)

    def create_personnels_tab(self):
        # Combinaison Utilisateurs (personnel) + Departements
        query = """
            SELECT u.*, d.role_administrative
            FROM utilisateurs u
            LEFT JOIN departements d ON d.id_personnel = u.id_utilisateur
            WHERE u.type_utilisateur = 'personnel'
        """
        # Exécuter une fois pour avoir les colonnes
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        conn.close()
        
        meta = {
            "type": "personnels", # Mixte
            "pk_column": "id_utilisateur",
            "non_editable": ["id_utilisateur", "qr_code", "date_inscription", "traitee_par", "type_utilisateur", "photo_profil", "est_anonymise"]
        }
        self._create_and_fill_table(query, cols, "👷 Personnels", meta)

    def create_bibliothecaires_tab(self):
        query = "SELECT * FROM bibliothecaires"
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        conn.close()
        
        meta = {
            "type": "bibliothecaires",
            "pk_column": "id_bibliothecaire",
            "non_editable": ["id_bibliothecaire", "date_inscription", "date_suppression"] # Autres filtrés par logique dialog
        }
        self._create_and_fill_table(query, cols, "📖 Bibliothécaires", meta)

    def create_ressources_tab(self):
        query = "SELECT * FROM ressources"
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        conn.close()
        
        meta = {
            "type": "ressources",
            "pk_column": "id_ressource",
            "multi_select": True,
            "editable_columns": ["titre", "auteur", "type_ressource", "genre", "description", "public_cible"],
            "non_editable": ["id_ressource", "qr_code", "url_cover"]
        }
        self._create_and_fill_table(query, cols, "📕 Ressources", meta)

    def create_simple_table_tab(self, table_name, display_name):
        query = f"SELECT * FROM {table_name}"
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(query)
        cols = [d[0] for d in cur.description]
        conn.close()
        
        # Déduire la PK : id_{nom_table_sans_s}  (ex: emprunts → id_emprunt)
        if table_name.endswith('s'):
            pk_col = f"id_{table_name[:-1]}"
        else:
            pk_col = f"id_{table_name}"
        
        meta = {
            "type": table_name,
            "pk_column": pk_col,
            "non_editable": [pk_col, "qr_code", "date_inscription"] # Generic non-editable
        }
        if table_name == "amendes":
            meta["depends_on_emprunt"] = True
            
        self._create_and_fill_table(query, cols, display_name, meta)

    # -------------------------------------------------------------------------
    # HANDLERS BOUTONS
    # -------------------------------------------------------------------------
    def _get_current_user_biblio_id(self):
        """Récupère l'ID du bibliothécaire connecté"""
        try:
            conn = sqlite3.connect(self.db_path)
            c = conn.cursor()
            c.execute("SELECT id_bibliothecaire FROM bibliothecaires WHERE nom = ?", (self.user_name,))
            res = c.fetchone()
            conn.close()
            return int(res[0]) if res else None
        except Exception as e:
            logger.error(f"Erreur récupération ID bibliothécaire: {e}")
            return None

    def _get_min_bibliothecaire_id(self):
        """Récupère le plus petit ID de bibliothécaire (administrateur principal)"""
        try:
            conn = sqlite3.connect(self.db_path)
            c = conn.cursor()
            c.execute("SELECT MIN(id_bibliothecaire) FROM bibliothecaires WHERE date_suppression IS NULL")
            res = c.fetchone()
            conn.close()
            return int(res[0]) if res else None
        except Exception as e:
            logger.error(f"Erreur récupération MIN ID bibliothécaire: {e}")
            return None

    def on_modify_clicked(self):
        current_tab_name = self.tab_widget.tabText(self.tab_widget.currentIndex())
        table_widget = self.tab_widget.currentWidget()
        selected_items = table_widget.selectedItems()
        
        if not selected_items:
            QMessageBox.warning(self, "Attention", "Veuillez sélectionner une ligne à modifier.")
            return
            
        # Récupérer métadonnées
        meta = self.tab_metadata.get(current_tab_name)
        if not meta:
            return

        # --- PERMISSION SPÉCIALE BIBLIOTHÉCAIRES ---
        if meta.get("type") == "bibliothecaires":
            current_user_id = self._get_current_user_biblio_id()
            min_admin_id = self._get_min_bibliothecaire_id()
            if current_user_id != min_admin_id:
                QMessageBox.warning(self, "Accès refusé", 
                    "Seul l'administrateur principal peut modifier les bibliothécaires.")
                return

        # Gestion Multi-sélection (Ressources uniquement)
        rows = sorted(list(set(item.row() for item in selected_items)))
        
        if meta.get("multi_select") and len(rows) > 1:
            # Mode modification groupée
            self.open_batch_edit_dialog(rows, table_widget, meta)
        else:
            # Mode modification simple (dernière ligne sélectionnée ou unique)
            row = rows[0]
            self.open_single_edit_dialog(row, table_widget, meta)

    def open_single_edit_dialog(self, row, table_widget, meta):
        # Construire le dictionnaire de données {col_name: value}
        data = {}
        col_names = meta.get("column_names", [])
        
        for col, name in enumerate(col_names):
            item = table_widget.item(row, col)
            data[name] = item.text() if item else ""

        # Déterminer si super admin (pour bibliothécaires) — MIN(id) dynamique
        is_super = self._get_current_user_biblio_id() == self._get_min_bibliothecaire_id()

        dialog = ModernEditDialog(self, data, meta, user_is_super_admin=is_super)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_modifications(dialog.modified_data, data, meta)

    def open_batch_edit_dialog(self, rows, table_widget, meta):
        """Ouvre un dialog pour modification en masse (uniquement champs communs vides)"""
        # On prend les données de la 1ère ligne comme base, mais on avertit
        row = rows[0]
        data = {}
        col_names = meta.get("column_names", [])
        for col, name in enumerate(col_names):
            item = table_widget.item(row, col)
            data[name] = item.text() if item else ""
            
        # On filtre pour ne garder que les colonnes éditables autorisées
        editable = meta.get("editable_columns", [])
        clean_data = {k: v for k, v in data.items() if k in editable}
        
        # On recrée un meta fictif pour n'afficher que ces colonnes
        batch_meta = meta.copy()
        
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Modification groupée")
        msg_box.setText(f"Vous allez modifier {len(rows)} éléments. Les valeurs saisies seront appliquées à tous.\nContinuer ?")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            dialog = ModernEditDialog(self, data, batch_meta) # Data contient tout, mais UI filtre
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.apply_batch_modifications(dialog.modified_data, rows, table_widget, meta, col_names)

    def _generer_qr_code_utilisateur(self, data, table_type):
        """Génère le QR code automatiquement en fonction du type d'utilisateur"""
        nom = data.get('nom', '').replace(' ', '_').lower()
        prenom = data.get('prenom', '').replace(' ', '_').lower()
        date_inscription = data.get('date_inscription', '')
        
        if table_type == "eleves":
            classe = data.get('nom_classe', '').replace(' ', '_').lower()
            numero = data.get('numero_classe', '').replace(' ', '_')
            return f"{nom}_{prenom}_{date_inscription}_{classe}_{numero}_ELV"
        
        elif table_type in ("personnels", "enseignants"):
            role = data.get('role_administrative', '').replace(' ', '_')
            return f"{nom}_{prenom}_{date_inscription}_{role}_PER"
        
        elif table_type == "admins":
            num_cni = data.get('num_cni', '').replace(' ', '_')
            return f"{nom}_{prenom}_{date_inscription}_{num_cni}_ADM"
        
        return None
    
    def _generer_qr_code_ressource(self, data, ancien_qr_code):
        """Génère le QR code pour une ressource en préservant le numéro d'exemplaire"""
        # Extraire le numéro d'exemplaire depuis l'ancien QR code (dernier segment)
        numero_exemplaire = "1"
        if ancien_qr_code:
            parties = ancien_qr_code.split('_')
            if parties:
                numero_exemplaire = parties[-1]  # Le dernier segment est toujours le numéro
        
        titre = data.get('titre', '').replace(' ', '')
        date_enregistrement = data.get('date_enregistrement', '')
        localisation = data.get('localisation', '').replace(' ', '')
        etat_physique = data.get('etat_physique', '')
        
        return f"{titre}_{date_enregistrement}_{localisation}_{etat_physique}_{numero_exemplaire}"
    
    def apply_modifications(self, modified_data, original_data, meta):
        """Applique les changements en base avec régénération automatique du QR code"""
        if not modified_data:
            return
            
        pk_col = meta.get("pk_column")
        pk_val = original_data.get(pk_col)
        table_type = meta.get("type")
        
        if not pk_val:
            return

        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Fusionner données originales + modifications pour recalculer le QR code
            donnees_finales = {**original_data, **modified_data}
            
            # Cas spécial Personnels (Update utilisateurs + departements)
            if table_type == "personnels":
                fields_user = {}
                fields_dep = {}
                
                cursor.execute("PRAGMA table_info(departements)")
                dep_cols = [c[1] for c in cursor.fetchall()]
                
                for k, v in modified_data.items():
                    if k in dep_cols:
                        fields_dep[k] = v
                    else:
                        fields_user[k] = v
                
                # Régénérer le QR code si des champs pertinents ont changé
                champs_qr = {"nom", "prenom", "role_administrative"}
                if champs_qr & set(modified_data.keys()):
                    nouveau_qr = self._generer_qr_code_utilisateur(donnees_finales, table_type)
                    if nouveau_qr:
                        fields_user["qr_code"] = nouveau_qr
                
                if fields_user:
                    set_clause = ", ".join([f"{k} = ?" for k in fields_user.keys()])
                    vals = list(fields_user.values()) + [pk_val]
                    cursor.execute(f"UPDATE utilisateurs SET {set_clause} WHERE id_utilisateur = ?", vals)
                
                if fields_dep:
                    set_clause = ", ".join([f"{k} = ?" for k in fields_dep.keys()])
                    vals = list(fields_dep.values()) + [pk_val]
                    cursor.execute(f"UPDATE departements SET {set_clause} WHERE id_personnel = ?", vals)

            # Cas spécial Enseignants (Update utilisateurs + departements)
            elif table_type == "enseignants":
                fields_user = {}
                fields_dep = {}
                
                cursor.execute("PRAGMA table_info(departements)")
                dep_cols = [c[1] for c in cursor.fetchall()]
                
                for k, v in modified_data.items():
                    if k in dep_cols:
                        fields_dep[k] = v
                    else:
                        fields_user[k] = v
                
                # Régénérer le QR code si des champs pertinents ont changé
                champs_qr = {"nom", "prenom", "role_administrative"}
                if champs_qr & set(modified_data.keys()):
                    nouveau_qr = self._generer_qr_code_utilisateur(donnees_finales, table_type)
                    if nouveau_qr:
                        fields_user["qr_code"] = nouveau_qr
                
                if fields_user:
                    set_clause = ", ".join([f"{k} = ?" for k in fields_user.keys()])
                    vals = list(fields_user.values()) + [pk_val]
                    cursor.execute(f"UPDATE utilisateurs SET {set_clause} WHERE id_utilisateur = ?", vals)
                
                if fields_dep:
                    cursor.execute("SELECT id_departement FROM departements WHERE id_personnel = ?", (pk_val,))
                    existing = cursor.fetchone()
                    
                    if existing:
                        set_clause = ", ".join([f"{k} = ?" for k in fields_dep.keys()])
                        vals = list(fields_dep.values()) + [pk_val]
                        cursor.execute(f"UPDATE departements SET {set_clause} WHERE id_personnel = ?", vals)
                    else:
                        fields_dep["id_personnel"] = pk_val
                        cols_str = ", ".join(fields_dep.keys())
                        placeholders = ", ".join(["?" for _ in fields_dep])
                        cursor.execute(f"INSERT INTO departements ({cols_str}) VALUES ({placeholders})", 
                                      list(fields_dep.values()))

            # Cas spécial Élèves (Eleves + Classes)
            elif table_type == "eleves":
                cursor.execute("PRAGMA table_info(eleves)")
                eleve_cols = [c[1] for c in cursor.fetchall()]
                valid_mods = {k: v for k, v in modified_data.items() if k in eleve_cols}
                
                # Régénérer le QR code si des champs pertinents ont changé
                champs_qr = {"nom", "prenom", "nom_classe", "numero_classe"}
                if champs_qr & set(modified_data.keys()):
                    nouveau_qr = self._generer_qr_code_utilisateur(donnees_finales, table_type)
                    if nouveau_qr:
                        valid_mods["qr_code"] = nouveau_qr
                
                if valid_mods:
                    set_str = ", ".join([f"{k} = ?" for k in valid_mods.keys()])
                    vals = list(valid_mods.values()) + [pk_val]
                    cursor.execute(f"UPDATE eleves SET {set_str} WHERE id_eleve = ?", vals)
                
                # Mettre à jour la table classes si nom_classe ou numero_classe modifiés
                champs_classe = {"nom_classe", "numero_classe"}
                mods_classe = {k: v for k, v in modified_data.items() if k in champs_classe}
                if mods_classe:
                    cursor.execute("SELECT id_classe FROM classes WHERE id_utilisateur_second = ?", (pk_val,))
                    classe_exist = cursor.fetchone()
                    if classe_exist:
                        set_str = ", ".join([f"{k} = ?" for k in mods_classe.keys()])
                        vals = list(mods_classe.values()) + [pk_val]
                        cursor.execute(f"UPDATE classes SET {set_str} WHERE id_utilisateur_second = ?", vals)
            
            # Cas spécial Admins
            elif table_type == "admins":
                # Régénérer le QR code si des champs pertinents ont changé
                champs_qr = {"nom", "prenom", "num_cni"}
                if champs_qr & set(modified_data.keys()):
                    nouveau_qr = self._generer_qr_code_utilisateur(donnees_finales, table_type)
                    if nouveau_qr:
                        modified_data["qr_code"] = nouveau_qr
                
                set_clause = ", ".join([f"{k} = ?" for k in modified_data.keys()])
                values = list(modified_data.values()) + [pk_val]
                cursor.execute(f"UPDATE admins SET {set_clause} WHERE id_admin = ?", values)
            
            # Cas spécial Ressources - Mise à jour avec régénération QR code
            elif table_type == "ressources":
                original_titre = original_data.get("titre", "")
                original_auteur = original_data.get("auteur", "")
                
                # Régénérer les QR codes si des champs pertinents ont changé
                champs_qr_ressource = {"titre", "localisation", "etat_physique"}
                doit_regenerer_qr = bool(champs_qr_ressource & set(modified_data.keys()))
                
                if original_titre and original_auteur:
                    # Récupérer tous les exemplaires pour régénérer leurs QR codes individuels
                    if doit_regenerer_qr:
                        cursor.execute(
                            "SELECT id_ressource, qr_code FROM ressources WHERE titre = ? AND auteur = ?",
                            (original_titre, original_auteur)
                        )
                        exemplaires = cursor.fetchall()
                        
                        for id_res, ancien_qr in exemplaires:
                            donnees_res = {**original_data, **modified_data}
                            nouveau_qr = self._generer_qr_code_ressource(donnees_res, ancien_qr)
                            mods_avec_qr = {**modified_data, "qr_code": nouveau_qr}
                            set_clause = ", ".join([f"{k} = ?" for k in mods_avec_qr.keys()])
                            values = list(mods_avec_qr.values()) + [id_res]
                            cursor.execute(f"UPDATE ressources SET {set_clause} WHERE id_ressource = ?", values)
                        
                        affected = len(exemplaires)
                    else:
                        # Pas besoin de régénérer le QR, update simple
                        set_clause = ", ".join([f"{k} = ?" for k in modified_data.keys()])
                        values = list(modified_data.values()) + [original_titre, original_auteur]
                        cursor.execute(f"UPDATE ressources SET {set_clause} WHERE titre = ? AND auteur = ?", values)
                        affected = cursor.rowcount
                    
                    if affected > 1:
                        QMessageBox.information(self, "Info", 
                            f"{affected} exemplaires de '{original_titre}' ont été mis à jour.")
                else:
                    # Fallback: update seulement la ressource sélectionnée
                    if doit_regenerer_qr:
                        ancien_qr = original_data.get("qr_code", "")
                        nouveau_qr = self._generer_qr_code_ressource(donnees_finales, ancien_qr)
                        modified_data["qr_code"] = nouveau_qr
                    
                    set_clause = ", ".join([f"{k} = ?" for k in modified_data.keys()])
                    values = list(modified_data.values()) + [pk_val]
                    cursor.execute(f"UPDATE ressources SET {set_clause} WHERE id_ressource = ?", values)
                    
            else:
                # Update standard
                set_clause = ", ".join([f"{k} = ?" for k in modified_data.keys()])
                values = list(modified_data.values()) + [pk_val]
                cursor.execute(f"UPDATE {table_type} SET {set_clause} WHERE {pk_col} = ?", values)
            
            conn.commit()
            
            QMessageBox.information(self, "Succès", "Modification enregistrée.")
            self.setup_page_donnees()  # Rafraîchir
            
        except Exception as e:
            logger.error(f"Erreur update: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la mise à jour: {e}")
        finally:
            if conn:
                conn.close()

    def apply_batch_modifications(self, modified_data, rows, table_widget, meta, col_names):
        """Applique modifs sur plusieurs lignes"""
        if not modified_data: return
        pk_col = meta.get("pk_column")
        
        ids = []
        for row in rows:
            # Trouver l'ID (colonne 0 ou autre index?)
            # On cherche l'index de pk_col dans col_names
            try:
                idx = col_names.index(pk_col)
                item = table_widget.item(row, idx)
                if item: ids.append(item.text())
            except Exception:
                continue
            
        if not ids: return
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            table = meta.get("type")
            set_clause = ", ".join([f"{k} = ?" for k in modified_data.keys()])
            values = list(modified_data.values())
            
            placeholders = ",".join("?" * len(ids))
            sql = f"UPDATE {table} SET {set_clause} WHERE {pk_col} IN ({placeholders})"
            
            cursor.execute(sql, values + ids)
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "Succès", "Modifications groupées appliquées.")
            self.setup_page_donnees()
            
        except Exception as e:
            logger.error(f"Erreur batch update: {e}")

    def on_delete_clicked(self):
        current_tab_name = self.tab_widget.tabText(self.tab_widget.currentIndex())
        table_widget = self.tab_widget.currentWidget()
        selected_items = table_widget.selectedItems()
        
        if not selected_items:
            return
            
        meta = self.tab_metadata.get(current_tab_name)
        if not meta: return
        
        col_names = meta.get("column_names", [])

        # --- PERMISSION SPÉCIALE BIBLIOTHÉCAIRES ---
        if meta.get("type") == "bibliothecaires":
            # 1. Vérification Super Admin
            current_user_id = self._get_current_user_biblio_id()
            if current_user_id != self._get_min_bibliothecaire_id():
                QMessageBox.warning(self, "Accès refusé", 
                    "Seul l'administrateur principal peut supprimer les bibliothécaires.")
                return

            # 2. Vérification Auto-suppression
            rows_checked = set(item.row() for item in selected_items)
            try:
                nom_idx = col_names.index("nom")
                for r in rows_checked:
                    item_nom = table_widget.item(r, nom_idx)
                    if item_nom and item_nom.text() == self.user_name:
                        QMessageBox.warning(self, "Action impossible", 
                            "Vous ne pouvez pas supprimer votre propre compte depuis cette table.\n"
                            "Veuillez utiliser le bouton 'Supprimer mon compte' si nécessaire.")
                        return
            except ValueError:
                logger.warning("Colonne 'nom' absente de la table bibliothécaires lors de la suppression.")
        
        pk_col = meta.get("pk_column")
        
        try:
            pk_idx = col_names.index(pk_col)
        except: return
        
        # Récupérer les IDs uniques
        rows = set(item.row() for item in selected_items)
        ids = []
        for r in rows:
            it = table_widget.item(r, pk_idx)
            if it: ids.append(it.text())
            
        if not ids: return
        
        # Confirmation
        msg = f"Voulez-vous vraiment supprimer {len(ids)} élément(s) ?"
        if meta.get("type") == "ressources":
            msg += "\n⚠️ Cela supprimera aussi les emprunts, réservations et amendes associés."
        elif meta.get("type") == "amendes":
            msg += "\n⚠️ Cela supprimera aussi l'emprunt lié."
        elif meta.get("type") in ["enseignants", "personnels"]:
            msg += "\n⚠️ Cela supprimera aussi le rôle administratif associé."
            
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation suppression")
        msg_box.setText(msg)
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_oui:
            self.perform_deletion(ids, meta)

    def perform_deletion(self, ids, meta):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            table = meta.get("type")
            pk_col = meta.get("pk_column")
            
            for id_val in ids:
                # Logique Cascade
                if table == "ressources":
                    # Récupérer info de la ressource avant suppression
                    cursor.execute("SELECT titre, url_cover FROM ressources WHERE id_ressource = ?", (id_val,))
                    ressource_info = cursor.fetchone()
                    
                    cursor.execute("DELETE FROM emprunts WHERE ressource_id = ?", (id_val,))
                    cursor.execute("DELETE FROM reservations WHERE ressource_id = ?", (id_val,))
                    cursor.execute("DELETE FROM amendes WHERE ressource = ?", (id_val,))
                    cursor.execute("DELETE FROM ressources WHERE id_ressource = ?", (id_val,))
                    
                    # Supprimer la cover SEULEMENT s'il n'existe plus de ressources avec ce titre
                    if ressource_info and ressource_info[1]:
                        titre = ressource_info[0]
                        cover_path = ressource_info[1]
                        
                        # Vérifier si d'autres ressources ont le même titre
                        cursor.execute("SELECT COUNT(*) FROM ressources WHERE titre = ?", (titre,))
                        count = cursor.fetchone()[0]
                        
                        if count == 0:
                            # Plus aucune ressource avec ce titre, supprimer le fichier
                            self._delete_file_safe(cover_path)
                    
                elif table == "amendes":
                    # Récupérer emprunt_id
                    cursor.execute("SELECT emprunt_id FROM amendes WHERE id_amende = ?", (id_val,))
                    res = cursor.fetchone()
                    if res:
                        emp_id = res[0]
                        cursor.execute("DELETE FROM emprunts WHERE id_emprunt = ?", (emp_id,))
                    cursor.execute("DELETE FROM amendes WHERE id_amende = ?", (id_val,))
                    
                elif table == "personnels":
                    # Récupérer photo_profil avant suppression
                    cursor.execute("SELECT photo_profil FROM utilisateurs WHERE id_utilisateur = ?", (id_val,))
                    photo_info = cursor.fetchone()
                    
                    cursor.execute("DELETE FROM departements WHERE id_personnel = ?", (id_val,))
                    cursor.execute("DELETE FROM utilisateurs WHERE id_utilisateur = ?", (id_val,))
                    
                    # Supprimer la photo de profil
                    if photo_info and photo_info[0]:
                        self._delete_file_safe(photo_info[0])
                
                elif table == "enseignants":
                    # Récupérer photo_profil avant suppression
                    cursor.execute("SELECT photo_profil FROM utilisateurs WHERE id_utilisateur = ?", (id_val,))
                    photo_info = cursor.fetchone()
                    
                    cursor.execute("DELETE FROM departements WHERE id_personnel = ?", (id_val,))
                    cursor.execute("DELETE FROM utilisateurs WHERE id_utilisateur = ?", (id_val,))
                    
                    # Supprimer la photo de profil
                    if photo_info and photo_info[0]:
                        self._delete_file_safe(photo_info[0])
                
                elif table == "eleves":
                    # Récupérer photo_profil avant suppression
                    cursor.execute("SELECT photo_profil FROM eleves WHERE id_eleve = ?", (id_val,))
                    photo_info = cursor.fetchone()
                    
                    cursor.execute("DELETE FROM classes WHERE id_utilisateur_second = ?", (id_val,))
                    cursor.execute("DELETE FROM eleves WHERE id_eleve = ?", (id_val,))
                    
                    # Supprimer la photo de profil
                    if photo_info and photo_info[0]:
                        self._delete_file_safe(photo_info[0])
                
                elif table == "admins":
                    # Récupérer photo_profil avant suppression
                    cursor.execute("SELECT photo_profil FROM admins WHERE id_admin = ?", (id_val,))
                    photo_info = cursor.fetchone()
                    
                    cursor.execute("DELETE FROM admins WHERE id_admin = ?", (id_val,))
                    
                    # Supprimer la photo de profil
                    if photo_info and photo_info[0]:
                        self._delete_file_safe(photo_info[0])
                
                elif table == "bibliothecaires":
                    # Récupérer photo_profil avant suppression
                    cursor.execute("SELECT photo_profil FROM bibliothecaires WHERE id_bibliothecaire = ?", (id_val,))
                    photo_info = cursor.fetchone()
                    
                    cursor.execute("DELETE FROM bibliothecaires WHERE id_bibliothecaire = ?", (id_val,))
                    
                    # Supprimer la photo de profil
                    if photo_info and photo_info[0]:
                        self._delete_file_safe(photo_info[0])
                    
                else:
                    cursor.execute(f"DELETE FROM {table} WHERE {pk_col} = ?", (id_val,))
            
            conn.commit()
            conn.close()
            self.setup_page_donnees()
            
        except Exception as e:
            logger.error(f"Erreur suppression: {e}")
            QMessageBox.critical(self, "Erreur", f"Échec de la suppression: {e}")

    def _delete_file_safe(self, file_path):
        """Supprime un fichier de manière sécurisée (dev ou production)"""
        if not file_path:
            return
            
        try:
            path = Path(file_path)
            
            # Si le chemin est relatif, essayer de le résoudre
            if not path.is_absolute():
                # Essayer avec le chemin de l'application (production)
                from Backend.Utils.paths import get_user_images_path
                possible_path = get_user_images_path() / file_path
                if possible_path.exists():
                    path = possible_path
            
            if path.exists():
                path.unlink()
                logger.info(f"Photo supprimée: {path}")
            else:
                logger.debug(f"Photo introuvable (déjà supprimée?): {file_path}")
                
        except Exception as e:
            logger.warning(f"Impossible de supprimer la photo {file_path}: {e}")
            
    # -------------------------------------------------------------------------
    # PARTIE SYSTÈME (Conservé de l'ancien code)
    # -------------------------------------------------------------------------
    def setup_page_systeme(self):
        """Configure la page système avec onglets Fichiers et Base de données"""
        old_layout = self.page_systeme.layout()
        if old_layout:
            QWidget().setLayout(old_layout)

        layout = QVBoxLayout(self.page_systeme)
        tab_widget = QTabWidget()
        
        fichiers_widget = self.create_fichiers_tab()
        tab_widget.addTab(fichiers_widget, "📁 Fichiers")
        
        bd_widget = self.create_basedonnees_tab()
        tab_widget.addTab(bd_widget, "🗃️ Base de données")
        
        layout.addWidget(tab_widget)

    def create_fichiers_tab(self):
        """Crée l'onglet Fichiers avec arborescence et visualisation d'images"""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        tree_label = QLabel("Arborescence des images")
        tree_label.setStyleSheet("font-weight: bold; font-size: 14px; margin: 5px;")
        left_layout.addWidget(tree_label)
        
        images_root = str(get_user_images_path())
        self.file_model = QFileSystemModel()
        self.file_model.setRootPath(images_root)
        self.file_model.setNameFilters(["*.png", "*.jpg", "*.jpeg", "*.gif", "*.bmp"])
        self.file_model.setNameFilterDisables(False)
        
        self.tree_view = QTreeView()
        self.tree_view.setModel(self.file_model)
        self.tree_view.setRootIndex(self.file_model.index(images_root))
        self.tree_view.setColumnWidth(0, 180)
        self.tree_view.hideColumn(1)
        self.tree_view.hideColumn(2)
        self.tree_view.hideColumn(3)
        
        for subdir in ["Admins", "Bibliothecaires", "Eleves", "Personnels", "Ressources"]:
            self.tree_view.expand(self.file_model.index(os.path.join(images_root, subdir)))
        
        left_layout.addWidget(self.tree_view)
        
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        self.image_label = QLabel("Sélectionnez une image")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setStyleSheet("""
            QLabel { border: 2px dashed #ccc; border-radius: 10px; background-color: #f9f9f9; min-height: 280px; }
        """)
        
        scroll_area = QScrollArea()
        scroll_area.setWidget(self.image_label)
        scroll_area.setWidgetResizable(True)
        scroll_area.setMinimumHeight(370)
        right_layout.addWidget(scroll_area)
        
        nav_widget = QWidget()
        nav_layout = QHBoxLayout(nav_widget)
        self.prev_btn = QPushButton("◀ Précédente")
        self.next_btn = QPushButton("Suivante ▶")
        
        btn_style = """
            QPushButton { background-color: #2C5282; color: white; border: none; border-radius: 5px; padding: 8px 15px; font-weight: bold; }
            QPushButton:hover { background-color: #1A365D; }
            QPushButton:disabled { background-color: #A0AEC0; }
        """
        self.prev_btn.setStyleSheet(btn_style)
        self.next_btn.setStyleSheet(btn_style)
        
        nav_layout.addWidget(self.prev_btn)
        nav_layout.addStretch()
        nav_layout.addWidget(self.next_btn)
        right_layout.addWidget(nav_widget)
        
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([300, 500])
        layout.addWidget(splitter)
        
        self.tree_view.clicked.connect(self.on_treeview_clicked)
        self.prev_btn.clicked.connect(self.previous_image)
        self.next_btn.clicked.connect(self.next_image)
        
        self.current_image_index = 0
        self.current_image_files = []
        return widget

    def create_basedonnees_tab(self):
        """Crée l'onglet Base de données"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        self.export_db_btn = QPushButton("⤴ Exporter une base de données")
        
        style = """
            QPushButton { background-color: #2C5282; color: white; border: none; border-radius: 5px; padding: 10px 15px; font-size: 10px; font-weight: bold; margin: 5px; }
            QPushButton:hover { background-color: #1A365D; }
        """
        self.export_db_btn.setStyleSheet(style)
        
        buttons_layout.addWidget(self.export_db_btn)
        buttons_layout.addStretch()
        layout.addWidget(buttons_widget)
        
        self.db_table = QTableWidget()
        self.db_table.setColumnCount(3)
        self.db_table.setHorizontalHeaderLabels(["Nom du fichier", "Dossier", "Taille"])
        self.db_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.db_table)
        
        self.load_database_files()
        self.connect_create_db_buttons()
        return widget

    def on_treeview_clicked(self, index):
        try:
            if self.file_model.isDir(index): return
            file_path = self.file_model.filePath(index)
            if not os.path.exists(file_path): return
            
            if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                self.display_image(file_path)
                directory = os.path.dirname(file_path)
                self.current_directory = directory
                self.current_image_files = self.get_image_files(directory)
                self.current_image_index = self.find_image_index(file_path, self.current_image_files) or 0
                self.update_navigation_buttons()
        except Exception as e:
            logger.error(f"Erreur treeview: {e}")

    def find_image_index(self, target_path, image_list):
        target_name = os.path.basename(target_path)
        for i, path in enumerate(image_list):
            if os.path.basename(path) == target_name:
                return i
        return None

    def get_image_files(self, directory):
        exts = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp')
        files = []
        try:
            if os.path.exists(directory):
                for item in os.listdir(directory):
                    if item.lower().endswith(exts):
                        files.append(os.path.join(directory, item))
            files.sort(key=lambda x: os.path.basename(x).lower())
        except: pass
        return files

    def display_image(self, path):
        pix = QPixmap(path)
        if not pix.isNull():
            scaled = pix.scaled(500, 370, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.image_label.setPixmap(scaled)
        else:
            self.image_label.setText("Erreur chargement")

    def previous_image(self):
        if self.current_image_index > 0:
            self.current_image_index -= 1
            self.display_image(self.current_image_files[self.current_image_index])
            self.update_navigation_buttons()

    def next_image(self):
        if self.current_image_index < len(self.current_image_files) - 1:
            self.current_image_index += 1
            self.display_image(self.current_image_files[self.current_image_index])
            self.update_navigation_buttons()

    def update_navigation_buttons(self):
        self.prev_btn.setEnabled(self.current_image_index > 0)
        self.next_btn.setEnabled(self.current_image_index < len(self.current_image_files) - 1)

    def _get_database_dir(self):
        """Retourne le répertoire de la base de données selon le mode (dev ou prod)"""
        if getattr(sys, 'frozen', False):
            # En production: utiliser le dossier AppData
            return get_app_data_root()
        else:
            # En développement: utiliser le chemin relatif
            return Path("Backend/Database")
    
    def _get_remplacant_dir(self):
        """Retourne le répertoire Remplacant selon le mode"""
        base = self._get_database_dir()
        remp = base / "Remplacant"
        remp.mkdir(parents=True, exist_ok=True)
        return remp

    def load_database_files(self):
        base_dir = self._get_database_dir()
        remp_dir = self._get_remplacant_dir()
        self.db_table.setRowCount(0)
        
        def add_row(path, label):
            row = self.db_table.rowCount()
            self.db_table.insertRow(row)
            self.db_table.setItem(row, 0, QTableWidgetItem(path.name if isinstance(path, Path) else os.path.basename(path)))
            self.db_table.setItem(row, 1, QTableWidgetItem(label))
            size = path.stat().st_size if isinstance(path, Path) and path.exists() else (os.path.getsize(path) if os.path.exists(path) else 0)
            self.db_table.setItem(row, 2, QTableWidgetItem(f"{size/1024:.1f} KB"))

        if base_dir.exists():
            for f in base_dir.iterdir():
                if f.suffix == ".db" and f.is_file():
                    add_row(f, "Racine")
        if remp_dir.exists():
            for f in remp_dir.iterdir():
                if f.suffix == ".db" and f.is_file():
                    add_row(f, "Remplacant")

    def show_donnees(self):
        self.stacked_widget.setCurrentIndex(0)
        self.btn_donnees.setChecked(True)
        self.btn_systeme.setChecked(False)

    def show_systeme(self):
        self.stacked_widget.setCurrentIndex(1)
        self.btn_systeme.setChecked(True)
        self.btn_donnees.setChecked(False)

    def connect_create_db_buttons(self):
        self.export_db_btn.clicked.connect(self.exporter_base_donnees)



    def exporter_base_donnees(self):
        auth = AuthentificationDialog(self)
        if auth.exec() == QDialog.DialogCode.Accepted:
            nom, pwd = auth.get_credentials()
            if self.verifier_authentification(nom, pwd):
                # Utiliser getSaveFileName pour laisser l'utilisateur choisir le nom et l'emplacement de l'archive ZIP
                default_name = f"base_de_donnees_export_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.zip"
                file_path, _ = QFileDialog.getSaveFileName(
                    self,
                    "Enregistrer l'export sécurisé sous",
                    default_name,
                    "Archive ZIP Sécurisée (*.zip)"
                )
                
                if file_path:
                    try:
                        # 1. Générer un mot de passe fort
                        password = secrets.token_urlsafe(16)
                        
                        # 2. Créer le ZIP chiffré AES-256
                        with pyzipper.AESZipFile(file_path, 'w', compression=pyzipper.ZIP_LZMA, encryption=pyzipper.WZ_AES) as zf:
                            zf.setpassword(password.encode('utf-8'))
                            # Ajouter la DB sous son nom original
                            zf.write(DB_PATH, arcname="bibliotheque.db")
                        
                        # 3. Afficher le mot de passe à l'utilisateur
                        self.show_export_password_dialog(password, file_path)
                        
                    except Exception as e:
                        logger.error(f"Erreur export DB sécurisé: {e}")
                        QMessageBox.critical(self, "Erreur", f"Échec de l'exportation : {e}")

    def show_export_password_dialog(self, password, file_path):
        """Affiche le mot de passe de l'export sécurisé"""
        dialog = QDialog(self)
        dialog.setWindowTitle("🔐 Export Réussi - Mot de Passe de Sécurité")
        dialog.setMinimumWidth(500)
        
        layout = QVBoxLayout(dialog)
        
        # Icône et Titre
        header = QLabel("Base de données exportée et chiffrée !")
        header.setStyleSheet("font-size: 18px; font-weight: bold; color: #2F855A;")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Explication
        info = QLabel(
            "Votre fichier a été compressé et chiffré (AES-256).\n"
            "Pour l'ouvrir, vous AUREZ BESOIN de ce mot de passe unique.\n\n"
            "⚠️ ATTENTION : Ce mot de passe ne s'affichera qu'une seule fois.\n"
            "Si vous le perdez, le fichier sera irrécupérable."
        )
        info.setWordWrap(True)
        info.setStyleSheet("font-size: 14px; margin: 10px 0;")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info)
        
        # Zone Mot de Passe
        pass_group = QGroupBox("Votre Clé de Déchiffrement")
        pass_layout = QHBoxLayout(pass_group)
        
        pass_display = QLineEdit(password)
        pass_display.setReadOnly(True)
        pass_display.setStyleSheet("""
            QLineEdit {
                font-size: 20px;
                font-family: 'Consolas', monospace;
                font-weight: bold;
                color: #C53030;
                padding: 10px;
                background-color: #FFF5F5;
                border: 2px solid #C53030;
                border-radius: 5px;
            }
        """)
        pass_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pass_layout.addWidget(pass_display)
        
        # Bouton Copier
        copy_btn = QPushButton("📋 Copier")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setStyleSheet("""
            QPushButton {
                background-color: #2B6CB0;
                color: white;
                font-weight: bold;
                padding: 8px 15px;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover { background-color: #2C5282; }
        """)
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(password))
        copy_btn.clicked.connect(lambda: copy_btn.setText("Copié !"))
        pass_layout.addWidget(copy_btn)
        
        layout.addWidget(pass_group)
        
        # Bouton Fermer
        close_btn = QPushButton("J'ai copié le mot de passe, fermer")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #718096;
                color: white;
                font-weight: bold;
                padding: 10px;
                border: none;
                border-radius: 5px;
                margin-top: 10px;
            }
            QPushButton:hover { background-color: #4A5568; }
        """)
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        
        dialog.exec()

    def verifier_authentification(self, email, password):
        """Vérifie l'authentification par email"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT mot_de_passe_hash FROM bibliothecaires WHERE nom = ? AND date_suppression IS NULL", (email,))
            result = cursor.fetchone()
            conn.close()
            
            if result and result[0]:
                stored = result[0]
                if isinstance(stored, str): stored = stored.encode('utf-8')
                return bcrypt.checkpw(password.encode('utf-8'), stored)
            return False
        except Exception as e:
            logger.error(f"Auth error: {e}")
            return False

    def on_delete_account_clicked(self):
        """Gère la suppression du compte bibliothécaire"""
        # 1. Vérifier s'il reste d'autres bibliothécaires
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM bibliothecaires WHERE date_suppression IS NULL")
            count = cursor.fetchone()[0]
            conn.close()
            
            if count <= 1:
                QMessageBox.warning(
                    self, 
                    "Suppression impossible", 
                    "⚠️ Vous ne pouvez pas supprimer ce compte car c'est le seul compte bibliothécaire actif.\n\nVeuillez créer un autre compte bibliothécaire avant de supprimer celui-ci."
                )
                return
        except Exception as e:
            logger.error(f"Erreur vérification nombre bibliothécaires: {e}")
            QMessageBox.critical(self, "Erreur", f"Impossible de vérifier le nombre de comptes : {e}")
            return

        # 2. Confirmation initiale
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation de suppression")
        msg_box.setText("Voulez-vous vraiment supprimer votre compte ?\n\n⚠️ Cette action est irréversible !")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()
        
        if msg_box.clickedButton() != btn_oui:
            return
        
        # 2. Dialog de confirmation avec mot de passe
        self._show_delete_confirmation_dialog()
    
    def _show_delete_confirmation_dialog(self):
        """Affiche le dialog moderne de confirmation de suppression"""
        # Créer le dialog sans barre de titre
        dialog = QDialog(self)
        dialog.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        dialog.setModal(True)
        dialog.setFixedSize(400, 550)
        
        # Container principal avec ombre
        container = QFrame(dialog)
        container.setGeometry(10, 10, 380, 530)
        container.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 15px;
                border: 1px solid #E53E3E;
            }
        """)
        
        # Effet d'ombre
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setXOffset(0)
        shadow.setYOffset(5)
        shadow.setColor(QColor(0, 0, 0, 80))
        container.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(container)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)
        
        # Titre
        title = QLabel("🗑️ Supprimer mon compte")
        title.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #E53E3E;
            font-family: 'Roboto';
        """)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # Instructions
        instructions = QLabel("Pour confirmer, tapez \"supprimer\" et entrez votre mot de passe :")
        instructions.setStyleSheet("font-size: 12px; color: #4A5568; font-family: 'Roboto';")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)
        
        # Champ "supprimer"
        confirm_label = QLabel("Tapez \"supprimer\" :")
        confirm_label.setStyleSheet("font-size: 13px; color: #2D3748; font-weight: bold;")
        layout.addWidget(confirm_label)
        
        confirm_input = QLineEdit()
        confirm_input.setPlaceholderText("supprimer")
        confirm_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #E2E8F0;
                border-radius: 8px;
                padding: 10px;
                font-size: 14px;
                background-color: #F7FAFC;
            }
            QLineEdit:focus {
                border: 2px solid #E53E3E;
            }
        """)
        layout.addWidget(confirm_input)
        
        # Champ mot de passe
        pwd_label = QLabel("Mot de passe :")
        pwd_label.setStyleSheet("font-size: 13px; color: #2D3748; font-weight: bold;")
        layout.addWidget(pwd_label)
        
        pwd_input = QLineEdit()
        pwd_input.setPlaceholderText("Votre mot de passe")
        pwd_input.setEchoMode(QLineEdit.EchoMode.Password)
        pwd_input.setStyleSheet("""
            QLineEdit {
                border: 2px solid #E2E8F0;
                border-radius: 8px;
                padding: 10px;
                font-size: 14px;
                background-color: #F7FAFC;
            }
            QLineEdit:focus {
                border: 2px solid #E53E3E;
            }
        """)
        layout.addWidget(pwd_input)
        
        # Boutons
        btn_layout = QHBoxLayout()
        
        cancel_btn = QPushButton("Annuler")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #A0AEC0;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #718096; }
        """)
        cancel_btn.clicked.connect(dialog.reject)
        
        delete_btn = QPushButton("Supprimer")
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #E53E3E;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #C53030; }
        """)
        
        def validate_and_delete():
            # Vérifier "supprimer" (insensible à la casse)
            if confirm_input.text().strip() != "supprimer":
                QMessageBox.warning(dialog, "Erreur", "Vous devez taper exactement \"supprimer\".")
                return
            
            # Vérifier le mot de passe
            password = pwd_input.text()
            if not self._verify_current_user_password(password):
                QMessageBox.warning(dialog, "Erreur", "Mot de passe incorrect.")
                return
            
            # Effectuer la suppression
            if self._perform_account_deletion():
                dialog.accept()
                QMessageBox.information(self, "Compte supprimé", "Votre compte a été supprimé avec succès.")
                self._logout_and_show_login()
            else:
                QMessageBox.critical(dialog, "Erreur", "Impossible de supprimer le compte.")
        
        delete_btn.clicked.connect(validate_and_delete)
        pwd_input.returnPressed.connect(validate_and_delete)
        
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(delete_btn)
        layout.addLayout(btn_layout)
        
        # Centrer le dialog
        dialog.move(
            self.geometry().center().x() - dialog.width() // 2,
            self.geometry().center().y() - dialog.height() // 2
        )
        
        dialog.exec()
    
    def _verify_current_user_password(self, password):
        """Vérifie le mot de passe de l'utilisateur connecté"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT mot_de_passe_hash FROM bibliothecaires WHERE nom = ? AND date_suppression IS NULL",
                (self.user_name,)
            )
            result = cursor.fetchone()
            conn.close()
            
            if result and result[0]:
                stored = result[0]
                if isinstance(stored, str):
                    stored = stored.encode('utf-8')
                return bcrypt.checkpw(password.encode('utf-8'), stored)
            return False
        except Exception as e:
            logger.error(f"Erreur vérification mot de passe: {e}")
            return False
    
    def _perform_account_deletion(self):
        """Marque le compte comme supprimé (soft delete)"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                "UPDATE bibliothecaires SET date_suppression = ? WHERE nom = ? AND date_suppression IS NULL",
                (now, self.user_name)
            )
            conn.commit()
            affected = cursor.rowcount
            conn.close()
            
            if affected > 0:
                logger.info(f"Compte '{self.user_name}' supprimé à {now}")
                return True
            return False
        except Exception as e:
            logger.error(f"Erreur suppression compte: {e}")
            return False
    
    def _logout_and_show_login(self):
        """Ferme l'interface et ouvre la page de connexion"""
        try:
            from Frontend.Views.Auth.Page_de_connexion import PagedeConnexion
            self.login_page = PagedeConnexion()
            self.login_page.show()
            
            # Fermer la fenêtre parente (Interface principale)
            parent = self.parent()
            while parent:
                if hasattr(parent, 'close'):
                    parent.close()
                    break
                parent = parent.parent()
            
            self.close()
        except Exception as e:
            logger.error(f"Erreur lors de la déconnexion: {e}")
