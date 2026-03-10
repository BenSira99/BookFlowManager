# Gestion_utilisateurs.py
"""Gestion des utilisateurs de la bibliothèque"""

import sys
import os
import sqlite3
import bcrypt
import shutil
from datetime import datetime, date, timedelta
from pathlib import Path
import random, json, tempfile

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# Logger
from Backend.Utils.logger import logger, setup_file_logging

# Document libraries
from docx import Document
from docx.shared import Inches, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# External libraries
import qrcode
import cv2
import numpy as np
from PIL import Image
from pyzbar.pyzbar import decode
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from reportlab.platypus import Table, TableStyle, SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image as PlatypusImage
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.units import cm, mm

# Local imports avec vérification
try:
    from Frontend.Users.Dialog.Utilisateur_dialog import UtilisateurDialog
    from Frontend.Users.Dialog.Userinfodialog import UserInfoDialog
    from Frontend.Users.Dialog.UserDetailsDialog import UserDetailsDialog
    from Frontend.Users.Dialog.Camera_dialog import CameraDialog
    from Frontend.Users.Dialog.Function.Reinscription.Reinscription import (
        ReinscriptionEleveDialog, ReinscriptionPersonnelDialog, ReinscriptionAdminDialog
    )
    from Backend.Analysis.Recommendations import RecommendationEngine
    from Backend.Controllers.CertificateGenerator import CertificateGenerator
    logger.info("Gestion_utilisateurs.py: Tous les dialogues importés avec succès")
except ImportError as e:
    logger.error(f"Gestion_utilisateurs.py: Erreur d'importation des dialogues: {e}")
    raise

from Backend.Utils.paths import get_database_path

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

