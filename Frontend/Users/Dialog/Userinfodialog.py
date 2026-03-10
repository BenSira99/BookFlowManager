# Userinfodialog.py
"""Dialogue d'information utilisateur avec actions (emprunts, réservations, etc.)"""

import sys
import os
import sqlite3
import json
import io
import qrcode
from PIL import Image
from datetime import datetime, date
from pathlib import Path

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# ReportLab imports
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib import colors
# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

from Frontend.Users.Dialog.Function.Utilities.Prolonger_reservation import *
from Frontend.Users.Dialog.Function.Utilities.Prolonger_emprunt import *
from Frontend.Users.Dialog.Function.Utilities.Camera_scanner import *
from Frontend.Users.Dialog.Reservation import *
from Frontend.Users.Dialog.Sanction_dialog import *
from Frontend.Users.Dialog.Emprunt import *
from Frontend.Users.Dialog.RendreLivre import *
from Frontend.Users.Dialog.RecommendationDialog import RecommendationDialog
from Backend.Analysis.Recommendations import RecommendationEngine

DB_PATH = get_database_path()

class UserInfoDialog(QDialog):
    def __init__(self, user_data, parent=None, user=""):
        super().__init__(parent)
        self.user = user
        self.user_data = user_data
        self.setMinimumHeight(500)
        self.setWindowTitle(f"Profil de {user_data['nom']} {user_data['prenom']}")
        self.setGeometry(0, 0, 1000, 700)
        self.showMaximized()
        self.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                border: 2px solid #2C5282;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #2C5282;
            }
            QTableWidget {
                gridline-color: #E2E8F0;
                background-color: white;
            }
            QHeaderView::section {
                background-color: #2C5282;
                color: white;
                font-weight: bold;
                padding: 5px;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
                margin-top: 10px;
                min-height: 30px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
        """)
        
        self.init_ui()
    
    def closeEvent(self, event):
        """Surcharge de l'événement de fermeture pour afficher le QR code et vérifier les scans"""
        self.generate_and_show_qr_code()
        self.check_scan_status()
        event.accept()

    def check_scan_status(self):
        """Vérifie si des éléments n'ont pas de statut de scan et propose une mise à jour"""
        # Vérifier si l'utilisateur est inscrit sur mobile
        inscrit_sur = (self.user_data.get('inscrit_sur') or '').lower()
        if inscrit_sur not in ['android', 'ios']:
            return

        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Identifier l'utilisateur
            user_type = (self.user_data.get('type_utilisateur') or '').lower()
            id_col = ""
            user_id = None
            
            if user_type in ('élève', 'eleve'):
                id_col = "eleve_id"
                user_id = self.user_data.get('id_eleve')
            elif user_type in ('enseignant', 'personnel'):
                id_col = "utilisateur_id"
                user_id = self.user_data.get('id_utilisateur')
            else:  # Admin
                id_col = "admin_id"
                user_id = self.user_data.get('id_admin')
            
            if not user_id:
                conn.close()
                return

            # Vérifier s'il y a des enregistrements avec donnee_scannee NULL
            tables = ['emprunts', 'reservations', 'amendes']
            has_unscanned_data = False
            
            for table in tables:
                # On ne vérifie que ceux qui sont liés à cet utilisateur précis
                query = f"SELECT count(*) FROM {table} WHERE {id_col} = ? AND (donnee_scannee IS NULL OR donnee_scannee = 'non')"
                cursor.execute(query, (user_id,))
                if cursor.fetchone()[0] > 0:
                    has_unscanned_data = True
                    break
            
            if has_unscanned_data:
                msg_box = QMessageBox(self)
                msg_box.setWindowTitle("Mise à jour statut scan")
                msg_box.setText("Certaines données n'ont pas été scannées.\nAvez-vous scanné les codes QR ?")
                msg_box.setIcon(QMessageBox.Icon.Question)
                
                # Boutons personnalisés en Français
                btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
                btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
                
                msg_box.setDefaultButton(btn_oui)
                msg_box.exec()
                
                clicked_button = msg_box.clickedButton()
                new_status = None
                
                if clicked_button == btn_oui:
                    new_status = "oui"
                elif clicked_button == btn_non:
                    new_status = "non"
                
                if new_status == "oui":
                    for table in tables:
                        update_query = f"UPDATE {table} SET donnee_scannee = ? WHERE {id_col} = ? AND (donnee_scannee IS NULL OR donnee_scannee = 'non')"
                        cursor.execute(update_query, (new_status, user_id))
                    
                    conn.commit()
                    QMessageBox.information(self, "Succès", "Mise à jour effectuée avec succès.")
                else :
                    for table in tables:
                        update_query = f"UPDATE {table} SET donnee_scannee = ? WHERE {id_col} = ? AND donnee_scannee IS NULL"
                        cursor.execute(update_query, (new_status, user_id))
                    
                    conn.commit()
                    QMessageBox.information(self, "Succès", "Mise à jour effectuée avec succès.")
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur check_scan_status: {e}")
    
    def reject(self):
        """Surcharge de la méthode reject pour afficher le QR code"""
        self.generate_and_show_qr_code()
        self.check_scan_status()
        super().reject()
    
    def generate_user_data_json(self):
        """Génère le JSON avec toutes les données de l'utilisateur"""
        try:
            user_data = {
                "emprunts": self.get_user_emprunts_complets(),
                "reservations": self.get_user_reservations_completes(),
                "amendes": self.get_user_amendes_completes()
            }
            return json.dumps(user_data, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Erreur génération JSON: {e}")
            return json.dumps({"error": str(e)})
    
    def get_user_emprunts_complets(self):
        """Récupère tous les emprunts de l'utilisateur avec détails complets"""
        try:
            user_type = self.user_data.get('type_utilisateur', '').lower()
            if user_type in ('élève', 'eleve'):
                id_field = 'eleve_id'
                id_value = self.user_data.get('id_eleve')
            elif user_type in ('enseignant', 'personnel'):
                id_field = 'utilisateur_id'
                id_value = self.user_data.get('id_utilisateur')
            else:
                id_field = 'admin_id'
                id_value = self.user_data.get('id_admin')

            if not id_value:
                return []

            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(f"""
                SELECT 
                    e.id_emprunt, e.date_emprunt, e.date_retour_prevue, 
                    e.statut, e.date_d_amende,
                    r.id_ressource, r.titre, r.auteur, r.type_ressource,
                    COALESCE(u.nom, el.nom, a.nom) AS nom_emprunteur,
                    COALESCE(u.prenom, el.prenom, a.prenom) AS prenom_emprunteur
                FROM emprunts e
                LEFT JOIN ressources r ON e.ressource_id = r.id_ressource
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.{id_field} = ? 
                AND (e.donnee_scannee IS NULL OR e.donnee_scannee = 'non')
                ORDER BY e.date_emprunt DESC
            """, (id_value,))
            
            emprunts = []
            for row in cursor.fetchall():
                emprunts.append(dict(row))
            
            conn.close()
            return emprunts
            
        except Exception as e:
            logger.error(f"Erreur récupération emprunts: {e}")
            return []
    
    def get_user_reservations_completes(self):
        """Récupère toutes les réservations de l'utilisateur avec détails complets"""
        try:
            user_type = self.user_data.get('type_utilisateur', '').lower()
            if user_type in ('élève', 'eleve'):
                id_field = 'eleve_id'
                id_value = self.user_data.get('id_eleve')
            elif user_type in ('enseignant', 'personnel'):
                id_field = 'utilisateur_id'
                id_value = self.user_data.get('id_utilisateur')
            else:
                id_field = 'admin_id'
                id_value = self.user_data.get('id_admin')

            if not id_value:
                return []

            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Récupère:
            # 1. Toutes les réservations 'en cours'
            # 2. Les réservations annulées aujourd'hui
            # 3. Les réservations expirées aujourd'hui
            cursor.execute(f"""
                SELECT 
                    r.id_reservation, r.date_reservation, r.date_expiration_reservation,
                    r.statut, r.date_annulation_reservation,
                    res.id_ressource, res.titre, res.auteur, res.type_ressource,
                    COALESCE(u.nom, el.nom, a.nom) AS nom_reservant,
                    COALESCE(u.prenom, el.prenom, a.prenom) AS prenom_reservant
                FROM reservations r
                LEFT JOIN ressources res ON r.ressource_id = res.id_ressource
                LEFT JOIN utilisateurs u ON r.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON r.eleve_id = el.id_eleve
                LEFT JOIN admins a ON r.admin_id = a.id_admin
                WHERE r.{id_field} = ?
                AND (r.donnee_scannee IS NULL OR r.donnee_scannee = 'non')
                ORDER BY r.date_reservation DESC
            """, (id_value,))
            
            reservations = []
            for row in cursor.fetchall():
                reservations.append(dict(row))
            
            conn.close()
            return reservations
            
        except Exception as e:
            logger.error(f"Erreur récupération réservations: {e}")
            return []
    
    def get_user_amendes_completes(self):
        """Récupère toutes les amendes de l'utilisateur avec détails complets"""
        try:
            user_type = self.user_data.get('type_utilisateur', '').lower()
            if user_type in ('élève', 'eleve'):
                id_field = 'eleve_id'
                id_value = self.user_data.get('id_eleve')
            elif user_type in ('enseignant', 'personnel'):
                id_field = 'utilisateur_id'
                id_value = self.user_data.get('id_utilisateur')
            else:
                id_field = 'admin_id'
                id_value = self.user_data.get('id_admin')

            if not id_value:
                return []

            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(f"""
                SELECT 
                    a.id_amende, a.montant, a.motif, a.date_emission, 
                    a.statut, a.emprunt_id,
                    r.id_ressource, r.titre, r.auteur,
                    COALESCE(u.nom, el.nom, ad.nom) AS nom_amende,
                    COALESCE(u.prenom, el.prenom, ad.prenom) AS prenom_amende
                FROM amendes a
                LEFT JOIN ressources r ON a.ressource = r.id_ressource
                LEFT JOIN utilisateurs u ON a.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON a.eleve_id = el.id_eleve
                LEFT JOIN admins ad ON a.admin_id = ad.id_admin
                WHERE a.{id_field} = ? 
                AND (a.donnee_scannee IS NULL OR a.donnee_scannee = 'non')
                ORDER BY a.date_emission DESC
            """, (id_value,))
            
            amendes = []
            for row in cursor.fetchall():
                amendes.append(dict(row))
            
            conn.close()
            return amendes
            
        except Exception as e:
            logger.error(f"Erreur récupération amendes: {e}")
            return []
    
    def generate_and_show_qr_code(self):
        """Génère et affiche le(s) QR code(s) avec pagination si nécessaire"""
        # Vérifier si l'utilisateur est inscrit sur mobile
        inscrit_sur = (self.user_data.get('inscrit_sur') or '').lower()
        if inscrit_sur not in ['android', 'ios']:
            return

        try:
            # Générer les données complètes
            user_data = {
                "user_id": self.user_data.get('id_eleve') or self.user_data.get('id_utilisateur') or self.user_data.get('id_admin'),
                "emprunts": self.get_user_emprunts_complets(),
                "reservations": self.get_user_reservations_completes(),
                "amendes": self.get_user_amendes_completes()
            }
            
            json_data = json.dumps(user_data, ensure_ascii=False)
            
            # Si données > 1500 caractères, utiliser la pagination
            if len(json_data) > 1500:
                self.generate_paginated_qr_codes(user_data)
            else:
                # QR code unique
                pixmap = self.create_qr_pixmap(json_data)
                self.show_qr_code_dialog(pixmap, json_data, page_info=None)
            
        except Exception as e:
            logger.error(f"Erreur génération QR code: {e}")
            QMessageBox.warning(self, "Erreur QR Code", 
                            f"Impossible de générer le QR code: {str(e)}")
    
    def generate_paginated_qr_codes(self, user_data):
        """Génère plusieurs QR codes paginés intelligemment (objet par objet)"""
        MAX_SIZE = 1500  # Taille de sécurité pour assurer une lecture facile
        pages = []
        
        # Données de base pour chaque page
        base_info = {
            "user_id": user_data.get("user_id"),
            "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        }
        
        current_page = {
            **base_info,
            "emprunts": [],
            "reservations": [],
            "amendes": []
        }
        
        # Listes à traiter
        lists_to_process = [
            ("emprunts", user_data.get("emprunts", [])),
            ("reservations", user_data.get("reservations", [])),
            ("amendes", user_data.get("amendes", []))
        ]
        
        for list_name, items in lists_to_process:
            for item in items:
                # Tenter d'ajouter l'élément
                current_page[list_name].append(item)
                
                # Vérifier la taille
                current_json = json.dumps(current_page, ensure_ascii=False)
                
                if len(current_json) > MAX_SIZE:
                    # Si trop grand, on retire le dernier item ajouté
                    current_page[list_name].pop()
                    
                    # On finalise la page actuelle et on l'ajoute
                    pages.append(current_page)
                    
                    # On crée une nouvelle page avec l'item qui a débordé
                    current_page = {
                        **base_info,
                        "emprunts": [],
                        "reservations": [],
                        "amendes": []
                    }
                    current_page[list_name].append(item)
        
        # Ajouter la dernière page si elle contient des données
        if any(current_page[k] for k in ["emprunts", "reservations", "amendes"]):
            pages.append(current_page)
            
        # Si aucune page n'a été créée (pas de données), on crée une page vide
        if not pages:
            pages.append(current_page)
            
        # Ajouter les métadonnées de pagination à chaque page
        final_pages_json = []
        total_pages = len(pages)
        
        for i, page in enumerate(pages):
            page["page_current"] = i + 1
            page["page_total"] = total_pages
            final_pages_json.append(json.dumps(page, ensure_ascii=False))
        
        # Afficher le dialogue
        self.show_paginated_qr_dialog(final_pages_json)

    def create_qr_pixmap(self, json_data):
        """Crée un QPixmap à partir des données JSON"""
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_L, # Moins de correction = plus de données
            box_size=10,
            border=4,
        )
        qr.add_data(json_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convertir en QPixmap
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        pixmap = QPixmap()
        pixmap.loadFromData(buffer.getvalue())
        return pixmap
    
    def show_paginated_qr_dialog(self, pages):
        """Affiche un dialogue avec navigation entre plusieurs QR codes - UI améliorée avec scroll"""
        qr_dialog = QDialog(self)
        qr_dialog.setWindowTitle("QR Codes - Données utilisateur")
        qr_dialog.setGeometry(0,0,680, 700)
        qr_dialog.setStyleSheet("""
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
        main_layout = QVBoxLayout(qr_dialog)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # === Scroll Area pour tout le contenu ===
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
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        # === En-tête avec gradient ===
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2C5282, stop:1 #1A365D);
                border-bottom: 3px solid #1A365D;
            }
        """)
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        title_label = QLabel("📱 Scanner chaque QR code dans l'ordre")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: white; letter-spacing: 1px;")
        header_layout.addWidget(title_label)
        
        content_layout.addWidget(header_frame)
        
        # === Container pour les sections avec padding ===
        sections_widget = QWidget()
        sections_layout = QVBoxLayout(sections_widget)
        sections_layout.setContentsMargins(20, 20, 20, 20)
        sections_layout.setSpacing(15)
        
        # === Section Indicateur de page ===
        page_group = QGroupBox("Navigation")
        page_layout = QVBoxLayout(page_group)
        page_layout.setContentsMargins(15, 20, 15, 15)
        
        self.page_indicator = QLabel()
        self.page_indicator.setStyleSheet("font-size: 16px; color: #2C5282; font-weight: bold;")
        self.page_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        page_layout.addWidget(self.page_indicator)
        
        self.page_type_label = QLabel()
        self.page_type_label.setStyleSheet("font-size: 12px; color: #718096;")
        self.page_type_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        page_layout.addWidget(self.page_type_label)
        
        # Boutons de navigation
        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(10)
        
        self.prev_btn = QPushButton("◀ Précédent")
        self.prev_btn.setStyleSheet("""
            QPushButton {
                background-color: #4A5568;
                color: white;
                padding: 10px 20px;
            }
            QPushButton:hover {
                background-color: #2D3748;
            }
            QPushButton:disabled {
                background-color: #CBD5E0;
            }
        """)
        self.prev_btn.clicked.connect(lambda: self.navigate_qr(-1, pages, qr_dialog))
        nav_layout.addWidget(self.prev_btn)
        
        self.next_btn = QPushButton("Suivant ▶")
        self.next_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C5282;
                color: white;
                padding: 10px 20px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:disabled {
                background-color: #CBD5E0;
            }
        """)
        self.next_btn.clicked.connect(lambda: self.navigate_qr(1, pages, qr_dialog))
        nav_layout.addWidget(self.next_btn)
        
        page_layout.addLayout(nav_layout)
        sections_layout.addWidget(page_group)
        
        # === Section QR Code ===
        qr_group = QGroupBox("Code QR à scanner")
        qr_layout = QVBoxLayout(qr_group)
        qr_layout.setContentsMargins(15, 20, 15, 15)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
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
        qr_frame.setFixedSize(500, 500)  # Un peu plus grand pour l'espace
        qr_frame_layout = QVBoxLayout(qr_frame)
        qr_frame_layout.setContentsMargins(10, 10, 10, 10)
        
        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setScaledContents(True)  # IMPORTANT: Adapter l'image au conteneur
        self.qr_label.setMinimumSize(450, 450)
        qr_frame_layout.addWidget(self.qr_label)
        
        qr_layout.addWidget(qr_frame, alignment=Qt.AlignmentFlag.AlignCenter)
        sections_layout.addWidget(qr_group)
        
        # === Section Actions ===
        actions_group = QGroupBox("Actions")
        actions_layout = QVBoxLayout(actions_group)
        actions_layout.setContentsMargins(15, 20, 15, 15)
        actions_layout.setSpacing(10)
        
        # Bouton Voir JSON
        self.view_json_btn = QPushButton("📄 Voir les données JSON")
        self.view_json_btn.setStyleSheet("""
            QPushButton {
                background-color: #4299E1;
                color: white;
            }
            QPushButton:hover {
                background-color: #3182CE;
            }
        """)
        self.view_json_btn.clicked.connect(lambda: self.show_json_viewer(pages[self.current_qr_page]))
        actions_layout.addWidget(self.view_json_btn)
        
        sections_layout.addWidget(actions_group)
        
        # === Footer avec bouton Fermer ===
        footer_frame = QFrame()
        footer_frame.setStyleSheet("background-color: white; border-top: 2px solid #E2E8F0; margin-top: 10px;")
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(20, 15, 20, 15)
        
        close_btn = QPushButton("✓ Terminé")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #38A169;
                color: white;
                padding: 12px 30px;
            }
            QPushButton:hover {
                background-color: #2F855A;
            }
        """)
        footer_layout.addWidget(close_btn)
        
        sections_layout.addWidget(footer_frame)
        
        content_layout.addWidget(sections_widget)
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area, 1)
        
        def fermer_paginated():
            qr_dialog.accept()
        
        close_btn.clicked.connect(fermer_paginated)
        
        # Afficher la première page
        self.current_qr_page = 0
        self.qr_pages = pages
        self.update_qr_display(pages, qr_dialog)
        
        qr_dialog.exec()
    
    def navigate_qr(self, direction, pages, dialog):
        """Navigue entre les pages de QR code"""
        self.current_qr_page += direction
        self.current_qr_page = max(0, min(self.current_qr_page, len(pages) - 1))
        self.update_qr_display(pages, dialog)
    
    def update_qr_display(self, pages, dialog):
        """Met à jour l'affichage du QR code actuel"""
        current_data = pages[self.current_qr_page]
        
        # Mettre à jour l'indicateur de page
        self.page_indicator.setText(f"Page {self.current_qr_page + 1} / {len(pages)}")
        
        # Afficher la taille du paquet
        size = len(current_data)
        self.page_type_label.setText(f"📊 Taille: {size} caractères")
        
        # Générer et afficher le QR code
        pixmap = self.create_qr_pixmap(current_data)
        self.qr_label.setPixmap(pixmap)
        
        # Activer/désactiver les boutons
        self.prev_btn.setEnabled(self.current_qr_page > 0)
        self.next_btn.setEnabled(self.current_qr_page < len(pages) - 1)
    
    def show_qr_code_dialog(self, pixmap, json_data, page_info=None):
        """Affiche un dialogue avec le QR code (version simple avec scroll)"""
        qr_dialog = QDialog(self)
        qr_dialog.setWindowTitle("QR Code - Données utilisateur")
        qr_dialog.setGeometry(0,0,680, 800)
        qr_dialog.setStyleSheet("""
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
        main_layout = QVBoxLayout(qr_dialog)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # === Scroll Area pour tout le contenu ===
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
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        # === En-tête avec gradient ===
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2C5282, stop:1 #1A365D);
                border-bottom: 3px solid #1A365D;
            }
        """)
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        title_label = QLabel("Scanner pour actualiser l'application mobile")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: white;")
        header_layout.addWidget(title_label)
        
        content_layout.addWidget(header_frame)
        
        # === Container pour les sections avec padding ===
        sections_widget = QWidget()
        sections_layout = QVBoxLayout(sections_widget)
        sections_layout.setContentsMargins(5, 5, 5, 5)
        sections_layout.setSpacing(5)
        
        # === Section Info ===
        info_group = QGroupBox("Informations")
        info_layout = QVBoxLayout(info_group)
        info_layout.setContentsMargins(5, 5, 5, 5)
        
        page_indicator = QLabel("Page 1 / 1")
        page_indicator.setStyleSheet("font-size: 14px; color: #2C5282; font-weight: bold;")
        page_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info_layout.addWidget(page_indicator)
        
        size_label = QLabel(f"📊 Données: {len(json_data)} caractères")
        size_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        size_label.setStyleSheet("color: #718096; font-size: 11px;")
        info_layout.addWidget(size_label)
        
        user_info_label = QLabel(
            f"👤 {self.user_data.get('prenom', '')} {self.user_data.get('nom', '')}\n"
            f"📚 Emprunts: {len(self.get_user_emprunts_complets())} | "
            f"📅 Réservations: {len(self.get_user_reservations_completes())} | "
            f"💰 Amendes: {len(self.get_user_amendes_completes())}"
        )
        user_info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        user_info_label.setStyleSheet("color: #4A5568; font-size: 12px;")
        info_layout.addWidget(user_info_label)
        
        sections_layout.addWidget(info_group)
        
        # === Section QR Code ===
        qr_group = QGroupBox("Code QR à scanner")
        qr_layout = QVBoxLayout(qr_group)
        qr_layout.setContentsMargins(5, 5, 5, 5)
        qr_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        qr_frame = QFrame()
        qr_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 3px solid #2C5282;
                border-radius: 15px;
                padding: 10px;
            }
        """)
        qr_frame.setFixedSize(500, 500)
        qr_frame_layout = QVBoxLayout(qr_frame)
        qr_frame_layout.setContentsMargins(10, 10, 10, 10)
        
        qr_label = QLabel()
        qr_label.setScaledContents(True)  # IMPORTANT: Adapter l'image au conteneur
        qr_label.setPixmap(pixmap)
        qr_label.setMinimumSize(450, 450)
        qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_frame_layout.addWidget(qr_label)
        
        qr_layout.addWidget(qr_frame, alignment=Qt.AlignmentFlag.AlignCenter)
        sections_layout.addWidget(qr_group)
        
        # === Section Actions ===
        actions_group = QGroupBox("Actions")
        actions_layout = QVBoxLayout(actions_group)
        actions_layout.setContentsMargins(15, 20, 15, 15)
        actions_layout.setSpacing(10)
        
        view_json_btn = QPushButton("📄 Voir les données JSON")
        view_json_btn.setStyleSheet("""
            QPushButton {
                background-color: #4299E1;
                color: white;
            }
            QPushButton:hover {
                background-color: #3182CE;
            }
        """)
        view_json_btn.clicked.connect(lambda: self.show_json_viewer(json_data))
        actions_layout.addWidget(view_json_btn)
        
        sections_layout.addWidget(actions_group)
        # === Footer avec bouton Fermer ===
        footer_frame = QFrame()
        footer_frame.setStyleSheet("background-color: white; border-top: 2px solid #E2E8F0; margin-top: 10px;")
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(20, 15, 20, 15)
        
        close_btn = QPushButton("✓ Terminé")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #38A169;
                color: white;
                padding: 12px 30px;
            }
            QPushButton:hover {
                background-color: #2F855A;
            }
        """)
        footer_layout.addWidget(close_btn)
        
        sections_layout.addWidget(footer_frame)
        
        content_layout.addWidget(sections_widget)
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area, 1)

        def fermer():
            qr_dialog.accept()
        
        close_btn.clicked.connect(fermer)
        
        qr_dialog.exec()
    
    def show_json_viewer(self, json_data):
        """Affiche le JSON dans une fenêtre avec QTextEdit"""
        json_dialog = QDialog(self)
        json_dialog.setWindowTitle("Contenu JSON")
        json_dialog.setGeometry(0, 0, 600, 500)
        json_dialog.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
            QTextEdit {
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 11px;
                background-color: #1A202C;
                color: #68D391;
                border: 2px solid #2C5282;
                border-radius: 8px;
                padding: 10px;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
        """)
        
        layout = QVBoxLayout()
        
        # Titre
        title = QLabel("📄 Données JSON de la page")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2C5282; margin: 10px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # TextEdit avec le JSON formaté
        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        try:
            # Essayer de formater joliment le JSON
            formatted_json = json.dumps(json.loads(json_data), ensure_ascii=False, indent=2)
            text_edit.setText(formatted_json)
        except:
            text_edit.setText(json_data)
        layout.addWidget(text_edit)
        
        # Bouton Fermer
        close_btn = QPushButton("Fermer")
        close_btn.clicked.connect(json_dialog.accept)
        layout.addWidget(close_btn)
        
        json_dialog.setLayout(layout)
        json_dialog.exec()

    def init_ui(self):
        layout = QVBoxLayout()
        
        # Boutons d'action
        action_layout = QHBoxLayout()
        
        # Dans votre méthode d'initialisation
        self.btn_prolonger2 = QPushButton("Prolonger un emprunt")
        self.btn_prolonger2.setFixedHeight(40)
        self.btn_prolonger2.clicked.connect(self.on_prolonger_clicked)
        action_layout.addWidget(self.btn_prolonger2)
        self.btn_sanctionner_gracier = QPushButton("Sanctionner/Gracier")
        self.btn_sanctionner_gracier.setFixedHeight(40)
        self.btn_sanctionner_gracier.clicked.connect(self.on_sanctionner_gracier_clicked)
        action_layout.addWidget(self.btn_sanctionner_gracier)
        self.reserver = QPushButton("Réserver")
        self.reserver.setFixedHeight(40)
        self.reserver.clicked.connect(self.on_reserver_clicked)
        self.valider_reservation = QPushButton("Valider la réservation")
        self.valider_reservation.setFixedHeight(40)
        action_layout.addWidget(self.valider_reservation)
        action_layout.addWidget(self.reserver)
        self.delete_reservation = QPushButton("Annuler la réservation")
        self.delete_reservation.setFixedHeight(40)
        action_layout.addWidget(self.delete_reservation)
        self.valider_reservation.clicked.connect(self.on_valider_reservation_clicked)
        self.delete_reservation.clicked.connect(self.on_annuler_reservation_clicked)
        self.emprunter = QPushButton("Emprunter")
        self.emprunter.setFixedHeight(40)
        action_layout.addWidget(self.emprunter)
        self.rendre_livre = QPushButton("Rendre un livre")
        self.rendre_livre.setFixedHeight(40)
        action_layout.addWidget(self.rendre_livre)
        self.emprunter.clicked.connect(self.on_emprunter_clicked)
        self.rendre_livre.clicked.connect(self.on_rendre_livre_clicked)
        self.btn_recommandations = QPushButton("Recommandations")
        self.btn_recommandations.setFixedHeight(40)
        self.btn_recommandations.clicked.connect(self.on_recommandations_clicked)
        action_layout.addWidget(self.btn_recommandations)
        
        layout.addLayout(action_layout)

        # Zone de défilement pour le contenu
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        
        # Section identité
        self.create_identity_section(scroll_layout)
        
        # Section emprunts
        self.create_loans_section(scroll_layout)
        
        # Section réservations
        self.create_reservations_section(scroll_layout)
        
        # Section amendes
        self.create_fines_section(scroll_layout)

        self.setup_table_selection()
        
        scroll_area.setWidget(scroll_content)
        layout.addWidget(scroll_area)
        self.setLayout(layout)

    # === VÉRIFICATION D'ÉLIGIBILITÉ (compte suspendu / amendes impayées) ===
    def verifier_eligibilite_utilisateur(self, action_label="cette action"):
        """Vérifie si l'utilisateur peut effectuer une action.
        Retourne True si éligible, False sinon (affiche un message d'erreur).
        Bloque si le compte est suspendu OU s'il existe des amendes impayées."""
        try:
            # 1. Vérifier le statut du compte
            statut_compte = self.user_data.get('statut_compte', 'actif')
            if statut_compte == 'suspendu':
                QMessageBox.warning(
                    self, "Compte suspendu",
                    f"⚠️ Le compte de cet utilisateur est suspendu.\n"
                    f"Impossible d'effectuer : {action_label}.\n\n"
                    f"Veuillez d'abord régler les amendes impayées."
                )
                return False
            
            # 2. Vérifier les amendes impayées en base de données
            user_type = (self.user_data.get('type_utilisateur') or '').lower()
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            if user_type in ('élève', 'eleve'):
                utilisateur_id = self.user_data.get('id_eleve')
                cursor.execute(
                    "SELECT COUNT(*) FROM amendes WHERE eleve_id = ? AND statut = 'impayée'",
                    (utilisateur_id,)
                )
            elif user_type in ('enseignant', 'personnel'):
                utilisateur_id = self.user_data.get('id_utilisateur')
                cursor.execute(
                    "SELECT COUNT(*) FROM amendes WHERE utilisateur_id = ? AND statut = 'impayée'",
                    (utilisateur_id,)
                )
            else:
                utilisateur_id = self.user_data.get('id_admin')
                cursor.execute(
                    "SELECT COUNT(*) FROM amendes WHERE admin_id = ? AND statut = 'impayée'",
                    (utilisateur_id,)
                )
            
            nb_amendes_impayees = cursor.fetchone()[0]
            conn.close()
            
            if nb_amendes_impayees > 0:
                QMessageBox.warning(
                    self, "Amendes impayées",
                    f"⚠️ Cet utilisateur a {nb_amendes_impayees} amende(s) impayée(s).\n"
                    f"Impossible d'effectuer : {action_label}.\n\n"
                    f"Veuillez d'abord régler les amendes en cours."
                )
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Erreur vérification éligibilité: {e}")
            # En cas d'erreur technique, on autorise par sécurité
            return True

    # Fonctions pour gérer les clics sur les boutons
    def on_emprunter_clicked(self):
        """Gère le clic sur le bouton Emprunter"""
        if not self.verifier_eligibilite_utilisateur("Emprunter un livre"):
            return
        dialog = EmprunterLivreDialog(self, self.user, self.user_data.get('nom', 'N/A'), self.user_data.get('prenom', 'N/A'))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Recharger les données si nécessaire
            if hasattr(self, 'update_loans'):
                self.update_loans()
            QMessageBox.information(self, "Succès", "Emprunt effectué avec succès!")
        self.update_loans()

    def on_rendre_livre_clicked(self):
        """Gère le clic sur le bouton Rendre un livre avec sélection directe"""
        current_row = self.get_current_emprunt_row()
        if current_row == -1:
            # Si aucune sélection, ouvrir le scanner pour rendre un livre
            try:
                dialog = RendreLivreDialog(self, user_data=self.user_data)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    # Rafraîchir les données après retour
                    if hasattr(self, 'update_loans'):
                        self.update_loans()
            except Exception as e:
                logger.error(f"Erreur ouverture dialogue rendre livre: {e}")
                QMessageBox.critical(self, "Erreur", f"Impossible d'ouvrir le scanner: {e}")
            return

        emprunt_info = self.get_emprunt_info(current_row)
        if not emprunt_info:
            QMessageBox.warning(self, "Erreur", "Impossible de récupérer les informations de l'emprunt.")
            return

        # Vérifier si déjà retourné (même si normalement filtré)
        if emprunt_info.get('statut') == 'retourné' or emprunt_info.get('date_retour_effective'):
            QMessageBox.warning(self, "Déjà retourné", "Ce livre a déjà été retourné.")
            return

        # Confirmation simple
        titre = emprunt_info.get('titre', 'Inconnu')
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation de retour")
        msg_box.setText(f"Confirmer le retour du livre : {titre} ?")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()

        if msg_box.clickedButton() == btn_oui:
            # Ouvrir le dialogue d'état physique directement
            try:
                # Utilise la classe importée depuis RendreLivre.py
                dialog = EtatPhysiqueDialog(self)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    etat_physique = dialog.get_etat_physique()
                    self.enregistrer_retour_emprunt(emprunt_info, etat_physique)
            except NameError:
                # Fallback si l'import n'a pas fonctionné comme prévu (devrait être OK avec from ... import *)
                from Frontend.Users.Dialog.RendreLivre import EtatPhysiqueDialog
                dialog = EtatPhysiqueDialog(self)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    etat_physique = dialog.get_etat_physique()
                    self.enregistrer_retour_emprunt(emprunt_info, etat_physique)

    def enregistrer_retour_emprunt(self, emprunt_info, etat_physique):
        """Enregistre le retour en base de données"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # 1. Mettre à jour l'emprunt
            cursor.execute("""
                UPDATE emprunts 
                SET date_retour_effective = datetime('now'), statut = 'retourné', donnee_scannee = 'non'
                WHERE id_emprunt = ?
            """, (emprunt_info['id_emprunt'],))
            
            # 2. Mettre à jour l'état physique de la ressource
            # Utilise ressource_id qui doit être présent dans emprunt_info
            ressource_id = emprunt_info.get('ressource_id') or emprunt_info.get('id_ressource')
            
            if ressource_id:
                cursor.execute("""
                    UPDATE ressources 
                    SET statut_general = 'disponible', etat_physique = ?
                    WHERE id_ressource = ?
                """, (etat_physique, ressource_id))
            
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "Succès", "Livre retourné avec succès!")
            self.update_loans()
            
        except Exception as e:
            logger.error(f"Erreur enregistrement retour direct: {e}")
            QMessageBox.critical(self, "Erreur", f"Une erreur est survenue : {e}")

    def on_recommandations_clicked(self):
        """Gère le clic sur le bouton Recommandations"""
        try:
            # Identifier l'utilisateur
            user_type = (self.user_data.get('type_utilisateur') or '').lower()
            user_id = None
            
            if user_type in ('élève', 'eleve'):
                user_id = self.user_data.get('id_eleve')
                reco_user_type = 'eleves' # Default in engine is eleve_id
            elif user_type in ('enseignant', 'personnel'):
                user_id = self.user_data.get('id_utilisateur')
                reco_user_type = 'utilisateurs'
            else:
                user_id = self.user_data.get('id_admin')
                reco_user_type = 'admins'
                
            if not user_id:
                QMessageBox.warning(self, "Erreur", "Impossible d'identifier l'utilisateur pour les recommandations.")
                return

            # Générer les recommandations
            # Le moteur s'initialise sans argument (DB_PATH est géré en interne ou via import)
            engine = RecommendationEngine()
            
            # get_recommendations_for_user(user_id, user_type, limit=5)
            recommendations = engine.get_recommendations_for_user(user_id, reco_user_type, limit=5)
            
            if not recommendations:
                # Fallback sur les populaires
                recommendations = engine.get_top_popular(limit=5)
            
            # Afficher le dialogue
            dialog = RecommendationDialog(self.user_data, recommendations, self)
            dialog.exec()
            
        except Exception as e:
            logger.error(f"Erreur lors de la génération des recommandations: {e}")
            QMessageBox.critical(self, "Erreur", f"Echec de la génération des recommandations: {e}")

    # Fonction pour gérer le clic sur le bouton Réserver
    def on_reserver_clicked(self):
        """Gère le clic sur le bouton Réserver"""
        if not self.verifier_eligibilite_utilisateur("Réserver un livre"):
            return
        dialog = CameraScannerDialog(self, self.user, self.user_data.get('nom', 'N/A'), self.user_data.get('prenom', 'N/A') )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Recharger les données des réservations si nécessaire
            if hasattr(self, 'load_reservations_data'):
                self.load_reservations_data()
            QMessageBox.information(self, "Succès", "Réservation effectuée avec succès!")
        self.load_reservations_data()

    # Méthode pour gérer le clic sur le bouton Prolonger
    def on_prolonger_clicked(self):
        """Gère le clic sur le bouton Prolonger"""
        if not self.verifier_eligibilite_utilisateur("Prolonger un emprunt"):
            return
        current_row = self.get_current_emprunt_row()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner un emprunt à prolonger.")
            return
            
        emprunt_info = self.get_emprunt_info(current_row)
        
        # Vérifier si l'emprunt peut être prolongé
        if not self.peut_etre_prolonge(emprunt_info):
            QMessageBox.warning(self, "Non prolongeable", 
                            "Cet emprunt ne peut pas être prolongé (déjà retourné ou réservé par un autre utilisateur).")
            return
            
        # Ouvrir le dialogue de prolongation
        dialog = ProlongerEmpruntDialog(emprunt_info, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.update_loans()  # Recharger les données
        self.update_loans()

    def peut_etre_prolonge(self, emprunt_info):
        """Vérifie si l'emprunt peut être prolongé"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Vérifier si le livre n'est pas déjà retourné
            if emprunt_info.get('date_retour_effective'):
                return False
                
            # Vérifier s'il n'y a pas de réservation en attente pour ce livre
            cursor.execute("""
                SELECT COUNT(*) FROM reservations 
                WHERE ressource_id = ? AND statut = 'en cours'
            """, (emprunt_info.get('ressource_id'),))
            
            reservations_en_cours = cursor.fetchone()[0]
            
            conn.close()
            
            return reservations_en_cours == 0
            
        except Exception as e:
            logger.error(f"Erreur vérification prolongation: {e}")
            return False

    # Méthodes utilitaires pour les emprunts (à adapter selon votre structure)
    def get_current_emprunt_row(self):
        """Retourne la ligne sélectionnée dans le tableau des emprunts"""
        # Si vous avez un tableau spécifique pour les emprunts
        if hasattr(self, 'loans_table'):
            return self.loans_table.currentRow()
        
        return -1

    def get_emprunt_info(self, row):
        """Récupère les informations de l'emprunt sélectionné"""
        try:
            # Récupérer les données de la ligne sélectionnée
            if hasattr(self, 'loans_table'):
                table = self.loans_table
            else:
                table = self.current_table
                
            emprunt_info = {
                'id_emprunt': int(table.item(row, 0).text()) if table.item(row, 0) and table.item(row, 0).text() else None,
                'titre': table.item(row, 1).text() if table.item(row, 1) else '',
                'nom': self.user_data.get('nom', 'N/A'),
                'prenom': self.user_data.get('prenom', 'N/A'),
                'date_emprunt': table.item(row, 2).text() if table.item(row, 1) else '',
                'date_retour_prevue': table.item(row, 3).text() if table.item(row, 2) else '',
                'localisation': table.item(row, 5).text() if table.item(row, 3) else '',
            }
            
            # Compléter avec les informations depuis la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT e.*, r.id_ressource, r.titre, r.prix,
                    u.nom, u.prenom, u.type_utilisateur, u.id_utilisateur,
                    el.nom, el.prenom, el.id_eleve,
                    a.nom, a.prenom, a.id_admin, r.localisation
                FROM emprunts e
                LEFT JOIN ressources r ON e.ressource_id = r.id_ressource
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.id_emprunt = ?
            """, (emprunt_info['id_emprunt'],))
            
            result = cursor.fetchone()
            if result:
                columns = [description[0] for description in cursor.description]
                db_info = dict(zip(columns, result))
                emprunt_info.update(db_info)
            
            # Restaurer les infos de l'utilisateur car la requête SQL peut renvoyer des NULLs
            # (à cause des jointures multiples et des noms de colonnes identiques)
            emprunt_info['nom'] = self.user_data.get('nom', 'N/A')
            emprunt_info['prenom'] = self.user_data.get('prenom', 'N/A')
            
            conn.close()
            return emprunt_info
            
        except Exception as e:
            logger.error(f"Erreur récupération emprunt: {e}")
            return {}

    def create_identity_section(self, layout):
        group_box = QGroupBox("Identité de l'utilisateur")
        grid_layout = QGridLayout()
        
        # Photo de profil
        photo_label = QLabel()
        photo_label.setFixedSize(120, 120)
        photo_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: white;")
        if self.user_data.get('photo_profil') and os.path.exists(self.user_data['photo_profil']):
            pixmap = QPixmap(self.user_data['photo_profil'])
            if not pixmap.isNull():
                photo_label.setPixmap(pixmap.scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio))
            else:
                photo_label.setText("Pas de photo")
                photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        else:
            photo_label.setText("Pas de photo")
            photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        grid_layout.addWidget(photo_label, 0, 0, 4, 1)
        
        # Informations utilisateur
        infos = [
            ("Nom", self.user_data.get('nom', 'N/A')),
            ("Prénom", self.user_data.get('prenom', 'N/A')),
            ("Type", self.user_data.get('type_utilisateur', 'N/A')),
            ("Statut", self.user_data.get('statut_compte', 'N/A')),
            ("Date expiration", self.format_date_fr_long(self.user_data.get('date_expiration')))
        ]
        
        for i, (label, value) in enumerate(infos):
            grid_layout.addWidget(QLabel(f"<b>{label}:</b>"), i, 1)
            grid_layout.addWidget(QLabel(value), i, 2)
        
        group_box.setLayout(grid_layout)
        layout.addWidget(group_box)
    
    def create_loans_section(self, layout):
        """Crée la section des emprunts en cours"""
        group_box = QGroupBox("Emprunts en cours")
        loan_layout = QVBoxLayout()
        
        self.loans_table = QTableWidget()
        self.loans_table.setColumnCount(6)
        self.loans_table.setHorizontalHeaderLabels([
            "ID", "Oeuvre", "Date emprunt", "Date retour", "Temps restant", "Localisation"
        ])
        
        # Configuration du tableau
        self.loans_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.loans_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.loans_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.loans_table.setAlternatingRowColors(True)
        
        # Masquer la colonne ID si souhaité
        self.loans_table.setColumnHidden(0, True)
        
        loan_layout.addWidget(self.loans_table)
        group_box.setLayout(loan_layout)
        layout.addWidget(group_box)
        
        # Charger les données
        self.update_loans()

    def update_loans(self):
        """Met à jour le tableau des emprunts en cours"""
        try:
            loans = self.get_current_loans()
            self.loans_table.setRowCount(len(loans))
            
            for row_idx, loan in enumerate(loans):
                # Formater correctement les dates
                date_emprunt = loan.get('date_emprunt', '')
                date_retour = loan.get('date_retour_prevue', '')
                
                # Convertir les dates en format lisible
                date_emprunt_str = self.format_date(date_emprunt) if date_emprunt else "N/A"
                date_retour_str = self.format_date(date_retour) if date_retour else "N/A"
                
                # Créer de NOUVEAUX items pour chaque cellule
                items = [
                    QTableWidgetItem(str(loan.get('id_emprunt', ''))),
                    QTableWidgetItem(loan.get('titre', '')),
                    QTableWidgetItem(date_emprunt_str),
                    QTableWidgetItem(date_retour_str),
                    QTableWidgetItem(loan.get('temps_restant', '')),
                    QTableWidgetItem(str(loan.get('localisation', ''))),
                ]
                
                # Rendre tous les items non éditables
                for item in items:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                
                # Assigner les items aux colonnes
                for col_idx, item in enumerate(items):
                    self.loans_table.setItem(row_idx, col_idx, item)
                
                # Appliquer la couleur de fond si nécessaire
                couleur_hex = loan.get('couleur')
                if couleur_hex:
                    try:
                        color = QColor(couleur_hex)
                        for col_idx in range(self.loans_table.columnCount()):
                            item = self.loans_table.item(row_idx, col_idx)
                            if item:
                                item.setBackground(color)
                    except Exception as e:
                        logger.error(f"Erreur coloration ligne {row_idx}: {e}")
                        
        except Exception as e:
            logger.error(f"Erreur update_loans: {e}")

    def format_date(self, date_value):
        """Formate une date depuis différents formats possibles"""
        if not date_value:
            return "N/A"
        
        try:
            # Si c'est déjà une string
            if isinstance(date_value, str):
                # Essayer différents formats de date
                formats = ['%Y-%m-%d', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S']
                for fmt in formats:
                    try:
                        date_obj = datetime.strptime(date_value, fmt)
                        return date_obj.strftime('%d/%m/%Y')
                    except ValueError:
                        continue
                
                # Si aucun format ne fonctionne, retourner la valeur originale
                return date_value
            
            # Si c'est un objet date/datetime
            elif isinstance(date_value, (datetime, date)):
                return date_value.strftime('%d/%m/%Y')
            
            # Si c'est un timestamp (nombre)
            elif isinstance(date_value, (int, float)):
                if date_value > 0:  # Éviter les valeurs 0
                    return datetime.fromtimestamp(date_value).strftime('%d/%m/%Y')
                else:
                    return "N/A"
                    
        except Exception as e:
            logger.error(f"Erreur format_date: {e} pour la valeur: {date_value}")
        
        return "N/A"

    def format_date_fr_long(self, date_value):
        """Formate une date en format long français (16 Février 2026)"""
        if not date_value:
            return "N/A"
            
        MOIS = {
            1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril", 
            5: "Mai", 6: "Juin", 7: "Juillet", 8: "Août", 
            9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre"
        }
        
        try:
            dt = None
            if isinstance(date_value, str):
                for fmt in ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y']:
                    try:
                        dt = datetime.strptime(date_value, fmt)
                        break
                    except ValueError:
                        continue
            elif isinstance(date_value, (datetime, date)):
                dt = date_value
                
            if dt:
                return f"{dt.day} {MOIS[dt.month]} {dt.year}"
                
        except Exception:
            pass
            
        return str(date_value)

    def create_fines_section(self, layout):
        group_box = QGroupBox("Amendes impayées")
        fine_layout = QVBoxLayout()
        self.fines_table = QTableWidget()
        self.fines_table.setColumnCount(6)  # +1 pour l'ID
        self.fines_table.setHorizontalHeaderLabels(["ID", "Montant", "Livre", "Motif", "Date émission", "Localisation"])
        self.fines_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.fines_table.setSortingEnabled(True)
        self.fines_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.fines_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        
        # Cacher la colonne ID
        self.fines_table.setColumnHidden(0, True)
        
        fine_layout.addWidget(self.fines_table)
        group_box.setLayout(fine_layout)
        layout.addWidget(group_box)
        self.update_fines()

    def update_fines(self):
        fines = self.get_unpaid_fines()
        self.fines_table.setRowCount(len(fines))
        for row_idx, f in enumerate(fines):
            # Créer tous les items
            items = [
                QTableWidgetItem(str(f.get('id_amende', ''))),  # ID (colonne 0, cachée)
                self.create_amount_item(f.get('montant', 0)),   # Montant
                QTableWidgetItem(f.get('titre_livre', '')),     # Livre
                QTableWidgetItem(f.get('motif', '')),           # Motif
                self.create_date_item(f.get('date_emission', '')),  # Date
                QTableWidgetItem(f.get('localisation', ''))
            ]
            
            # Assigner les items aux colonnes
            for col_idx, item in enumerate(items):
                self.fines_table.setItem(row_idx, col_idx, item)

    def create_amount_item(self, montant):
        """Crée un item formaté pour le montant"""
        try:
            if float(montant).is_integer():
                montant_str = f"{int(montant):n} FCFA"
            else:
                montant_str = f"{float(montant):,.2f} FCFA"
        except Exception:
            montant_str = f"{montant} FCFA"
        
        item = QTableWidgetItem(montant_str)
        item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        return item

    def create_date_item(self, date_em):
        """Crée un item formaté pour la date"""
        if isinstance(date_em, str):
            date_em_str = date_em
        else:
            try:
                date_em_str = date_em.strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                date_em_str = str(date_em)
        
        item = QTableWidgetItem(date_em_str)
        item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        return item

    def get_unpaid_fines(self):
        """
        Retourne la liste des amendes impayées pour l'utilisateur courant.
        """
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Déterminer le champ id selon le type d'utilisateur
            user_type = (self.user_data.get('type_utilisateur') or '').lower()
            if user_type in ('élève', 'eleve'):
                id_field = 'eleve_id'
                id_value = self.user_data.get('id_eleve')
            elif user_type in ('enseignant', 'personnel'):
                id_field = 'utilisateur_id'
                id_value = self.user_data.get('id_utilisateur')
            else:
                id_field = 'admin_id'
                id_value = self.user_data.get('id_admin')

            if id_value is None:
                conn.close()
                return []

            cursor.execute(f"""
                SELECT a.id_amende, a.montant, a.motif, a.date_emission,
                    a.emprunt_id, a.ressource, r.titre AS titre_livre, e.date_emprunt, r.localisation
                FROM amendes a
                LEFT JOIN ressources r ON a.ressource = r.id_ressource
                LEFT JOIN emprunts e ON a.emprunt_id = e.id_emprunt
                WHERE a.{id_field} = ? AND a.statut = 'impayée'
                ORDER BY a.date_emission DESC
            """, (id_value,))

            rows = cursor.fetchall()
            conn.close()

            result = []
            for row in rows:
                d = dict(row)
                result.append({
                    'id_amende': d.get('id_amende'),
                    'montant': d.get('montant'),
                    'titre_livre': d.get('titre_livre') or '',
                    'motif': d.get('motif') or '',
                    'date_emission': d.get('date_emission'),
                    'date_emprunt': d.get('date_emprunt'),
                    'localisation': d.get('localisation') or ''
                })

            return result

        except Exception as e:
            logger.error("Erreur récupération amendes:", e)
            return []

    def calculate_remaining_time(self, date_retour):
        """Calcule le temps restant avant retour. Gère plusieurs formats possibles."""
        if not date_retour:
            return "Indisponible"
        now = datetime.now()
        dt = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(date_retour, fmt)
                break
            except Exception:
                continue
        if dt is None:
            # Si on ne peut pas parser, retourne la chaîne brute
            return date_retour

        diff = dt - now
        if diff.total_seconds() <= 0:
            return "En retard"
        days = diff.days
        hours, rem = divmod(diff.seconds, 3600)
        minutes, secondes = divmod(rem, 60)
        return f"{days}j {hours}h {minutes}m {secondes}s"
    
    def get_current_loans(self):
        """Récupère les emprunts en cours avec calcul du temps restant (utilise sqlite3.Row pour sécurité)."""
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Identifier l'ID utilisateur selon le type (gérer plusieurs orthographes)
            user_type = self.user_data.get('type_utilisateur', '').lower()
            if user_type in ('élève', 'eleve'):
                id_field = 'eleve_id'
                id_value = self.user_data.get('id_eleve')
            elif user_type in ('enseignant', 'personnel'):
                id_field = 'utilisateur_id'
                id_value = self.user_data.get('id_utilisateur')
            else:  # admin ou autre
                id_field = 'admin_id'
                id_value = self.user_data.get('id_admin')

            if id_value is None:
                # Pas d'ID connu -> pas d'emprunts
                return []

            cursor.execute(f"""
                SELECT e.*, r.titre, r.type_ressource, r.localisation
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.{id_field} = ? AND e.statut IN ('actif', 'en retard')
                ORDER BY e.date_retour_prevue
            """, (id_value,))
            
            rows = cursor.fetchall()
            conn.close()
            
            result = []
            maintenant = datetime.now()

            # formats de date possibles
            date_formats = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d")

            for row in rows:
                raw_date = row['date_retour_prevue']
                date_retour = None
                if raw_date:
                    # si c'est déjà un datetime (rare avec sqlite), laisser tel quel
                    if isinstance(raw_date, datetime):
                        date_retour = raw_date
                    else:
                        # tenter plusieurs formats
                        for fmt in date_formats:
                            try:
                                date_retour = datetime.strptime(raw_date, fmt)
                                break
                            except Exception:
                                continue

                if date_retour is None:
                    # impossible de parser la date -> affichage neutre
                    statut = "inconnu"
                    temps_restant = "—"
                    couleur = "#FFA500"  # orange pour signaler l'incertitude
                else:
                    diff = date_retour - maintenant
                    if diff.total_seconds() <= 0:
                        statut = "en_retard"
                        temps_restant = "0j 0h 0m"
                        couleur = "#FF0000"
                    else:
                        statut = "actif"
                        jours = diff.days
                        heures, reste = divmod(diff.seconds, 3600)
                        minutes, _ = divmod(reste, 60)
                        temps_restant = f"{jours}j {heures}h {minutes}m"
                        couleur = "#008000"

                # prolongations_effectuees existe dans ta table (index nommée)
                prolongs = row['prolongations_effectuees'] if 'prolongations_effectuees' in row.keys() else row.get('prolongations', 0)

                result.append({
                    'id_emprunt': row['id_emprunt'],
                    'titre': row['titre'] if row['titre'] is not None else '',
                    'type_ressource': row['type_ressource'] if row['type_ressource'] is not None else '',
                    'date_emprunt': row['date_emprunt'] if row['date_emprunt'] is not None else '',
                    'date_retour_prevue': raw_date if raw_date is not None else '',
                    'statut': statut,
                    'temps_restant': temps_restant,
                    'couleur': couleur,
                    'prolongations': prolongs,
                    'localisation' : row['localisation'] if row['localisation'] is not None else ''
                })
            
            return result

        except Exception as e:
            logger.error(f"Erreur récupération emprunts: {e}")
            return []

    def generer_recu_graciation_pdf(self, amende_info):
        """Génère un reçu de paiement pour une amende graciée/payée"""
        try:
            # 1. Demander où enregistrer le fichier
            default_name = f"Recu_Paiement_Amende_{amende_info.get('id_amende', '')}_{datetime.now().strftime('%Y%m%d')}.pdf"
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer le reçu", 
                default_name, 
                "PDF Files (*.pdf)"
            )
            
            if not file_path:
                return

            # 2. Générer le PDF
            c = canvas.Canvas(file_path, pagesize=A4)
            width, height = A4
            
            # --- Design Vert (Succès/Paiement) ---
            primary_color = HexColor("#2F855A")  # Vert foncé professionnel
            accent_color = HexColor("#48BB78")   # Vert plus clair
            light_bg = HexColor("#F0FFF4")       # Vert très pâle
            text_dark = HexColor("#2D3748")
            text_muted = HexColor("#718096")
            
            # En-tête
            c.setFillColor(primary_color)
            c.rect(0, height - 120, width, 120, fill=True, stroke=False)
            c.setFillColor(accent_color)
            c.rect(0, height - 125, width, 5, fill=True, stroke=False)
            
            # Titre
            c.setFillColor(colors.white)
            c.setFont("Helvetica-Bold", 30)
            c.drawString(50, height - 60, "REÇU DE PAIEMENT")
            c.setFont("Helvetica", 12)
            c.drawString(50, height - 85, "Justificatif officiel de régularisation")
            
            # Info Reçu
            c.setFont("Helvetica-Bold", 12)
            c.drawRightString(width - 50, height - 60, f"N° REC-{amende_info.get('id_amende')}")
            c.setFont("Helvetica", 10)
            c.drawRightString(width - 50, height - 75, f"Date: {datetime.now().strftime('%d/%m/%Y')}")
            
            y_pos = height - 160
            
            # Nom du client formatté
            nom_client = self.user_data.get('nom', '').upper()
            prenom_client = self.user_data.get('prenom', '').title()
            
            c.setFillColor(text_dark)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, y_pos, f"Reçu par : {nom_client} {prenom_client}")
            
            y_pos -= 40
            
            # Détails
            c.setFillColor(text_dark)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, y_pos, "Détails de l'amende réglée")
            
            y_pos -= 30
            c.setFont("Helvetica", 11)
            c.setFillColor(text_muted)
            c.drawString(50, y_pos, "Motif:")
            c.setFillColor(text_dark)
            c.drawString(150, y_pos, str(amende_info.get('motif', 'N/A')))
            
            y_pos -= 25
            c.setFillColor(text_muted)
            c.drawString(50, y_pos, "Montant:")
            c.setFillColor(primary_color)
            c.setFont("Helvetica-Bold", 12)
            c.drawString(150, y_pos, f"{amende_info.get('montant', 0)} FCFA")
            
            # Tampon PAYÉ
            c.saveState()
            c.translate(width - 150, y_pos - 50)
            c.rotate(15)
            c.setStrokeColor(primary_color)
            c.setLineWidth(3)
            c.roundRect(0, 0, 100, 40, 5, stroke=True, fill=False)
            c.setFillColor(primary_color)
            c.setFont("Helvetica-Bold", 20)
            c.drawCentredString(50, 12, "PAYÉE")
            c.restoreState()
            
            # --- Signatures ---
            y_sig = 90
            
            c.saveState()
            c.setStrokeColor(text_dark)
            c.setLineWidth(1)
            
            # Signature Client (Gauche)
            c.setFont("Helvetica-Bold", 10)
            c.setFillColor(text_dark)
            c.drawString(50, y_sig, "Signature du Client :")
            c.line(50, y_sig - 40, 200, y_sig - 40)  # Ligne de signature
            c.setFont("Helvetica-Oblique", 8)
            c.setFillColor(text_muted)
            c.drawString(50, y_sig - 55, "Lu et approuvé")
            
            # Signature Bibliothécaire (Droite)
            c.setFont("Helvetica-Bold", 10)
            c.setFillColor(text_dark)
            c.drawString(width - 250, y_sig, "Signature du Bibliothécaire :")
            c.line(width - 250, y_sig - 40, width - 50, y_sig - 40)  # Ligne de signature
            c.setFont("Helvetica-Oblique", 8)
            c.setFillColor(text_muted)
            c.restoreState()
            
            # Pied de page
            c.saveState()
            c.setFont("Helvetica", 9)
            c.setFillColor(text_muted)
            c.drawCentredString(width/2, 30, "Ce document vaut preuve de paiement pour l'amende susmentionnée.")
            c.drawCentredString(width/2, 15, "BookFlow Manager - Gestion Bibliothécaire")
            c.restoreState()
            
            c.save()
            
            # 3. Enregistrer dans la base de données
            self.enregistrer_fichier_db(file_path, "Reçu Paiement")
            
            QMessageBox.information(self, "Succès", f"Reçu généré avec succès :\n{file_path}")
            
        except Exception as e:
            logger.error(f"Erreur génération reçu: {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération du reçu: {e}")

    def enregistrer_fichier_db(self, chemin, type_fichier):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            nom_fichier = os.path.basename(chemin)
            
            cursor.execute("""
                INSERT INTO fichiers (
                    nom_fichier, chemin_fichier, type_de_fichier, 
                    date_ajout, traitee_par, utilite
                ) VALUES (?, ?, ?, datetime('now'), ?, ?)
            """, (
                nom_fichier, 
                chemin, 
                type_fichier, 
                self.user or "Système", 
                "Justificatif de paiement d'amende"
            ))
            
            conn.commit()
            conn.close()
            logger.info(f"Fichier enregistré en BD: {nom_fichier}")
            
        except Exception as e:
            logger.error(f"Erreur enregistrement fichier BD: {e}")

    def on_sanctionner_gracier_clicked(self):
        """Gère le clic sur le bouton Sanctionner/Gracier - VERSION CORRIGÉE"""
        current_section = self.get_current_section()
        
        if current_section == "emprunts":
            current_row = self.get_current_emprunt_row()
            if current_row == -1:
                QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner un emprunt ou une amende.")
                return
                
            emprunt_info = self.get_emprunt_info(current_row)
            if not emprunt_info:
                QMessageBox.warning(self, "Erreur", "Impossible de récupérer les informations de l'emprunt.")
                return
            
            # Vérifier si l'emprunt est en retard
            try:
                from datetime import datetime
                
                date_retour_str = emprunt_info.get('date_retour_prevue', '')
                if not date_retour_str:
                    QMessageBox.information(self, "Information", "Aucune date de retour définie.")
                    return
                    
                # Essayer différents formats de date
                date_formats = ['%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d']
                date_retour = None
                
                for fmt in date_formats:
                    try:
                        date_retour = datetime.strptime(date_retour_str, fmt)
                        break
                    except ValueError:
                        continue
                
                if date_retour is None:
                    QMessageBox.warning(self, "Erreur", f"Format de date non reconnu: {date_retour_str}")
                    return
                    

            except Exception as e:
                logger.error(f"Erreur vérification date: {e}")
                # Continuer même en cas d'erreur de date
                
            # Ouvrir le dialogue de sanction
            dialog = SanctionDialog(self.user_data, emprunt_info, self, self.user)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.update_fines()  # Recharger les données
                self.update_loans()
            
        elif current_section == "amendes":
            current_row = self.get_current_amende_row()
            if current_row == -1:
                QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner une amende.")
                return
                
            amende_info = self.get_amende_info(current_row)
            
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Gracier")
            msg_box.setText(f"Voulez-vous gracier l'amende de {amende_info.get('montant', 0)} FCFA?")
            msg_box.setIcon(QMessageBox.Icon.Question)
            btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
            btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
            msg_box.setDefaultButton(btn_non)
            msg_box.exec()
            
            if msg_box.clickedButton() == btn_oui:
                if self.appliquer_grace(amende_info):
                    # Proposer le reçu
                    msg_recu = QMessageBox(self)
                    msg_recu.setWindowTitle("Reçu de paiement")
                    msg_recu.setText("Voulez-vous générer un reçu pour cette amende payée ?")
                    msg_recu.setIcon(QMessageBox.Icon.Question)
                    btn_recu_oui = msg_recu.addButton("Oui", QMessageBox.ButtonRole.YesRole)
                    btn_recu_non = msg_recu.addButton("Non", QMessageBox.ButtonRole.NoRole)
                    msg_recu.setDefaultButton(btn_recu_oui)
                    msg_recu.exec()
                    
                    if msg_recu.clickedButton() == btn_recu_oui:
                        self.generer_recu_graciation_pdf(amende_info)
                        
                    QMessageBox.information(self, "Succès", "Amende graciée et compte réactivé.")
                    self.update_fines()  # Recharger les données
                    self.update_loans()
                else:
                    QMessageBox.critical(self, "Erreur", "Erreur lors de la grâce.")
        self.update_fines()  # Recharger les données
        self.update_loans()

    def appliquer_grace(self, amende_info):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # 1. Marquer l'amende comme payée
            cursor.execute("""UPDATE amendes
                            SET statut = 'payée', date_paiement = datetime('now'), donnee_scannee = 'non'
                            WHERE id_amende = ?
                            """, (amende_info.get('id_amende'),))
            
            # 2. Récupérer le motif de l'amende
            motif = amende_info.get('motif')
            emprunt_id = amende_info.get('emprunt_id')
            
            # 3. Mettre à jour le statut de l'emprunt selon le motif
            if emprunt_id:
                if motif in ["retard de livre", "degat quasi du livre"]:
                    # Pour retard et dégât quasi : mettre date_retour_effective
                    if motif == "degat quasi du livre" :
                        cursor.execute("""
                            UPDATE emprunts 
                            SET statut = 'remboursé', date_retour_effective = datetime('now'), date_de_remboursement = datetime('now'), donnee_scannee = 'non'
                            WHERE id_emprunt = ?
                        """, (emprunt_id,))
                    else :
                        cursor.execute("""
                            UPDATE emprunts 
                            SET statut = 'remboursé', date_retour_effective = datetime('now'), donnee_scannee = 'non'
                            WHERE id_emprunt = ?
                        """, (emprunt_id,))
                elif motif in ["degat total du livre", "perte de livre"]:
                    # Pour dégât total et perte : pas de date_retour_effective
                    cursor.execute("""
                        UPDATE emprunts 
                        SET statut = 'remboursé', date_de_remboursement = datetime('now'), donnee_scannee = 'non'
                        WHERE id_emprunt = ?
                    """, (emprunt_id,))
                else:
                    # Pour les autres motifs (comme "perte de la carte"), utiliser le comportement par défaut
                    cursor.execute("""
                        UPDATE emprunts 
                        SET statut = 'remboursé', donnee_scannee = 'non'
                        WHERE id_emprunt = ?
                    """, (emprunt_id,))
            
            # 4. Réactiver le compte de l'utilisateur
            utilisateur_type = None
            utilisateur_id = None
            
            # Déterminer le type d'utilisateur et son ID
            if amende_info.get('utilisateur_id'):
                utilisateur_type = 'utilisateur'
                utilisateur_id = amende_info.get('utilisateur_id')
            elif amende_info.get('eleve_id'):
                utilisateur_type = 'eleve'
                utilisateur_id = amende_info.get('eleve_id')
            elif amende_info.get('admin_id'):
                utilisateur_type = 'admin'
                utilisateur_id = amende_info.get('admin_id')
            
            # Réactiver le compte selon le type d'utilisateur
            if utilisateur_type == 'eleve':
                cursor.execute("UPDATE eleves SET statut_compte = 'actif' WHERE id_eleve = ?", (utilisateur_id,))
            elif utilisateur_type == 'utilisateur':
                cursor.execute("UPDATE utilisateurs SET statut_compte = 'actif' WHERE id_utilisateur = ?", (utilisateur_id,))
            elif utilisateur_type == 'admin':
                cursor.execute("UPDATE admins SET statut_compte = 'actif' WHERE id_admin = ?", (utilisateur_id,))
                    
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Erreur grâce: {e}")
            return False
    
    def setup_table_selection(self):
        """Configure la sélection exclusive entre les tables - VERSION ROBUSTE"""
        try:
            # Vérifier que les tables existent
            if not hasattr(self, 'loans_table'):
                logger.warning("ATTENTION: loans_table n'existe pas")
                return
                
            if not hasattr(self, 'fines_table'):
                logger.warning("ATTENTION: fines_table n'existe pas") 
                return
            
            logger.debug(" Configuration de la sélection exclusive entre les tables")
            
            # Connecter les signaux de sélection
            self.loans_table.itemSelectionChanged.connect(self.on_loans_selected)
            self.fines_table.itemSelectionChanged.connect(self.on_fines_selected)
            
            # Variables pour suivre l'état
            self.ignore_selection_changes = False
            self.current_active_table = "loans"  # Par défaut
            
            logger.debug(" Sélection exclusive configurée avec succès")
            
        except Exception as e:
            logger.error(f" dans setup_table_selection: {e}")

    def on_loans_selected(self):
        """Quand les emprunts sont sélectionnés, désélectionner les amendes"""
        try:
            if self.ignore_selection_changes:
                return
                
            if self.loans_table.currentRow() >= 0:
                logger.debug(" Table emprunts activée")
                self.ignore_selection_changes = True
                self.fines_table.clearSelection()
                self.current_active_table = "loans"
                self.ignore_selection_changes = False
        except Exception as e:
            logger.error(f" dans on_loans_selected: {e}")

    def on_fines_selected(self):
        """Quand les amendes sont sélectionnées, désélectionner les emprunts"""
        try:
            if self.ignore_selection_changes:
                return
                
            if self.fines_table.currentRow() >= 0:
                logger.debug(" Table amendes activée")
                self.ignore_selection_changes = True
                self.loans_table.clearSelection()
                self.current_active_table = "fines"
                self.ignore_selection_changes = False
        except Exception as e:
            logger.error(f" dans on_fines_selected: {e}")

    def get_current_section(self):
        """Retourne la section basée sur la table active"""
        if hasattr(self, 'current_active_table'):
            if self.current_active_table == "fines":
                return "amendes"
            else:
                return "emprunts"
        return "emprunts"

    def get_current_emprunt_row(self):
        """Retourne la ligne sélectionnée dans le tableau des emprunts"""
        if hasattr(self, 'loans_table'):  # Si vous avez un tableau dédié pour les emprunts
            return self.loans_table.currentRow()
        else:
            # Si les emprunts sont affichés dans un tableau générique
            current_section = self.get_current_section()
            if current_section == "emprunts" and hasattr(self, 'current_table'):
                return self.current_table.currentRow()
        return -1

    def get_current_amende_row(self):
        """Retourne la ligne sélectionnée dans le tableau des amendes"""
        if hasattr(self, 'fines_table'):
            return self.fines_table.currentRow()
        return -1

    def get_amende_info(self, row):
        """Récupère les informations de l'amende sélectionnée"""
        try:
            # Récupérer l'ID depuis la colonne 0 (cachée)
            id_item = self.fines_table.item(row, 0)
            if not id_item:
                return None
            
            amende_id = int(id_item.text())
            
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT a.*, r.titre AS titre_livre,
                    COALESCE(u.nom, el.nom, a2.nom) AS nom_utilisateur,
                    COALESCE(u.prenom, el.prenom, a2.prenom) AS prenom_utilisateur,
                    u.id_utilisateur, el.id_eleve, a2.id_admin,
                    e.id_emprunt AS emprunt_id,
                    a.motif AS motif
                FROM amendes a
                LEFT JOIN ressources r ON a.ressource = r.id_ressource
                LEFT JOIN utilisateurs u ON a.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON a.eleve_id = el.id_eleve
                LEFT JOIN admins a2 ON a.admin_id = a2.id_admin
                LEFT JOIN emprunts e ON a.emprunt_id = e.id_emprunt  -- AJOUT: Joindre la table emprunts
                WHERE a.id_amende = ?
            """, (amende_id,))
            
            result = cursor.fetchone()
            conn.close()
            
            if not result:
                return None
            
            # Convertir en dictionnaire
            columns = [description[0] for description in cursor.description]
            amende_info = dict(zip(columns, result))
            
            return amende_info
            
        except Exception as e:
            logger.error(f"Erreur get_amende_info: {e}")
            return None
    
    def get_utilisateur_info_from_amende(self, amende_info):
        """Récupère le type et l'ID de l'utilisateur depuis les informations de l'amende"""
        try:
            if amende_info.get('eleve_id'):
                return 'eleve', amende_info['eleve_id']
            elif amende_info.get('utilisateur_id'):
                return 'utilisateur', amende_info['utilisateur_id']
            elif amende_info.get('admin_id'):
                return 'admin', amende_info['admin_id']
            else:
                return None, None
        except Exception as e:
            logger.error(f"Erreur get_utilisateur_info_from_amende: {e}")
            return None, None

    def on_valider_reservation_clicked(self):
        """Gère le clic sur Valider la réservation en vérifiant la date d'expiration."""
        if not self.verifier_eligibilite_utilisateur("Valider une réservation"):
            return
        from datetime import datetime

        def _parse_date_safe(date_value):
            """Retourne un datetime ou None. Accepte str ISO, '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'."""
            if not date_value or date_value == "Pas de date en cours" or "En attente" in str(date_value):
                return None
            if isinstance(date_value, datetime):
                return date_value
            if isinstance(date_value, (int, float)):
                try:
                    return datetime.fromtimestamp(date_value)
                except Exception:
                    return None
            if isinstance(date_value, str):
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d"):
                    try:
                        return datetime.strptime(date_value, fmt)
                    except Exception:
                        continue
                # fallback : essayer parse heuristique
                try:
                    return datetime.fromisoformat(date_value)
                except Exception:
                    return None
            return None

        current_row = self.get_current_reservation_row()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner une réservation à valider.")
            return

        reservation_info = self.get_reservation_info(current_row)
        if not reservation_info:
            QMessageBox.warning(self, "Erreur", "Impossible de récupérer les informations de la réservation.")
            return

        # Vérifier la date d'expiration
        date_exp_str = reservation_info.get('date_expiration_reservation', '')
        date_exp = _parse_date_safe(date_exp_str)
        maintenant = datetime.now()

        if date_exp is not None and maintenant > date_exp:
            QMessageBox.warning(self, "Réservation expirée",
                            "La date d'expiration est dépassée — la réservation ne peut pas être validée.")
            return

        # Ouvrir le dialogue de validation
        dialog = ValiderReservationDialog(reservation_info, self, self.user)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Recharger les données
            self.update_reservations()
            self.update_loans()
        self.update_reservations()
        self.update_loans()

    def create_reservations_section(self, layout):
        """Crée la section UI pour les réservations"""
        group_box = QGroupBox("Réservations en cours")
        res_layout = QVBoxLayout()

        # Créer la table
        self.reservations_table = QTableWidget()
        self.reservations_table.setColumnCount(6)
        self.reservations_table.setHorizontalHeaderLabels([
            "ID", "Livre", "Type", "Date réservation", "Date expiration", "Localisation"
        ])
        
        # Configuration du tableau
        self.reservations_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.reservations_table.setSortingEnabled(True)
        self.reservations_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.reservations_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.reservations_table.setAlternatingRowColors(True)
        
        res_layout.addWidget(self.reservations_table)

        # Label d'info si vide
        self.reservations_empty_label = QLabel("")
        self.reservations_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        res_layout.addWidget(self.reservations_empty_label)

        # Bouton pour prolonger les réservations
        self.btn_prolonger_reservation = QPushButton("Prolonger la réservation")
        self.btn_prolonger_reservation.setFixedHeight(40)
        self.btn_prolonger_reservation.clicked.connect(self.on_prolonger_reservation_clicked)
        res_layout.addWidget(self.btn_prolonger_reservation)

        group_box.setLayout(res_layout)
        layout.addWidget(group_box)

        # Remplir la table
        self.update_reservations()

    def update_reservations(self):
        """Met à jour le tableau des réservations"""
        try:
            reservations = self.get_current_reservations()
            self.reservations_table.setRowCount(len(reservations))
            
            # Cacher la colonne ID
            self.reservations_table.setColumnHidden(0, True)
            
            for row, reservation in enumerate(reservations):
                # Créer de NOUVEAUX items pour chaque ligne
                items = [
                    QTableWidgetItem(str(reservation.get('id_reservation', ''))),
                    QTableWidgetItem(reservation.get('titre', '')),
                    QTableWidgetItem(reservation.get('type_ressource', '')),
                    QTableWidgetItem(reservation.get('date_reservation', '')),
                    QTableWidgetItem(reservation.get('date_expiration', '')),
                    QTableWidgetItem(reservation.get('localisation', ''))
                ]
                
                # Rendre tous les items non éditables
                for item in items:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                
                # Assigner les items aux colonnes
                for col, item in enumerate(items):
                    self.reservations_table.setItem(row, col, item)
            
            # Afficher un message si aucune réservation
            if len(reservations) == 0:
                self.reservations_empty_label.setText("Aucune réservation en cours")
            else:
                self.reservations_empty_label.setText(f"{len(reservations)} réservation(s) en cours")
                    
        except Exception as e:
            logger.error(f"Erreur lors du chargement des réservations: {e}")
            self.reservations_empty_label.setText("Erreur lors du chargement")
    
    def annuler_reservation_db(self, reservation_info):
        """Annule la réservation dans la base de données"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Mettre à jour le statut de la réservation
            cursor.execute("""
                UPDATE reservations 
                SET statut = 'annulée', date_annulation_reservation = datetime('now'), donnee_scannee = 'non'
                WHERE id_reservation = ?
            """, (reservation_info['id_reservation'],))
            
            cursor.execute("""
                UPDATE ressources 
                SET statut_general = 'disponible' 
                WHERE id_ressource = ? AND statut_general = 'reservé'
            """, (reservation_info.get('ressource_id'),))
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            logger.error("Erreur lors de l'annulation de la réservation:", e)
            return False

    def on_annuler_reservation_clicked(self):
        """Gère le clic sur Annuler la réservation"""
        current_row = self.get_current_reservation_row()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner une réservation à annuler.")
            return

        reservation_info = self.get_reservation_info(current_row)
        if not reservation_info:
            QMessageBox.warning(self, "Erreur", "Impossible de récupérer les informations de la réservation.")
            return

        # Vérifier si l'utilisateur peut annuler cette réservation
        user_type = self.user_data.get('type_utilisateur', '').lower()
        reservation_user_id = None
        
        if user_type in ('élève', 'eleve'):
            reservation_user_id = reservation_info.get('eleve_id')
        elif user_type in ('enseignant', 'personnel'):
            reservation_user_id = reservation_info.get('utilisateur_id')
        else:  # Admin
            reservation_user_id = reservation_info.get('admin_id')

        current_user_id = self.user_data.get('id_utilisateur') or self.user_data.get('id_eleve') or self.user_data.get('id_admin')
        
        # la réservation n'appartient pas à l'utilisateur
        if reservation_user_id != current_user_id:
            QMessageBox.warning(self, "Non autorisé", "Vous ne pouvez annuler que vos propres réservations.")
            return

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Confirmation d'annulation")
        msg_box.setText(f"Êtes-vous sûr de vouloir annuler la réservation de '{reservation_info.get('titre', '')}' ?")
        msg_box.setIcon(QMessageBox.Icon.Question)
        btn_oui = msg_box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_non = msg_box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(btn_non)
        msg_box.exec()

        if msg_box.clickedButton() == btn_oui:


            if self.annuler_reservation_db(reservation_info):
                QMessageBox.information(self, "Succès", "Réservation annulée avec succès.")
                self.update_reservations()  # Recharger les données
            else:
                QMessageBox.critical(self, "Erreur", "Erreur lors de l'annulation de la réservation.")
        self.update_reservations()
    
    def refresh_reservations_table(self):
        """Actualise le tableau des réservations avec les données actuelles"""
        try:
            # Vérifier si la table existe
            if not hasattr(self, 'reservations_table') or self.reservations_table is None:
                logger.warning("Table des réservations non initialisée")
                return
            
            # Récupérer les réservations actuelles
            reservations = self.get_current_reservations()
            
            # Mettre à jour la table
            self.reservations_table.setRowCount(len(reservations))
            
            if reservations:
                for row, res in enumerate(reservations):
                    self.reservations_table.setItem(row, 0, QTableWidgetItem(res['id_reservation']))
                    self.reservations_table.setItem(row, 1, QTableWidgetItem(res['titre']))
                    self.reservations_table.setItem(row, 2, QTableWidgetItem(res['type_ressource']))
                    self.reservations_table.setItem(row, 3, QTableWidgetItem(res['date_reservation']))
                    
                    # Gérer l'affichage de la date d'expiration
                    expiration = "Pas de date en cours" if res['position_file'] > 0 else res['date_expiration']
                    self.reservations_table.setItem(row, 4, QTableWidgetItem(expiration))
                    
                    self.reservations_table.setItem(row, 4, QTableWidgetItem(str(res['position_file'])))
            else:
                # Si pas de réservations, afficher un message dans la première ligne
                self.reservations_table.setRowCount(1)
                item = QTableWidgetItem("Aucune réservation en cours")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.reservations_table.setItem(0, 0, item)
                self.reservations_table.setSpan(0, 0, 1, 5)  # Fusionner les colonnes
            
            # Redimensionner les colonnes si nécessaire
            self.reservations_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            
            logger.debug(f"Tableau des réservations actualisé : {len(reservations)} réservation(s)")
            
        except Exception as e:
            logger.error(f"Erreur lors de l'actualisation du tableau des réservations: {e}")

    def load_reservations_data(self):
        """Recharge les données des réservations et actualise l'affichage"""
        try:
            # Actualiser le tableau des réservations s'il existe
            if hasattr(self, 'reservations_table'):
                self.refresh_reservations_table()
            # Sinon, recréer la section si nécessaire
            elif hasattr(self, 'create_reservations_section'):
                # Vous devrez peut-être passer le layout parent approprié
                # Cette partie dépend de votre structure d'interface
                pass
                
        except Exception as e:
            logger.error(f"Erreur lors du chargement des réservations: {e}")
        # Méthode pour obtenir la section actuelle

    def get_current_reservations(self):
        """Récupère les réservations en cours"""
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            user_type = (self.user_data.get('type_utilisateur') or '').lower()
            where_clauses = ["r.statut = 'en cours'"]
            params = []

            # Identifier l'utilisateur actuel
            if user_type in ('élève', 'eleve'):
                id_eleve = self.user_data.get('id_eleve')
                if id_eleve:
                    where_clauses.append("r.eleve_id = ?")
                    params.append(id_eleve)
            elif user_type in ('enseignant', 'personnel'):
                id_utilisateur = self.user_data.get('id_utilisateur')
                if id_utilisateur:
                    where_clauses.append("r.utilisateur_id = ?")
                    params.append(id_utilisateur)
            else:  # Admin
                id_admin = self.user_data.get('id_admin')
                if id_admin:
                    where_clauses.append("r.admin_id = ?")
                    params.append(id_admin)

            if not params:
                logger.debug(" Aucun ID utilisateur trouvé")
                conn.close()
                return []

            where_sql = " AND ".join(where_clauses)

            query = """
                SELECT 
                    r.id_reservation,
                    res.titre,
                    res.type_ressource,
                    r.date_reservation,
                    r.date_expiration_reservation as date_expiration,
                    (SELECT COUNT(*) FROM reservations r2 
                    WHERE r2.ressource_id = r.ressource_id 
                    AND r2.date_reservation < r.date_reservation 
                    AND r2.statut = 'en cours') as position,
                    res.localisation
                FROM reservations r
                JOIN ressources res ON r.ressource_id = res.id_ressource
                WHERE """ + where_sql + """
                ORDER BY r.date_reservation DESC
            """

            logger.debug("SQL query:", query)
            logger.debug("SQL params:", params)

            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            result = []
            for row in rows:
                position = row['position'] or 0
                date_expiration = row['date_expiration'] or ""
                
                # Si ce n'est pas la première réservation dans la file, la date d'expiration n'est pas pertinente
                if position > 0:
                    date_expiration = f"En attente (position {position + 1})"

                result.append({
                    'id_reservation': row['id_reservation'],
                    'titre': row['titre'] or '',
                    'type_ressource': row['type_ressource'] or '',
                    'date_reservation': row['date_reservation'] or '',
                    'date_expiration': date_expiration,
                    'position': position,
                    'localisation': row['localisation'] or ''
                })

            conn.close()
            return result

        except Exception as e:
            logger.error(f"Erreur récupération réservations: {e}")
            return []

    def on_prolonger_reservation_clicked(self):
        """Gère le clic sur le bouton Prolonger pour les réservations"""
        if not self.verifier_eligibilite_utilisateur("Prolonger une réservation"):
            return
        current_row = self.reservations_table.currentRow()
        if current_row == -1:
            QMessageBox.warning(self, "Aucune sélection", "Veuillez sélectionner une réservation à prolonger.")
            return
            
        reservation_info = self.get_reservation_info(current_row)
        
        # Ouvrir le dialogue de prolongation
        dialog = ProlongerReservationDialog(reservation_info, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.update_reservations()  # Recharger les réservations
        self.update_reservations()

    def get_current_reservation_row(self):
        """Retourne la ligne sélectionnée dans le tableau des réservations"""
        if hasattr(self, 'reservations_table'):
            return self.reservations_table.currentRow()
        return -1

    def get_reservation_info(self, row):
        """Récupère les informations de la réservation sélectionnée"""
        try:
            # Récupérer l'ID depuis la colonne 0 (cachée)
            id_item = self.reservations_table.item(row, 0)
            if not id_item:
                return None
            
            reservation_id = int(id_item.text())
            
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT r.*, res.titre, res.type_ressource,
                    COALESCE(u.nom, el.nom, a.nom) AS nom,
                    COALESCE(u.prenom, el.prenom, a.prenom) AS prenom,
                    u.id_utilisateur, el.id_eleve, a.id_admin
                FROM reservations r
                LEFT JOIN ressources res ON r.ressource_id = res.id_ressource
                LEFT JOIN utilisateurs u ON r.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON r.eleve_id = el.id_eleve
                LEFT JOIN admins a ON r.admin_id = a.id_admin
                WHERE r.id_reservation = ?
            """, (reservation_id,))
            
            result = cursor.fetchone()
            conn.close()
            
            if not result:
                return None
            
            # Convertir en dictionnaire
            columns = [description[0] for description in cursor.description]
            reservation_info = dict(zip(columns, result))
            
            # Ajouter les champs calculés pour compatibilité
            reservation_info['titre'] = reservation_info.get('titre', '')
            reservation_info['date_expiration'] = reservation_info.get('date_expiration_reservation', '')
            
            return reservation_info
            
        except Exception as e:
            logger.error(f"Erreur get_reservation_info: {e}")
            return None

    def refresh_reservations_table(self):
        """Alias pour update_reservations pour la compatibilité"""
        self.update_reservations()