class GestionUtilisateurs(QWidget):
    def __init__(self, user = ""):
        self.user = user
        super().__init__()
        self.setObjectName("gestion_utilisateurs")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(10)

        # Titre
        title = QLabel("Gestion des utilisateurs")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1A365D;")
        self.layout.addWidget(title)

        # Boutons d'action
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(5)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.topbar = QFrame()
        self.container = QVBoxLayout(self.topbar)
        self.container_1 = QHBoxLayout()
        self.container_2 = QHBoxLayout()
        self.topbar.setStyleSheet("""
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
                min-height: 30px;
                max-width: 300px;
                padding: 5px 15px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
            QComboBox, QLineEdit {
                border-radius: 3px;
            }
        """)
        self.add_btn = QPushButton("Ajouter un utilisateur")
        self.sanction_btn = QPushButton("Sanctionner/Gracier")
        self.inscription = QPushButton("Tirer la fiche d'inscription")
        self.android_connexion = QPushButton("Connecter un utilisateur smartphone")
        self.investigation = QPushButton("Investiguer un utilisateur")
        self.reinscription = QPushButton("Reinscription")
        self.bouton_anonymiser = QPushButton("Anonymiser")
        self.bouton_exporter = QPushButton("Exporter Dossier")
        self.refresh = QPushButton("Rafraichir")

        self.container_1.addWidget(self.add_btn)
        self.container_1.addWidget(self.sanction_btn)
        self.container_1.addWidget(self.inscription)
        self.container_1.addWidget(self.reinscription)
        self.container_2.addWidget(self.android_connexion)
        self.container_2.addWidget(self.investigation)
        self.container_2.addWidget(self.bouton_anonymiser)
        self.container_2.addWidget(self.bouton_exporter)
        self.container_2.addWidget(self.refresh)
        
        self.container.addLayout(self.container_1)
        self.container.addLayout(self.container_2)
        btn_layout.addWidget(self.topbar)
        self.layout.addLayout(btn_layout)

        # Remplacer la section du tableau par un QTabWidget
        self.tab_widget = QTabWidget()
        self.tab_widget.setObjectName("mainTabs")
        self.layout.addWidget(self.tab_widget, 1)

        # Créer les onglets
        self.eleves_tab = QWidget()
        self.personnel_tab = QWidget()
        self.enseignants_tab = QWidget()
        self.admins_tab = QWidget()

        # Ajouter les onglets au QTabWidget
        self.tab_widget.addTab(self.eleves_tab, "Élèves")
        self.tab_widget.addTab(self.personnel_tab, "Personnel")
        self.tab_widget.addTab(self.enseignants_tab, "Enseignants")
        self.tab_widget.addTab(self.admins_tab, "Admins")

        # Configurer chaque onglet
        self.setup_eleves_tab()
        self.setup_personnel_tab()
        self.setup_enseignants_tab()
        self.setup_admins_tab()

        # Appliquer le style
        self.apply_tab_style()

        # Connexions
        # Connecter le bouton à la fonction
        self.android_connexion.clicked.connect(self.afficher_qr_utilisateur_selectionne)
        self.reinscription.clicked.connect(self.on_reinscription_clicked)
        self.add_btn.clicked.connect(self.open_add_dialog)
        self.sanction_btn.clicked.connect(self.sanction_user)
        self.bouton_anonymiser.clicked.connect(self.anonymiser_utilisateur)
        self.bouton_exporter.clicked.connect(self.exporter_dossier)
        self.inscription.clicked.connect(self.fiche_d_inscription)
        self.investigation.clicked.connect(self.entretien_utilisateur)
        self.refresh.clicked.connect(self.load_table)

    def load_table(self) :
        self.load_eleves_data()
        self.load_admins_data()
        self.load_enseignants_data()
        self.load_personnel_data()

    def load_eleves_data(self):
        """Charge les données des élèves depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête pour récupérer les élèves avec les informations de classe
            # Utilisation de COALESCE pour gérer les cas où l'élève n'a pas de classe (évite NULL -> 'None')
            cursor.execute("""
                SELECT e.id_eleve, e.nom, e.prenom, e.sexe, 
                    COALESCE(c.nom_classe || ' ' || c.numero_classe, '') as classe_complete,
                    e.numero_telephone, e.nom_parent, e.prenom_parent, 
                    e.numero_telephone_parent, e.date_inscription, e.statut_compte
                FROM eleves e
                LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                WHERE e.est_anonymise = 'Non'
                ORDER BY e.nom, e.prenom
            """)
            
            eleves_data = cursor.fetchall()
            
            if not eleves_data:
                self.show_no_data_message(self.eleves_table, "élèves")
                return
            
            # Configurer le tableau
            self.eleves_table.setRowCount(len(eleves_data))
            self.eleves_table.setColumnCount(10)
            self.eleves_table.setHorizontalHeaderLabels([
                "Nom", "Prénom", "Sexe", "Classe", "Téléphone", 
                "Nom Parent", "Prénom Parent", "Tél. Parent", "Date Inscription", "Statut"
            ])
            
            # Remplir le tableau
            for row, eleve_row in enumerate(eleves_data):
                id_eleve = eleve_row[0]
                # Les données à afficher commencent à l'index 1
                for col in range(1, len(eleve_row)):
                    value = eleve_row[col]
                    val_str = str(value) if value is not None else ""
                    item = QTableWidgetItem(val_str)
                    if col == 1: # Colonne Nom
                        item.setData(Qt.ItemDataRole.UserRole, id_eleve)
                    self.eleves_table.setItem(row, col-1, item)
            
            # Ajuster les colonnes
            self.eleves_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des élèves: {e}")
            self.show_no_data_message(self.eleves_table, "élèves")
        finally:
            conn.close()

    def load_personnel_data(self):
        """Charge les données du personnel depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête pour récupérer le personnel (type_utilisateur = 'personnel')
            cursor.execute("""
                SELECT u.id_utilisateur, u.nom, u.prenom, u.sexe, u.numero_telephone, 
                    u.nom_proche_urgence, u.numero_telephone_proche,
                    u.date_inscription, u.statut_compte, d.role_administrative
                FROM utilisateurs u
                LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel
                WHERE u.type_utilisateur = 'personnel' AND u.est_anonymise = 'Non'
                ORDER BY u.nom, u.prenom
            """)
            
            personnel_data = cursor.fetchall()
            
            if not personnel_data:
                self.show_no_data_message(self.personnel_table, "personnel")
                return
            
            # Configurer le tableau
            self.personnel_table.setRowCount(len(personnel_data))
            self.personnel_table.setColumnCount(9)
            self.personnel_table.setHorizontalHeaderLabels([
                "Nom", "Prénom", "Sexe", "Téléphone", "Nom Proche", 
                "Tél. Proche", "Date Inscription", "Statut", "Rôle"
            ])
            
            # Remplir le tableau
            for row, person_row in enumerate(personnel_data):
                id_user = person_row[0]
                for col in range(1, len(person_row)):
                    value = person_row[col]
                    val_str = str(value) if value is not None else ""
                    item = QTableWidgetItem(val_str)
                    if col == 1: # Nom
                        item.setData(Qt.ItemDataRole.UserRole, id_user)
                    self.personnel_table.setItem(row, col-1, item)
            
            # Ajuster les colonnes
            self.personnel_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement du personnel: {e}")
            self.show_no_data_message(self.personnel_table, "personnel")
        finally:
            conn.close()

    def load_enseignants_data(self):
        """Charge les données des enseignants depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête pour récupérer les enseignants (type_utilisateur = 'enseignant')
            cursor.execute("""
                SELECT u.id_utilisateur, u.nom, u.prenom, u.sexe, u.numero_telephone, 
                    u.nom_proche_urgence, u.numero_telephone_proche,
                    u.date_inscription, u.statut_compte, d.role_administrative
                FROM utilisateurs u
                LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel
                WHERE u.type_utilisateur = 'enseignant' AND u.est_anonymise = 'Non'
                ORDER BY u.nom, u.prenom
            """)
            
            enseignants_data = cursor.fetchall()
            
            if not enseignants_data:
                self.show_no_data_message(self.enseignants_table, "enseignants")
                return
            
            # Configurer le tableau
            self.enseignants_table.setRowCount(len(enseignants_data))
            self.enseignants_table.setColumnCount(9)
            self.enseignants_table.setHorizontalHeaderLabels([
                "Nom", "Prénom", "Sexe", "Téléphone", "Nom Proche", 
                "Tél. Proche", "Date Inscription", "Statut", "Rôle"
            ])
            
            # Remplir le tableau
            for row, teacher_row in enumerate(enseignants_data):
                id_user = teacher_row[0]
                for col in range(1, len(teacher_row)):
                    value = teacher_row[col]
                    val_str = str(value) if value is not None else ""
                    item = QTableWidgetItem(val_str)
                    if col == 1: # Nom
                        item.setData(Qt.ItemDataRole.UserRole, id_user)
                    self.enseignants_table.setItem(row, col-1, item)
            
            # Ajuster les colonnes
            self.enseignants_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des enseignants: {e}")
            self.show_no_data_message(self.enseignants_table, "enseignants")
        finally:
            conn.close()

    def load_admins_data(self):
        """Charge les données des administrateurs depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête pour récupérer les administrateurs
            cursor.execute("""
                SELECT id_admin, nom, prenom, sexe, email, numero_telephone, 
                    statut_compte, date_inscription
                FROM admins
                WHERE est_anonymise = 'Non'
                ORDER BY nom, prenom
            """)
            
            admins_data = cursor.fetchall()
            
            if not admins_data:
                self.show_no_data_message(self.admins_table, "administrateurs")
                return
            
            # Configurer le tableau
            self.admins_table.setRowCount(len(admins_data))
            self.admins_table.setColumnCount(7)
            self.admins_table.setHorizontalHeaderLabels([
                "Nom", "Prénom", "Sexe", "Email", "Téléphone", "Statut", "Date Inscription"
            ])
            
            # Remplir le tableau
            for row, admin_row in enumerate(admins_data):
                id_admin = admin_row[0]
                for col in range(1, len(admin_row)):
                    value = admin_row[col]
                    val_str = str(value) if value is not None else ""
                    item = QTableWidgetItem(val_str)
                    if col == 1: # Nom
                        item.setData(Qt.ItemDataRole.UserRole, id_admin)
                    self.admins_table.setItem(row, col-1, item)
            
            # Ajuster les colonnes
            self.admins_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des administrateurs: {e}")
            self.show_no_data_message(self.admins_table, "administrateurs")
        finally:
            conn.close()
    
    def entretien_utilisateur(self):
        """Ouvre le dialogue de scan QR et affiche les informations"""
        # Si une ligne est sélectionnée dans un des tableaux, utiliser cette sélection
        try:
            selected_qr = None
            # vérifier chaque table
            for table_name, table_type, table in [
                ("eleve", "ELV", self.eleves_table),
                ("personnel", "PER", self.personnel_table),
                ("enseignant", "PER", self.enseignants_table),
                ("admin", "ADM", self.admins_table),
            ]:
                # Vérifier qu'il y a réellement une sélection (pas juste un currentRow)
                if table.selectionModel().hasSelection():
                    row = table.currentRow()
                    if row != -1:
                        # récupérer nom/prenom depuis la ligne
                        try:
                            nom = table.item(row, 0).text()
                            prenom = table.item(row, 1).text()
                        except Exception:
                            nom = None
                            prenom = None

                        if nom and prenom:
                            conn = sqlite3.connect(DB_PATH)
                            cursor = conn.cursor()
                            if table_name == "eleve":
                                # essayer d'utiliser la classe si présente
                                classe = ''
                                try:
                                    classe = table.item(row, 3).text()
                                except Exception:
                                    classe = ''
                                
                                # Parsing robuste de la classe
                                cls_nom = ''
                                cls_numero = ''
                                if classe:
                                    parts = classe.split()
                                    if len(parts) >= 2:
                                        # Assumer que le dernier élément est le numéro, et le reste le nom
                                        cls_numero = parts[-1]
                                        cls_nom = ' '.join(parts[:-1])
                                    elif len(parts) == 1:
                                        # Cas fallback
                                        cls_nom = parts[0]
                                
                                if cls_nom and cls_numero:
                                    cursor.execute("""
                                        SELECT e.qr_code FROM eleves e
                                        LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                                        WHERE e.nom = ? AND e.prenom = ? AND c.nom_classe = ? AND c.numero_classe = ? AND e.est_anonymise = 'Non' LIMIT 1
                                    """, (nom, prenom, cls_nom, cls_numero))
                                    logger.info(f"Recherche élève avec classe: {nom} {prenom} {cls_nom} {cls_numero}")
                                else:
                                    cursor.execute("""
                                        SELECT e.qr_code FROM eleves e
                                        LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                                        WHERE e.nom = ? AND e.prenom = ? AND e.est_anonymise = 'Non' LIMIT 1
                                    """, (nom, prenom))
                                    logger.info(f"Recherche élève sans classe complète: {nom} {prenom}")
                            elif table_name in ("personnel", "enseignant"):
                                cursor.execute("""
                                    SELECT u.qr_code FROM utilisateurs u
                                    WHERE u.nom = ? AND u.prenom = ? AND u.type_utilisateur = ? AND u.est_anonymise = 'Non' LIMIT 1
                                """, (nom, prenom, 'enseignant' if table_name == 'enseignant' else 'personnel'))
                                logger.info(f"Recherche {table_name}: {nom} {prenom}")
                            else:  # admin
                                cursor.execute("SELECT qr_code FROM admins WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non' LIMIT 1", (nom, prenom))
                                logger.info(f"Recherche admin: {nom} {prenom}")

                            res = cursor.fetchone()
                            conn.close()
                            
                            logger.info(f"Résultat recherche: {res}")
                            
                            if res and res[0]:
                                selected_qr = res[0]
                                logger.info(f"QR code trouvé: {selected_qr}")
                                break
                            else:
                                # Même si qr_code est vide, on peut utiliser directement les infos pour chercher l'utilisateur
                                logger.warning(f"QR code vide ou NULL pour {nom} {prenom}, recherche directe par nom/prénom")
                                # Rechercher l'utilisateur directement par nom/prénom
                                user_data = self.get_user_by_name(nom, prenom, table_name)
                                if user_data:
                                    if user_data.get('statut_compte', 'actif') == 'actif':
                                        info_dialog = UserInfoDialog(user_data, self, self.user)
                                        info_dialog.exec()
                                    else:
                                        # Proposer la réinscription
                                        if table_name == "eleve":
                                            self.lancer_reinscription_eleve(user_data)
                                        elif table_name in ("personnel", "enseignant"):
                                            self.lancer_reinscription_personnel(user_data)
                                        elif table_name == "admin":
                                            self.lancer_reinscription_admin(user_data)
                                    return
                                else:
                                    QMessageBox.warning(self, "Utilisateur non trouvé", f"Utilisateur {nom} {prenom} non trouvé dans la base de données")
                                    return

            if selected_qr:
                # Utiliser verify_user_in_database pour garder le même traitement
                user_data = self.verify_user_in_database(selected_qr)
                if user_data:
                    if user_data.get('statut_compte') in ['actif', 'suspendu']:
                        info_dialog = UserInfoDialog(user_data, self, self.user)
                        info_dialog.exec()
                    else:
                        QMessageBox.warning(self, "Compte inactif", f"Le compte de {user_data.get('prenom','')} {user_data.get('nom','')} est inactif.")
                else:
                    QMessageBox.warning(self, "Utilisateur non trouvé", "Utilisateur non trouvé dans la base de données")
                return
        except Exception as e:
            logger.error(f"Erreur lors de l'utilisation de la sélection: {e}")
            import traceback
            logger.error(traceback.format_exc())

        try:
            camera_dialog = CameraDialog(self)
            if camera_dialog.exec() == QDialog.DialogCode.Accepted:
                qr_data = camera_dialog.get_qr_data()
                if not qr_data:
                    QMessageBox.warning(self, "QR invalide", "Aucune donnée QR n'a été détectée.")
                    return
                
                # Rechercher l'utilisateur dans la base de données
                user_data = self.verify_user_in_database(qr_data)
                if user_data:
                    # Afficher les informations utilisateur (tous statuts)
                    info_dialog = UserInfoDialog(user_data, self, self.user)
                    info_dialog.exec()
                    # Rafraîchir le tableau après fermeture (au cas où un changement a été fait)
                    self.load_table()
                else:
                    QMessageBox.warning(
                        self, "Utilisateur non trouvé",
                        "Aucun utilisateur correspondant n'a été trouvé dans la base de données."
                    )
        except Exception as e:
            logger.error(f"Erreur lors de l'investigation utilisateur: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de l'investigation : {str(e)}") 

    def on_reinscription_clicked(self):
        """Gère le clic sur le bouton Réinscription"""
        # Déterminer quel onglet est actif
        current_tab = self.tab_widget.currentIndex()
        
        if current_tab == 0:  # Onglet Élèves
            self.check_and_reinscrire_eleve()
        elif current_tab == 1:  # Onglet Personnel
            self.check_and_reinscrire_personnel()
        elif current_tab == 2:  # Onglet Enseignants
            self.check_and_reinscrire_enseignant()
        elif current_tab == 3:  # Onglet Admins
            self.check_and_reinscrire_admin()

    def check_and_reinscrire_eleve(self):
        """Vérifie si l'élève sélectionné a une carte expirée et lance la réinscription"""
        current_row = self.eleves_table.currentRow()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner un élève.")
            return
        
        # Récupérer les données de la ligne sélectionnée (blindage AttributeError)
        item_nom = self.eleves_table.item(current_row, 0)
        item_prenom = self.eleves_table.item(current_row, 1)
        item_classe = self.eleves_table.item(current_row, 3)
        
        id_eleve = item_nom.data(Qt.ItemDataRole.UserRole) if item_nom else None
        
        if not all([item_nom, item_prenom, item_classe]) or id_eleve is None:
            logger.error(f"Données élève invalides ou ID manquant (ID: {id_eleve})")
            QMessageBox.critical(self, "Erreur Données", "Impossible de lire les informations de l'élève. Essayez de rafraîchir le tableau.")
            return

        nom = item_nom.text()
        prenom = item_prenom.text()
        classe_str = item_classe.text()
        
        # Vérifier si la carte a expiré
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT date_expiration, statut_compte 
            FROM eleves 
            WHERE id_eleve = ? AND est_anonymise = 'Non'
        """, (id_eleve,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            QMessageBox.warning(self, "Erreur", "Élève non trouvé dans la base de données via son ID.")
            return
        
        date_expiration_str, statut = result
        date_expiration = QDate.fromString(date_expiration_str[:10], 'yyyy-MM-dd') if date_expiration_str else QDate()
        current_date = QDate.currentDate()
        
        # Vérifier si la carte est expirée
        if date_expiration.isValid() and date_expiration >= current_date and statut == 'actif':
            QMessageBox.information(self, "Carte valide", 
                                f"La carte de {prenom} {nom} est encore valide jusqu'au {date_expiration.toString('dd/MM/yyyy')}.")
            return
        
        # Si la carte est expirée ou le statut n'est pas actif, lancer la réinscription
        # On passe classe_str.split()[0] pour compatibilité avec le dialogue s'il attend un nom court
        self.show_reinscription_dialog_eleve(id_eleve, nom, prenom, classe_str.split()[0] if classe_str else "", date_expiration_str)

    def check_and_reinscrire_personnel(self):
        """Vérifie si le personnel sélectionné a une carte expirée et lance la réinscription"""
        current_row = self.personnel_table.currentRow()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner un membre du personnel.")
            return
        
        # Récupérer les données de la ligne sélectionnée (blindage AttributeError)
        item_nom = self.personnel_table.item(current_row, 0)
        item_prenom = self.personnel_table.item(current_row, 1)
        
        id_user = item_nom.data(Qt.ItemDataRole.UserRole) if item_nom else None
        
        if not item_nom or not item_prenom or id_user is None:
            logger.error("Cellules Personnel vides ou ID manquant")
            QMessageBox.critical(self, "Erreur Données", "Impossible de lire les informations. Réessayez dans un instant.")
            return

        nom = item_nom.text()
        prenom = item_prenom.text()
        
        # Vérifier si la carte a expiré
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT date_expiration, statut_compte 
            FROM utilisateurs 
            WHERE id_utilisateur = ? AND type_utilisateur = 'personnel' AND est_anonymise = 'Non'
        """, (id_user,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            QMessageBox.warning(self, "Erreur", "Personnel non trouvé dans la base de données.")
            return
        
        date_expiration_str, statut = result
        date_expiration = QDate.fromString(date_expiration_str[:10], 'yyyy-MM-dd') if date_expiration_str else QDate()
        current_date = QDate.currentDate()
        
        # Vérifier si la carte est expirée
        if date_expiration.isValid() and date_expiration >= current_date and statut == 'actif':
            QMessageBox.information(self, "Carte valide", 
                                f"La carte de {prenom} {nom} est encore valide jusqu'au {date_expiration.toString('dd/MM/yyyy')}.")
            return
        
        # Si la carte est expirée, lancer la réinscription
        self.show_reinscription_dialog_personnel(id_user, nom, prenom, 'personnel', date_expiration_str)

    def check_and_reinscrire_enseignant(self):
        """Vérifie si l'enseignant sélectionné a une carte expirée et lance la réinscription"""
        current_row = self.enseignants_table.currentRow()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner un enseignant.")
            return
        
        # Récupérer les données de la ligne sélectionnée (blindage AttributeError)
        item_nom = self.enseignants_table.item(current_row, 0)
        item_prenom = self.enseignants_table.item(current_row, 1)
        
        id_user = item_nom.data(Qt.ItemDataRole.UserRole) if item_nom else None
        
        if not item_nom or not item_prenom or id_user is None:
            logger.error("Cellules Enseignants vides ou ID manquant")
            QMessageBox.critical(self, "Erreur Données", "Impossible de lire les informations. Réessayez dans un instant.")
            return

        nom = item_nom.text()
        prenom = item_prenom.text()
        
        # Vérifier si la carte a expiré
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT date_expiration, statut_compte 
            FROM utilisateurs 
            WHERE id_utilisateur = ? AND type_utilisateur = 'enseignant' AND est_anonymise = 'Non'
        """, (id_user,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            QMessageBox.warning(self, "Erreur", "Enseignant non trouvé dans la base de données.")
            return
        
        date_expiration_str, statut = result
        date_expiration = QDate.fromString(date_expiration_str[:10], 'yyyy-MM-dd') if date_expiration_str else QDate()
        current_date = QDate.currentDate()
        
        # Vérifier si la carte est expirée
        if date_expiration.isValid() and date_expiration >= current_date and statut == 'actif':
            QMessageBox.information(self, "Carte valide", 
                                f"La carte de {prenom} {nom} est encore valide jusqu'au {date_expiration.toString('dd/MM/yyyy')}.")
            return
        
        # Si la carte est expirée, lancer la réinscription
        self.show_reinscription_dialog_personnel(id_user, nom, prenom, 'enseignant', date_expiration_str)

    def show_reinscription_dialog_eleve(self, id_eleve, nom, prenom, classe, date_expiration):
        """Affiche le dialogue de réinscription pour un élève"""
        eleve_info = {
            'id_eleve': id_eleve,
            'nom': nom,
            'prenom': prenom,
            'classe': classe,
            'date_expiration': date_expiration
        }
        
        dialog = ReinscriptionEleveDialog(eleve_info, self)
        dialog.exec()

    def show_reinscription_dialog_personnel(self, id_utilisateur, nom, prenom, type_utilisateur, date_expiration):
        """Affiche le dialogue de réinscription pour le personnel/enseignant"""
        personnel_info = {
            'id_utilisateur': id_utilisateur,
            'nom': nom,
            'prenom': prenom,
            'type_utilisateur': type_utilisateur,
            'date_expiration': date_expiration
        }
        
        dialog = ReinscriptionPersonnelDialog(personnel_info, self)
        dialog.exec()

    def show_reinscription_dialog_admin(self, id_admin, nom, prenom, date_expiration):
        """Affiche le dialogue de réinscription pour un admin"""
        admin_info = {
            'id_admin': id_admin,
            'nom': nom,
            'prenom': prenom,
            'date_expiration': date_expiration
        }
        dialog = ReinscriptionAdminDialog(admin_info, self)
        dialog.exec()
        
    def check_and_reinscrire_admin(self):
        """Vérifie si l'admin sélectionné a une carte expirée et lance la réinscription"""
        current_row = self.admins_table.currentRow()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner un administrateur.")
            return
        
        # Récupérer l'ID admin
        item_nom = self.admins_table.item(current_row, 0)
        id_admin = item_nom.data(Qt.ItemDataRole.UserRole) if item_nom else None
        
        if id_admin is None:
            QMessageBox.critical(self, "Erreur", "ID administrateur introuvable.")
            return

        nom = item_nom.text()
        prenom = self.admins_table.item(current_row, 1).text()
        
        # Vérifier si la carte a expiré
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT date_expiration, statut_compte 
            FROM admins 
            WHERE id_admin = ? AND est_anonymise = 'Non'
        """, (id_admin,))
        
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            QMessageBox.warning(self, "Erreur", "Administrateur non trouvé dans la base de données.")
            return
        
        date_expiration_str, statut = result
        date_expiration = QDate.fromString(date_expiration_str[:10], 'yyyy-MM-dd') if date_expiration_str else QDate()
        current_date = QDate.currentDate()
        
        # Vérifier si la carte est expirée
        if date_expiration.isValid() and date_expiration >= current_date and statut == 'actif':
            QMessageBox.information(self, "Carte valide", 
                                f"La carte de {prenom} {nom} est encore valide jusqu'au {date_expiration.toString('dd/MM/yyyy')}.")
            return
        
        # Si la carte est expirée, lancer la réinscription
        self.show_reinscription_dialog_admin(id_admin, nom, prenom, date_expiration_str)

    def verify_user_in_database(self, qr_data):
        """Vérifie si l'utilisateur existe dans la base et lance la réinscription si inactif"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            qr_user = qr_data
            liste = qr_data.split("_")
            user_type = liste[-1]
            
            user = None
            user_dict = None
            
            if user_type == "ELV":
                cursor.execute("""
                    SELECT e.*, c.nom_classe, c.numero_classe, 'élève' as type_utilisateur 
                    FROM eleves e
                    LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                    WHERE e.qr_code = ? AND e.est_anonymise = 'Non'
                """, (qr_user,))
                user = cursor.fetchone()
                if user:
                    columns = [desc[0] for desc in cursor.description]
                    user_dict = dict(zip(columns, user))
                    
                    # Vérifier si le compte est inactif
                    if user_dict.get('statut_compte') == 'inactif':
                        self.lancer_reinscription_eleve(user_dict)
                        conn.close()
                        return user_dict
                    
            elif user_type == "PER":
                cursor.execute("""
                    SELECT u.*, d.role_administrative, u.type_utilisateur
                    FROM utilisateurs u
                    LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel
                    WHERE u.qr_code = ? AND u.est_anonymise = 'Non'
                """, (qr_user,))
                user = cursor.fetchone()
                if user:
                    columns = [desc[0] for desc in cursor.description]
                    user_dict = dict(zip(columns, user))
                    
                    # Vérifier si le compte est inactif
                    if user_dict.get('statut_compte') == 'inactif':
                        self.lancer_reinscription_personnel(user_dict)
                        conn.close()
                        return user_dict
                    
            elif user_type == "ADM":
                cursor.execute("""
                    SELECT *, 'admin' as type_utilisateur FROM admins 
                    WHERE qr_code = ? AND est_anonymise = 'Non'
                """, (qr_user,))
                user = cursor.fetchone()
                if user:
                    columns = [desc[0] for desc in cursor.description]
                    user_dict = dict(zip(columns, user))
                    
                    # Vérifier si le compte est inactif
                    if user_dict.get('statut_compte') == 'inactif':
                        self.lancer_reinscription_admin(user_dict)
                        conn.close()
                        return user_dict
            
            conn.close()
            
            if user_dict:
                return user_dict
            else:
                return None
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur BDD", f"Erreur vérification utilisateur: {str(e)}")
            return None

    def get_user_by_name(self, nom: str, prenom: str, table_name: str):
        """Recherche un utilisateur par nom et prénom (utilisé quand qr_code est vide)"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            user_dict = None
            
            if table_name == "eleve":
                cursor.execute("""
                    SELECT e.*, c.nom_classe, c.numero_classe, 'élève' as type_utilisateur 
                    FROM eleves e
                    LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                    WHERE e.nom = ? AND e.prenom = ? AND e.est_anonymise = 'Non'
                    LIMIT 1
                """, (nom, prenom))
                user = cursor.fetchone()
                if user:
                    columns = [desc[0] for desc in cursor.description]
                    user_dict = dict(zip(columns, user))
                    
            elif table_name in ("personnel", "enseignant"):
                type_user = 'enseignant' if table_name == 'enseignant' else 'personnel'
                cursor.execute("""
                    SELECT u.*, d.role_administrative, u.type_utilisateur
                    FROM utilisateurs u
                    LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel
                    WHERE u.nom = ? AND u.prenom = ? AND u.type_utilisateur = ? AND u.est_anonymise = 'Non'
                    LIMIT 1
                """, (nom, prenom, type_user))
                user = cursor.fetchone()
                if user:
                    columns = [desc[0] for desc in cursor.description]
                    user_dict = dict(zip(columns, user))
                    
            elif table_name == "admin":
                cursor.execute("""
                    SELECT *, 'admin' as type_utilisateur FROM admins 
                    WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'
                    LIMIT 1
                """, (nom, prenom))
                user = cursor.fetchone()
                if user:
                    columns = [desc[0] for desc in cursor.description]
                    user_dict = dict(zip(columns, user))
            
            conn.close()
            
            logger.info(f"get_user_by_name({nom}, {prenom}, {table_name}) -> {user_dict is not None}")
            return user_dict
                
        except Exception as e:
            logger.error(f"Erreur get_user_by_name: {e}")
            return None

    def lancer_reinscription_eleve(self, user_dict):
        """Lance la réinscription pour un élève"""
        try:
            # Préparer les informations pour la réinscription
            eleve_info = {
                'id_eleve': user_dict.get('id_eleve'),
                'nom': user_dict.get('nom'),
                'prenom': user_dict.get('prenom'),
                'sexe': user_dict.get('sexe'),
                'date_expiration': user_dict.get('date_expiration')
            }
            
            msg = QMessageBox(self)
            msg.setWindowTitle("Compte inactif")
            msg.setText(f"Le compte de {user_dict.get('prenom')} {user_dict.get('nom')} est inactif.\n\n"
                        "Voulez-vous procéder à la réinscription maintenant ?")
            msg.setIcon(QMessageBox.Icon.Information)
            btn_oui = msg.addButton("Oui", QMessageBox.ButtonRole.YesRole)
            btn_non = msg.addButton("Non", QMessageBox.ButtonRole.NoRole)
            msg.exec()
            
            if msg.clickedButton() == btn_oui:
                # Utiliser la nouvelle méthode
                self.lancer_reinscription_avec_fiche("eleve", eleve_info)
            else:
                QMessageBox.information(
                    self, 
                    "Réinscription annulée", 
                    "La réinscription a été annulée. Le compte reste inactif."
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du lancement de la réinscription: {str(e)}")
    
    def lancer_reinscription_avec_fiche(self, type_utilisateur, user_info):
        """Lance la réinscription avec génération de fiche si iOS/Android"""
        try:
            if type_utilisateur == "eleve":
                dialog = ReinscriptionEleveDialog(user=self.user, eleve_info=user_info, parent=self)
                result = dialog.exec()
            elif type_utilisateur == "personnel" or type_utilisateur == "enseignant" :
                dialog = ReinscriptionPersonnelDialog(user=self.user, personnel_info=user_info, parent=self)
                result = dialog.exec()
            elif type_utilisateur == "admin":
                dialog = ReinscriptionAdminDialog(user=self.user, admin_info=user_info, parent=self)
                result = dialog.exec()
                
            return result
            
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du lancement de la réinscription: {str(e)}")
            return False
        
    def lancer_reinscription_personnel(self, user_dict):
        """Lance la réinscription pour le personnel/enseignant"""
        try:
            # Préparer les informations pour la réinscription
            personnel_info = {
                'id_utilisateur': user_dict.get('id_utilisateur'),
                'nom': user_dict.get('nom'),
                'prenom': user_dict.get('prenom'),
                'sexe': user_dict.get('sexe'),
                'type_utilisateur': user_dict.get('type_utilisateur'),
                'date_expiration': user_dict.get('date_expiration')
            }
            
            user_type = user_dict.get('type_utilisateur', 'personnel').capitalize()
            
            # Afficher un message d'information
            msg = QMessageBox(self)
            msg.setWindowTitle("Compte inactif")
            msg.setText(f"Le compte de {user_dict.get('prenom')} {user_dict.get('nom')} ({user_type}) est inactif.\n\n"
                        "Voulez-vous procéder à la réinscription maintenant ?")
            msg.setIcon(QMessageBox.Icon.Information)
            btn_oui = msg.addButton("Oui", QMessageBox.ButtonRole.YesRole)
            btn_non = msg.addButton("Non", QMessageBox.ButtonRole.NoRole)
            msg.exec()
            
            if msg.clickedButton() == btn_oui:
                # Lancer le dialogue de réinscription
                self.lancer_reinscription_avec_fiche("personnel", personnel_info)
            else:
                QMessageBox.information(
                    self, 
                    "Réinscription annulée", 
                    "La réinscription a été annulée. Le compte reste inactif."
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du lancement de la réinscription: {str(e)}")

    def lancer_reinscription_admin(self, user_dict):
        """Lance la réinscription pour un admin"""
        try:
            # Préparer les informations pour la réinscription
            admin_info = {
                'id_admin': user_dict.get('id_admin'),
                'nom': user_dict.get('nom'),
                'prenom': user_dict.get('prenom'),
                'date_expiration': user_dict.get('date_expiration')
            }
            
            # Afficher un message d'information
            msg = QMessageBox(self)
            msg.setWindowTitle("Compte inactif")
            msg.setText(f"Le compte administrateur de {user_dict.get('prenom')} {user_dict.get('nom')} est inactif.\n\n"
                        "Voulez-vous procéder à la réinscription maintenant ?")
            msg.setIcon(QMessageBox.Icon.Information)
            btn_oui = msg.addButton("Oui", QMessageBox.ButtonRole.YesRole)
            btn_non = msg.addButton("Non", QMessageBox.ButtonRole.NoRole)
            msg.exec()
            
            if msg.clickedButton() == btn_oui:
                self.lancer_reinscription_avec_fiche("admin", admin_info)
            else:
                QMessageBox.information(
                    self, 
                    "Réinscription annulée", 
                    "La réinscription a été annulée. Le compte reste inactif."
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors du lancement de la réinscription: {str(e)}")
        
    def fiche_d_inscription(self):
        """Génère une fiche d'inscription pour l'utilisateur sélectionné"""
        # Déterminer l'onglet actif
        current_tab_index = self.tab_widget.currentIndex()
        current_tab_name = self.tab_widget.tabText(current_tab_index)
        
        # Déterminer le tableau actif en fonction de l'onglet
        if current_tab_name == "Élèves":
            table = self.eleves_table
            user_type = "élève"
        elif current_tab_name == "Personnel":
            table = self.personnel_table
            user_type = "personnel"
        elif current_tab_name == "Enseignants":
            table = self.enseignants_table
            user_type = "enseignant"
        elif current_tab_name == "Admins":
            table = self.admins_table
            user_type = "admin"
        else:
            QMessageBox.warning(self, "Erreur", "Aucun onglet sélectionné")
            return
        
        # Vérifier qu'une ligne est sélectionnée
        selected_row = table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Erreur", "Veuillez sélectionner un utilisateur")
            return
        
        try:
            # Récupérer l'ID de l'utilisateur (supposons que l'ID est dans la colonne 0 cachée)
            user_nom = table.item(selected_row, 0).text().lower()
            user_prenom = table.item(selected_row, 1).text().lower()
            
            # Récupérer les données complètes depuis la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            if user_type == "élève":
                cursor.execute("""
                    SELECT e.*, c.nom_classe , c.numero_classe
                    FROM eleves e 
                    LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second 
                    WHERE e.nom = ? AND e.prenom = ? AND e.est_anonymise = 'Non'
                """, (user_nom, user_prenom))
                user_data = cursor.fetchone()
                if not user_data:
                    QMessageBox.warning(self, "Erreur", "Utilisateur introuvable en base de données")
                    conn.close()
                    return
                columns = [description[0] for description in cursor.description]
                user_dict = dict(zip(columns, user_data))
                
            elif user_type in ["personnel", "enseignant"]:
                cursor.execute("SELECT * FROM utilisateurs WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (user_nom, user_prenom))
                user_data = cursor.fetchone()
                if not user_data:
                    QMessageBox.warning(self, "Erreur", "Utilisateur introuvable en base de données")
                    conn.close()
                    return
                columns = [description[0] for description in cursor.description]
                user_dict = dict(zip(columns, user_data))
                
                # Déterminer le département/role
                cursor.execute("""
                    SELECT role_administrative 
                    FROM departements 
                    WHERE id_personnel = ?
                """, (user_data[0],))
                role_result = cursor.fetchone()
                role = role_result[0] if role_result else "Non spécifié"
                user_dict['role'] = role
                user_dict['role_administrative'] = role # Pour compatibilité
                
            elif user_type == "admin":
                cursor.execute("SELECT * FROM admins WHERE nom = ? AND prenom= ? AND est_anonymise = 'Non'", (user_nom, user_prenom))
                user_data = cursor.fetchone()
                if not user_data:
                    QMessageBox.warning(self, "Erreur", "Utilisateur introuvable en base de données")
                    conn.close()
                    return
                columns = [description[0] for description in cursor.description]
                user_dict = dict(zip(columns, user_data))
            
            conn.close()
            
            # Normaliser le type pour la fonction de génération
            gen_type = "eleve" if user_type == "élève" else user_type
            
            # Demander où enregistrer le fichier
            default_filename = f"fiche_inscription_{gen_type}_{user_dict.get('nom', '')}_{user_dict.get('prenom', '')}.pdf"
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer la fiche d'inscription", 
                default_filename, 
                "PDF Files (*.pdf)"
            )
            
            if not file_path:
                return
            
            # Générer le PDF avec la nouvelle méthode unifiée
            # On passe user_dict comme 'user_data' attendu par generate_professional_fiche_pdf
            self.generate_professional_fiche_pdf(user_dict, gen_type, file_path)
            
            QMessageBox.information(self, "Succès", f"Fiche d'inscription générée avec succès:\n{file_path}")
            
        except Exception as e:
            logger.error(f"Erreur lors de la génération de la fiche: {e}")
            import traceback
            logger.error(traceback.format_exc())
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération de la fiche:\n{str(e)}")

    def open_add_dialog(self):
        self.users = []
        dialog = UtilisateurDialog(self, user=self.user)
        if dialog.exec() :
            new_user = dialog.get_data()
            # Génération fictive du QR code
            new_user["carte"] = f"QR-{new_user['prenom'][0].upper()}{new_user['nom'][0].upper()}{random.randint(100000,999999)}"
            new_user["historique"] = ""
            self.users.append(new_user)
            self.load_eleves_data()
            self.load_personnel_data()
            self.load_enseignants_data()
            self.load_admins_data()

    def on_lecteur_mois_clicked(self):
        """Affiche le lecteur du mois et propose de générer le certificat"""
        try:
            engine = RecommendationEngine()
            winner = engine.get_user_monthly_stats()
            
            if not winner:
                QMessageBox.information(self, "Pas de gagnant", "Aucune donnée d'emprunt suffisante sur les 30 derniers jours.")
                return
            
            # Afficher le gagnant
            msg = QMessageBox(self)
            msg.setWindowTitle("👑 Lecteur du Mois")
            msg.setText(f"Le lecteur du mois est :\n\n"
                        f"👤 {winner['prenom']} {winner['nom']}\n"
                        f"📚 {winner['total_emprunts']} livres empruntés\n"
                        f"🏷️ {winner['type_user']}")
            msg.setIcon(QMessageBox.Icon.Information)
            
            btn_certif = msg.addButton("Générer Certificat", QMessageBox.ButtonRole.ActionRole)
            btn_ok = msg.addButton("Fermer", QMessageBox.ButtonRole.AcceptRole)
            
            msg.exec()
            
            if msg.clickedButton() == btn_certif:
                # Générer le certificat
                default_name = f"Certificat_Lecteur_Mois_{winner['nom']}_{date.today()}.pdf"
                file_path, _ = QFileDialog.getSaveFileName(self, "Enregistrer le certificat", default_name, "PDF Files (*.pdf)")
                
                if file_path:
                    generator = CertificateGenerator()
                    if generator.generate_reader_certificate(winner, file_path):
                        # Enregistrer dans la table fichiers (optionnel, mais recommandé)
                        try:
                            conn = sqlite3.connect(DB_PATH)
                            cursor = conn.cursor()
                            cursor.execute("""
                                INSERT INTO fichiers (nom_fichier, chemin_fichier, type_de_fichier, date_ajout, traitee_par, utilite)
                                VALUES (?, ?, 'Certificat', datetime('now'), ?, ?)
                            """, (os.path.basename(file_path), file_path, self.user, "Certificat Lecteur du Mois"))
                            conn.commit()
                            conn.close()
                        except Exception as e:
                            logger.error(f"Erreur enregistrement fichier certificat: {e}")
                            
                        QMessageBox.information(self, "Succès", f"Certificat généré avec succès :\n{file_path}")
                    else:
                        QMessageBox.critical(self, "Erreur", "Echec de la génération du certificat.")
                        
        except Exception as e:
            logger.error(f"Erreur Lecteur du Mois: {e}")
            QMessageBox.critical(self, "Erreur", f"Une erreur est survenue : {e}")

    def setup_eleves_tab(self):
        """Configure l'onglet des élèves"""
        layout = QVBoxLayout(self.eleves_tab)
        
        # Barre de recherche générale
        search_layout = QHBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.eleve_search_general = QLineEdit()
        self.eleve_search_general.setPlaceholderText("Rechercher dans toutes les colonnes...")
        search_layout.addWidget(self.eleve_search_general)
        layout.addLayout(search_layout)
        
        # Barre de filtres spécifiques
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filtrer par:"))
        
        self.eleve_filter_nom = QLineEdit()
        self.eleve_filter_nom.setPlaceholderText("Nom")
        filter_layout.addWidget(self.eleve_filter_nom)
        
        self.eleve_filter_classe = QComboBox()
        self.eleve_filter_classe.addItem("Toutes les classes")
        # Charger les classes depuis la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT nom_classe || ' ' || numero_classe FROM classes ORDER BY nom_classe, numero_classe")
            classes = cursor.fetchall()
            for cls in classes:
                if cls and cls[0]:
                    self.eleve_filter_classe.addItem(cls[0])
            conn.close()
        except Exception as e:
            logger.error(f"Erreur lors du chargement des classes: {e}")
        filter_layout.addWidget(self.eleve_filter_classe)
        
        self.eleve_filter_statut = QComboBox()
        self.eleve_filter_statut.addItem("Tous les statuts")
        self.eleve_filter_statut.addItems(["actif", "suspendu", "inactif"])
        filter_layout.addWidget(self.eleve_filter_statut)
        
        
        filter_layout.addStretch()
        
        # Bouton Lecteur du Mois
        self.btn_lecteur_mois = QPushButton("👑 Lecteur du Mois")
        self.btn_lecteur_mois.setStyleSheet("""
            QPushButton {
                background-color: #D69E2E; 
                color: white; 
                font-weight: bold; 
                border-radius: 5px; 
                padding: 5px 10px;
            }
            QPushButton:hover {
                background-color: #B7791F;
            }
        """)
        self.btn_lecteur_mois.clicked.connect(self.on_lecteur_mois_clicked)
        filter_layout.addWidget(self.btn_lecteur_mois)
        
        layout.addLayout(filter_layout)
        
        # Tableau des élèves
        self.eleves_table = QTableWidget()  # Correction du nom
        self.eleves_table.setObjectName("roundedTable")
        self.eleves_table.setColumnCount(10)
        self.eleves_table.setHorizontalHeaderLabels([
            "Nom", "Prénom", "Sexe", "Classe", "Téléphone", 
            "Nom Parent", "Prénom Parent", "Tél. Parent", "Date Inscription", "Statut"
        ])
        
        # Rendre la table non modifiable mais sélectionnable
        self.eleves_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.eleves_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.eleves_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        
        self.eleves_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.eleves_table)

        # Selection handlers: toggle selection on click
        self.eleves_table.cellClicked.connect(lambda r, c, t=self.eleves_table: self.toggle_row_selection(t, r))
        
        # Double-clic pour afficher les détails
        self.eleves_table.doubleClicked.connect(lambda idx: self.show_user_details_from_table('eleve', self.eleves_table, idx.row()))
        
        # Connecter les filtres
        self.eleve_search_general.textChanged.connect(self.filter_eleves)
        self.eleve_filter_nom.textChanged.connect(self.filter_eleves)
        self.eleve_filter_classe.currentTextChanged.connect(self.filter_eleves)
        self.eleve_filter_statut.currentTextChanged.connect(self.filter_eleves)
        
        # Charger les données
        self.load_eleves_data()

    def on_lecteur_mois_clicked(self):
        """Affiche le lecteur du mois et propose de générer le certificat"""
        try:
            engine = RecommendationEngine()
            winner = engine.get_user_monthly_stats()
            
            if not winner:
                QMessageBox.information(self, "Pas de gagnant", "Aucune donnée d'emprunt suffisante sur les 30 derniers jours.")
                return
            
            # Afficher le gagnant
            msg = QMessageBox(self)
            msg.setWindowTitle("👑 Lecteur du Mois")
            msg.setText(f"Le lecteur du mois est :\n\n"
                        f"👤 {winner['nom']} {winner['prenom']}\n"
                        f"📚 {winner['total_emprunts']} livres empruntés\n"
                        f"🏷️ {winner['type_user']}")
            msg.setIcon(QMessageBox.Icon.Information)
            
            btn_certif = msg.addButton("Générer Certificat", QMessageBox.ButtonRole.ActionRole)
            btn_ok = msg.addButton("Fermer", QMessageBox.ButtonRole.AcceptRole)
            
            msg.exec()
            
            if msg.clickedButton() == btn_certif:
                # Générer le certificat
                default_name = f"Certificat_Lecteur_Mois_{winner['nom']}_{date.today()}.pdf"
                file_path, _ = QFileDialog.getSaveFileName(self, "Enregistrer le certificat", default_name, "PDF Files (*.pdf)")
                
                if file_path:
                    generator = CertificateGenerator()
                    if generator.generate_reader_certificate(winner, file_path):
                        # Enregistrer dans la table fichiers (optionnel, mais recommandé)
                        try:
                            conn = sqlite3.connect(DB_PATH)
                            cursor = conn.cursor()
                            cursor.execute("""
                                INSERT INTO fichiers (nom_fichier, chemin_fichier, type_de_fichier, date_ajout, traitee_par, utilite)
                                VALUES (?, ?, 'Certificat', datetime('now'), ?, ?)
                            """, (os.path.basename(file_path), file_path, self.user, "Certificat Lecteur du Mois"))
                            conn.commit()
                            conn.close()
                        except Exception as e:
                            logger.error(f"Erreur enregistrement fichier certificat: {e}")
                            
                        QMessageBox.information(self, "Succès", f"Certificat généré avec succès :\n{file_path}")
                    else:
                        QMessageBox.critical(self, "Erreur", "Echec de la génération du certificat.")
                        
        except Exception as e:
            logger.error(f"Erreur Lecteur du Mois: {e}")
            QMessageBox.critical(self, "Erreur", f"Une erreur est survenue : {e}")

    def setup_personnel_tab(self):
        """Configure l'onglet du personnel"""
        layout = QVBoxLayout(self.personnel_tab)
        
        # Barre de recherche générale
        search_layout = QHBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.personnel_search_general = QLineEdit()
        self.personnel_search_general.setPlaceholderText("Rechercher dans toutes les colonnes...")
        search_layout.addWidget(self.personnel_search_general)
        layout.addLayout(search_layout)
        
        # Barre de filtres spécifiques
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filtrer par:"))
        
        self.personnel_filter_nom = QLineEdit()
        self.personnel_filter_nom.setPlaceholderText("Nom")
        filter_layout.addWidget(self.personnel_filter_nom)
        
        self.personnel_filter_departement = QComboBox()
        self.personnel_filter_departement.addItem("Tous les départements")
        # Charger les départements depuis la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT d.role_administrative
                FROM departements d
                JOIN utilisateurs u ON d.id_personnel = u.id_utilisateur
                WHERE u.type_utilisateur = 'personnel' AND u.est_anonymise = 'Non'
                ORDER BY d.role_administrative
            """)
            departements = cursor.fetchall()
            for dept in departements:
                if dept and dept[0]:
                    self.personnel_filter_departement.addItem(dept[0])
            conn.close()
        except Exception as e:
            logger.error(f"Erreur lors du chargement des départements: {e}")
        filter_layout.addWidget(self.personnel_filter_departement)
        
        self.personnel_filter_statut = QComboBox()
        self.personnel_filter_statut.addItem("Tous les statuts")
        self.personnel_filter_statut.addItems(["actif", "suspendu", "inactif"])
        filter_layout.addWidget(self.personnel_filter_statut)
        
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Tableau du personnel
        self.personnel_table = QTableWidget()
        self.personnel_table.setObjectName("roundedTable")
        self.personnel_table.setColumnCount(9)
        self.personnel_table.setHorizontalHeaderLabels([
            "Nom", "Prénom", "Sexe", "Téléphone", "Nom Proche", 
            "Tél. Proche", "Date Inscription", "Statut", "Rôle"
        ])
        
        # Rendre la table non modifiable mais sélectionnable
        self.personnel_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.personnel_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.personnel_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        
        self.personnel_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.personnel_table)

        # Selection handlers: toggle selection on click
        self.personnel_table.cellClicked.connect(lambda r, c, t=self.personnel_table: self.toggle_row_selection(t, r))
        
        # Double-clic pour afficher les détails
        self.personnel_table.doubleClicked.connect(lambda idx: self.show_user_details_from_table('personnel', self.personnel_table, idx.row()))
        
        # Connecter les filtres
        self.personnel_search_general.textChanged.connect(self.filter_personnel)
        self.personnel_filter_nom.textChanged.connect(self.filter_personnel)
        self.personnel_filter_departement.currentTextChanged.connect(self.filter_personnel)
        self.personnel_filter_statut.currentTextChanged.connect(self.filter_personnel)
        
        # Charger les données
        self.load_personnel_data()

    def setup_enseignants_tab(self):
        """Configure l'onglet des enseignants"""
        layout = QVBoxLayout(self.enseignants_tab)
        
        # Barre de recherche générale
        search_layout = QHBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        search_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.enseignant_search_general = QLineEdit()
        self.enseignant_search_general.setPlaceholderText("Rechercher dans toutes les colonnes...")
        search_layout.addWidget(self.enseignant_search_general)
        layout.addLayout(search_layout)
        
        # Barre de filtres spécifiques
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filtrer par:"))
        
        self.enseignant_filter_nom = QLineEdit()
        self.enseignant_filter_nom.setPlaceholderText("Nom")
        filter_layout.addWidget(self.enseignant_filter_nom)
        
        self.enseignant_filter_matiere = QComboBox()
        self.enseignant_filter_matiere.addItem("Toutes les matières")
        # Charger les matières depuis la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT d.role_administrative
                FROM departements d
                JOIN utilisateurs u ON d.id_personnel = u.id_utilisateur
                WHERE u.type_utilisateur = 'enseignant' AND u.est_anonymise = 'Non'
                ORDER BY d.role_administrative
            """)
            matieres = cursor.fetchall()
            for matiere in matieres:
                if matiere and matiere[0]:
                    self.enseignant_filter_matiere.addItem(matiere[0])
            conn.close()
        except Exception as e:
            logger.error(f"Erreur lors du chargement des matières: {e}")
        filter_layout.addWidget(self.enseignant_filter_matiere)
        
        self.enseignant_filter_statut = QComboBox()
        self.enseignant_filter_statut.addItem("Tous les statuts")
        self.enseignant_filter_statut.addItems(["actif", "suspendu", "inactif"])
        filter_layout.addWidget(self.enseignant_filter_statut)
        
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Tableau des enseignants
        self.enseignants_table = QTableWidget()
        self.enseignants_table.setObjectName("roundedTable")
        self.enseignants_table.setColumnCount(9)
        self.enseignants_table.setHorizontalHeaderLabels([
            "Nom", "Prénom", "Sexe", "Téléphone", "Nom Proche", 
            "Tél. Proche", "Date Inscription", "Statut", "Rôle"
        ])
        
        # Rendre la table non modifiable mais sélectionnable
        self.enseignants_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.enseignants_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.enseignants_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        
        self.enseignants_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.enseignants_table)

        # Selection handlers: toggle selection on click
        self.enseignants_table.cellClicked.connect(lambda r, c, t=self.enseignants_table: self.toggle_row_selection(t, r))
        
        # Double-clic pour afficher les détails
        self.enseignants_table.doubleClicked.connect(lambda idx: self.show_user_details_from_table('enseignant', self.enseignants_table, idx.row()))
        
        # Connecter les filtres
        self.enseignant_search_general.textChanged.connect(self.filter_enseignants)
        self.enseignant_filter_nom.textChanged.connect(self.filter_enseignants)
        self.enseignant_filter_matiere.currentTextChanged.connect(self.filter_enseignants)
        self.enseignant_filter_statut.currentTextChanged.connect(self.filter_enseignants)
        
        # Charger les données
        self.load_enseignants_data()

    def setup_admins_tab(self):
        """Configure l'onglet des administrateurs"""
        layout = QVBoxLayout(self.admins_tab)
        
        # Barre de recherche générale
        search_layout = QHBoxLayout()
        search_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.admin_search_general = QLineEdit()
        self.admin_search_general.setPlaceholderText("Rechercher dans toutes les colonnes...")
        search_layout.addWidget(self.admin_search_general)
        layout.addLayout(search_layout)
        
        # Barre de filtres spécifiques
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filtrer par:"))
        
        self.admin_filter_nom = QLineEdit()
        self.admin_filter_nom.setPlaceholderText("Nom")
        filter_layout.addWidget(self.admin_filter_nom)
        
        self.admin_filter_statut = QComboBox()
        self.admin_filter_statut.addItem("Tous les statuts")
        self.admin_filter_statut.addItems(["actif", "suspendu", "inactif"])
        filter_layout.addWidget(self.admin_filter_statut)
        
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Tableau des administrateurs
        self.admins_table = QTableWidget()
        self.admins_table.setObjectName("roundedTable")
        self.admins_table.setColumnCount(7)
        self.admins_table.setHorizontalHeaderLabels([
            "Nom", "Prénom", "Sexe", "Email", "Téléphone", "Statut", "Date Inscription"
        ])
        
        # Rendre la table non modifiable mais sélectionnable
        self.admins_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.admins_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.admins_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        
        self.admins_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.admins_table)

        # Selection handlers: toggle selection on click
        self.admins_table.cellClicked.connect(lambda r, c, t=self.admins_table: self.toggle_row_selection(t, r))
        
        # Double-clic pour afficher les détails
        self.admins_table.doubleClicked.connect(lambda idx: self.show_user_details_from_table('admin', self.admins_table, idx.row()))
        
        # Connecter les filtres
        self.admin_search_general.textChanged.connect(self.filter_admins)
        self.admin_filter_nom.textChanged.connect(self.filter_admins)
        self.admin_filter_statut.currentTextChanged.connect(self.filter_admins)
        
        # Charger les données
        self.load_admins_data()

    def toggle_row_selection(self, table, row):
        """Toggle selection for clicked row; if already selected, deselect it."""
        try:
            # keep track of last selected row per table to detect previous state
            if not hasattr(self, '_last_selected_row'):
                self._last_selected_row = {}

            prev = self._last_selected_row.get(table, -1)

            if prev == row:
                table.clearSelection()
                self._last_selected_row[table] = -1
            else:
                table.selectRow(row)
                self._last_selected_row[table] = row

                # clear selections on other tables and reset their stored values
                for t in [self.eleves_table, self.personnel_table, self.enseignants_table, self.admins_table]:
                    if t is not table:
                        t.clearSelection()
                        if hasattr(self, '_last_selected_row'):
                            self._last_selected_row[t] = -1
        except Exception as e:
            logger.error(f"Erreur toggle_row_selection: {e}")

    def show_user_details_from_table(self, user_type, table, row):
        """Affiche les détails de l'utilisateur lors du double-clic sur une ligne"""
        try:
            nom_item = table.item(row, 0)
            prenom_item = table.item(row, 1)
            
            if not nom_item or not prenom_item:
                QMessageBox.warning(self, "Erreur", "Impossible de récupérer les données de l'utilisateur")
                return
            
            nom = nom_item.text()
            prenom = prenom_item.text()
            
            if not nom or not prenom:
                QMessageBox.warning(self, "Erreur", "Nom ou prénom manquant")
                return
            
            # Ouvrir le dialogue des détails
            dialog = UserDetailsDialog(user_type, nom, prenom, parent=self)
            dialog.exec()
            
        except Exception as e:
            logger.error(f"Erreur show_user_details_from_table: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de l'affichage des détails: {e}")

    def clear_other_tables_selection(self, source_table):
        """Clear selection on all tables except the source_table."""
        try:
            for t in [self.eleves_table, self.personnel_table, self.enseignants_table, self.admins_table]:
                if t is not source_table:
                    t.clearSelection()
        except Exception as e:
            logger.error(f"Erreur clear_other_tables_selection: {e}")

    def get_eleve_by_id(self, eleve_id):
        """Récupère les données complètes d'un élève par son ID"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT e.*, c.nom_classe 
                FROM eleves e 
                LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second 
                WHERE e.id_eleve = ?
            """, (eleve_id,))
            eleve = cursor.fetchone()
            conn.close()
            
            if eleve:
                columns = [desc[0] for desc in cursor.description]
                return dict(zip(columns, eleve))
            return None
        except Exception as e:
            logger.error(f"Erreur récupération élève: {e}")
            return None

    def get_personnel_by_id(self, personnel_id):
        """Récupère les données complètes du personnel par son ID"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT u.*, d.role_administrative 
                FROM utilisateurs u 
                LEFT JOIN departements d ON u.id_utilisateur = d.id_personnel 
                WHERE u.id_utilisateur = ?
            """, (personnel_id,))
            personnel = cursor.fetchone()
            conn.close()
            
            if personnel:
                columns = [desc[0] for desc in cursor.description]
                return dict(zip(columns, personnel))
            return None
        except Exception as e:
            logger.error(f"Erreur récupération personnel: {e}")
            return None

    def get_admin_by_id(self, admin_id):
        """Récupère les données complètes d'un admin par son ID"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM admins WHERE id_admin = ?", (admin_id,))
            admin = cursor.fetchone()
            conn.close()
            
            if admin:
                columns = [desc[0] for desc in cursor.description]
                return dict(zip(columns, admin))
            return None
        except Exception as e:
            logger.error(f"Erreur récupération admin: {e}")
            return None

    def filter_eleves(self):
        """Filtre les élèves en fonction des critères de recherche"""
        search_text = self.eleve_search_general.text().lower()
        nom_filter = self.eleve_filter_nom.text().lower()
        classe_filter = self.eleve_filter_classe.currentText()
        statut_filter = self.eleve_filter_statut.currentText()
        
        # Séparer les mots de la recherche générale
        search_words = search_text.split()
        
        for row in range(self.eleves_table.rowCount()):
            should_show = True
            
            # Filtrer par recherche générale
            if search_words:
                row_text = ""
                for col in range(self.eleves_table.columnCount()):
                    item = self.eleves_table.item(row, col)
                    if item and item.text():
                        row_text += item.text().lower() + " "
                
                # Vérifier si tous les mots de recherche sont présents dans la ligne
                for word in search_words:
                    if word not in row_text:
                        should_show = False
                        break
            
            # Filtrer par nom
            if should_show and nom_filter:
                nom_item = self.eleves_table.item(row, 0)
                if not nom_item or (nom_item.text() and nom_filter not in nom_item.text().lower()):
                    should_show = False
            
            # Filtrer par classe
            if should_show and classe_filter != "Toutes les classes":
                classe_item = self.eleves_table.item(row, 3)
                if not classe_item or (classe_item.text() and classe_item.text() != classe_filter):
                    should_show = False
            
            # Filtrer par statut
            if should_show and statut_filter != "Tous les statuts":
                statut_item = self.eleves_table.item(row, 9)
                if not statut_item or (statut_item.text() and statut_item.text() != statut_filter):
                    should_show = False
            
            # Afficher ou masquer la ligne
            self.eleves_table.setRowHidden(row, not should_show)

    def filter_personnel(self):
        """Filtre le personnel en fonction des critères de recherche"""
        search_text = self.personnel_search_general.text().lower()
        nom_filter = self.personnel_filter_nom.text().lower()
        departement_filter = self.personnel_filter_departement.currentText()
        statut_filter = self.personnel_filter_statut.currentText()
        
        # Séparer les mots de la recherche générale
        search_words = search_text.split()
        
        for row in range(self.personnel_table.rowCount()):
            should_show = True
            
            # Filtrer par recherche générale
            if search_words:
                row_text = ""
                for col in range(self.personnel_table.columnCount()):
                    item = self.personnel_table.item(row, col)
                    if item and item.text():
                        row_text += item.text().lower() + " "
                
                # Vérifier si tous les mots de recherche sont présents dans la ligne
                for word in search_words:
                    if word not in row_text:
                        should_show = False
                        break
            
            # Filtrer par nom
            if should_show and nom_filter:
                nom_item = self.personnel_table.item(row, 0)
                if not nom_item or (nom_item.text() and nom_filter not in nom_item.text().lower()):
                    should_show = False
            
            # Filtrer par département
            if should_show and departement_filter != "Tous les départements":
                departement_item = self.personnel_table.item(row, 8)  # Rôle administratif
                if not departement_item or (departement_item.text() and departement_item.text() != departement_filter):
                    should_show = False
            
            # Filtrer par statut
            if should_show and statut_filter != "Tous les statuts":
                statut_item = self.personnel_table.item(row, 7)  # Statut
                if not statut_item or (statut_item.text() and statut_item.text() != statut_filter):
                    should_show = False
            
            # Afficher ou masquer la ligne
            self.personnel_table.setRowHidden(row, not should_show)

    def filter_enseignants(self):
        """Filtre les enseignants en fonction des critères de recherche"""
        search_text = self.enseignant_search_general.text().lower()
        nom_filter = self.enseignant_filter_nom.text().lower()
        matiere_filter = self.enseignant_filter_matiere.currentText()
        statut_filter = self.enseignant_filter_statut.currentText()
        
        # Séparer les mots de la recherche générale
        search_words = search_text.split()
        
        for row in range(self.enseignants_table.rowCount()):
            should_show = True
            
            # Filtrer par recherche générale
            if search_words:
                row_text = ""
                for col in range(self.enseignants_table.columnCount()):
                    item = self.enseignants_table.item(row, col)
                    if item and item.text():
                        row_text += item.text().lower() + " "
                
                # Vérifier si tous les mots de recherche sont présents dans la ligne
                for word in search_words:
                    if word not in row_text:
                        should_show = False
                        break
            
            # Filtrer par nom
            if should_show and nom_filter:
                nom_item = self.enseignants_table.item(row, 0)
                if not nom_item or (nom_item.text() and nom_filter not in nom_item.text().lower()):
                    should_show = False
            
            # Filtrer par matière
            if should_show and matiere_filter != "Toutes les matières":
                matiere_item = self.enseignants_table.item(row, 8)  # Rôle administratif
                if not matiere_item or (matiere_item.text() and matiere_item.text() != matiere_filter):
                    should_show = False
            
            # Filtrer par statut
            if should_show and statut_filter != "Tous les statuts":
                statut_item = self.enseignants_table.item(row, 7)  # Statut
                if not statut_item or (statut_item.text() and statut_item.text() != statut_filter):
                    should_show = False
            
            # Afficher ou masquer la ligne
            self.enseignants_table.setRowHidden(row, not should_show)

    def filter_admins(self):
        """Filtre les administrateurs en fonction des critères de recherche"""
        search_text = self.admin_search_general.text().lower()
        nom_filter = self.admin_filter_nom.text().lower()
        statut_filter = self.admin_filter_statut.currentText()
        
        # Séparer les mots de la recherche générale
        search_words = search_text.split()
        
        for row in range(self.admins_table.rowCount()):
            should_show = True
            
            # Filtrer par recherche générale
            if search_words:
                row_text = ""
                for col in range(self.admins_table.columnCount()):
                    item = self.admins_table.item(row, col)
                    if item and item.text():
                        row_text += item.text().lower() + " "
                
                # Vérifier si tous les mots de recherche sont présents dans la ligne
                for word in search_words:
                    if word not in row_text:
                        should_show = False
                        break
            
            # Filtrer par nom
            if should_show and nom_filter:
                nom_item = self.admins_table.item(row, 0)
                if not nom_item or (nom_item.text() and nom_filter not in nom_item.text().lower()):
                    should_show = False
            
            # Filtrer par statut
            if should_show and statut_filter != "Tous les statuts":
                statut_item = self.admins_table.item(row, 5)  # Statut
                if not statut_item or (statut_item.text() and statut_item.text() != statut_filter):
                    should_show = False
            
            # Afficher ou masquer la ligne
            self.admins_table.setRowHidden(row, not should_show)
    
    def apply_tab_style(self):
        """Applique le style aux onglets et aux tables"""
        self.tab_widget.setStyleSheet("""
            QTabWidget::pane {
                border: 2px solid #1A365D;
                border-radius: 10px;
                background: white;
            }
            QTabWidget::tab-bar {
                alignment: center;
            }
            QTabBar::tab {
                background: #E2E8F0;
                color: #1A365D;
                border: 1px solid #CBD5E0;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                padding: 8px 16px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #1A365D;
                color: white;
                border-bottom-color: #1A365D;
            }
            QTabBar::tab:hover:!selected {
                background: #CBD5E0;
            }
            QTableWidget#roundedTable {
                border: 2px solid #1A365D;
                border-radius: 10px;
                background-color: white;
                gridline-color: #CBD5E0;
                alternate-background-color: #EBF4FF;
            }
            QTableWidget#roundedTable::item {
                padding: 8px;
                border-bottom: 1px solid #E2E8F0;
            }
            QTableWidget#roundedTable::item:selected {
                background-color: #1A365D;
                color: white;
            }
            QHeaderView::section {
                background-color: #1A365D;
                color: white;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
        """)
        
        # Appliquer des couleurs alternées aux lignes
        for table in [self.eleves_table, self.personnel_table, self.enseignants_table, self.admins_table]:
            table.setAlternatingRowColors(True)
    
    def show_no_data_message(self, table, type_data):
        """Affiche un message lorsqu'il n'y a pas de données"""
        table.setRowCount(1)
        table.setColumnCount(1)
        table.setHorizontalHeaderLabels(["Information"])
        
        # Masquer les en-têtes verticaux
        table.verticalHeader().setVisible(False)
        
        # Créer un item avec le message
        message_item = QTableWidgetItem(f"Aucune donnée {type_data} enregistrée")
        message_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        message_item.setFlags(Qt.ItemFlag.ItemIsEnabled)  # Rendre l'item non éditable
        
        table.setItem(0, 0, message_item)
        
        # Ajuster la hauteur de la ligne et la largeur de la colonne
        table.setRowHeight(0, 200)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        
        # Centrer le texte
        table.setStyleSheet("""
            QTableWidget {
                gridline-color: transparent;
                background-color: #F7FAFC;
            }
            QTableWidget::item {
                border: none;
                font-size: 18px;
                color: #718096;
            }
        """)

    def sanction_user(self):
        """Bascule le statut_compte d'un utilisateur entre 'actif' et 'suspendu'."""
        # Déterminer l'onglet actif
        current_tab_index = self.tab_widget.currentIndex()
        current_tab_name = self.tab_widget.tabText(current_tab_index)
        
        # Sélectionner la table, la colonne Statut et le type d'utilisateur
        # Colonnes Statut : Élèves=9, Personnel/Enseignants=7, Admins=5
        user_type = None
        if current_tab_name == "Élèves":
            table_widget = self.eleves_table
            table_name = "eleves"
            col_statut = 9
        elif current_tab_name == "Personnel":
            table_widget = self.personnel_table
            table_name = "utilisateurs"
            user_type = "personnel"
            col_statut = 7
        elif current_tab_name == "Enseignants":
            table_widget = self.enseignants_table
            table_name = "utilisateurs"
            user_type = "enseignant"
            col_statut = 7
        elif current_tab_name == "Admins":
            table_widget = self.admins_table
            table_name = "admins"
            col_statut = 5
        else:
            return

        # Vérifier la sélection
        row = table_widget.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Sélection", "Sélectionnez un utilisateur à sanctionner.")
            return

        # Récupérer les données de la ligne (blindage AttributeError)
        item_nom = table_widget.item(row, 0)
        item_prenom = table_widget.item(row, 1)
        item_sexe = table_widget.item(row, 2)
        
        if not all([item_nom, item_prenom, item_sexe]):
            logger.error(f"Données de l'utilisateur incomplètes dans le tableau (Table: {table_name})")
            QMessageBox.critical(self, "Erreur Données", "Impossible de lire les données utilisateur. Le tableau est peut-être indisponible.")
            return

        nom = item_nom.text()
        prenom = item_prenom.text()
        sexe = item_sexe.text()
        
        # Récupérer le statut depuis la bonne colonne et inverser
        item_statut = table_widget.item(row, col_statut)
        current_status = item_statut.text() if item_statut else "actif"
        new_status = "suspendu" if current_status == "actif" else "actif"

        # Confirmation avant changement (boutons en français)
        action_label = "suspendre" if new_status == "suspendu" else "réactiver"
        boite_confirmation = QMessageBox(self)
        boite_confirmation.setWindowTitle("Confirmation")
        boite_confirmation.setText(f"Voulez-vous {action_label} le compte de {prenom} {nom} ?")
        boite_confirmation.setIcon(QMessageBox.Icon.Question)
        bouton_oui = boite_confirmation.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        bouton_non = boite_confirmation.addButton("Non", QMessageBox.ButtonRole.NoRole)
        boite_confirmation.setDefaultButton(bouton_non)
        boite_confirmation.exec()
        if boite_confirmation.clickedButton() != bouton_oui:
            return

        # Mettre à jour la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            if table_name == "utilisateurs":
                # Personnel / Enseignant : filtrer aussi par type_utilisateur
                cursor.execute("""
                    UPDATE utilisateurs 
                    SET statut_compte = ? 
                    WHERE nom = ? AND prenom = ? AND sexe = ? AND type_utilisateur = ? AND est_anonymise = 'Non'
                """, (new_status, nom, prenom, sexe, user_type))
            elif table_name == "eleves":
                cursor.execute("""
                    UPDATE eleves
                    SET statut_compte = ?
                    WHERE nom = ? AND prenom = ? AND sexe = ? AND est_anonymise = 'Non'
                """, (new_status, nom, prenom, sexe))
            else:  # admins
                cursor.execute("""
                    UPDATE admins 
                    SET statut_compte = ? 
                    WHERE nom = ? AND prenom = ? AND sexe = ? AND est_anonymise = 'Non'
                """, (new_status, nom, prenom, sexe))
            
            conn.commit()
            conn.close()

            # Mettre à jour l'interface
            try:
                self.load_table()
            except Exception as ex:
                import traceback
                logger.error(f"Erreur lors du rechargement de la table après sanction: {ex}")
                logger.debug(traceback.format_exc())
            
            logger.info(f"Statut {prenom} {nom} changé: '{current_status}' → '{new_status}'")
            QMessageBox.information(self, "Sanction", 
                f"Statut de {prenom} {nom} changé de '{current_status}' à '{new_status}'")

        except sqlite3.Error as e:
            logger.error(f"Erreur changement statut: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur base de données : {str(e)}")

    def chercher_info_utilisateur_selectionne(self):
        """Helper pour récupérer les infos de l'utilisateur sélectionné (DRY)"""
        # Déterminer l'onglet actif et le tableau correspondant
        current_tab_index = self.tab_widget.currentIndex()
        
        if current_tab_index == 0:
            table = self.eleves_table
            user_type = "eleve"
            table_name = "eleves"
        elif current_tab_index == 1:
            table = self.personnel_table
            user_type = "personnel"
            table_name = "utilisateurs"
        elif current_tab_index == 2:
            table = self.enseignants_table
            user_type = "enseignant"
            table_name = "utilisateurs"
        elif current_tab_index == 3:
            table = self.admins_table
            user_type = "admin"
            table_name = "admins"
        else:
            return None, None, None, None

        selected_row = table.currentRow()
        if selected_row == -1:
            return None, None, None, None

        # Récupérer nom/prénom (supposé col 0 et 1)
        nom = table.item(selected_row, 0).text()
        prenom = table.item(selected_row, 1).text()
        
        # Récupérer l'ID réel depuis la DB pour être sûr
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            id_user = None
            
            if table_name == "eleves":
                cursor.execute("SELECT id_eleve FROM eleves WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (nom, prenom))
                res = cursor.fetchone()
                if res: id_user = res[0]
            elif table_name == "utilisateurs":
                cursor.execute("SELECT id_utilisateur FROM utilisateurs WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (nom, prenom))
                res = cursor.fetchone()
                if res: id_user = res[0]
            elif table_name == "admins":
                cursor.execute("SELECT id_admin FROM admins WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (nom, prenom))
                res = cursor.fetchone()
                if res: id_user = res[0]
            
            conn.close()
            return user_type, table_name, id_user, (nom, prenom)
            
        except Exception as e:
            logger.error(f"Erreur recherche ID : {e}")
            return None, None, None, None

    def anonymiser_utilisateur(self):
        """Anonymise les données personnelles de l'utilisateur sélectionné (GDPR/Droit à l'oubli)"""
        user_type, table_name, id_user, noms = self.chercher_info_utilisateur_selectionne()
        
        if not id_user:
            QMessageBox.warning(self, "Sélection", "Veuillez sélectionner un utilisateur à anonymiser.")
            return
            
        nom_actuel, prenom_actuel = noms
        
        # 1. Avertissement solennel
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle("Droit à l'oubli - Irréversible")
        msg_box.setText(f"Vous allez anonymiser définitivement <b>{nom_actuel} {prenom_actuel}</b>.")
        msg_box.setInformativeText("Cette action effacera toutes les données personnelles (Nom, Prénom, Téléphones, Email, etc.).\n\nSeules les statistiques anonymes seront conservées.\n\nVoulez-vous continuer ?")
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        
        msg_box.exec()
        if msg_box.clickedButton() != btn_oui:
            return

        # 2. Vérification Mot de passe de sécurité
        pwd, ok = QInputDialog.getText(self, "Sécurité AppSec", "Confirmation requise : Mot de passe Bibliothécaire/Admin", QLineEdit.EchoMode.Password)
        if not ok or not pwd:
            return

        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Vérification sur la table bibliothecaires 
            # Correction AppSec : Vérification du hash et non du texte clair
            cursor.execute("SELECT mot_de_passe_hash FROM bibliothecaires WHERE nom = ? AND date_suppression IS NULL", (self.user,))
            result = cursor.fetchone()
            
            auth_valid = False
            if result and result[0]:
                stored_hash = result[0]
                if isinstance(stored_hash, str):
                    stored_hash = stored_hash.encode('utf-8')
                
                try:
                    auth_valid = bcrypt.checkpw(pwd.encode('utf-8'), stored_hash)
                except ValueError as e:
                    logger.error(f"Erreur vérification bcrypt: {e}")
                    auth_valid = False

            if not auth_valid:
                conn.close()
                QMessageBox.critical(self, "Erreur d'authentification", "Mot de passe incorrect ou droits insuffisants pour l'utilisateur courant.\nAction annulée.")
                return
            
            # 3. Exécution de l'anonymisation
            anonyme_str = f"ANONYME_{id_user}"
            email_anonyme = f"{anonyme_str}@deleted.local"
            
            if table_name == "eleves":
                cursor.execute("""
                    UPDATE eleves 
                    SET nom = ?, prenom = 'Anonyme', 
                        numero_telephone = '000000', numero_telephone_second = NULL,
                        nom_parent = 'Anonyme', prenom_parent = 'Anonyme', 
                        numero_telephone_parent = '000000', numero_telephone_parent_second = NULL,  statut_compte = 'inactif',
                        photo_profil = NULL, est_anonymise = 'Oui'
                    WHERE id_eleve = ?
                """, (anonyme_str, id_user))
                
                # Anonymiser la classe correspondante
                cursor.execute("""
                    UPDATE classes
                    SET nom_classe = 'Anonyme', numero_classe = '00'
                    WHERE id_utilisateur_second = ?
                """, (id_user,))
            
            elif table_name == "utilisateurs": 
                cursor.execute("""
                    UPDATE utilisateurs
                    SET nom = ?, prenom = 'Anonyme', 
                        numero_telephone = '000000', numero_telephone_second = NULL,
                        nom_proche_urgence = 'Anonyme', numero_telephone_proche = '000000', numero_telephone_proche_second = NULL,  statut_compte = 'inactif',
                        photo_profil = NULL, est_anonymise = 'Oui'
                    WHERE id_utilisateur = ?
                """, (anonyme_str, id_user))

                # Anonymiser le département correspondant
                cursor.execute("""
                    UPDATE departements
                    SET role_administrative = 'Anonyme'
                    WHERE id_personnel = ?
                """, (id_user,))
                
            elif table_name == "admins":
                cursor.execute("""
                    UPDATE admins
                    SET nom = ?, prenom = 'Anonyme', 
                        email = ?, email_second = NULL,
                        numero_telephone = '000000', numero_telephone_second = NULL,
                        num_cni = NULL, num_nni = NULL, statut_compte = 'inactif',
                        photo_profil = NULL, est_anonymise = 'Oui'
                    WHERE id_admin = ?
                """, (anonyme_str, email_anonyme, id_user))

            conn.commit()
            conn.close()
            
            logger.info(f"GDPR: Anonymisation complète réussie pour {nom_actuel} {prenom_actuel} (ID: {id_user})")
            QMessageBox.information(self, "Succès", "L'utilisateur a été entièrement anonymisé.")
            self.load_table() 
            
        except sqlite3.Error as e:
            logger.error(f"Erreur SQL Anonymisation: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur base de données: {e}")

    def exporter_dossier(self):
        """Exporte toutes les données de l'utilisateur (PDF ou Excel)"""
        user_type, table_name, id_user, noms = self.chercher_info_utilisateur_selectionne()
        
        if not id_user:
            QMessageBox.warning(self, "Sélection", "Veuillez sélectionner un utilisateur à exporter.")
            return

        nom, prenom = noms
        
        # Choix du format
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Format d'export")
        msg_box.setText("Choisissez le format du dossier :")
        btn_pdf = msg_box.addButton("PDF", QMessageBox.ButtonRole.ActionRole)
        btn_excel = msg_box.addButton("Excel", QMessageBox.ButtonRole.ActionRole)
        msg_box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        msg_box.exec()
        
        if msg_box.clickedButton() == btn_pdf:
            format_choisi = "pdf"
            ext = ".pdf"
            filter_str = "PDF Files (*.pdf)"
        elif msg_box.clickedButton() == btn_excel:
            format_choisi = "xlsx"
            ext = ".xlsx"
            filter_str = "Excel Files (*.xlsx)"
        else:
            return

        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Exporter Dossier Utilisateur", 
                f"Dossier_GDPR_{nom}_{prenom}_{date.today()}{ext}", 
                filter_str
            )
            
            if not file_path:
                return

            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # --- Récupération des données ---
            
            # 1. Infos perso
            if table_name == "eleves":
                cursor.execute("SELECT * FROM eleves WHERE id_eleve = ? AND est_anonymise = 'Non'", (id_user,))
                id_column_fk = "eleve_id"
            elif table_name == "utilisateurs":
                cursor.execute("SELECT * FROM utilisateurs WHERE id_utilisateur = ? AND est_anonymise = 'Non'", (id_user,))
                id_column_fk = "utilisateur_id"
            elif table_name == "admins":
                cursor.execute("SELECT * FROM admins WHERE id_admin = ? AND est_anonymise = 'Non'", (id_user,))
                id_column_fk = "admin_id"
            
            user_data = cursor.fetchone()
            user_columns = [desc[0] for desc in cursor.description] if user_data else []
            
            # 2. Emprunts (Join avec ressources)
            query_emprunts = f"""
                SELECT r.titre, r.auteur, e.date_emprunt, e.date_retour_prevue, e.statut
                FROM emprunts e
                LEFT JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.{id_column_fk} = ?
                ORDER BY e.date_emprunt DESC
            """
            cursor.execute(query_emprunts, (id_user,))
            emprunts_data = cursor.fetchall()
            emprunts_columns = ["Titre", "Auteur", "Date Emprunt", "Retour Prévu", "Statut"]

            # 3. Reservations
            query_reservs = f"""
                SELECT r.titre, res.date_reservation, res.statut
                FROM reservations res
                LEFT JOIN ressources r ON res.ressource_id = r.id_ressource
                WHERE res.{id_column_fk} = ?
                ORDER BY res.date_reservation DESC
            """
            cursor.execute(query_reservs, (id_user,))
            reservations_data = cursor.fetchall()
            reservations_columns = ["Titre", "Date Réservation", "Statut"]

            # 4. Amendes
            # Table amendes a une colonne 'ressource' (int) qui est la FK vers id_ressource
            query_amendes = f"""
                SELECT r.titre, a.montant, a.motif, a.date_emission, a.statut
                FROM amendes a
                LEFT JOIN ressources r ON a.ressource = r.id_ressource
                WHERE a.{id_column_fk} = ?
                ORDER BY a.date_emission DESC
            """
            cursor.execute(query_amendes, (id_user,))
            amendes_data = cursor.fetchall()
            amendes_columns = ["Livre Concerné", "Montant", "Motif", "Date Emission", "Statut"]
            
            conn.close()

            # --- Génération du Fichier ---
            
            if format_choisi == "pdf":
                self._generate_pdf_export(file_path, nom, prenom, user_type, id_user, 
                                          user_columns, user_data, 
                                          emprunts_columns, emprunts_data,
                                          reservations_columns, reservations_data,
                                          amendes_columns, amendes_data)
            else:
                self._generate_excel_export(file_path, nom, prenom, user_type, id_user,
                                            user_columns, user_data,
                                            emprunts_columns, emprunts_data,
                                            reservations_columns, reservations_data,
                                            amendes_columns, amendes_data)

            QMessageBox.information(self, "Export Réussi", f"Dossier exporté avec succès:\n{file_path}")

        except Exception as e:
            logger.error(f"Erreur Export: {e}")
            QMessageBox.critical(self, "Erreur", f"Echec de l'export: {e}")

    def _generate_pdf_export(self, path, nom, prenom, user_type, id_user, 
                             u_cols, u_data, e_cols, e_data, r_cols, r_data, a_cols, a_data):
        
        # 1. Définition des couleurs et du style selon le type utilisateur
        type_nettoye = user_type.lower()
        if "eleve" in type_nettoye or "élève" in type_nettoye:
            couleur_principale = colors.HexColor("#27ae60") # Vert Émeraude
            couleur_accent = colors.HexColor("#e8f8f5")
        elif "admin" in type_nettoye:
            couleur_principale = colors.HexColor("#c0392b") # Rouge Brique
            couleur_accent = colors.HexColor("#f9ebea")
        else: # Enseignant / Personnel
            couleur_principale = colors.HexColor("#d35400") # Orange
            couleur_accent = colors.HexColor("#fef5e7")

        # Configuration du document
        document = SimpleDocTemplate(path, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=60, bottomMargin=40)
        elements = []
        feuille_style = getSampleStyleSheet()
        
        # Styles personnalisés
        style_titre = ParagraphStyle(
            'TitrePerso', 
            parent=feuille_style['Heading1'], 
            fontSize=22, 
            textColor=couleur_principale, 
            spaceAfter=10, 
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        style_sous_titre = ParagraphStyle(
            'SousTitrePerso', 
            parent=feuille_style['Normal'], 
            fontSize=11, 
            textColor=colors.grey, 
            spaceAfter=30, 
            alignment=TA_CENTER
        )
        style_h2 = ParagraphStyle(
            'H2Perso', 
            parent=feuille_style['Heading2'], 
            fontSize=14, 
            textColor=couleur_principale, 
            spaceBefore=20, 
            spaceAfter=15,
            borderPadding=5,
            borderColor=couleur_principale,
            borderWidth=0,
            borderBottomWidth=1,
            fontName='Helvetica-Bold'
        )
        style_normal = feuille_style["Normal"]
        
        # En-tête & Pied de page (Callback)
        def en_tete_pied_page(canvas, doc):
            canvas.saveState()
            
            # Bandeau Supérieur Coloré
            canvas.setFillColor(couleur_principale)
            canvas.rect(0, A4[1]-40, A4[0], 40, fill=1, stroke=0)
            
            # Titre dans le bandeau
            canvas.setFillColor(colors.white)
            canvas.setFont("Helvetica-Bold", 14)
            canvas.drawString(40, A4[1]-28, "BOOKFLOW MANAGER")
            
            # Date à droite
            canvas.setFont("Helvetica", 10)
            canvas.drawRightString(A4[0]-40, A4[1]-28, f"Exporté le {datetime.now().strftime('%d/%m/%Y')}")
            
            # Pied de page
            canvas.setStrokeColor(colors.lightgrey)
            canvas.line(40, 40, A4[0]-40, 40)
            
            canvas.setFillColor(colors.grey)
            canvas.setFont("Helvetica", 8)
            canvas.drawString(40, 25, f"Dossier confidentiel - {nom.upper()} {prenom}")
            canvas.drawRightString(A4[0]-40, 25, f"Page {doc.page}")
            
            canvas.restoreState()

        # --- Construction du contenu ---

        # 1. En-tête du document
        elements.append(Spacer(1, 10))
        elements.append(Paragraph(f"Dossier Personnel", style_sous_titre))
        elements.append(Paragraph(f"{nom.upper()} {prenom.title()}", style_titre))
        
        # Barre d'infos
        texte_info = f"<b>ID:</b> {id_user} &nbsp; | &nbsp; <b>Statut:</b> {user_type.capitalize()} &nbsp;"
        elements.append(Paragraph(texte_info, ParagraphStyle('InfoBar', parent=style_sous_titre, textColor=colors.black)))
        
        elements.append(Spacer(1, 10))

        # 2. Informations Personnelles
        elements.append(Paragraph("1. Informations Personnelles", style_h2))
        if u_data:
            donnees_info = []
            for col, val in zip(u_cols, u_data):
                if val and str(val).strip():
                    p_cle = Paragraph(f"<b>{col}</b>", ParagraphStyle('Cle', fontSize=10, textColor=colors.darkgrey))
                    p_valeur = Paragraph(str(val), ParagraphStyle('Valeur', fontSize=10))
                    donnees_info.append([p_cle, p_valeur])
            
            if donnees_info:
                t_info = Table(donnees_info, colWidths=[180, 335])
                t_info.setStyle(TableStyle([
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.lightgrey),
                    ('BACKGROUND', (0,0), (0,-1), colors.whitesmoke),
                    ('PADDING', (0,0), (-1,-1), 10),
                ]))
                elements.append(t_info)
        
        elements.append(Spacer(1, 10))

        # Helper pour tableaux
        def ajouter_tableau_section(titre, colonnes, donnees, msg_vide):
            elements.append(Paragraph(titre, style_h2))
            
            if not donnees:
                elements.append(Paragraph(f"<i>{msg_vide}</i>", ParagraphStyle('Vide', parent=style_normal, textColor=colors.grey, leftIndent=10)))
                return

            ligne_en_tete = [Paragraph(f"<b>{col}</b>", ParagraphStyle('EnTete', textColor=colors.white, fontSize=9, alignment=TA_CENTER)) for col in colonnes]
            donnees_tableau = [ligne_en_tete]
            
            for ranges in donnees:
                ligne_convertie = [Paragraph(str(item), ParagraphStyle('Cellule', fontSize=9, leading=11)) for item in ranges]
                donnees_tableau.append(ligne_convertie)

            largeur_colonne = 515 / len(colonnes)
            
            t = Table(donnees_tableau, colWidths=[largeur_colonne]*len(colonnes), repeatRows=1)
            t.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), couleur_principale),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [couleur_accent, colors.white]),
                ('PADDING', (0,0), (-1,-1), 6),
            ]))
            elements.append(t)
            elements.append(Spacer(1, 15))

        # 3. Emprunts
        ajouter_tableau_section("2. Historique des Emprunts", e_cols, e_data, "Aucun emprunt enregistré dans l'historique.")
        
        # 4. Réservations
        cols_reservations = ["Titre", "Date", "Statut"] 
        ajouter_tableau_section("3. Réservations en cours", cols_reservations, r_data, "Aucune réservation active.")

        # 5. Amendes
        ajouter_tableau_section("4. Amendes & Sanctions", a_cols, a_data, "Aucune amende ou sanction enregistrée.")

        # Génération
        try:
            document.build(elements, onFirstPage=en_tete_pied_page, onLaterPages=en_tete_pied_page)
        except Exception as e:
            logger.error(f"Erreur build PDF: {e}")
            raise e

    def _generate_excel_export(self, path, nom, prenom, user_type, id_user, 
                             u_cols, u_data, e_cols, e_data, r_cols, r_data, a_cols, a_data):
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill
        except ImportError:
            QMessageBox.critical(self, "Erreur", "Le module openpyxl n'est pas installé.")
            return

        wb = openpyxl.Workbook()
        
        # Feuille 1: Infos
        ws1 = wb.active
        ws1.title = "Informations"
        ws1.append(["DOSSIER PERSONNEL", f"{nom} {prenom}"])
        ws1.append(["ID", id_user])
        ws1.append(["Type", user_type])
        ws1.append(["Date Génération", datetime.now().strftime('%Y-%m-%d %H:%M')])
        ws1.append([])
        
        if u_data:
            for col, val in zip(u_cols, u_data):
                ws1.append([col, val])
        
        # Feuille 2: Emprunts
        ws2 = wb.create_sheet("Emprunts")
        ws2.append(e_cols)
        for row in e_data:
            ws2.append(row)
            
        # Feuille 3: Réservations
        ws3 = wb.create_sheet("Réservations")
        ws3.append(r_cols)
        for row in r_data:
            ws3.append(row)
            
        # Feuille 4: Amendes
        ws4 = wb.create_sheet("Amendes")
        ws4.append(a_cols)
        for row in a_data:
            ws4.append(row)
            
        # Style headers
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="336699", end_color="336699", fill_type="solid")
        
        for ws in [ws2, ws3, ws4]:
            for cell in ws[1]:
                cell.font = header_font
                cell.fill = header_fill
        
        wb.save(path)

    def afficher_qr_utilisateur_selectionne(self):
        """Affiche le QR code d'un utilisateur sélectionné dans n'importe quel tableau"""
        try:
            # Déterminer l'onglet actif et le tableau correspondant
            current_tab_index = self.tab_widget.currentIndex()
            current_tab_name = self.tab_widget.tabText(current_tab_index)
            
            if current_tab_index == 0:
                table = self.eleves_table
                user_type = "eleve"
            elif current_tab_index == 1:
                table = self.personnel_table
                user_type = "personnel"
            elif current_tab_index == 2:
                table = self.enseignants_table
                user_type = "enseignant"  # Les enseignants sont aussi du personnel
            elif current_tab_index == 3:
                table = self.admins_table
                user_type = "admin"
            else:
                QMessageBox.warning(self, "Erreur", "Aucun onglet valide sélectionné")
                return
            
            # Vérifier qu'une ligne est sélectionnée
            selected_row = table.currentRow()
            if selected_row == -1:
                QMessageBox.warning(self, "Erreur", "Veuillez sélectionner un utilisateur")
                return
            
            # Récupérer l'ID de l'utilisateur (supposé être dans la colonne 0 cachée)
            user_nom = table.item(selected_row, 0).text().lower()
            user_prenom = table.item(selected_row, 1).text().lower()
            
            # Récupérer les données complètes depuis la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            if user_type == "eleve":
                cursor.execute("""
                    SELECT e.*, c.nom_classe, c.numero_classe
                    FROM eleves e 
                    LEFT JOIN classes c ON e.id_eleve = c.id_utilisateur_second
                    WHERE e.nom = ? AND e.prenom = ? AND e.est_anonymise = 'Non'
                """, (user_nom, user_prenom))
                user_data = cursor.fetchone()
                columns = [description[0] for description in cursor.description]
                data_dict = dict(zip(columns, user_data))
                
                # Préparer les données pour le JSON
                json_data = {
                    "type": "eleve",
                    "id": data_dict.get('id_eleve', ''),
                    "nom": data_dict.get('nom', ''),
                    "prenom": data_dict.get('prenom', ''),
                    "sexe": data_dict.get('sexe', ''),
                    "telephone": data_dict.get('numero_telephone', ''),
                    "telephone_secondaire": data_dict.get('numero_telephone_second', ''),
                    "nom_parent": data_dict.get('nom_parent', ''),
                    "prenom_parent": data_dict.get('prenom_parent', ''),
                    "telephone_parent": data_dict.get('numero_telephone_parent', ''),
                    "telephone_parent_secondaire": data_dict.get('numero_telephone_parent_second', ''),
                    "classe": data_dict.get('nom_classe', ''),
                    "numero_classe": data_dict.get('numero_classe', ''),
                    "date_inscription": data_dict.get('date_inscription', ''),
                    "date_expiration": data_dict.get('date_expiration', ''),
                    "statut": data_dict.get('statut_compte', ''),
                    "inscrit_sur": data_dict.get('inscrit_sur', ''),
                    "traite_par": data_dict.get('traitee_par', ''),
                    "qr_code": data_dict.get('qr_code', ''),
                    "date_generation": datetime.now().isoformat()
                }
                
            elif user_type in ["enseignant", "personnel"]:
                cursor.execute("""
                    SELECT u.*, d.role_administrative 
                    FROM utilisateurs u 
                    LEFT JOIN departements d ON d.id_personnel = u.id_utilisateur 
                    WHERE u.nom = ? AND u.prenom = ? AND u.est_anonymise = 'Non'
                """, (user_nom, user_prenom))
                user_data = cursor.fetchone()
                columns = [description[0] for description in cursor.description]
                data_dict = dict(zip(columns, user_data))
                
                json_data = {
                    "type": data_dict.get('type_utilisateur', 'personnel'),
                    "id": data_dict.get('id_utilisateur', ''),
                    "nom": data_dict.get('nom', ''),
                    "prenom": data_dict.get('prenom', ''),
                    "sexe": data_dict.get('sexe', ''),
                    "telephone": data_dict.get('numero_telephone', ''),
                    "telephone_secondaire": data_dict.get('numero_telephone_second', ''),
                    "nom_proche": data_dict.get('nom_proche_urgence', ''),
                    "telephone_proche": data_dict.get('numero_telephone_proche', ''),
                    "telephone_proche_secondaire": data_dict.get('numero_telephone_proche_second', ''),
                    "role_administrative": data_dict.get('role_administrative', ''),
                    "date_inscription": data_dict.get('date_inscription', ''),
                    "date_expiration": data_dict.get('date_expiration', ''),
                    "statut": data_dict.get('statut_compte', ''),
                    "inscrit_sur": data_dict.get('inscrit_sur', ''),
                    "traite_par": data_dict.get('traitee_par', ''),
                    "qr_code": data_dict.get('qr_code', ''),
                    "date_generation": datetime.now().isoformat()
                }
                
            else:  # admin
                cursor.execute("SELECT * FROM admins WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (user_nom, user_prenom))
                user_data = cursor.fetchone()
                columns = [description[0] for description in cursor.description]
                data_dict = dict(zip(columns, user_data))
                
                json_data = {
                    "type": "admin",
                    "id": data_dict.get('id_admin', ''),
                    "nom": data_dict.get('nom', ''),
                    "prenom": data_dict.get('prenom', ''),
                    "sexe": data_dict.get('sexe', ''),
                    "email": data_dict.get('email', ''),
                    "email_secondaire": data_dict.get('email_second', ''),
                    "telephone": data_dict.get('numero_telephone', ''),
                    "telephone_secondaire": data_dict.get('numero_telephone_second', ''),
                    "cni": data_dict.get('num_cni', ''),
                    "nni": data_dict.get('num_nni', ''),
                    "date_inscription": data_dict.get('date_inscription', ''),
                    "date_expiration": data_dict.get('date_expiration', ''),
                    "statut": data_dict.get('statut_compte', ''),
                    "inscrit_sur": data_dict.get('inscrit_sur', ''),
                    "traite_par": data_dict.get('traitee_par', ''),
                    "qr_code": data_dict.get('qr_code', ''),
                    "date_generation": datetime.now().isoformat()
                }
            
            conn.close()
            
            # Générer le QR code
            qr_code_file = self.generer_qr_code_from_json(json_data)
            
            # Afficher le dialogue avec le QR code
            self.afficher_dialogue_qr_code(json_data, qr_code_file, user_type)
            
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération du QR code : {str(e)}")

    def generer_qr_code_from_json(self, json_data):
        """Génère un QR code à partir des données JSON"""
        try:
            import qrcode
            from io import BytesIO
            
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

    def afficher_dialogue_qr_code(self, json_data, qr_code_path, user_type):
        """Affiche un dialogue avec le QR code et les informations de l'utilisateur"""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"QR Code - {user_type.capitalize()}")
        dialog.setMinimumSize(550, 750)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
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
            QLabel {
                color: #2D3748;
            }
            QPushButton {
                border-radius: 8px;
                font-weight: bold;
                min-height: 40px;
                font-size: 13px;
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
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2C5282, stop:1 #1A365D);
                border-bottom: 3px solid #1A365D;
            }
        """)
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        titre = QLabel("QR Code pour Smartphone")
        titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titre.setStyleSheet("font-size: 20px; font-weight: bold; color: white; letter-spacing: 1px;")
        header_layout.addWidget(titre)
        
        sous_titre = QLabel(f"Connexion {user_type.capitalize()}")
        sous_titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sous_titre.setStyleSheet("font-size: 12px; color: #BEE3F8;")
        header_layout.addWidget(sous_titre)
        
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
        
        # === Section Informations utilisateur ===
        info_group = QGroupBox("Informations de l'utilisateur")
        info_layout = QGridLayout(info_group)
        info_layout.setSpacing(10)
        info_layout.setContentsMargins(15, 20, 15, 15)
        
        # Icône utilisateur
        icon_label = QLabel()
        icon_label.setFixedSize(60, 60)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet("""
            background-color: #EBF8FF;
            border-radius: 30px;
            font-size: 28px;
        """)
        icon_label.setText("👤")
        info_layout.addWidget(icon_label, 0, 0, 3, 1)
        
        # Infos détaillées
        nom_label = QLabel(f"<b>Nom:</b> {json_data.get('nom', 'N/A').upper()} {json_data.get('prenom', 'N/A').capitalize()}")
        nom_label.setStyleSheet("font-size: 14px;")
        info_layout.addWidget(nom_label, 0, 1)
        
        type_label = QLabel(f"<b>Type:</b> {json_data.get('type', 'N/A').capitalize()}")
        type_label.setStyleSheet("font-size: 13px;")
        info_layout.addWidget(type_label, 1, 1)
        
        statut = json_data.get('statut', 'N/A')
        statut_color = "#38A169" if statut == 'actif' else "#E53E3E"
        statut_label = QLabel(f"<b>Statut:</b> <span style='color: {statut_color}; font-weight: bold;'>{statut.upper()}</span>")
        statut_label.setStyleSheet("font-size: 13px;")
        info_layout.addWidget(statut_label, 2, 1)
        
        content_layout.addWidget(info_group)
        
        # === Section QR Code ===
        qr_group = QGroupBox("Code QR à scanner")
        qr_layout = QVBoxLayout(qr_group)
        qr_layout.setSpacing(10)
        qr_layout.setContentsMargins(15, 20, 15, 15)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        if qr_code_path and os.path.exists(qr_code_path):
            # Cadre pour le QR Code
            qr_frame = QFrame()
            qr_frame.setStyleSheet("""
                QFrame {
                    background-color: white;
                    border: 3px solid #2C5282;
                    border-radius: 15px;
                    padding: 10px;
                }
            """)
            qr_frame.setFixedSize(420, 420)
            qr_frame_layout = QVBoxLayout(qr_frame)
            qr_frame_layout.setContentsMargins(0, 0, 0, 0)
            
            qr_label = QLabel()
            pixmap = QPixmap(qr_code_path)
            qr_label.setPixmap(pixmap.scaled(400, 400, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_frame_layout.addWidget(qr_label)
            
            qr_layout.addWidget(qr_frame, alignment=Qt.AlignmentFlag.AlignCenter)
            
            instruction = QLabel("📱 Scannez ce code avec l'application BookFlow")
            instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
            instruction.setStyleSheet("color: #4A5568; font-style: italic; font-size: 12px; margin-top: 10px;")
            qr_layout.addWidget(instruction)
        else:
            error_frame = QFrame()
            error_frame.setStyleSheet("background-color: #FED7D7; border-radius: 10px; padding: 20px;")
            error_layout = QVBoxLayout(error_frame)
            
            error_label = QLabel("❌ Impossible de générer le QR code")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            error_label.setStyleSheet("color: #C53030; font-weight: bold; font-size: 14px;")
            error_layout.addWidget(error_label)
            
            qr_layout.addWidget(error_frame)
        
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
        
        btn_json = QPushButton("📊 Voir JSON")
        btn_json.setStyleSheet("""
            QPushButton {
                background-color: #4299E1;
                color: white;
            }
            QPushButton:hover {
                background-color: #3182CE;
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
        

        
        def voir_json():
            """Affiche les données JSON complètes"""
            json_dialog = QDialog(dialog)
            json_dialog.setWindowTitle("Données JSON")
            json_dialog.setMinimumSize(600, 500)
            json_dialog.setStyleSheet("background-color: #1A202C;")
            
            layout_json = QVBoxLayout(json_dialog)
            layout_json.setContentsMargins(15, 15, 15, 15)
            
            text_edit = QTextEdit()
            text_edit.setPlainText(json.dumps(json_data, indent=2, ensure_ascii=False))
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
        
        def on_close(event):
            # Vérifier si l'utilisateur est inscrit sur 'carte physique'
            inscrit_sur = json_data.get('inscrit_sur')
            if inscrit_sur == 'carte physique':
                msg_box = QMessageBox(dialog)
                msg_box.setWindowTitle("Confirmation")
                msg_box.setText("Les données de l'utilisateur ont-elles été scannées ?")
                msg_box.setIcon(QMessageBox.Question)
                
                # Boutons personnalisés en français
                btn_oui = msg_box.addButton("Oui", QMessageBox.YesRole)
                btn_non = msg_box.addButton("Non", QMessageBox.NoRole)
                msg_box.setDefaultButton(btn_non)
                
                msg_box.exec()
                
                if msg_box.clickedButton() == btn_oui:
                    # Demander le support (Android/iOS)
                    items = ["Android", "iOS"]
                    item, ok = QInputDialog.getItem(dialog, "Support mobile", "Sur quel support l'utilisateur s'est-il connecté ?", items, 0, False)
                    
                    if ok and item:
                        new_status = item.lower()
                        # Mettre à jour la base de données
                        try:
                            # Déterminer la table et l'ID column
                            if user_type == "eleve":
                                table = "eleves"
                                id_col = "id_eleve"
                            elif user_type == "admin":
                                table = "admins"
                                id_col = "id_admin"
                            else:
                                table = "utilisateurs"
                                id_col = "id_utilisateur"
                                
                            conn = sqlite3.connect(DB_PATH)
                            cursor = conn.cursor()
                            
                            u_id = json_data.get('id')
                            cursor.execute(f"UPDATE {table} SET inscrit_sur = ? WHERE {id_col} = ?", (new_status, u_id))
                            conn.commit()
                            conn.close()
                            
                            QMessageBox.information(dialog, "Succès", f"Statut de connexion mis à jour : {item}")
                            logger.info(f"Statut mis à jour pour user {u_id}: carte physique -> {new_status}")
                            
                        except Exception as e:
                            logger.error(f"Erreur MAJ inscrit_sur: {e}")
                            QMessageBox.warning(dialog, "Erreur", f"Impossible de mettre à jour le statut: {e}")

            event.accept()

        dialog.closeEvent = on_close
        
        btn_json.clicked.connect(voir_json)
        btn_fermer.clicked.connect(dialog.close)
        
        dialog.exec()

    def get_user_sync_data(self, user_type, nom, prenom):
        """Récupère les emprunts, réservations et amendes d'un utilisateur"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer l'ID de l'utilisateur
            if user_type == "eleve":
                cursor.execute("SELECT id_eleve FROM eleves WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (nom.lower(), prenom.lower()))
                result = cursor.fetchone()
                user_id = result[0] if result else None
                user_id_col = "id_eleve"
            elif user_type in ["enseignant", "personnel"]:
                cursor.execute("SELECT id_utilisateur FROM utilisateurs WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (nom.lower(), prenom.lower()))
                result = cursor.fetchone()
                user_id = result[0] if result else None
                user_id_col = "id_utilisateur"
            else:  # admin
                cursor.execute("SELECT id_admin FROM admins WHERE nom = ? AND prenom = ? AND est_anonymise = 'Non'", (nom.lower(), prenom.lower()))
                result = cursor.fetchone()
                user_id = result[0] if result else None
                user_id_col = "id_admin"
            
            if not user_id:
                conn.close()
                return {"emprunts": [], "reservations": [], "amendes": []}
            
            # Récupérer les emprunts
            emprunts = []
            try:
                cursor.execute("""
                    SELECT e.id_emprunt, e.date_emprunt, e.date_retour_prevue, e.date_retour_effective, 
                           e.statut, e.note, r.titre, r.auteur
                    FROM emprunts e
                    LEFT JOIN ressources r ON e.id_ressource = r.id_ressource
                    WHERE e.{} = ?
                    ORDER BY e.date_emprunt DESC
                """.format(user_id_col), (user_id,))
                
                for row in cursor.fetchall():
                    emprunts.append({
                        "id": row[0],
                        "date_emprunt": row[1] or "",
                        "date_retour_prevue": row[2] or "",
                        "date_retour_effective": row[3] or "",
                        "statut": row[4] or "en_cours",
                        "note": row[5] or "",
                        "titre": row[6] or "Titre inconnu",
                        "auteur": row[7] or "Auteur inconnu"
                    })
            except sqlite3.Error as e:
                logger.warning(f"Erreur récupération emprunts: {e}")
            
            # Récupérer les réservations
            reservations = []
            try:
                cursor.execute("""
                    SELECT res.id_reservation, res.date_reservation, res.date_expiration, 
                           res.statut, res.note, r.titre, r.auteur
                    FROM reservations res
                    LEFT JOIN ressources r ON res.id_ressource = r.id_ressource
                    WHERE res.{} = ?
                    ORDER BY res.date_reservation DESC
                """.format(user_id_col), (user_id,))
                
                for row in cursor.fetchall():
                    reservations.append({
                        "id": row[0],
                        "date_reservation": row[1] or "",
                        "date_expiration": row[2] or "",
                        "statut": row[3] or "en_attente",
                        "note": row[4] or "",
                        "titre": row[5] or "Titre inconnu",
                        "auteur": row[6] or "Auteur inconnu"
                    })
            except sqlite3.Error as e:
                logger.warning(f"Erreur récupération réservations: {e}")
            
            # Récupérer les amendes
            amendes = []
            try:
                cursor.execute("""
                    SELECT id_amende, montant, motif, date_creation, statut, date_paiement
                    FROM amendes
                    WHERE {} = ?
                    ORDER BY date_creation DESC
                """.format(user_id_col), (user_id,))
                
                for row in cursor.fetchall():
                    amendes.append({
                        "id": row[0],
                        "montant": row[1] or 0,
                        "motif": row[2] or "Motif non spécifié",
                        "date_creation": row[3] or "",
                        "statut": row[4] or "impayee",
                        "date_paiement": row[5] or ""
                    })
            except sqlite3.Error as e:
                logger.warning(f"Erreur récupération amendes: {e}")
            
            conn.close()
            
            sync_data = {
                "user_id": user_id,
                "type": user_type,
                "nom": nom,
                "prenom": prenom,
                "emprunts": emprunts,
                "reservations": reservations,
                "amendes": amendes,
                "date_generation": datetime.now().isoformat()
            }
            
            logger.info(f"Données sync récupérées: {len(emprunts)} emprunts, {len(reservations)} réservations, {len(amendes)} amendes")
            return sync_data
            
        except Exception as e:
            logger.error(f"Erreur get_user_sync_data: {e}")
            return {"emprunts": [], "reservations": [], "amendes": []}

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
                    "traite_par": self.user,
                    "qr_code": data["qr_code"],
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
                    "traite_par": self.user,
                    "qr_code": data["qr_code"],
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
                    "traite_par": self.user,
                    "qr_code": data["qr_code"],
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
        dialog.setMinimumSize(500, 600)
        
        layout = QVBoxLayout()
        
        # Titre
        titre = QLabel("REINSCRIPTION EFFECTUÉE AVEC SUCCÈS")
        titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titre.setStyleSheet("font-size: 16px; font-weight: bold; color: green; margin: 10px;")
        layout.addWidget(titre)
        
        # Informations résumées
        info_label = QLabel(
            f"Type: {type_utilisateur.capitalize()}\n"
            f"Nom: {data['nom']} {data['prenom']}\n"
            f"ID: {user_id}\n"
            f"Date: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
        )
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info_label)
        
        # QR Code
        if qr_code_path and os.path.exists(qr_code_path):
            qr_label = QLabel()
            pixmap = QPixmap(qr_code_path)
            qr_label.setPixmap(pixmap.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio))
            qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(qr_label)
            
            qr_info = QLabel("QR Code contenant les données d'inscription")
            qr_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(qr_info)
        else:
            qr_error = QLabel("QR Code non généré")
            qr_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qr_error.setStyleSheet("color: red;")
            layout.addWidget(qr_error)
        
        # Boutons
        btn_layout = QVBoxLayout()
        
        # Bouton pour télécharger la fiche
        btn_fiche = QPushButton("📄 Télécharger la fiche de reinscription")
        btn_fiche.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; padding: 12px; font-size: 14px; font-weight: bold; }")
        
        # Bouton pour voir le JSON
        btn_json = QPushButton("🔍 Voir les données JSON")
        btn_json.setStyleSheet("QPushButton { background-color: #2196F3; color: white; padding: 10px; font-size: 12px; }")
        
        # Bouton fermer
        btn_fermer = QPushButton("Fermer")
        btn_fermer.setStyleSheet("QPushButton { background-color: #f44336; color: white; padding: 10px; }")
        
        btn_layout.addWidget(btn_fiche)
        btn_layout.addWidget(btn_json)
        btn_layout.addWidget(btn_fermer)
        layout.addLayout(btn_layout)
        
        dialog.setLayout(layout)
        
        # Dans la fonction telecharger_fiche de afficher_dialogue_fiche_inscription :
        def telecharger_fiche():
            try:
                if type_utilisateur == "eleve":
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog, "Enregistrer la fiche de reinscription", 
                        f"fiche_inscription_eleve_{data['nom']}_{data['prenom']}.docx", 
                        "Word Documents (*.docx)"
                    )
                    if file_path:
                        self.fiche_d_inscription_eleve(user_id, file_path)
                elif type_utilisateur == "personnel":
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog, "Enregistrer la fiche de reinscription", 
                        f"fiche_inscription_{data['type']}_{data['nom']}_{data['prenom']}.docx", 
                        "Word Documents (*.docx)"
                    )
                    if file_path:
                        self.fiche_d_inscription_personnel(user_id, file_path)
                else:  # admin
                    file_path, _ = QFileDialog.getSaveFileName(
                        dialog, "Enregistrer la fiche de reinscription", 
                        f"fiche_inscription_admin_{data['nom']}_{data['prenom']}.docx", 
                        "Word Documents (*.docx)"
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
                    
                    layout_json = QVBoxLayout()
                    text_edit = QTextEdit()
                    text_edit.setPlainText(json_content)
                    text_edit.setReadOnly(True)
                    layout_json.addWidget(text_edit)
                    
                    btn_fermer_json = QPushButton("Fermer")
                    btn_fermer_json.clicked.connect(json_dialog.accept)
                    layout_json.addWidget(btn_fermer_json)
                    
                    json_dialog.setLayout(layout_json)
                    json_dialog.exec()
            except Exception as e:
                QMessageBox.warning(dialog, "Erreur", f"Impossible d'afficher le JSON: {str(e)}")
        
        def fermer():
            dialog.accept()
        
        btn_fiche.clicked.connect(telecharger_fiche)
        btn_json.clicked.connect(voir_json)
        btn_fermer.clicked.connect(fermer)
        
        return dialog.exec()

    # === FONCTION GÉNÉRATION PDF ARTISTIQUE ===
    def generate_professional_fiche_pdf(self, user_data, user_type, file_path):
        """
        Génère une fiche d'inscription professionnelle et artistique au format PDF.
        Inspiré du design 'Facture Amende' avec header coloré et blocs arrondis.
        Même logique que Utilisateur_dialog.py.
        """
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.colors import HexColor
            from reportlab.pdfgen import canvas
            from reportlab.lib import colors
            from reportlab.lib.utils import ImageReader
            import textwrap
            import qrcode
            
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
            draw_header("FICHE DE REINSCRIPTION", f"Profil : {type_label}")
            
            y_pos = height - 180
            
            # --- BLOC : IDENTITÉ (Gauche) ---
            # Hauteur adaptée selon le type (plus d'infos pour eleve)
            box_height = 220 if user_type == 'eleve' else (220 if user_type == 'admin' else 190)
            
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
                current_x = x_left if i < 3 else x_right
                current_y = iy if i < 3 else iy + ((i-3)*20)
                if i == 3: current_y = iy
                elif i > 3: current_y = iy - ((i-3)*20)
                else: current_y = iy - (i*20)

                c.setFillColor(text_muted)
                c.setFont("Times-Roman", 10)
                c.drawString(current_x, current_y, f"{label}:")
                
                c.setFillColor(text_dark)
                c.setFont("Times-Bold", 11)
                c.drawString(current_x + 90, current_y, str(val))

            # --- SECTION QR CODE (Bas de page) ---
            y_qr = 180 
            
            c.setStrokeColor(text_muted)
            c.setLineWidth(1)
            c.setDash(4, 4) # Ligne pointillée
            c.line(0, y_qr + 60, width, y_qr + 60)
            c.setDash([], 0) # Reset dash
            
            c.setFillColor(text_dark)
            c.setFont("Times-Roman", 8)
            c.drawCentredString(width/2, y_qr + 65, "✂ -- Découper ici pour la carte provisoire -- ✂")
            
            # Contenu Carte SANS CADRE
            # QR Code Image AGRANDI + DESCENDU
            qr_y_offset = -20
            qr_img_y = y_qr - 80 + qr_y_offset
            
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
            
            # Texte Carte Décalé
            text_y_base = y_qr + qr_y_offset
            
            c.setFillColor(primary_color)
            c.setFont("Times-Bold", 20)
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
            c.setFillColor(light_bg)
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
                    ry -= 15
                ry -= 8
            
            c.setFont("Times-Italic", 10)
            c.drawCentredString(width/2, ry - 20, "En signant ce document, je déclare accepter ce règlement sans réserve.")

            # --- BLOC : SIGNATURES (Remonté) ---
            y_sig = 400 
            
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
            
            QMessageBox.information(self, "Succès", f"Fiche PDF générée :\n{file_path}\n(Design Artistique)")
            
            # Ouvrir le fichier
            if os.name == 'nt' and os.path.exists(file_path):
                try:
                    os.startfile(file_path)
                except:
                    pass

        except Exception as e:
            logger.error(f"Erreur PDF Artistique: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Erreur", f"Erreur génération PDF : {str(e)}")

    def fiche_d_inscription_eleve(self, eleve_id, file_path):
        """Génère la fiche d'inscription pour un élève (Format PDF Artistique)"""
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row # Important pour dict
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
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération de la fiche : {str(e)}")

    def fiche_d_inscription_personnel(self, personnel_id, file_path):
        """Génère la fiche d'inscription pour un membre du personnel (Format PDF Artistique)"""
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
                user_type = row['type_utilisateur']
                self.generate_professional_fiche_pdf(dict(row), user_type, file_path)
            
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération de la fiche : {str(e)}")

    def fiche_d_inscription_admin(self, admin_id, file_path):
        """Génère la fiche d'inscription pour un administrateur (Format PDF Artistique)"""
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
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération de la fiche : {str(e)}")
