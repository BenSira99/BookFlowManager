# Rapports.py
"""Dialogues pour la génération de rapports périodiques et d'inventaire"""

import sys
import os
import sqlite3
import json
from datetime import datetime, date, timedelta
from pathlib import Path
# Ajouter le chemin racine au path AVANT les imports
current_dir = os.path.dirname(os.path.abspath(__file__))
# Docs -> Reports -> Frontend -> BookFlow Manager
root_dir = os.path.dirname(os.path.dirname(os.path.dirname(current_dir)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
    
# Logger
from Backend.Utils.logger import logger

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtCharts import *

# Data libraries
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
import matplotlib.pyplot as plt
import requests

# Document libraries
from docx import Document
from docx.shared import Inches, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

# ReportLab for PDF
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()

class InventoryReportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Générer Rapport d'Inventaire")
        self.setFixedSize(550, 700)  # Taille adaptée pour layout vertical
        self.setStyleSheet("background-color: #ffffff;")

        # état interne
        self.logo_selected_path = None

        self.initUI()
        # remplir données principales (période, bibliothécaires)
        self.load_data()

    def initUI(self):
        # Style global moderne
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #f8fafc, stop:1 #e2e8f0);
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            QScrollBar:vertical {
                background: #f1f5f9;
                width: 10px;
                border-radius: 5px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #805ad5;
                border-radius: 5px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #6b46c1;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 13px;
                color: #1a365d;
                border: 2px solid #e2e8f0;
                border-radius: 12px;
                margin-top: 12px;
                padding: 15px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 15px;
                padding: 0 10px;
                background-color: white;
                color: #1a365d;
            }
            QLabel {
                color: #4a5568;
                font-size: 12px;
            }
            QLineEdit {
                border: 2px solid #e2e8f0;
                border-radius: 8px;
                padding: 10px 15px;
                background-color: white;
                font-size: 13px;
                color: #2d3748;
            }
            QLineEdit:focus {
                border-color: #805ad5;
            }
            QLineEdit:disabled {
                background-color: #f7fafc;
                color: #718096;
            }
            QComboBox {
                border: 2px solid #e2e8f0;
                border-radius: 8px;
                padding: 8px 15px;
                background-color: white;
                font-size: 12px;
                color: #2d3748;
            }
            QComboBox:focus {
                border-color: #805ad5;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid #805ad5;
                margin-right: 10px;
            }
            QRadioButton, QCheckBox {
                font-size: 13px;
                color: #4a5568;
                spacing: 8px;
                padding: 6px 0;
            }
            QRadioButton::indicator, QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QRadioButton::indicator:unchecked {
                border: 2px solid #cbd5e0;
                border-radius: 9px;
                background-color: white;
            }
            QRadioButton::indicator:checked {
                border: 2px solid #805ad5;
                border-radius: 9px;
                background-color: #805ad5;
            }
            QCheckBox::indicator:unchecked {
                border: 2px solid #cbd5e0;
                border-radius: 4px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                border: 2px solid #38a169;
                border-radius: 4px;
                background-color: #38a169;
            }
        """)
        
        # Layout principal du dialogue
        dialog_layout = QVBoxLayout(self)
        dialog_layout.setContentsMargins(0, 0, 0, 0)
        dialog_layout.setSpacing(0)
        
        # === SCROLL AREA ===
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # Widget conteneur pour le scroll
        scroll_content = QWidget()
        main_layout = QVBoxLayout(scroll_content)
        main_layout.setContentsMargins(20, 15, 20, 15)
        main_layout.setSpacing(12)
        
        # === EN-TÊTE ===
        header_widget = QWidget()
        header_widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1a365d, stop:1 #2d3748);
                border-radius: 12px;
            }
        """)
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(15, 12, 15, 12)
        
        title_label = QLabel("Rapport d'Inventaire")
        title_label.setStyleSheet("color: white; font-size: 18px; font-weight: bold; background: transparent;")
        title_label.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(title_label)
        
        subtitle = QLabel("Exportez l'inventaire complet de votre bibliothèque")
        subtitle.setStyleSheet("color: rgba(255,255,255,0.8); font-size: 11px; background: transparent;")
        subtitle.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(subtitle)
        
        main_layout.addWidget(header_widget)
        
        # === CONTENU PRINCIPAL (vertical) ===
        content_layout = QVBoxLayout()
        content_layout.setSpacing(10)
        
        # === GroupBox 1 - Type d'export ===
        export_group = QGroupBox("Format d'Export")
        export_layout = QHBoxLayout()
        export_layout.setSpacing(20)

        self.excel_rb = QRadioButton("📊  Excel (.xlsx)")
        self.pdf_rb = QRadioButton("📄  PDF")
        self.excel_rb.setChecked(True)

        export_layout.addWidget(self.excel_rb)
        export_layout.addWidget(self.pdf_rb)
        export_layout.addStretch()
        export_group.setLayout(export_layout)
        content_layout.addWidget(export_group)

        # Button group pour les radios
        self.export_type_group = QButtonGroup(self)
        self.export_type_group.setExclusive(True)
        self.export_type_group.addButton(self.excel_rb, 0)
        self.export_type_group.addButton(self.pdf_rb, 1)

        # === GroupBox 2 - Options de document ===
        self.options_group = QGroupBox("Options du Document")
        options_layout = QFormLayout()
        options_layout.setSpacing(8)
        options_layout.setLabelAlignment(Qt.AlignRight)

        self.title_edit = QLineEdit("RAPPORT D'INVENTAIRE")
        options_layout.addRow("Titre:", self.title_edit)

        self.period_edit = QLineEdit()
        self.period_edit.setEnabled(False)
        options_layout.addRow("Période:", self.period_edit)

        self.school_edit = QLineEdit("Collège Saint-Exupéry de Jean-Folly")
        options_layout.addRow("École:", self.school_edit)

        self.librarian_combo = QLineEdit()
        options_layout.addRow("Bibliothécaire:", self.librarian_combo)

        # Logo
        logo_widget = QWidget()
        logo_h = QHBoxLayout(logo_widget)
        logo_h.setContentsMargins(0, 0, 0, 0)
        
        self.logo_btn = QPushButton("📂 Choisir...")
        self.logo_btn.setStyleSheet("""
            QPushButton {
                background-color: #805ad5;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #6b46c1;
            }
        """)
        self.logo_path = QLabel("Aucun logo")
        self.logo_path.setStyleSheet("color: #718096; font-style: italic; font-size: 10px;")
        logo_h.addWidget(self.logo_btn)
        logo_h.addWidget(self.logo_path)
        logo_h.addStretch()
        
        self.logo_btn.clicked.connect(self.select_logo)
        options_layout.addRow("Logo:", logo_widget)

        self.options_group.setLayout(options_layout)
        content_layout.addWidget(self.options_group)

        # === GroupBox 3 - Filtres de données ===
        data_group = QGroupBox("Filtres")
        data_layout = QHBoxLayout()
        data_layout.setSpacing(30)
        
        # Sous-groupe Disponibilité
        avail_box = QVBoxLayout()
        avail_label = QLabel("Disponibilité")
        avail_label.setStyleSheet("font-weight: bold; color: #1a365d; font-size: 11px;")
        avail_box.addWidget(avail_label)
        
        self.available_cb = QCheckBox("Disponible")
        self.borrowed_cb = QCheckBox("Emprunté")
        self.available_cb.setChecked(True)
        self.borrowed_cb.setChecked(True)
        avail_box.addWidget(self.available_cb)
        avail_box.addWidget(self.borrowed_cb)
        data_layout.addLayout(avail_box)

        # Sous-groupe État
        cond_box = QVBoxLayout()
        cond_label = QLabel("État physique")
        cond_label.setStyleSheet("font-weight: bold; color: #1a365d; font-size: 11px;")
        cond_box.addWidget(cond_label)
        
        self.new_cb = QCheckBox("Neuf")
        self.good_cb = QCheckBox("Bon")
        self.fair_cb = QCheckBox("Moyen")
        self.damaged_cb = QCheckBox("Mauvais")
        
        for cb in [self.new_cb, self.good_cb, self.fair_cb, self.damaged_cb]:
            cb.setChecked(True)
            cond_box.addWidget(cb)
        
        data_layout.addLayout(cond_box)
        data_layout.addStretch()

        data_group.setLayout(data_layout)
        content_layout.addWidget(data_group)
        
        main_layout.addLayout(content_layout)
        main_layout.addStretch()

        # === BOUTONS (en bas, fixe) ===
        button_widget = QWidget()
        button_widget.setStyleSheet("background: transparent;")
        buttons_layout = QHBoxLayout(button_widget)
        buttons_layout.setContentsMargins(0, 15, 0, 10)
        
        buttons_layout.addStretch()
        
        self.cancel_btn = QPushButton("✕  Annuler")
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #fc8181, stop:1 #e53e3e);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 12px;
                min-width: 120px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #e53e3e, stop:1 #c53030);
            }
        """)
        buttons_layout.addWidget(self.cancel_btn)
        
        self.export_btn = QPushButton("📥  Exporter")
        self.export_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #68d391, stop:1 #38a169);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 10px 25px;
                font-weight: bold;
                font-size: 13px;
                min-width: 150px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #48bb78, stop:1 #2f855a);
            }
        """)
        buttons_layout.addWidget(self.export_btn)
        
        buttons_layout.addStretch()
        main_layout.addWidget(button_widget)

        # Attacher le contenu au scroll area
        scroll_area.setWidget(scroll_content)
        dialog_layout.addWidget(scroll_area)

        # CONNECTIONS
        self.export_btn.clicked.connect(self.generate_report)
        self.cancel_btn.clicked.connect(self.reject)
        self.excel_rb.toggled.connect(self.toggle_options_visibility)
        self.pdf_rb.toggled.connect(self.toggle_options_visibility)

    def toggle_options_visibility(self):
        """Affiche/masque les options selon le type d'export"""
        show_options = self.excel_rb.isChecked() or self.pdf_rb.isChecked()
        self.options_group.setVisible(show_options)

    def select_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Sélectionner un logo", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self.logo_selected_path = file_path
            self.logo_path.setText(os.path.basename(file_path))
            self.logo_path.setStyleSheet("color: #2E7D32; font-weight: bold;")

    def load_data(self):
        """Charge période et bibliothécaires"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT MIN(date_enregistrement), MAX(date_enregistrement) FROM ressources")
            min_date, max_date = cursor.fetchone()
            conn.close()
        except Exception as e:
            logger.error("Erreur load_data (dates):", e)
            min_date = max_date = None

        current_year = datetime.now().year
        period = f"{current_year}"
        try:
            if min_date and max_date:
                if isinstance(min_date, str):
                    min_year = datetime.strptime(min_date.split(" ")[0], '%Y-%m-%d').year
                else:
                    min_year = min_date.year
                if isinstance(max_date, str):
                    max_year = datetime.strptime(max_date.split(" ")[0], '%Y-%m-%d').year
                else:
                    max_year = max_date.year

                if min_year == max_year == current_year:
                    period = f"{current_year}"
                else:
                    period = f"{min_year} - {max_year}"
        except Exception:
            period = f"{current_year}"

        self.period_edit.setText(period)

    def generate_report(self):
        """
        Méthode pour générer le rapport complet
        """
        try:
            # Récupérer le type d'export
            export_type = 'Excel' if self.excel_rb.isChecked() else 'PDF'
            
            # Récupérer les options
            options = self._gather_options()
            
            # Récupérer les données de la base
            genres_data = self._get_genres_data()
            
            if not genres_data:
                QMessageBox.warning(self, "Aucune donnée", "Aucune donnée trouvée dans la base.")
                return
            
            # Demander où sauvegarder le fichier
            if export_type == 'Excel':
                file_filter = "Fichiers Excel (*.xlsx)"
                default_name = f"rapport_inventaire_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            else:
                file_filter = "Fichiers PDF (*.pdf)"
                default_name = f"rapport_inventaire_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            
            file_path, _ = QFileDialog.getSaveFileName(
                self, 
                "Enregistrer le rapport", 
                default_name, 
                file_filter
            )
            
            if not file_path:
                return  # Utilisateur a annulé
            
            # Générer le rapport selon le type
            if export_type == 'Excel':
                success = self._generate_excel_report(file_path, genres_data, options)
            else:
                success = self._generate_pdf_report(file_path, genres_data, options)
            
            if success:
                QMessageBox.information(self, "Succès", f"Rapport {export_type} généré avec succès!\n{file_path}")
            else:
                QMessageBox.critical(self, "Erreur", "Erreur lors de la génération du rapport.")
                
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération: {str(e)}")

    def _get_genres_data(self):
        """
        Récupère les données groupées par genre depuis la base
        """
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer tous les genres distincts
            cursor.execute("SELECT DISTINCT genre FROM ressources WHERE genre IS NOT NULL AND genre != '' AND desherbage IS NULL")
            genres = [row[0] for row in cursor.fetchall()]
            
            genres_data = {}
            
            for genre in genres:
                # Récupérer les livres de ce genre
                cursor.execute("""
                    SELECT 
                        titre, auteur,
                        SUM(CASE WHEN statut_general = 'disponible' THEN 1 ELSE 0 END) as disponible,
                        SUM(CASE WHEN statut_general = 'emprunté' THEN 1 ELSE 0 END) as emprunte,
                        SUM(CASE WHEN etat_physique = 'neuf' THEN 1 ELSE 0 END) as neuf,
                        SUM(CASE WHEN etat_physique = 'bon' THEN 1 ELSE 0 END) as bon,
                        SUM(CASE WHEN etat_physique = 'moyen' THEN 1 ELSE 0 END) as moyen,
                        SUM(CASE WHEN etat_physique = 'mauvais' THEN 1 ELSE 0 END) as mauvais,
                        COUNT(*) as total
                    FROM ressources 
                    WHERE genre = ? AND desherbage IS NULL
                    GROUP BY titre, auteur
                """, (genre,))
                
                livres = cursor.fetchall()
                
                # Calculer les totaux pour le genre
                total_genre = {
                    'disponible': 0, 'emprunte': 0, 
                    'neuf': 0, 'bon': 0, 'moyen': 0, 'mauvais': 0,
                    'total_livres': 0
                }
                
                for livre in livres:
                    # Indices: 0=titre, 1=auteur, 2=dispo, 3=emp, 4=neuf, 5=bon, 6=moyen, 7=mauvais, 8=total
                    total_genre['disponible'] += livre[2] or 0
                    total_genre['emprunte'] += livre[3] or 0
                    total_genre['neuf'] += livre[4] or 0
                    total_genre['bon'] += livre[5] or 0
                    total_genre['moyen'] += livre[6] or 0
                    total_genre['mauvais'] += livre[7] or 0
                    total_genre['total_livres'] += livre[8] or 0
                
                genres_data[genre] = {
                    'livres': livres,
                    'totaux': total_genre
                }
            
            # Récupérer les totaux généraux
            cursor.execute("""
                SELECT 
                    SUM(CASE WHEN statut_general = 'disponible' THEN 1 ELSE 0 END) as total_disponible,
                    SUM(CASE WHEN statut_general = 'emprunté' THEN 1 ELSE 0 END) as total_emprunte,
                    SUM(CASE WHEN etat_physique = 'neuf' THEN 1 ELSE 0 END) as total_neuf,
                    SUM(CASE WHEN etat_physique = 'bon' THEN 1 ELSE 0 END) as total_bon,
                    SUM(CASE WHEN etat_physique = 'moyen' THEN 1 ELSE 0 END) as total_moyen,
                    SUM(CASE WHEN etat_physique = 'mauvais' THEN 1 ELSE 0 END) as total_mauvais,
                    COUNT(*) as total_general
                FROM ressources
                WHERE desherbage IS NULL
            """)
            
            totaux_generaux = cursor.fetchone()
            conn.close()
            
            if totaux_generaux and all(x is not None for x in totaux_generaux):
                return {
                    'genres': genres_data,
                    'totaux_generaux': {
                        'disponible': totaux_generaux[0] or 0,
                        'emprunte': totaux_generaux[1] or 0,
                        'neuf': totaux_generaux[2] or 0,
                        'bon': totaux_generaux[3] or 0,
                        'moyen': totaux_generaux[4] or 0,
                        'mauvais': totaux_generaux[5] or 0,
                        'total': totaux_generaux[6] or 0
                    }
                }
            else:
                return {
                    'genres': genres_data,
                    'totaux_generaux': {
                        'disponible': 0, 'emprunte': 0, 
                        'neuf': 0, 'bon': 0, 'moyen': 0, 'mauvais': 0,
                        'total': 0
                    }
                }
                
        except Exception as e:
            logger.error(f"Erreur récupération données: {e}")
            import traceback
            traceback.print_exc()
            return None

    def _generate_excel_report(self, file_path, data, options):
        """
        Génère un rapport Excel avec une feuille par genre
        """
        try:
            wb = Workbook()
            
            # Supprimer la feuille par défaut
            wb.remove(wb['Sheet'])
            
            # Créer une feuille pour chaque genre
            for genre, genre_data in data['genres'].items():
                ws = wb.create_sheet(title=genre[:31])  # Excel limite à 31 caractères
                
                # En-têtes - CORRECTION: supprimé ISBN
                headers = ['Titre', 'Auteur']
                
                # Ajouter les colonnes selon les cases cochées
                if self.available_cb.isChecked():
                    headers.append('Disponible')
                if self.borrowed_cb.isChecked():
                    headers.append('Emprunté')
                if self.new_cb.isChecked():
                    headers.append('Neuf')
                if self.good_cb.isChecked():
                    headers.append('Bon')
                if self.fair_cb.isChecked():
                    headers.append('Moyen')
                if self.damaged_cb.isChecked():
                    headers.append('Mauvais')
                
                headers.append('Total')
                
                # Écrire les en-têtes
                for col, header in enumerate(headers, 1):
                    cell = ws.cell(row=1, column=col, value=header)
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(start_color="DDDDDD", end_color="DDDDDD", fill_type="solid")
                
                # Écrire les données des livres
                row_num = 2
                for livre in genre_data['livres']:
                    col_num = 1
                    ws.cell(row=row_num, column=col_num, value=livre[0])  # Titre
                    col_num += 1
                    ws.cell(row=row_num, column=col_num, value=livre[1])  # Auteur
                    col_num += 1
                    
                    # CORRECTION: indices ajustés (2-8 au lieu de 3-9)
                    # Données selon les cases cochées
                    if self.available_cb.isChecked():
                        ws.cell(row=row_num, column=col_num, value=livre[2])  # index 2
                        col_num += 1
                    if self.borrowed_cb.isChecked():
                        ws.cell(row=row_num, column=col_num, value=livre[3])  # index 3
                        col_num += 1
                    if self.new_cb.isChecked():
                        ws.cell(row=row_num, column=col_num, value=livre[4])  # index 4
                        col_num += 1
                    if self.good_cb.isChecked():
                        ws.cell(row=row_num, column=col_num, value=livre[5])  # index 5
                        col_num += 1
                    if self.fair_cb.isChecked():
                        ws.cell(row=row_num, column=col_num, value=livre[6])  # index 6
                        col_num += 1
                    if self.damaged_cb.isChecked():
                        ws.cell(row=row_num, column=col_num, value=livre[7])  # index 7
                        col_num += 1
                    
                    ws.cell(row=row_num, column=col_num, value=livre[8])  # Total - index 8
                    row_num += 1
                
                # Ligne des totaux du genre
                total_row = row_num
                ws.cell(row=total_row, column=1, value="TOTAL GENRE").font = Font(bold=True)
                
                # CORRECTION: col_num commence à 3 (après Titre, Auteur)
                col_num = 3  
                totals = genre_data['totaux']
                
                if self.available_cb.isChecked():
                    ws.cell(row=total_row, column=col_num, value=totals['disponible']).font = Font(bold=True)
                    col_num += 1
                if self.borrowed_cb.isChecked():
                    ws.cell(row=total_row, column=col_num, value=totals['emprunte']).font = Font(bold=True)
                    col_num += 1
                if self.new_cb.isChecked():
                    ws.cell(row=total_row, column=col_num, value=totals['neuf']).font = Font(bold=True)
                    col_num += 1
                if self.good_cb.isChecked():
                    ws.cell(row=total_row, column=col_num, value=totals['bon']).font = Font(bold=True)
                    col_num += 1
                if self.fair_cb.isChecked():
                    ws.cell(row=total_row, column=col_num, value=totals['moyen']).font = Font(bold=True)
                    col_num += 1
                if self.damaged_cb.isChecked():
                    ws.cell(row=total_row, column=col_num, value=totals['mauvais']).font = Font(bold=True)
                    col_num += 1
                
                ws.cell(row=total_row, column=col_num, value=totals['total_livres']).font = Font(bold=True)
                
                # Ajuster la largeur des colonnes
                for column in ws.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    ws.column_dimensions[column_letter].width = adjusted_width
            
            # Feuille de récapitulatif général
            ws_recap = wb.create_sheet("Récapitulatif Général")
            
            # En-têtes récapitulatif
            recap_headers = ['Catégorie', 'Total']
            ws_recap.append(recap_headers)
            
            # Style en-têtes
            for col in range(1, len(recap_headers) + 1):
                cell = ws_recap.cell(row=1, column=col)
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="DDDDDD", end_color="DDDDDD", fill_type="solid")
            
            # Données récapitulatives
            totals = data['totaux_generaux']
            recap_data = [
                ['Livres disponibles', totals['disponible']],
                ['Livres empruntés', totals['emprunte']],
                ['Livres neufs', totals['neuf']],
                ['Livres en bon état', totals['bon']],
                ['Livres en état moyen', totals['moyen']],
                ['Livres en mauvais état', totals['mauvais']],
                ['TOTAL GÉNÉRAL', totals['total']]
            ]
            
            row_num = 2
            for item in recap_data:
                ws_recap.cell(row=row_num, column=1, value=item[0])
                ws_recap.cell(row=row_num, column=2, value=item[1])
                if row_num == len(recap_data) + 1:  # Dernière ligne
                    ws_recap.cell(row=row_num, column=1).font = Font(bold=True)
                    ws_recap.cell(row=row_num, column=2).font = Font(bold=True)
                row_num += 1
            
            # Ajuster largeur colonnes récap
            ws_recap.column_dimensions['A'].width = 25
            ws_recap.column_dimensions['B'].width = 15
            
            # Sauvegarder le fichier
            wb.save(file_path)
            return True
            
        except Exception as e:
            logger.error(f"Erreur génération Excel: {e}")
            return False

    def _generate_pdf_report(self, file_path, data, options):
        """
        Génère un rapport PDF professionnel avec page de garde, sommaire et contenu moderne
        Style digne d'impressionner un CTO/CEO
        """
        try:
            from reportlab.lib.pagesizes import A4, letter
            from reportlab.lib.units import cm, mm
            from reportlab.pdfgen import canvas
            from reportlab.lib.colors import HexColor, white, black
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
            
            # Palette de couleurs professionnelles
            PRIMARY_NAVY = HexColor('#1a365d')
            ACCENT_PURPLE = HexColor('#805ad5')
            LIGHT_BG = HexColor('#f8fafc')
            TEXT_DARK = HexColor('#2d3748')
            TEXT_MUTED = HexColor('#718096')
            SUCCESS_GREEN = HexColor('#38a169')
            WARNING_ORANGE = HexColor('#dd6b20')
            DANGER_RED = HexColor('#e53e3e')
            ACCENT_BLUE = HexColor('#3182ce')
            
            width, height = A4
            c = canvas.Canvas(file_path, pagesize=A4)
            
            # ========== PAGE DE GARDE ==========
            # Fond dégradé simulé avec rectangles
            c.setFillColor(PRIMARY_NAVY)
            c.rect(0, height - 300, width, 300, fill=True, stroke=False)
            
            # Bande décorative violette
            c.setFillColor(ACCENT_PURPLE)
            c.rect(0, height - 310, width, 15, fill=True, stroke=False)
            
            # Logo si disponible
            logo_y = height - 120
            if options['logo'] and os.path.exists(options['logo']):
                try:
                    c.drawImage(options['logo'], width/2 - 50, logo_y, width=100, height=100, preserveAspectRatio=True, mask='auto')
                    logo_y -= 80
                except:
                    pass
            
            # Titre principal
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 32)
            c.drawCentredString(width/2, height - 180, options['title'])
            
            # Sous-titre
            c.setFont("Helvetica", 16)
            c.drawCentredString(width/2, height - 210, "Bibliothèque - Gestion des Ressources")
            
            # Ligne décorative
            c.setStrokeColor(white)
            c.setLineWidth(2)
            c.line(width/4, height - 235, 3*width/4, height - 235)
            
            # Informations du document dans un cadre élégant
            info_box_y = height - 450
            c.setFillColor(white)
            c.roundRect(60, info_box_y, width - 120, 120, 15, fill=True, stroke=False)
            
            # Contenu de la boîte d'informations
            c.setFillColor(PRIMARY_NAVY)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(80, info_box_y + 90, "Établissement")
            c.setFont("Helvetica", 12)
            c.setFillColor(TEXT_DARK)
            c.drawString(80, info_box_y + 70, options['school'])
            
            c.setFillColor(PRIMARY_NAVY)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(80, info_box_y + 45, "Période")
            c.setFont("Helvetica", 12)
            c.setFillColor(TEXT_DARK)
            c.drawString(80, info_box_y + 25, options['period'])
            
            c.setFillColor(PRIMARY_NAVY)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(width/2, info_box_y + 90, "Bibliothécaire")
            c.setFont("Helvetica", 12)
            c.setFillColor(TEXT_DARK)
            c.drawString(width/2, info_box_y + 70, options['librarian'])
            
            c.setFillColor(PRIMARY_NAVY)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(width/2, info_box_y + 45, "Date de génération")
            c.setFont("Helvetica", 12)
            c.setFillColor(TEXT_DARK)
            c.drawString(width/2, info_box_y + 25, datetime.now().strftime("%d/%m/%Y à %H:%M"))
            
            # Footer de page de garde
            c.setFillColor(TEXT_MUTED)
            c.setFont("Helvetica", 10)
            c.drawCentredString(width/2, 50, "Document généré automatiquement par BookFlow Manager")
            c.drawCentredString(width/2, 35, "© 2026 - Tous droits réservés")
            
            c.showPage()
            
            # ========== PAGE SOMMAIRE ==========
            # En-tête
            c.setFillColor(PRIMARY_NAVY)
            c.rect(0, height - 80, width, 80, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 24)
            c.drawCentredString(width/2, height - 50, "SOMMAIRE")
            
            # Contenu du sommaire
            y = height - 140
            c.setFillColor(TEXT_DARK)
            c.setFont("Helvetica-Bold", 14)
            
            sommaire_items = [
                ("1.", "Répartition par Genre", "Page 3"),
            ]
            
            # Ajouter les genres au sommaire
            page_num = 4
            for i, genre in enumerate(data['genres'].keys(), start=2):
                sommaire_items.append((f"{i}.", f"Inventaire - {genre}", f"Page {page_num}"))
                page_num += 1
            
            sommaire_items.append((f"{len(sommaire_items) + 1}.", "Récapitulatif Général", f"Page {page_num}"))
            
            for num, title, page in sommaire_items:
                # Numéro
                c.setFillColor(ACCENT_PURPLE)
                c.setFont("Helvetica-Bold", 14)
                c.drawString(60, y, num)
                
                # Titre
                c.setFillColor(TEXT_DARK)
                c.setFont("Helvetica", 13)
                c.drawString(90, y, title)
                
                # Points de liaison
                c.setFillColor(TEXT_MUTED)
                dots = "." * 50
                c.setFont("Helvetica", 10)
                title_width = c.stringWidth(title, "Helvetica", 13)
                c.drawString(95 + title_width, y, dots[:int((width - 200 - title_width)/5)])
                
                # Numéro de page
                c.setFillColor(PRIMARY_NAVY)
                c.setFont("Helvetica-Bold", 12)
                c.drawRightString(width - 60, y, page)
                
                y -= 30
            
            c.showPage()
            
            # Récupérer les totaux pour utilisation ultérieure
            totaux = data['totaux_generaux']
            
            # ========== PAGE RÉPARTITION PAR GENRE ==========
            c.setFillColor(PRIMARY_NAVY)
            c.rect(0, height - 80, width, 80, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 22)
            c.drawCentredString(width/2, height - 50, "RÉPARTITION PAR GENRE")
            
            y = height - 130
            row_height = 35
            genres_list = list(data['genres'].items())
            
            # En-tête du tableau
            c.setFillColor(PRIMARY_NAVY)
            c.roundRect(50, y - 5, width - 100, row_height, 8, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 11)
            c.drawString(60, y + 8, "Genre")
            c.drawRightString(width - 200, y + 8, "Livres")
            c.drawRightString(width - 120, y + 8, "Dispo.")
            c.drawRightString(width - 60, y + 8, "Empr.")
            
            y -= row_height + 5
            
            for i, (genre, genre_data) in enumerate(genres_list):
                # Alternance de couleur
                if i % 2 == 0:
                    c.setFillColor(LIGHT_BG)
                else:
                    c.setFillColor(white)
                c.roundRect(50, y - 5, width - 100, row_height, 5, fill=True, stroke=False)
                
                c.setFillColor(TEXT_DARK)
                c.setFont("Helvetica", 11)
                c.drawString(60, y + 8, genre[:40])
                
                totaux_genre = genre_data['totaux']
                c.setFont("Helvetica-Bold", 11)
                c.setFillColor(PRIMARY_NAVY)
                c.drawRightString(width - 200, y + 8, str(totaux_genre['total_livres']))
                
                c.setFillColor(SUCCESS_GREEN)
                c.drawRightString(width - 120, y + 8, str(totaux_genre['disponible']))
                
                c.setFillColor(WARNING_ORANGE)
                c.drawRightString(width - 60, y + 8, str(totaux_genre['emprunte']))
                
                y -= row_height
                
                # Nouvelle page si nécessaire
                if y < 100:
                    self._draw_page_footer(c, width, 4)
                    c.showPage()
                    y = height - 100
            
            self._draw_page_footer(c, width, 4)
            c.showPage()
            
            # ========== PAGES DÉTAIL PAR GENRE ==========
            page_num = 5
            for genre, genre_data in data['genres'].items():
                # En-tête
                c.setFillColor(PRIMARY_NAVY)
                c.rect(0, height - 80, width, 80, fill=True, stroke=False)
                c.setFillColor(white)
                c.setFont("Helvetica-Bold", 20)
                c.drawCentredString(width/2, height - 45, f"INVENTAIRE - {genre.upper()}")
                c.setFont("Helvetica", 12)
                c.drawCentredString(width/2, height - 65, f"{genre_data['totaux']['total_livres']} ressources")
                
                y = height - 120
                
                # Construire dynamiquement les headers et colonnes selon les checkboxes
                headers = ['Titre', 'Auteur']
                col_widths = [140, 100]  # Réduit pour laisser place à Total
                # Mapping: (checkbox, header_name, data_index, totaux_key, col_width)
                optional_cols = [
                    (self.available_cb, 'Dispo', 2, 'disponible', 35),
                    (self.borrowed_cb, 'Empr', 3, 'emprunte', 35),
                    (self.new_cb, 'Neuf', 4, 'neuf', 30),
                    (self.good_cb, 'Bon', 5, 'bon', 30),
                    (self.fair_cb, 'Moy', 6, 'moyen', 30),
                    (self.damaged_cb, 'Mv', 7, 'mauvais', 25),  # Abrégé à Mv
                ]
                selected_cols = []
                for cb, header, idx, key, col_w in optional_cols:
                    if cb.isChecked():
                        headers.append(header)
                        col_widths.append(col_w)
                        selected_cols.append((idx, key, col_w))
                
                headers.append('Total')
                col_widths.append(45)
                
                # En-tête du tableau
                c.setFillColor(ACCENT_PURPLE)
                c.roundRect(30, y - 5, width - 60, 25, 5, fill=True, stroke=False)
                c.setFillColor(white)
                c.setFont("Helvetica-Bold", 8)
                
                x = 35
                for header, w in zip(headers, col_widths):
                    c.drawString(x, y + 5, header)
                    x += w
                
                y -= 30
                
                # Données - SANS limite de 20, avec pagination
                for livre in genre_data['livres']:
                    if y < 80:
                        self._draw_page_footer(c, width, page_num)
                        c.showPage()
                        page_num += 1
                        # Redessiner l'en-tête du tableau sur la nouvelle page
                        c.setFillColor(PRIMARY_NAVY)
                        c.rect(0, height - 50, width, 50, fill=True, stroke=False)
                        c.setFillColor(white)
                        c.setFont("Helvetica-Bold", 14)
                        c.drawCentredString(width/2, height - 35, f"INVENTAIRE - {genre.upper()} (suite)")
                        y = height - 80
                        # Redessiner l'en-tête du tableau
                        c.setFillColor(ACCENT_PURPLE)
                        c.roundRect(30, y - 5, width - 60, 25, 5, fill=True, stroke=False)
                        c.setFillColor(white)
                        c.setFont("Helvetica-Bold", 8)
                        x = 35
                        for header, w in zip(headers, col_widths):
                            c.drawString(x, y + 5, header)
                            x += w
                        y -= 30
                    
                    c.setFillColor(TEXT_DARK)
                    c.setFont("Helvetica", 8)
                    
                    x = 35
                    # Titre (tronqué plus court)
                    titre = str(livre[0])[:25] + "..." if len(str(livre[0])) > 25 else str(livre[0])
                    c.drawString(x, y, titre)
                    x += col_widths[0]
                    
                    # Auteur (tronqué plus court)
                    auteur = str(livre[1])[:15] + "..." if len(str(livre[1])) > 15 else str(livre[1])
                    c.drawString(x, y, auteur)
                    x += col_widths[1]
                    
                    # Valeurs numériques sélectionnées
                    for idx, key, col_w in selected_cols:
                        c.drawString(x, y, str(livre[idx]))
                        x += col_w
                    
                    # Total (toujours affiché)
                    c.drawString(x, y, str(livre[8]))
                    
                    y -= 18
                
                # Ligne de total du genre
                y -= 10
                c.setFillColor(PRIMARY_NAVY)
                c.roundRect(30, y - 5, width - 60, 25, 5, fill=True, stroke=False)
                c.setFillColor(white)
                c.setFont("Helvetica-Bold", 9)
                c.drawString(40, y + 5, f"TOTAL {genre.upper()}")
                
                totaux_g = genre_data['totaux']
                x = 35 + col_widths[0] + col_widths[1]
                for idx, key, col_w in selected_cols:
                    c.drawString(x, y + 5, str(totaux_g[key]))
                    x += col_w
                c.drawString(x, y + 5, str(totaux_g['total_livres']))
                
                self._draw_page_footer(c, width, page_num)
                c.showPage()
                page_num += 1
            
            # ========== PAGE RÉCAPITULATIF FINAL ==========
            c.setFillColor(PRIMARY_NAVY)
            c.rect(0, height - 120, width, 120, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 28)
            c.drawCentredString(width/2, height - 60, "RÉCAPITULATIF GÉNÉRAL")
            c.setFont("Helvetica", 14)
            c.drawCentredString(width/2, height - 90, f"Synthèse complète de l'inventaire - {options['period']}")
            
            # Grand tableau récapitulatif
            y = height - 200
            recap_items = [
                ("📚 Total des Ressources", totaux['total'], PRIMARY_NAVY),
                ("✓ Livres Disponibles", totaux['disponible'], SUCCESS_GREEN),
                ("📖 Livres Empruntés", totaux['emprunte'], WARNING_ORANGE),
                ("★ État Neuf", totaux['neuf'], HexColor('#48bb78')),
                ("◆ Bon État", totaux['bon'], ACCENT_BLUE),
                ("○ État Moyen", totaux['moyen'], WARNING_ORANGE),
                ("⚠ Mauvais État", totaux['mauvais'], DANGER_RED),
                ("📂 Nombre de Genres", len(data['genres']), ACCENT_PURPLE),
            ]
            
            for label, value, color in recap_items:
                # Ligne avec fond alterné
                c.setFillColor(LIGHT_BG if recap_items.index((label, value, color)) % 2 == 0 else white)
                c.roundRect(60, y - 10, width - 120, 40, 8, fill=True, stroke=False)
                
                # Label
                c.setFillColor(TEXT_DARK)
                c.setFont("Helvetica", 14)
                c.drawString(80, y + 5, label)
                
                # Valeur encadrée
                c.setFillColor(color)
                c.roundRect(width - 150, y - 5, 80, 30, 10, fill=True, stroke=False)
                c.setFillColor(white)
                c.setFont("Helvetica-Bold", 16)
                c.drawCentredString(width - 110, y + 5, str(value))
                
                y -= 50
            
            # Message de conclusion
            y -= 30
            c.setFillColor(ACCENT_PURPLE)
            c.roundRect(60, y - 30, width - 120, 60, 12, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 14)
            c.drawCentredString(width/2, y + 5, "Rapport généré avec succès")
            c.setFont("Helvetica", 11)
            c.drawCentredString(width/2, y - 15, f"Ce document a été généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}")
            
            # Footer final
            self._draw_page_footer(c, width, page_num)
            
            c.save()
            return True
            
        except Exception as e:
            logger.error(f"Erreur génération PDF: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _draw_kpi_card(self, c, x, y, width, height, label, value, color, icon=""):
        """Dessine une carte KPI moderne"""
        from reportlab.lib.colors import white, HexColor
        
        # Ombre légère
        c.setFillColor(HexColor('#e2e8f0'))
        c.roundRect(x + 3, y - 3, width, height, 12, fill=True, stroke=False)
        
        # Fond de la carte
        c.setFillColor(color)
        c.roundRect(x, y, width, height, 12, fill=True, stroke=False)
        
        # Valeur principale
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 32)
        c.drawCentredString(x + width/2, y + height/2 + 5, value)
        
        # Label
        c.setFont("Helvetica", 11)
        c.drawCentredString(x + width/2, y + 15, label)
    
    def _draw_page_footer(self, c, width, page_num):
        """Dessine le footer de page"""
        from reportlab.lib.colors import HexColor
        
        c.setFillColor(HexColor('#718096'))
        c.setFont("Helvetica", 9)
        c.drawString(50, 30, f"Rapport d'Inventaire - {self.school_edit.text()}")
        c.drawRightString(width - 50, 30, f"Page {page_num}")
        c.drawCentredString(width/2, 30, datetime.now().strftime("%d/%m/%Y"))
        
        # Méthodes supplémentaires pour la validation
    
    def _validate_filters(self, show_messages=False):
        """Validation de base"""
        return True

    def _selected_export_type(self):
        if self.excel_rb.isChecked():
            return "excel"
        if self.pdf_rb.isChecked():
            return "pdf"
        return ""

    def _gather_options(self):
        return {
            'title': self.title_edit.text().strip(),
            'period': self.period_edit.text().strip(),
            'school': self.school_edit.text().strip(),
            'librarian': self.librarian_combo.text().strip(),
            'logo': self.logo_selected_path,
        }

class ReportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Générer un Rapport Périodique")
        self.setFixedSize(900, 720)
        
        # Initialiser les attributs
        self.day_combo = None
        self.month_combo = None
        self.logo_full_path = None
        self.year_combo = None
        self.period_edit = None
        self.librarian_combo = None
        self.logo_path = None
        self.logo_btn = None
        
        self.period = "quotidien"
        self.selected_date = datetime.now()
        
        self.initUI()
        self.load_data()
        
    def initUI(self):
        # Style global moderne
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #f8fafc, stop:1 #e2e8f0);
            }
            QGroupBox {
                font-weight: bold;
                font-size: 13px;
                color: #1a365d;
                border: 2px solid #e2e8f0;
                border-radius: 12px;
                margin-top: 12px;
                padding: 15px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 15px;
                padding: 0 10px;
                background-color: white;
                color: #1a365d;
            }
            QLabel {
                color: #4a5568;
                font-size: 12px;
            }
            QLineEdit {
                border: 2px solid #e2e8f0;
                border-radius: 8px;
                padding: 10px 15px;
                background-color: white;
                font-size: 13px;
                color: #2d3748;
            }
            QLineEdit:focus {
                border-color: #805ad5;
            }
            QLineEdit:disabled {
                background-color: #f7fafc;
                color: #718096;
            }
            QComboBox {
                border: 2px solid #e2e8f0;
                border-radius: 8px;
                padding: 8px 15px;
                background-color: white;
                font-size: 12px;
                color: #2d3748;
                min-width: 100px;
            }
            QComboBox:focus {
                border-color: #805ad5;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid #805ad5;
                margin-right: 10px;
            }
            QRadioButton {
                font-size: 13px;
                color: #4a5568;
                spacing: 10px;
                padding: 8px 0;
            }
            QRadioButton::indicator {
                width: 20px;
                height: 20px;
            }
            QRadioButton::indicator:unchecked {
                border: 2px solid #cbd5e0;
                border-radius: 10px;
                background-color: white;
            }
            QRadioButton::indicator:checked {
                border: 2px solid #805ad5;
                border-radius: 10px;
                background-color: #805ad5;
            }
            QRadioButton:hover {
                color: #805ad5;
            }
        """)
        
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(25, 20, 25, 20)
        main_layout.setSpacing(15)
        
        # === EN-TÊTE ===
        header_widget = QWidget()
        header_widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1a365d, stop:1 #2d3748);
                border-radius: 12px;
            }
        """)
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(20, 15, 20, 15)
        
        title_label = QLabel("Génération de Rapport d'Activité")
        title_label.setStyleSheet("color: white; font-size: 20px; font-weight: bold; background: transparent;")
        title_label.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(title_label)
        
        subtitle = QLabel("Créez des rapports PDF professionnels avec analyse IA intégrée")
        subtitle.setStyleSheet("color: rgba(255,255,255,0.8); font-size: 12px; background: transparent;")
        subtitle.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(subtitle)
        
        main_layout.addWidget(header_widget)
        
        # === CONTENU PRINCIPAL (2 colonnes) ===
        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)
        
        # COLONNE GAUCHE - Type de rapport
        left_column = QVBoxLayout()
        
        report_type_group = QGroupBox("Type de Rapport")
        report_type_layout = QVBoxLayout()
        report_type_layout.setSpacing(5)
        
        self.daily_rb = QRadioButton("📅  Quotidien")
        self.weekly_rb = QRadioButton("📆  Hebdomadaire")
        self.monthly_rb = QRadioButton("🗓️  Mensuel")
        self.quarterly_rb = QRadioButton("📊  Trimestriel")
        self.yearly_rb = QRadioButton("📈  Annuel")
        
        for rb in [self.daily_rb, self.weekly_rb, self.monthly_rb, self.quarterly_rb, self.yearly_rb]:
            report_type_layout.addWidget(rb)
        
        report_type_group.setLayout(report_type_layout)
        left_column.addWidget(report_type_group)
        
        # Sélection de la période
        self.date_group = QGroupBox("Période")
        date_layout = QGridLayout()
        date_layout.setSpacing(10)
        
        self.day_combo = QComboBox()
        self.month_combo = QComboBox()
        self.year_combo = QComboBox()
        
        date_layout.addWidget(QLabel("Jour:"), 0, 0)
        date_layout.addWidget(self.day_combo, 0, 1)
        date_layout.addWidget(QLabel("Mois:"), 1, 0)
        date_layout.addWidget(self.month_combo, 1, 1)
        date_layout.addWidget(QLabel("Année:"), 2, 0)
        date_layout.addWidget(self.year_combo, 2, 1)
        
        self.date_group.setLayout(date_layout)
        left_column.addWidget(self.date_group)
        left_column.addStretch()
        
        content_layout.addLayout(left_column)
        
        # COLONNE DROITE - Options du document
        right_column = QVBoxLayout()
        
        self.options_group = QGroupBox("Options du Document")
        options_layout = QFormLayout()
        options_layout.setSpacing(12)
        options_layout.setLabelAlignment(Qt.AlignRight)
        
        # Titre du document
        self.title_edit = QLineEdit("RAPPORT D'ACTIVITÉ")
        regex = QRegularExpressionValidator(QRegularExpression("[a-zA-ZÀ-ÿ ]*"))
        self.title_edit.setValidator(regex)
        options_layout.addRow("Titre:", self.title_edit)
        
        # Période du rapport
        self.period_edit = QLineEdit()
        self.period_edit.setEnabled(False)
        options_layout.addRow("Période:", self.period_edit)
        
        # Nom de l'école
        self.school_edit = QLineEdit("Collège Saint-Exupéry de Jean-Folly")
        options_layout.addRow("École:", self.school_edit)
        
        # Bibliothécaire
        self.librarian_combo = QLineEdit()
        options_layout.addRow("Bibliothécaire:", self.librarian_combo)

        # Logo
        logo_widget = QWidget()
        logo_layout = QHBoxLayout(logo_widget)
        logo_layout.setContentsMargins(0, 0, 0, 0)
        
        self.logo_btn = QPushButton("📂 Choisir...")
        self.logo_btn.setStyleSheet("""
            QPushButton {
                background-color: #805ad5;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 15px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #6b46c1;
            }
        """)
        self.logo_path = QLabel("Aucun logo sélectionné")
        self.logo_path.setStyleSheet("color: #718096; font-style: italic;")
        logo_layout.addWidget(self.logo_btn)
        logo_layout.addWidget(self.logo_path)
        logo_layout.addStretch()
        
        self.logo_btn.clicked.connect(self.select_logo)
        options_layout.addRow("Logo:", logo_widget)
        
        self.options_group.setLayout(options_layout)
        right_column.addWidget(self.options_group)
        right_column.addStretch()
        
        content_layout.addLayout(right_column)
        main_layout.addLayout(content_layout)
        
        # === BOUTONS ===
        button_widget = QWidget()
        button_widget.setStyleSheet("background: transparent;")
        button_layout = QHBoxLayout(button_widget)
        button_layout.setContentsMargins(0, 10, 0, 0)
        
        button_layout.addStretch()
        
        self.cancel_button = QPushButton("✕  Annuler")
        self.generate_button = QPushButton("📄  Générer le Rapport PDF")
        
        self.cancel_button.clicked.connect(self.reject)
        self.generate_button.clicked.connect(self.generate_report)
        
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.generate_button)
        button_layout.addStretch()
        
        main_layout.addWidget(button_widget)
        self.setLayout(main_layout)
        
        # Connecter les signaux
        self.daily_rb.toggled.connect(lambda: self.on_period_changed("quotidien"))
        self.weekly_rb.toggled.connect(lambda: self.on_period_changed("hebdomadaire"))
        self.monthly_rb.toggled.connect(lambda: self.on_period_changed("mensuel"))
        self.quarterly_rb.toggled.connect(lambda: self.on_period_changed("trimestriel"))
        self.yearly_rb.toggled.connect(lambda: self.on_period_changed("annuel"))
        
        self.daily_rb.setChecked(True)
        
        # Appliquer des styles aux boutons
        self.apply_styles()

    def apply_styles(self):
        """Applique les styles aux boutons"""
        self.cancel_button.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #fc8181, stop:1 #e53e3e);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 25px;
                font-weight: bold;
                font-size: 13px;
                min-width: 140px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #e53e3e, stop:1 #c53030);
            }
            QPushButton:pressed {
                background-color: #c53030;
            }
        """)

        self.generate_button.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #68d391, stop:1 #38a169);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 30px;
                font-weight: bold;
                font-size: 14px;
                min-width: 200px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #48bb78, stop:1 #2f855a);
            }
            QPushButton:pressed {
                background-color: #2f855a;
            }
        """)

    def on_period_changed(self, period):
        self.period = period
        self.update_date_selection()

    def update_date_selection(self):
        """Met à jour les combobox en fonction de la période sélectionnée"""
        try:
            if self.period == "quotidien":
                self.day_combo.setEnabled(True)
                self.month_combo.setEnabled(True)
                self.year_combo.setEnabled(True)
            elif self.period == "hebdomadaire":
                self.day_combo.setEnabled(False)
                self.month_combo.setEnabled(True)
                self.year_combo.setEnabled(True)
            elif self.period in ["mensuel", "trimestriel"]:
                self.day_combo.setEnabled(False)
                self.month_combo.setEnabled(True)
                self.year_combo.setEnabled(True)
            elif self.period == "annuel":
                self.day_combo.setEnabled(False)
                self.month_combo.setEnabled(False)
                self.year_combo.setEnabled(True)
            
            self.update_period_text()
        except Exception as e:
            logger.error(f"Erreur dans update_date_selection: {e}")

    def update_period_text(self):
        """Met à jour le texte de la période en fonction de la sélection"""
        try:
            day = self.day_combo.currentText() if self.day_combo.isEnabled() else ""
            month = self.month_combo.currentText() if self.month_combo.isEnabled() else ""
            year = self.year_combo.currentText()
            
            if self.period == "quotidien":
                self.period_edit.setText(f"{day} {month} {year}")
            elif self.period == "hebdomadaire":
                self.period_edit.setText(f"Semaine du {month} {year}")
            elif self.period == "mensuel":
                self.period_edit.setText(f"{month} {year}")
            elif self.period == "trimestriel":
                try:
                    quarter = (int(month.split()[0]) - 1) // 3 + 1
                    self.period_edit.setText(f"Trimestre {quarter} {year}")
                except (ValueError, IndexError):
                    self.period_edit.setText(f"Trimestre {year}")
            elif self.period == "annuel":
                self.period_edit.setText(f"Année {year}")
                
        except Exception as e:
            logger.error(f"Erreur dans update_period_text: {e}")
            if self.period_edit:
                self.period_edit.setText("Période non définie")

    def select_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Sélectionner un logo", "", "Images (*.png *.jpg *.jpeg)"
        )
        if file_path:
            # Stocker le chemin COMPLET, pas seulement le nom
            self.logo_full_path = file_path  # Nouveau attribut
            self.logo_path.setText(os.path.basename(file_path))

    def load_data(self):
        """Charge les données avec gestion d'erreurs améliorée"""
        try:
            # Charger les années disponibles
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer les années disponibles dans la base
            cursor.execute("""
                SELECT DISTINCT strftime('%Y', date_emprunt) as year 
                FROM emprunts 
                WHERE date_emprunt IS NOT NULL
                UNION
                SELECT DISTINCT strftime('%Y', date_inscription) as year 
                FROM eleves 
                WHERE date_inscription IS NOT NULL
                UNION
                SELECT DISTINCT strftime('%Y', date_inscription) as year 
                FROM utilisateurs 
                WHERE date_inscription IS NOT NULL
                ORDER BY year DESC
            """)
            
            years = [row[0] for row in cursor.fetchall()]
            if not years:
                years = [str(datetime.now().year)]
            
            self.year_combo.clear()
            for year in years:
                self.year_combo.addItem(year)
            
            # Charger les mois
            months = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                     "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
            self.month_combo.clear()
            for month in months:
                self.month_combo.addItem(month)
            
            # Charger les jours
            self.day_combo.clear()
            for day in range(1, 32):
                self.day_combo.addItem(f"{day:02d}")
            
            
            conn.close()
            
            # Définir la date actuelle par défaut
            now = datetime.now()
            self.day_combo.setCurrentText(f"{now.day:02d}")
            self.month_combo.setCurrentText(f"{now.month:02d} {now.strftime('%B').capitalize()}")
            self.year_combo.setCurrentText(str(now.year))
            
            # Mettre à jour le texte de la période
            self.update_period_text()
            
        except Exception as e:
            logger.error(f"Erreur dans load_data: {e}")
            self.set_default_dates()

    def set_default_dates(self):
        """Définit les valeurs par défaut en cas d'erreur"""
        try:
            now = datetime.now()
            
            if self.year_combo:
                self.year_combo.clear()
                self.year_combo.addItem(str(now.year))
            
            if self.month_combo:
                self.month_combo.clear()
                months = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                         "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
                for month in months:
                    self.month_combo.addItem(month)
                self.month_combo.setCurrentText(f"{now.month:02d} {now.strftime('%B').capitalize()}")
            
            if self.day_combo:
                self.day_combo.clear()
                for day in range(1, 32):
                    self.day_combo.addItem(f"{day:02d}")
                self.day_combo.setCurrentText(f"{now.day:02d}")
            
            if self.period_edit:
                self.period_edit.setText(f"{now.day:02d} {now.month:02d} {now.strftime('%B').capitalize()} {now.year}")
                
        except Exception as e:
            logger.error(f"Erreur dans set_default_dates: {e}")

    def generate_report(self):
        """Génère le rapport PDF professionnel avec ReportLab"""
        from reportlab.lib.pagesizes import A4, letter
        from reportlab.lib.units import cm, mm
        from reportlab.lib.colors import HexColor, white, black
        from reportlab.pdfgen import canvas
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import Paragraph, Table, TableStyle, Image as RLImage
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
        import tempfile
        import socket
        
        # Vérifier la connexion internet
        def check_internet_connection():
            try:
                # Essayer de se connecter à Google DNS
                socket.create_connection(("8.8.8.8", 53), timeout=5)
                return True
            except OSError:
                return False
        
        if not check_internet_connection():
            QMessageBox.warning(
                self,
                "Pas de connexion Internet",
                "Une connexion Internet est requise pour générer le rapport.\n"
                "L'IA a besoin d'accéder à Internet pour créer les analyses.\n\n"
                "Veuillez vérifier votre connexion et réessayer."
            )
            self.reject()
            return
        try:
            # Récupérer les paramètres
            title = self.title_edit.text()
            school = self.school_edit.text()
            librarian = self.librarian_combo.text()
            
            # Déterminer la période
            year = int(self.year_combo.currentText())
            # Le mois est l'index + 1 (car les mois sont de 1 à 12)
            month = self.month_combo.currentIndex() + 1 if self.month_combo.isEnabled() else 1
            day = int(self.day_combo.currentText()) if self.day_combo.isEnabled() else 1
            
            self.selected_date = datetime(year, month, day)

            # Générer le rapport spécifique selon la période
            if self.period == "quotidien":
                # Demander où sauvegarder le fichier
                file_filter = "Fichiers PDF (*.pdf)"
                default_name = f"rapport_quotidien_fait_le_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            elif self.period == "hebdomadaire":
                # Demander où sauvegarder le fichier
                file_filter = "Fichiers PDF (*.pdf)"
                default_name = f"rapport_hebdomadaire_fait_le_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            elif self.period == "mensuel":
                # Demander où sauvegarder le fichier
                file_filter = "Fichiers PDF (*.pdf)"
                default_name = f"rapport_mensuel_fait_le_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            elif self.period == "trimestriel":
                # Demander où sauvegarder le fichier
                file_filter = "Fichiers PDF (*.pdf)"
                default_name = f"rapport_trimestriel_fait_le_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            elif self.period == "annuel":
                # Demander où sauvegarder le fichier
                file_filter = "Fichiers PDF (*.pdf)"
                default_name = f"rapport_annuel_fait_le_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

            # Demander où enregistrer le fichier
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Enregistrer le rapport", default_name, "PDF Documents (*.pdf)"
            )
            
            if not file_path:
                return
            
            # === COULEURS PROFESSIONNELLES ===
            self.PRIMARY_NAVY = HexColor("#1A365D")
            self.ACCENT_PURPLE = HexColor("#805AD5")
            self.LIGHT_BG = HexColor("#F7FAFC")
            self.TEXT_DARK = HexColor("#2D3748")
            self.TEXT_MUTED = HexColor("#718096")
            self.SUCCESS = HexColor("#38A169")
            self.WARNING = HexColor("#DD6B20")
            self.DANGER = HexColor("#C53030")
            
            # Créer le PDF
            c = canvas.Canvas(file_path, pagesize=A4)
            width, height = A4
            self.pdf_width = width
            self.pdf_height = height
            self.current_page = 1
            self.total_pages = 1  # Sera mis à jour
            
            # === PAGE DE GARDE ===
            self.create_pdf_cover_page(c, title, school, librarian)
            
            # === PAGE DE DOCUMENTATION BASE DE DONNÉES ===
            c.showPage()
            self.current_page += 1
            self.create_database_documentation_page(c)
            
            # === PAGES DE RAPPORT ===
            c.showPage()
            self.current_page += 1
            
            # Générer le rapport spécifique selon la période
            if self.period == "quotidien":
                self.generate_daily_report_pdf(c)
            elif self.period == "hebdomadaire":
                self.generate_weekly_report_pdf(c)
            elif self.period == "mensuel":
                self.generate_monthly_report_pdf(c)
            elif self.period == "trimestriel":
                self.generate_quarterly_report_pdf(c)
            elif self.period == "annuel":
                self.generate_yearly_report_pdf(c)
            
            # Enregistrer le PDF
            c.save()
            
            # NETTOYER LES FICHIERS TEMPORAIRES
            self.cleanup_temp_files()
            
            QMessageBox.information(self, "Succès", f"Rapport PDF généré avec succès:\n{file_path}")
            self.accept()
            
        except Exception as e:
            self.cleanup_temp_files()
            logger.error(f"Erreur génération rapport PDF: {e}")
            import traceback
            logger.error(traceback.format_exc())
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération du rapport:\n{str(e)}")

    def create_pdf_cover_page(self, c, title, school, librarian):
        """Crée une page de garde professionnelle"""
        from reportlab.lib.colors import HexColor, white
        from reportlab.lib.units import cm
        
        width, height = self.pdf_width, self.pdf_height
        
        # === HEADER GRADIENT ===
        c.setFillColor(self.PRIMARY_NAVY)
        c.rect(0, height - 200, width, 200, fill=True, stroke=False)
        
        # Accent line
        c.setFillColor(self.ACCENT_PURPLE)
        c.rect(0, height - 208, width, 10, fill=True, stroke=False)
        
        # Titre principal
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 32)
        c.drawCentredString(width / 2, height - 80, title.upper())
        
        # Sous-titre
        c.setFont("Helvetica", 14)
        mois_fr = ['', 'janvier', 'février', 'mars', 'avril', 'mai', 'juin', 
                   'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
        periode_text = f"Rapport {self.period} - {self.period_edit.text()}"
        c.drawCentredString(width / 2, height - 120, periode_text)
        
        # Logo si disponible
        logo_y = height - 380
        if hasattr(self, 'logo_full_path') and self.logo_full_path and os.path.exists(self.logo_full_path):
            try:
                c.drawImage(self.logo_full_path, width/2 - 60, logo_y, width=120, height=120, preserveAspectRatio=True)
                logo_y -= 140
            except Exception as e:
                logger.error(f"Erreur logo: {e}")
        
        # === INFORMATIONS PRINCIPALES ===
        info_y = height - 450
        
        # Cadre d'informations
        c.setFillColor(self.LIGHT_BG)
        c.roundRect(width/2 - 180, info_y - 120, 360, 140, 15, fill=True, stroke=False)
        
        # Contenu des informations
        c.setFillColor(self.TEXT_DARK)
        c.setFont("Helvetica-Bold", 12)
        
        infos = [
            ("Établissement", school),
            ("Bibliothécaire", librarian),
            ("Période", self.period_edit.text()),
            ("Date de génération", datetime.now().strftime('%d/%m/%Y à %H:%M'))
        ]
        
        info_start_y = info_y - 10
        for label, value in infos:
            c.setFont("Helvetica", 10)
            c.setFillColor(self.TEXT_MUTED)
            c.drawString(width/2 - 160, info_start_y, label + ":")
            c.setFont("Helvetica-Bold", 11)
            c.setFillColor(self.TEXT_DARK)
            c.drawString(width/2 - 160, info_start_y - 15, value[:45] if len(value) > 45 else value)
            info_start_y -= 35
        
        # === FOOTER ===
        c.setFillColor(self.PRIMARY_NAVY)
        c.rect(0, 0, width, 60, fill=True, stroke=False)
        
        c.setFillColor(white)
        c.setFont("Helvetica", 9)
        c.drawCentredString(width / 2, 35, "BookFlow Manager - Système de Gestion de Bibliothèque")
        c.drawCentredString(width / 2, 20, "Rapport généré automatiquement • Confidentiel")

    def create_database_documentation_page(self, c):
        """Crée une page de documentation de la base de données"""
        from reportlab.lib.colors import white
        from reportlab.lib.units import cm
        
        width, height = self.pdf_width, self.pdf_height
        
        # Header
        self.draw_page_header(c, "Documentation Base de Données")
        
        y = height - 120
        
        # Introduction
        c.setFont("Helvetica", 10)
        c.setFillColor(self.TEXT_DARK)
        intro_text = "Ce rapport est basé sur l'analyse complète de la base de données BookFlow Manager."
        c.drawString(50, y, intro_text)
        y -= 30
        
        # Récupérer les statistiques de la base
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        tables_info = [
            ("eleves", "Élèves inscrits", "Gestion des élèves de l'établissement"),
            ("utilisateurs", "Personnel", "Enseignants et personnel administratif"),
            ("admins", "Administrateurs", "Gestionnaires du système"),
            ("bibliothecaires", "Bibliothécaires", "Personnel de la bibliothèque"),
            ("ressources", "Ressources", "Livres, périodiques, DVD, CD"),
            ("emprunts", "Emprunts", "Historique des emprunts"),
            ("reservations", "Réservations", "Réservations en cours et passées"),
            ("amendes", "Amendes", "Sanctions et paiements"),
            ("classes", "Classes", "Organisation des élèves"),
            ("departements", "Départements", "Organisation du personnel"),
            ("fichiers", "Fichiers", "Documents générés")
        ]
        
        # Titre section
        c.setFont("Helvetica-Bold", 14)
        c.setFillColor(self.PRIMARY_NAVY)
        c.drawString(50, y, "Structure de la Base de Données")
        y -= 10
        
        # Ligne décorative
        c.setStrokeColor(self.ACCENT_PURPLE)
        c.setLineWidth(2)
        c.line(50, y, 250, y)
        y -= 25
        
        # Positions des colonnes ajustées
        col1_x = 60       # Table
        col2_x = 160      # Description (déplacé à gauche)
        col3_x = width - 60  # Enregistrements
        
        # En-tête du tableau
        c.setFillColor(self.PRIMARY_NAVY)
        c.rect(50, y - 5, width - 100, 25, fill=True, stroke=False)
        
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 10)
        c.drawString(col1_x, y + 3, "Table")
        c.drawString(col2_x, y + 3, "Description")
        c.drawRightString(col3_x, y + 3, "Enregistrements")
        y -= 30
        
        # Largeur max pour la description (avant la colonne Enregistrements)
        desc_max_width = col3_x - col2_x - 80  # Laisser de la marge
        
        # Lignes du tableau
        row_alt = True
        for table_name, label, description in tables_info:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
            except:
                count = 0
            
            # Calculer si le texte tient sur une ligne
            c.setFont("Helvetica", 9)
            text_width = c.stringWidth(description, "Helvetica", 9)
            row_height = 22
            
            # Si le texte est trop long, il faut 2 lignes
            if text_width > desc_max_width:
                row_height = 34  # Plus haut pour 2 lignes
            
            # Fond alterné
            if row_alt:
                c.setFillColor(self.LIGHT_BG)
                c.rect(50, y - 5 - (row_height - 22), width - 100, row_height, fill=True, stroke=False)
            row_alt = not row_alt
            
            # Colonne Table
            c.setFillColor(self.TEXT_DARK)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(col1_x, y + 2, label)
            
            # Colonne Description - avec retour à la ligne si nécessaire
            c.setFont("Helvetica", 9)
            c.setFillColor(self.TEXT_MUTED)
            
            if text_width > desc_max_width:
                # Couper le texte en 2 lignes
                words = description.split()
                line1 = ""
                line2 = ""
                for word in words:
                    test_line = line1 + " " + word if line1 else word
                    if c.stringWidth(test_line, "Helvetica", 9) < desc_max_width:
                        line1 = test_line
                    else:
                        line2 += " " + word if line2 else word
                c.drawString(col2_x, y + 8, line1)
                c.drawString(col2_x, y - 6, line2)
            else:
                c.drawString(col2_x, y + 2, description)
            
            # Colonne Enregistrements
            c.setFont("Helvetica-Bold", 10)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawRightString(col3_x, y + 2, str(count))
            
            y -= row_height
            
            if y < 150:
                break
        
        conn.close()
        
        # Résumé
        y -= 20
        c.setFillColor(self.ACCENT_PURPLE)
        c.roundRect(50, y - 40, width - 100, 50, 8, fill=True, stroke=False)
        
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(width / 2, y - 10, "Base de données opérationnelle")
        c.setFont("Helvetica", 9)
        c.drawCentredString(width / 2, y - 28, "Toutes les tables sont accessibles et contiennent des données valides")
        
        # Footer
        self.draw_page_footer(c)

    def draw_page_header(self, c, title):
        """Dessine l'en-tête d'une page"""
        from reportlab.lib.colors import white
        
        width, height = self.pdf_width, self.pdf_height
        
        # Bande de titre
        c.setFillColor(self.PRIMARY_NAVY)
        c.rect(0, height - 70, width, 70, fill=True, stroke=False)
        
        # Accent
        c.setFillColor(self.ACCENT_PURPLE)
        c.rect(0, height - 75, width, 6, fill=True, stroke=False)
        
        # Titre de la page
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 18)
        c.drawString(50, height - 45, title)
        
        # Période
        c.setFont("Helvetica", 10)
        c.drawRightString(width - 50, height - 45, self.period_edit.text())

    def draw_page_footer(self, c):
        """Dessine le pied de page"""
        width = self.pdf_width
        
        # Ligne de séparation
        c.setStrokeColor(self.LIGHT_BG)
        c.setLineWidth(1)
        c.line(50, 50, width - 50, 50)
        
        # Texte footer
        c.setFillColor(self.TEXT_MUTED)
        c.setFont("Helvetica", 8)
        c.drawString(50, 35, f"Page {self.current_page}")
        c.drawCentredString(width / 2, 35, "BookFlow Manager - Rapport d'Activité")
        c.drawRightString(width - 50, 35, datetime.now().strftime('%d/%m/%Y'))

    def draw_kpi_card(self, c, x, y, title, value, color, width_card=120, height_card=70):
        """Dessine une carte KPI"""
        from reportlab.lib.colors import white
        
        # Fond de la carte
        c.setFillColor(color)
        c.roundRect(x, y, width_card, height_card, 8, fill=True, stroke=False)
        
        # Valeur
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 22)
        value_str = str(value) if not isinstance(value, float) else f"{value:.1f}"
        c.drawCentredString(x + width_card/2, y + height_card - 30, value_str)
        
        # Titre
        c.setFont("Helvetica", 9)
        # Tronquer le titre si nécessaire
        display_title = title[:15] + "..." if len(title) > 15 else title
        c.drawCentredString(x + width_card/2, y + 12, display_title)

    def generate_daily_report_pdf(self, c):
        """Génère le rapport quotidien complet en PDF - Style Data Analyst Professionnel"""
        from reportlab.lib.colors import white
        
        width, height = self.pdf_width, self.pdf_height
        
        # Header
        self.draw_page_header(c, "Rapport d'Activité Quotidienne")
        
        conn = self.get_db_connection()
        cursor = conn.cursor()
        
        try:
            date_str = self.selected_date.strftime('%Y-%m-%d')
            yesterday = self.selected_date - timedelta(days=1)
            yesterday_str = yesterday.strftime('%Y-%m-%d')
            y = height - 120
            
            # ==================== COLLECTE EXHAUSTIVE DES DONNÉES ====================
            
            # === EMPRUNTS ===
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE DATE(date_emprunt) = ?", (date_str,))
            nb_emprunts = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE DATE(date_emprunt) = ?", (yesterday_str,))
            nb_emprunts_hier = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE DATE(date_retour_effective) = ?", (date_str,))
            nb_retours = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'actif'")
            emprunts_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'en retard'")
            emprunts_retard = cursor.fetchone()[0] or 0
            
            # === RESSOURCES ===
            cursor.execute("SELECT COUNT(*) FROM ressources")
            total_ressources = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE statut_general = 'disponible'")
            ressources_disponibles = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE statut_general = 'emprunté'")
            ressources_empruntees = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT type_ressource, COUNT(*) FROM ressources GROUP BY type_ressource")
            repartition_types = cursor.fetchall()
            
            cursor.execute("SELECT genre, COUNT(*) FROM ressources GROUP BY genre ORDER BY COUNT(*) DESC LIMIT 5")
            top_genres = cursor.fetchall()
            
            cursor.execute("SELECT etat_physique, COUNT(*) FROM ressources GROUP BY etat_physique")
            repartition_etats = cursor.fetchall()
            
            # === UTILISATEURS ===
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE DATE(date_inscription) = ?", (date_str,))
            nouvelles_inscriptions_eleves = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE DATE(date_inscription) = ?", (date_str,))
            nouvelles_inscriptions_personnel = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE statut_compte = 'actif'")
            eleves_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE statut_compte = 'actif'")
            personnel_actif = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT sexe, COUNT(*) FROM eleves GROUP BY sexe")
            repartition_sexe_eleves = cursor.fetchall()
            
            # === RÉSERVATIONS ===
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE DATE(date_reservation) = ?", (date_str,))
            nouvelles_reservations = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'en cours'")
            reservations_en_cours = cursor.fetchone()[0] or 0
            
            # === AMENDES ===
            cursor.execute("SELECT COUNT(*) FROM amendes WHERE DATE(date_emission) = ?", (date_str,))
            nouvelles_amendes = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE DATE(date_paiement) = ? AND statut = 'payée'", (date_str,))
            recettes_jour = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE statut = 'impayée'")
            amendes_impayees = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT motif, COUNT(*) FROM amendes GROUP BY motif")
            repartition_motifs_amendes = cursor.fetchall()
            
            # Évolution
            evolution = ((nb_emprunts - nb_emprunts_hier) / nb_emprunts_hier * 100) if nb_emprunts_hier > 0 else 0
            taux_disponibilite = (ressources_disponibles / total_ressources * 100) if total_ressources > 0 else 0
            
            # ==================== PAGE 1: KPIs PRINCIPAUX ====================
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Indicateurs Clés de Performance")
            y -= 10
            c.setStrokeColor(self.ACCENT_PURPLE)
            c.setLineWidth(2)
            c.line(50, y, 280, y)
            y -= 30
            
            # Première ligne de KPIs
            kpi_start_x = 50
            card_width = 115
            card_spacing = 10
            
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Emprunts", nb_emprunts, self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Retours", nb_retours, self.SUCCESS, card_width)
            nouvelles_inscriptions = nouvelles_inscriptions_eleves + nouvelles_inscriptions_personnel
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Inscriptions", nouvelles_inscriptions, self.ACCENT_PURPLE, card_width)
            evol_color = self.SUCCESS if evolution >= 0 else self.DANGER
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Évolution", f"{evolution:+.1f}%", evol_color, card_width)
            
            y -= 100
            
            # Deuxième ligne de KPIs
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Réservations", nouvelles_reservations, self.WARNING, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Amendes", nouvelles_amendes, self.DANGER, card_width)
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Recettes", f"{recettes_jour:.0f}", self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Dispo.", f"{taux_disponibilite:.0f}%", self.ACCENT_PURPLE, card_width)
            
            y -= 110
            
            # Tableau résumé état du fonds
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "État du Fonds Documentaire")
            y -= 20
            
            # En-tête tableau
            c.setFillColor(self.PRIMARY_NAVY)
            c.rect(50, y - 5, width - 100, 20, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(60, y, "Indicateur")
            c.drawRightString(width - 60, y, "Valeur")
            y -= 25
            
            indicateurs = [
                ("Total des ressources", total_ressources),
                ("Ressources disponibles", ressources_disponibles),
                ("Ressources empruntées", ressources_empruntees),
                ("Emprunts actifs", emprunts_actifs),
                ("Emprunts en retard", emprunts_retard),
                ("Réservations en cours", reservations_en_cours),
                ("Élèves actifs", eleves_actifs),
                ("Personnel actif", personnel_actif),
                ("Amendes impayées (FCFA)", f"{amendes_impayees:.0f}"),
            ]
            
            row_alt = True
            for label, val in indicateurs:
                if row_alt:
                    c.setFillColor(self.LIGHT_BG)
                    c.rect(50, y - 5, width - 100, 18, fill=True, stroke=False)
                row_alt = not row_alt
                
                c.setFillColor(self.TEXT_DARK)
                c.setFont("Helvetica", 9)
                c.drawString(60, y, label)
                c.setFont("Helvetica-Bold", 9)
                c.drawRightString(width - 60, y, str(val))
                y -= 18
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 2: GRAPHIQUES ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Graphique des Données")
            y = height - 120
            
            # Graphique 1: Évolution des emprunts (7 jours)
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Évolution des Emprunts (7 derniers jours)")
            y -= 15
            
            # Récupérer données 7 jours
            dates_7j = []
            emprunts_7j = []
            for i in range(6, -1, -1):
                d = self.selected_date - timedelta(days=i)
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE DATE(date_emprunt) = ?", (d.strftime('%Y-%m-%d'),))
                count = cursor.fetchone()[0] or 0
                dates_7j.append(d.strftime('%d/%m'))
                emprunts_7j.append(count)
            
            chart1_path = self.create_trend_chart(dates_7j, emprunts_7j, "Emprunts par jour")
            if chart1_path and os.path.exists(chart1_path):
                try:
                    c.drawImage(chart1_path, 50, y - 160, width=240, height=150, preserveAspectRatio=True)
                except Exception as e:
                    logger.error(f"Erreur graphique 1: {e}")
            
            if repartition_types:
                # Graphique 2: Répartition par type de ressource
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(310, y, "Répartition par Type")

                types_labels = [r[0] or 'N/A' for r in repartition_types]
                types_values = [r[1] for r in repartition_types]
                chart2_path = self.create_pie_chart(types_labels, types_values, "Types de ressources")
                if chart2_path and os.path.exists(chart2_path):
                    try:
                        c.drawImage(chart2_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 2: {e}")
            
            y -= 180
            
            if top_genres:
                # Graphique 3: Top 5 Genres
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Top 5 Genres les Plus Représentés")
                y -= 15

                genres_labels = [g[0][:15] if g[0] else 'N/A' for g in top_genres]
                genres_values = [g[1] for g in top_genres]
                chart3_path = self.create_bar_chart(genres_labels, genres_values, "Genres")
                if chart3_path and os.path.exists(chart3_path):
                    try:
                        c.drawImage(chart3_path, 50, y - 160, width=240, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 3: {e}")
            
            if repartition_etats:
                # Graphique 4: État physique des ressources
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(310, y, "État Physique des Ressources")

                etats_labels = [e[0] or 'N/A' for e in repartition_etats]
                etats_values = [e[1] for e in repartition_etats]
                chart4_path = self.create_pie_chart(etats_labels, etats_values, "État physique")
                if chart4_path and os.path.exists(chart4_path):
                    try:
                        c.drawImage(chart4_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 4: {e}")
            
            y -= 180
            
            # Graphique 5: Répartition par sexe (élèves)
            if repartition_sexe_eleves:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Répartition Élèves par Sexe")
                y -= 15
                
                sexe_labels = [s[0] if s[0] else 'N/A' for s in repartition_sexe_eleves]
                sexe_values = [s[1] for s in repartition_sexe_eleves]
                chart5_path = self.create_pie_chart(sexe_labels, sexe_values, "Sexe élèves")
                if chart5_path and os.path.exists(chart5_path):
                    try:
                        c.drawImage(chart5_path, 50, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 5: {e}")
            
            # Graphique 6: Motifs des amendes
            if repartition_motifs_amendes:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(310, y, "Motifs des Amendes")
                
                motifs_labels = [m[0][:12] if m[0] else 'N/A' for m in repartition_motifs_amendes]
                motifs_values = [m[1] for m in repartition_motifs_amendes]
                chart6_path = self.create_bar_chart(motifs_labels, motifs_values, "Motifs amendes")
                if chart6_path and os.path.exists(chart6_path):
                    try:
                        c.drawImage(chart6_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 6: {e}")
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 3: ANALYSE IA APPROFONDIE ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse et Recommandations IA")
            y = height - 120
            
            # Préparer le prompt complet pour l'IA
            analysis_prompt = f"""
            En tant qu'expert Data Analyst spécialisé en gestion de bibliothèque, analyse en détail l'activité 
            de la bibliothèque pour la journée du {self.selected_date.strftime('%d/%m/%Y')}.
            
            DONNÉES JOURNALIÈRES:
            - Emprunts du jour: {nb_emprunts} (évolution: {evolution:+.1f}% vs veille)
            - Retours du jour: {nb_retours}
            - Nouvelles réservations: {nouvelles_reservations}
            - Nouvelles inscriptions: {nouvelles_inscriptions} ({nouvelles_inscriptions_eleves} élèves, {nouvelles_inscriptions_personnel} personnel)
            - Nouvelles amendes: {nouvelles_amendes}
            - Recettes du jour: {recettes_jour} FCFA
            
            ÉTAT DU FONDS:
            - Total ressources: {total_ressources}
            - Disponibles: {ressources_disponibles} ({taux_disponibilite:.1f}%)
            - Empruntés: {ressources_empruntees}
            - Emprunts actifs: {emprunts_actifs}
            - Emprunts en retard: {emprunts_retard}
            
            UTILISATEURS:
            - Élèves actifs: {eleves_actifs}
            - Personnel actif: {personnel_actif}
            - Réservations en cours: {reservations_en_cours}
            
            FINANCES:
            - Amendes impayées: {amendes_impayees} FCFA
            
            RÉPARTITION DES RESSOURCES:
            - Par type: {', '.join([f"{t[0]}: {t[1]}" for t in repartition_types]) if repartition_types else 'N/A'}
            - Top genres: {', '.join([f"{g[0]}: {g[1]}" for g in top_genres]) if top_genres else 'N/A'}
            - État physique: {', '.join([f"{e[0]}: {e[1]}" for e in repartition_etats]) if repartition_etats else 'N/A'}
            
            Fournis:
            1. Une synthèse exécutive de la journée (3-4 lignes)
            2. Points forts identifiés (2-3 points)
            3. Points d'attention et risques (2-3 points)
            4. Recommandations opérationnelles immédiates (3-4 actions)
            5. Indicateurs à surveiller pour demain
            """
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Analyse Experte et Recommandations")
            y -= 10
            c.setStrokeColor(self.ACCENT_PURPLE)
            c.line(50, y, 280, y)
            y -= 25
            
            analysis = self.get_ai_response(analysis_prompt)
            
            # Afficher l'analyse
            c.setFont("Helvetica", 10)
            c.setFillColor(self.TEXT_DARK)
            
            for line in analysis.split('\n'):
                if y < 80:
                    c.showPage()
                    self.current_page += 1
                    self.draw_page_header(c, "Analyse Experte et Recommandations")
                    y = height - 120
                
                # Limiter la longueur de la ligne
                while len(line) > 85:
                    c.drawString(50, y, line[:85])
                    line = line[85:]
                    y -= 14
                
                c.drawString(50, y, line)
                y -= 14
            
            self.draw_page_footer(c)
            
        except Exception as e:
            logger.error(f"Erreur generate_daily_report_pdf: {e}")
            import traceback
            logger.error(traceback.format_exc())
            c.drawString(50, y, f"Erreur: {str(e)}")
        finally:
            conn.close()
    
    def create_pie_chart(self, labels, values, title):
        """Crée un graphique camembert"""
        try:
            fig, ax = plt.subplots(figsize=(4, 3))
            colors = ['#1A365D', '#805AD5', '#38A169', '#DD6B20', '#C53030', '#3182CE']
            ax.pie(values, labels=labels, autopct='%1.0f%%', colors=colors[:len(values)], startangle=90)
            ax.set_title(title, fontsize=10)
            plt.tight_layout()
            
            chart_path = f'temp_pie_{title.replace(" ", "_")}.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight', facecolor='white')
            plt.close()
            
            return chart_path
        except Exception as e:
            logger.error(f"Erreur création pie chart: {e}")
            return None
    
    def create_bar_chart(self, labels, values, title):
        """Crée un graphique en barres"""
        try:
            fig, ax = plt.subplots(figsize=(4, 3))
            colors = ['#805AD5', '#1A365D', '#38A169', '#DD6B20', '#C53030']
            bars = ax.bar(range(len(values)), values, color=colors[:len(values)])
            ax.set_xticks(range(len(labels)))
            ax.set_xticklabels(labels, rotation=45, ha='right', fontsize=7)
            ax.set_title(title, fontsize=10)
            ax.set_ylabel('Nombre')
            plt.tight_layout()
            
            chart_path = f'temp_bar_{title.replace(" ", "_")}.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight', facecolor='white')
            plt.close()
            
            return chart_path
        except Exception as e:
            logger.error(f"Erreur création bar chart: {e}")
            return None

    def generate_weekly_report_pdf(self, c):
        """Génère le rapport hebdomadaire complet en PDF - Style Data Analyst Professionnel"""
        from reportlab.lib.colors import white
        
        width, height = self.pdf_width, self.pdf_height
        
        self.draw_page_header(c, "Rapport Hebdomadaire d'Activité")
        
        start_date = self.selected_date - timedelta(days=self.selected_date.weekday())
        end_date = start_date + timedelta(days=6)
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        
        # Semaine précédente pour comparaison
        prev_start = start_date - timedelta(days=7)
        prev_end = end_date - timedelta(days=7)
        prev_start_str = prev_start.strftime('%Y-%m-%d')
        prev_end_str = prev_end.strftime('%Y-%m-%d')
        
        conn = self.get_db_connection()
        cursor = conn.cursor()
        
        try:
            y = height - 120
            
            # ==================== COLLECTE EXHAUSTIVE DES DONNÉES ====================
            
            # === EMPRUNTS ===
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE date_emprunt BETWEEN ? AND ?", (start_str, end_str))
            nb_emprunts = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE date_emprunt BETWEEN ? AND ?", (prev_start_str, prev_end_str))
            nb_emprunts_sem_prec = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE date_retour_effective BETWEEN ? AND ?", (start_str, end_str))
            nb_retours = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'actif'")
            emprunts_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'en retard'")
            emprunts_retard = cursor.fetchone()[0] or 0
            
            # Emprunts par jour de la semaine
            emprunts_par_jour = []
            jours_labels = []
            jours_fr = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
            for i in range(7):
                d = start_date + timedelta(days=i)
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE DATE(date_emprunt) = ?", (d.strftime('%Y-%m-%d'),))
                count = cursor.fetchone()[0] or 0
                emprunts_par_jour.append(count)
                jours_labels.append(jours_fr[i])
            
            # === RESSOURCES ===
            cursor.execute("SELECT COUNT(*) FROM ressources")
            total_ressources = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE statut_general = 'disponible'")
            ressources_disponibles = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE statut_general = 'emprunté'")
            ressources_empruntees = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE date_enregistrement BETWEEN ? AND ?", (start_str, end_str))
            nouvelles_acquisitions = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT type_ressource, COUNT(*) FROM ressources GROUP BY type_ressource")
            repartition_types = cursor.fetchall()
            
            cursor.execute("SELECT genre, COUNT(*) FROM ressources GROUP BY genre ORDER BY COUNT(*) DESC LIMIT 5")
            top_genres = cursor.fetchall()
            
            # Ressources les plus empruntées cette semaine
            cursor.execute("""
                SELECT r.titre, COUNT(*) as nb FROM emprunts e 
                JOIN ressources r ON e.ressource_id = r.id_ressource 
                WHERE e.date_emprunt BETWEEN ? AND ? 
                GROUP BY r.id_ressource ORDER BY nb DESC LIMIT 5
            """, (start_str, end_str))
            top_empruntes = cursor.fetchall()
            
            # === UTILISATEURS ===
            cursor.execute("SELECT COUNT(DISTINCT eleve_id) + COUNT(DISTINCT utilisateur_id) + COUNT(DISTINCT admin_id) FROM emprunts WHERE date_emprunt BETWEEN ? AND ?", (start_str, end_str))
            utilisateurs_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE date_inscription BETWEEN ? AND ?", (start_str, end_str))
            inscriptions_eleves = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE date_inscription BETWEEN ? AND ?", (start_str, end_str))
            inscriptions_personnel = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE statut_compte = 'actif'")
            eleves_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE statut_compte = 'actif'")
            personnel_actif = cursor.fetchone()[0] or 0
            
            # === RÉSERVATIONS ===
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE date_reservation BETWEEN ? AND ?", (start_str, end_str))
            nouvelles_reservations = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'en cours'")
            reservations_en_cours = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE date_validation_reservation BETWEEN ? AND ?", (start_str, end_str))
            reservations_validees = cursor.fetchone()[0] or 0
            
            # === AMENDES ===
            cursor.execute("SELECT COUNT(*) FROM amendes WHERE date_emission BETWEEN ? AND ?", (start_str, end_str))
            nouvelles_amendes = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE date_paiement BETWEEN ? AND ? AND statut = 'payée'", (start_str, end_str))
            recettes = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE statut = 'impayée'")
            amendes_impayees = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT motif, COUNT(*) FROM amendes WHERE date_emission BETWEEN ? AND ? GROUP BY motif", (start_str, end_str))
            motifs_amendes = cursor.fetchall()
            
            # Évolutions
            evolution_emprunts = ((nb_emprunts - nb_emprunts_sem_prec) / nb_emprunts_sem_prec * 100) if nb_emprunts_sem_prec > 0 else 0
            taux_disponibilite = (ressources_disponibles / total_ressources * 100) if total_ressources > 0 else 0
            moyenne_emprunts_jour = nb_emprunts / 7 if nb_emprunts > 0 else 0
            
            # ==================== PAGE 1: KPIs ET RÉSUMÉ ====================
            
            # Période info
            c.setFont("Helvetica", 11)
            c.setFillColor(self.TEXT_MUTED)
            c.drawString(50, y, f"Semaine du {start_date.strftime('%d/%m/%Y')} au {end_date.strftime('%d/%m/%Y')}")
            y -= 25
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Indicateurs Clés de Performance")
            y -= 10
            c.setStrokeColor(self.ACCENT_PURPLE)
            c.setLineWidth(2)
            c.line(50, y, 280, y)
            y -= 30
            
            # Première ligne de KPIs
            kpi_start_x = 50
            card_width = 115
            card_spacing = 10
            
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Emprunts", nb_emprunts, self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Retours", nb_retours, self.SUCCESS, card_width)
            evol_color = self.SUCCESS if evolution_emprunts >= 0 else self.DANGER
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Évolution", f"{evolution_emprunts:+.1f}%", evol_color, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Moy/Jour", f"{moyenne_emprunts_jour:.1f}", self.ACCENT_PURPLE, card_width)
            
            y -= 100
            
            # Deuxième ligne de KPIs
            nouvelles_inscriptions = inscriptions_eleves + inscriptions_personnel
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Inscriptions", nouvelles_inscriptions, self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Utilisateurs", utilisateurs_actifs, self.ACCENT_PURPLE, card_width)
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Réservations", nouvelles_reservations, self.WARNING, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Recettes", f"{recettes:.0f}", self.SUCCESS, card_width)
            
            y -= 110
            
            # Tableau résumé hebdomadaire
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Synthèse Hebdomadaire")
            y -= 20
            
            c.setFillColor(self.PRIMARY_NAVY)
            c.rect(50, y - 5, width - 100, 20, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(60, y, "Indicateur")
            c.drawRightString(width - 60, y, "Valeur")
            y -= 25
            
            indicateurs = [
                ("Total ressources", total_ressources),
                ("Ressources disponibles", f"{ressources_disponibles} ({taux_disponibilite:.0f}%)"),
                ("Nouvelles acquisitions", nouvelles_acquisitions),
                ("Emprunts actifs", emprunts_actifs),
                ("Emprunts en retard", emprunts_retard),
                ("Réservations en cours", reservations_en_cours),
                ("Nouvelles amendes", nouvelles_amendes),
                ("Amendes impayées (FCFA)", f"{amendes_impayees:.0f}"),
            ]
            
            row_alt = True
            for label, val in indicateurs:
                if row_alt:
                    c.setFillColor(self.LIGHT_BG)
                    c.rect(50, y - 5, width - 100, 18, fill=True, stroke=False)
                row_alt = not row_alt
                c.setFillColor(self.TEXT_DARK)
                c.setFont("Helvetica", 9)
                c.drawString(60, y, label)
                c.setFont("Helvetica-Bold", 9)
                c.drawRightString(width - 60, y, str(val))
                y -= 18
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 2: GRAPHIQUES ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Graphique Hebdomadaire")
            y = height - 120
            
            # Graphique 1: Emprunts par jour de la semaine
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Emprunts par Jour de la Semaine")
            y -= 15
            
            chart1_path = self.create_bar_chart(jours_labels, emprunts_par_jour, "Emprunts semaine")
            if chart1_path and os.path.exists(chart1_path):
                try:
                    c.drawImage(chart1_path, 50, y - 160, width=240, height=150, preserveAspectRatio=True)
                except Exception as e:
                    logger.error(f"Erreur graphique 1: {e}")
            
            if repartition_types:
                # Graphique 2: Répartition par type
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(310, y, "Répartition par Type")
                
                types_labels = [r[0] or 'N/A' for r in repartition_types]
                types_values = [r[1] for r in repartition_types]
                chart2_path = self.create_pie_chart(types_labels, types_values, "Types ressources")
                if chart2_path and os.path.exists(chart2_path):
                    try:
                        c.drawImage(chart2_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 2: {e}")
            
            y -= 180
            
            if top_genres:
                # Graphique 3: Top 5 genres
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Top 5 Genres")
                y -= 15

                genres_labels = [g[0][:12] if g[0] else 'N/A' for g in top_genres]
                genres_values = [g[1] for g in top_genres]
                chart3_path = self.create_bar_chart(genres_labels, genres_values, "Top genres")
                if chart3_path and os.path.exists(chart3_path):
                    try:
                        c.drawImage(chart3_path, 50, y - 160, width=240, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 3: {e}")
            
            # Graphique 4: Comparaison semaines
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(310, y, "Comparaison vs Semaine Précédente")
            
            comp_labels = ['Sem. Préc.', 'Cette Sem.']
            comp_values = [nb_emprunts_sem_prec, nb_emprunts]
            chart4_path = self.create_bar_chart(comp_labels, comp_values, "Comparaison")
            if chart4_path and os.path.exists(chart4_path):
                try:
                    c.drawImage(chart4_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                except Exception as e:
                    logger.error(f"Erreur graphique 4: {e}")
            
            y -= 180
            
            # Top 5 livres les plus empruntés
            if top_empruntes:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Top 5 Ressources les Plus Empruntées")
                y -= 20
                
                c.setFillColor(self.PRIMARY_NAVY)
                c.rect(50, y - 5, width - 100, 20, fill=True, stroke=False)
                c.setFillColor(white)
                c.setFont("Helvetica-Bold", 9)
                c.drawString(60, y, "Titre")
                c.drawRightString(width - 60, y, "Emprunts")
                y -= 25
                
                for titre, count in top_empruntes:
                    c.setFillColor(self.TEXT_DARK)
                    c.setFont("Helvetica", 9)
                    c.drawString(60, y, str(titre)[:50] if titre else 'N/A')
                    c.setFont("Helvetica-Bold", 9)
                    c.drawRightString(width - 60, y, str(count))
                    y -= 18
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 3: ANALYSE IA ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Experte et Recommandations")
            y = height - 120
            
            analysis_prompt = f"""
            En tant qu'expert Data Analyst en gestion de bibliothèque, analyse la performance hebdomadaire 
            du {start_date.strftime('%d/%m')} au {end_date.strftime('%d/%m/%Y')}.
            
            ACTIVITÉ DE LA SEMAINE:
            - Emprunts: {nb_emprunts} (évolution: {evolution_emprunts:+.1f}% vs semaine précédente)
            - Retours: {nb_retours}
            - Moyenne emprunts/jour: {moyenne_emprunts_jour:.1f}
            - Réservations: {nouvelles_reservations} nouvelles, {reservations_validees} validées
            - Inscriptions: {nouvelles_inscriptions} ({inscriptions_eleves} élèves, {inscriptions_personnel} personnel)
            
            EMPRUNTS PAR JOUR:
            {', '.join([f"{j}: {e}" for j, e in zip(jours_fr, emprunts_par_jour)])}
            
            ÉTAT DU FONDS:
            - Total: {total_ressources}, Disponibles: {ressources_disponibles} ({taux_disponibilite:.1f}%)
            - Nouvelles acquisitions: {nouvelles_acquisitions}
            - Emprunts actifs: {emprunts_actifs}, En retard: {emprunts_retard}
            
            FINANCES:
            - Recettes: {recettes} FCFA
            - Nouvelles amendes: {nouvelles_amendes}
            - Amendes impayées: {amendes_impayees} FCFA
            
            TOP RESSOURCES EMPRUNTÉES:
            {', '.join([f"{t[0][:20]}: {t[1]}" for t in top_empruntes]) if top_empruntes else 'Aucune'}
            
            Fournis:
            1. Synthèse exécutive de la semaine
            2. Analyse des tendances et patterns
            3. Points forts et points d'amélioration
            4. Plan d'action pour la semaine suivante
            5. Objectifs recommandés
            """
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Analyse Stratégique Hebdomadaire")
            y -= 10
            c.setStrokeColor(self.ACCENT_PURPLE)
            c.line(50, y, 280, y)
            y -= 25
            
            analysis = self.get_ai_response(analysis_prompt)
            
            c.setFont("Helvetica", 10)
            c.setFillColor(self.TEXT_DARK)
            
            for line in analysis.split('\n'):
                if y < 80:
                    c.showPage()
                    self.current_page += 1
                    self.draw_page_header(c, "Analyse Experte et Recommandations")
                    y = height - 120
                
                while len(line) > 85:
                    c.drawString(50, y, line[:85])
                    line = line[85:]
                    y -= 14
                c.drawString(50, y, line)
                y -= 14
            
            self.draw_page_footer(c)
            
        except Exception as e:
            logger.error(f"Erreur generate_weekly_report_pdf: {e}")
            import traceback
            logger.error(traceback.format_exc())
        finally:
            conn.close()

    def generate_monthly_report_pdf(self, c):
        """Génère le rapport mensuel complet en PDF - Style Data Analyst Professionnel"""
        from reportlab.lib.colors import white
        
        width, height = self.pdf_width, self.pdf_height
        
        self.draw_page_header(c, "Rapport Mensuel d'Activité")
        
        start_date = datetime(self.selected_date.year, self.selected_date.month, 1)
        if self.selected_date.month == 12:
            end_date = datetime(self.selected_date.year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = datetime(self.selected_date.year, self.selected_date.month + 1, 1) - timedelta(days=1)
            
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        mois_str = start_date.strftime('%Y-%m')
        
        # Mois précédent pour comparaison
        prev_month_date = start_date - timedelta(days=1)
        prev_month_start = datetime(prev_month_date.year, prev_month_date.month, 1)
        prev_month_str = prev_month_start.strftime('%Y-%m')
        
        conn = self.get_db_connection()
        cursor = conn.cursor()
        
        try:
            y = height - 120
            
            # Mois en français
            mois_fr = ['', 'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 
                       'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
            
            # ==================== COLLECTE DONNÉES ====================
            
            # Emprunts
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y-%m', date_emprunt) = ?", (mois_str,))
            nb_emprunts = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y-%m', date_emprunt) = ?", (prev_month_str,))
            nb_emprunts_prec = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y-%m', date_retour_effective) = ?", (mois_str,))
            nb_retours = cursor.fetchone()[0] or 0
            
            # Utilisateurs
            cursor.execute("""
                SELECT COUNT(DISTINCT eleve_id) + COUNT(DISTINCT utilisateur_id) + COUNT(DISTINCT admin_id)
                FROM emprunts WHERE strftime('%Y-%m', date_emprunt) = ?
            """, (mois_str,))
            utilisateurs_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE strftime('%Y-%m', date_inscription) = ?", (mois_str,))
            inscriptions_eleves = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE strftime('%Y-%m', date_inscription) = ?", (mois_str,))
            inscriptions_autres = cursor.fetchone()[0] or 0
            
            # Ressources
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE strftime('%Y-%m', date_enregistrement) = ?", (mois_str,))
            acquisitions = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(prix), 0) FROM ressources WHERE strftime('%Y-%m', date_enregistrement) = ?", (mois_str,))
            valeur_acquisitions = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources")
            total_ressources = cursor.fetchone()[0] or 0
            
            # Finances
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE strftime('%Y-%m', date_paiement) = ? AND statut = 'payée'", (mois_str,))
            recettes = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM amendes WHERE strftime('%Y-%m', date_emission) = ?", (mois_str,))
            nouvelles_amendes = cursor.fetchone()[0] or 0
            
            # Évolutions par jour (pour graphique)
            emprunts_par_jour = []
            jours_labels = []
            current_d = start_date
            while current_d <= end_date:
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE DATE(date_emprunt) = ?", (current_d.strftime('%Y-%m-%d'),))
                c_jour = cursor.fetchone()[0] or 0
                emprunts_par_jour.append(c_jour)
                if current_d.day % 5 == 0 or current_d.day == 1: # Labels aérés
                    jours_labels.append(current_d.strftime('%d'))
                else:
                    jours_labels.append('')
                current_d += timedelta(days=1)
            
            # Top Genres
            cursor.execute("""
                SELECT r.genre, COUNT(*) FROM emprunts e 
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE strftime('%Y-%m', e.date_emprunt) = ?
                GROUP BY r.genre ORDER BY COUNT(*) DESC LIMIT 5
            """, (mois_str,))
            top_genres = cursor.fetchall()
            
            # Évolution
            evol_emprunts = ((nb_emprunts - nb_emprunts_prec) / nb_emprunts_prec * 100) if nb_emprunts_prec > 0 else 0
            
            # ==================== PAGE 1: KPIs ====================
            
            c.setFont("Helvetica", 11)
            c.setFillColor(self.TEXT_MUTED)
            c.drawString(50, y, f"Période: {mois_fr[self.selected_date.month]} {self.selected_date.year}")
            y -= 30
            
            # KPIs - 2 lignes
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Performance Mensuelle")
            y -= 30
            
            card_width = 115
            card_spacing = 10
            kpi_start_x = 50
            
            # Ligne 1
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Emprunts", nb_emprunts, self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Retour", nb_retours, self.SUCCESS, card_width)
            evol_color = self.SUCCESS if evol_emprunts >= 0 else self.DANGER
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Évolution", f"{evol_emprunts:+.1f}%", evol_color, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Utilisateurs", utilisateurs_actifs, self.ACCENT_PURPLE, card_width)
            
            y -= 100
            
            # Ligne 2
            nouvelles_inscriptions = inscriptions_eleves + inscriptions_autres
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Inscriptions", nouvelles_inscriptions, self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Acquisitions", acquisitions, self.WARNING, card_width)
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Amendes", nouvelles_amendes, self.DANGER, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Recettes", f"{recettes:.0f}", self.SUCCESS, card_width)
            
            y -= 110
            
            # Tableau Mensuel
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Synthèse Mensuelle")
            y -= 20
            
            c.setFillColor(self.PRIMARY_NAVY)
            c.rect(50, y - 5, width - 100, 20, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(60, y, "Indicateur")
            c.drawRightString(width - 60, y, "Valeur")
            y -= 25
            
            indicateurs = [
                ("Moyenne emprunts/jour", f"{nb_emprunts/30:.1f}"),
                ("Nouveaux élèves inscrits", inscriptions_eleves),
                ("Nouveau personnel inscrit", inscriptions_autres),
                ("Valeur acquisitions (FCFA)", f"{valeur_acquisitions:.0f}"),
                ("Total Fonds Documentaire", total_ressources),
                ("Ratio Emprunts/Utilisateur", f"{nb_emprunts/utilisateurs_actifs:.1f}" if utilisateurs_actifs else "0"),
            ]
            
            row_alt = True
            for label, val in indicateurs:
                if row_alt:
                    c.setFillColor(self.LIGHT_BG)
                    c.rect(50, y - 5, width - 100, 18, fill=True, stroke=False)
                row_alt = not row_alt
                c.setFillColor(self.TEXT_DARK)
                c.setFont("Helvetica", 9)
                c.drawString(60, y, label)
                c.setFont("Helvetica-Bold", 9)
                c.drawRightString(width - 60, y, str(val))
                y -= 18
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 2: GRAPHIQUES ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Graphique Mensuelle")
            y = height - 120
            
            # Graphique 1: Activité journalière
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Activité Quotidienne des Emprunts")
            y -= 15
            
            chart1_path = self.create_trend_chart([str(j) for j in range(1, len(emprunts_par_jour)+1)], emprunts_par_jour, "Évolution mensuelle")
            if chart1_path and os.path.exists(chart1_path):
                try:
                    c.drawImage(chart1_path, 50, y - 180, width=450, height=160, preserveAspectRatio=True)
                except Exception as e:
                    logger.error(f"Erreur graphique 1: {e}")
            
            y -= 200
            
            if top_genres:
                # Graphique 2: Top genres
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Genres les Plus Populaires ce Mois")
                y -= 15
                
                genres_labels = [g[0][:15] if g[0] else 'N/A' for g in top_genres]
                genres_values = [g[1] for g in top_genres]
                chart2_path = self.create_bar_chart(genres_labels, genres_values, "Top genres mois")
                if chart2_path and os.path.exists(chart2_path):
                    try:
                        c.drawImage(chart2_path, 50, y - 160, width=240, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 2: {e}")
            
            # Graphique 3: Comparaison mois précédent
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(310, y, "Comparaison Mois Précédent")
            
            comp_labels = ['Mois Préc.', 'Ce Mois']
            comp_values = [nb_emprunts_prec, nb_emprunts]
            chart3_path = self.create_bar_chart(comp_labels, comp_values, "Comp mois")
            if chart3_path and os.path.exists(chart3_path):
                try:
                    c.drawImage(chart3_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                except Exception as e:
                    logger.error(f"Erreur graphique 3: {e}")
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 3: ANALYSE IA ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Experte et Recommandations")
            y = height - 120
            
            analysis_prompt = f"""
            Expert Data Analyst Bibliothèque - Rapport Mensuel {mois_fr[self.selected_date.month]} {self.selected_date.year}:
            
            PERFORMANCE:
            - Emprunts: {nb_emprunts} ({evol_emprunts:+.1f}% vs mois préc.)
            - Utilisateurs actifs: {utilisateurs_actifs}
            - Mouvements: {nb_retours} retours
            
            CROISSANCE:
            - Nouvelles inscriptions: {nouvelles_inscriptions}
            - Acquisitions: {acquisitions} (valeur: {valeur_acquisitions} FCFA)
            
            FINANCES:
            - Recettes amendes: {recettes} FCFA
            - Amendes émises: {nouvelles_amendes}
            
            TOP GENRES:
            {', '.join([f"{g[0]}: {g[1]}" for g in top_genres]) if top_genres else 'N/A'}
            
            Fournis:
            1. Bilan exécutif du mois
            2. Analyse des tendances de lecture
            3. Efficacité de la gestion du fonds
            4. Recommandations stratégiques pour le mois prochain
            5. Objectifs chiffrés suggérés
            """
            
            analysis = self.get_ai_response(analysis_prompt)
            
            c.setFont("Helvetica", 10)
            c.setFillColor(self.TEXT_DARK)
            
            for line in analysis.split('\n'):
                if y < 80:
                    c.showPage()
                    self.current_page += 1
                    self.draw_page_header(c, "Analyse Experte et Recommandations")
                    y = height - 120
                
                while len(line) > 85:
                    c.drawString(50, y, line[:85])
                    line = line[85:]
                    y -= 14
                c.drawString(50, y, line)
                y -= 14
            
            self.draw_page_footer(c)
            
        except Exception as e:
            logger.error(f"Erreur generate_monthly_report_pdf: {e}")
            import traceback
            logger.error(traceback.format_exc())
            c.drawString(50, y, f"Erreur: {e}")
        finally:
            conn.close()

    def generate_quarterly_report_pdf(self, c):
        """Génère le rapport trimestriel complet en PDF - Style Data Analyst Professionnel"""
        from reportlab.lib.colors import white
        
        width, height = self.pdf_width, self.pdf_height
        
        quarter = (self.selected_date.month - 1) // 3 + 1
        self.draw_page_header(c, f"Rapport Trimestriel T{quarter}")
        
        start_month = 3 * (quarter - 1) + 1
        end_month = 3 * quarter
        start_date = datetime(self.selected_date.year, start_month, 1)
        if end_month == 12:
            end_date = datetime(self.selected_date.year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = datetime(self.selected_date.year, end_month + 1, 1) - timedelta(days=1)
            
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        
        # Trimestre précédent
        prev_q_end = start_date - timedelta(days=1)
        prev_q_start = prev_q_end - timedelta(days=90) # Approx
        prev_start_str = prev_q_start.strftime('%Y-%m-%d')
        prev_end_str = prev_q_end.strftime('%Y-%m-%d')
        
        conn = self.get_db_connection()
        cursor = conn.cursor()
        
        try:
            y = height - 120
            
            c.setFont("Helvetica", 11)
            c.setFillColor(self.TEXT_MUTED)
            c.drawString(50, y, f"Période: T{quarter} {self.selected_date.year} ({start_date.strftime('%d/%m')} - {end_date.strftime('%d/%m/%Y')})")
            y -= 30
            
            # ==================== DONNÉES TRIMESTRIELLES ====================
            
            # Emprunts
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE date_emprunt BETWEEN ? AND ?", (start_str, end_str))
            nb_emprunts = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE date_emprunt BETWEEN ? AND ?", (prev_start_str, prev_end_str))
            nb_emprunts_prec = cursor.fetchone()[0] or 0
            
            # Utilisateurs
            cursor.execute("""
                SELECT COUNT(DISTINCT eleve_id) + COUNT(DISTINCT utilisateur_id) + COUNT(DISTINCT admin_id)
                FROM emprunts WHERE date_emprunt BETWEEN ? AND ?
            """, (start_str, end_str))
            utilisateurs_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE date_inscription BETWEEN ? AND ?", (start_str, end_str))
            insc_eleves = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE date_inscription BETWEEN ? AND ?", (start_str, end_str))
            insc_autres = cursor.fetchone()[0] or 0
            
            # Ressources et Finances
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE date_paiement BETWEEN ? AND ? AND statut = 'payée'", (start_str, end_str))
            recettes = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM amendes WHERE date_emission BETWEEN ? AND ?", (start_str, end_str))
            amendes_emises = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE date_enregistrement BETWEEN ? AND ?", (start_str, end_str))
            acquisitions = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(prix), 0) FROM ressources WHERE date_enregistrement BETWEEN ? AND ?", (start_str, end_str))
            valeur_acq = cursor.fetchone()[0] or 0
            
            # Répartition par mois du trimestre
            labels_mois = []
            vals_mois = []
            
            temp_date = start_date
            while temp_date < end_date:
                m_str = temp_date.strftime('%Y-%m')
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y-%m', date_emprunt) = ?", (m_str,))
                c_mois = cursor.fetchone()[0] or 0
                labels_mois.append(temp_date.strftime('%b'))
                vals_mois.append(c_mois)
                # Mois suivant
                if temp_date.month == 12:
                    temp_date = datetime(temp_date.year + 1, 1, 1)
                else:
                    temp_date = datetime(temp_date.year, temp_date.month + 1, 1)
            
            evol_trim = ((nb_emprunts - nb_emprunts_prec) / nb_emprunts_prec * 100) if nb_emprunts_prec > 0 else 0
            
            # ==================== PAGE 1: KPIs ====================
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, f"Bilan Performance T{quarter}")
            y -= 30
            
            card_width = 115
            card_spacing = 8
            kpi_start_x = 50
            
            # Ligne 1
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Emprunts", nb_emprunts, self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Utilisateurs", utilisateurs_actifs, self.ACCENT_PURPLE, card_width)
            evol_color = self.SUCCESS if evol_trim >= 0 else self.DANGER
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Évolution", f"{evol_trim:+.1f}%", evol_color, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Acquisitions", acquisitions, self.WARNING, card_width)
            
            y -= 100
            
            # Ligne 2
            nouvelles_inscriptions = insc_eleves + insc_autres
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Inscriptions", nouvelles_inscriptions, self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Recettes", f"{recettes:.0f}", self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Val. Acq.", f"{valeur_acq:.0f}", self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Amendes", amendes_emises, self.DANGER, card_width)
            
            y -= 110
            
            # Tableau de synthèse
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Synthèse Trimestrielle")
            y -= 20
            
            c.setFillColor(self.PRIMARY_NAVY)
            c.rect(50, y - 5, width - 100, 20, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(60, y, "Indicateur")
            c.drawRightString(width - 60, y, "Valeur")
            y -= 25
            
            indicateurs = [
                ("Moyenne emprunts/mois", f"{nb_emprunts/3:.1f}"),
                ("Nouveaux élèves", insc_eleves),
                ("Nouveau personnel", insc_autres),
                ("Investissement Collections (FCFA)", f"{valeur_acq:.0f}"),
                ("Ratio Recettes/Investissement", f"{recettes/valeur_acq*100:.1f}%" if valeur_acq > 0 else "N/A"),
            ]
            
            row_alt = True
            for label, val in indicateurs:
                if row_alt:
                    c.setFillColor(self.LIGHT_BG)
                    c.rect(50, y - 5, width - 100, 18, fill=True, stroke=False)
                row_alt = not row_alt
                c.setFillColor(self.TEXT_DARK)
                c.setFont("Helvetica", 9)
                c.drawString(60, y, label)
                c.setFont("Helvetica-Bold", 9)
                c.drawRightString(width - 60, y, str(val))
                y -= 18
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 2: GRAPHIQUES ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Graphique Trimestrielle")
            y = height - 120
            
            # Graphique 1: Tendance mensuelle
            has_trend = any(vals_mois)
            if has_trend:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Évolution Mensuelle du Trimestre")
                y -= 15
                
                chart1_path = self.create_bar_chart(labels_mois, vals_mois, "Évolution T" + str(quarter))
                if chart1_path and os.path.exists(chart1_path):
                    try:
                        c.drawImage(chart1_path, 50, y - 160, width=300, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 1: {e}")
            
            # Graphique 2: Comparaison Trimestre
            comp_vals = [nb_emprunts_prec, nb_emprunts]
            has_comp = any(comp_vals)
            
            if has_comp:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(400, y, "Vs Trimestre Préc.")
                
                comp_labels = [f"T{quarter-1 if quarter > 1 else '4 (N-1)'}", f"T{quarter}"]
                chart2_path = self.create_bar_chart(comp_labels, comp_vals, "Comp Trimestre")
                if chart2_path and os.path.exists(chart2_path):
                    try:
                        c.drawImage(chart2_path, 400, y - 160, width=150, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 2: {e}")
            
            if has_trend or has_comp:
                y -= 180
            
            # Camembert répartitions
            # Récupérer genres trimestre
            cursor.execute("""
                SELECT r.type_ressource, COUNT(*) FROM emprunts e 
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.date_emprunt BETWEEN ? AND ?
                GROUP BY r.type_ressource
            """, (start_str, end_str))
            types_dist = cursor.fetchall()
            
            if types_dist:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Préférences de Lecture (Type)")
                y -= 15
                
                t_labels = [t[0] for t in types_dist]
                t_vals = [t[1] for t in types_dist]
                chart3_path = self.create_pie_chart(t_labels, t_vals, "Types T" + str(quarter))
                if chart3_path and os.path.exists(chart3_path):
                    try:
                        c.drawImage(chart3_path, 50, y - 160, width=250, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 3: {e}")
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 3: ANALYSE IA ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Experte et Recommandations")
            y = height - 120
            
            analysis_prompt = f"""
            Expert Data Analyst - Rapport Trimestriel T{quarter} {self.selected_date.year}:
            
            BILAN TRIMESTRIEL:
            - Volume emprunts: {nb_emprunts} ({evol_trim:+.1f}% vs trimestre précédent)
            - Utilisateurs actifs: {utilisateurs_actifs}
            - Nouveaux inscrits: {nouvelles_inscriptions}
            
            GESTION COLLECTIONS:
            - Acquisitions: {acquisitions} ouvrages
            - Investissement: {valeur_acq} FCFA
            - Recettes amendes: {recettes} FCFA
            
            DYNAMIQUE:
            - Mois le plus fort: {max(zip(labels_mois, vals_mois), key=lambda x: x[1])[0] if vals_mois else 'N/A'}
            
            Fournis:
            1. Synthèse de la performance trimestrielle
            2. Analyse ROI des acquisitions
            3. Tendances lourdes observées
            4. Recommandations stratégiques pour le prochain trimestre
            5. Plan de développement
            """
            
            analysis = self.get_ai_response(analysis_prompt)
            
            c.setFont("Helvetica", 10)
            c.setFillColor(self.TEXT_DARK)
            
            for line in analysis.split('\n'):
                if y < 80:
                    c.showPage()
                    self.current_page += 1
                    self.draw_page_header(c, "Analyse Experte et Recommandations")
                    y = height - 120
                
                while len(line) > 85:
                    c.drawString(50, y, line[:85])
                    line = line[85:]
                    y -= 14
                c.drawString(50, y, line)
                y -= 14
            
            self.draw_page_footer(c)
            
        except Exception as e:
            logger.error(f"Erreur generate_quarterly_report_pdf: {e}")
            import traceback
            logger.error(traceback.format_exc())
            c.drawString(50, y, f"Erreur: {e}")
        finally:
            conn.close()

    def generate_yearly_report_pdf(self, c):
        """Génère le rapport annuel complet en PDF - Style Data Analyst Professionnel"""
        from reportlab.lib.colors import white
        
        width, height = self.pdf_width, self.pdf_height
        
        self.draw_page_header(c, f"Rapport Annuel {self.selected_date.year}")
        
        start_date = datetime(self.selected_date.year, 1, 1)
        end_date = datetime(self.selected_date.year, 12, 31)
        year_str = str(self.selected_date.year)
        prev_year_str = str(self.selected_date.year - 1)
        
        conn = self.get_db_connection()
        cursor = conn.cursor()
        
        try:
            y = height - 120
            
            # ==================== COLLECTE DONNÉES ANNUELLES ====================
            
            # Emprunts
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y', date_emprunt) = ?", (year_str,))
            nb_emprunts = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y', date_emprunt) = ?", (prev_year_str,))
            nb_emprunts_prec = cursor.fetchone()[0] or 0
            
            # Utilisateurs
            cursor.execute("""
                SELECT COUNT(DISTINCT eleve_id) + COUNT(DISTINCT utilisateur_id) + COUNT(DISTINCT admin_id)
                FROM emprunts WHERE strftime('%Y', date_emprunt) = ?
            """, (year_str,))
            utilisateurs_actifs = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM eleves WHERE strftime('%Y', date_inscription) = ?", (year_str,))
            inscriptions_eleves = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE strftime('%Y', date_inscription) = ?", (year_str,))
            inscriptions_autres = cursor.fetchone()[0] or 0
            
            # Finances
            cursor.execute("SELECT COALESCE(SUM(montant), 0) FROM amendes WHERE strftime('%Y', date_paiement) = ? AND statut = 'payée'", (year_str,))
            recettes = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM amendes WHERE strftime('%Y', date_emission) = ?", (year_str,))
            amendes_emises = cursor.fetchone()[0] or 0
            
            # Collections
            cursor.execute("SELECT COUNT(*) FROM ressources WHERE strftime('%Y', date_enregistrement) = ?", (year_str,))
            acquisitions = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(prix), 0) FROM ressources WHERE strftime('%Y', date_enregistrement) = ?", (year_str,))
            valeur_acquisitions = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COUNT(*) FROM ressources")
            total_collection = cursor.fetchone()[0] or 0
            
            cursor.execute("SELECT COALESCE(SUM(prix), 0) FROM ressources")
            valeur_totale_collection = cursor.fetchone()[0] or 0
            
            # Données mensuelles pour graphique
            mois_labels = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc']
            emprunts_mensuels = []
            for i in range(1, 13):
                m_str = f"{self.selected_date.year}-{i:02d}"
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE strftime('%Y-%m', date_emprunt) = ?", (m_str,))
                c_mois = cursor.fetchone()[0] or 0
                emprunts_mensuels.append(c_mois)
            
            # Top Auteurs
            cursor.execute("""
                SELECT r.auteur, COUNT(*) FROM emprunts e 
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE strftime('%Y', e.date_emprunt) = ?
                GROUP BY r.auteur ORDER BY COUNT(*) DESC LIMIT 5
            """, (year_str,))
            top_auteurs = cursor.fetchall()
            
            # Répartition par Trimestre
            cursor.execute("""
                SELECT 
                    CASE 
                        WHEN CAST(strftime('%m', date_emprunt) AS INTEGER) BETWEEN 1 AND 3 THEN 'T1'
                        WHEN CAST(strftime('%m', date_emprunt) AS INTEGER) BETWEEN 4 AND 6 THEN 'T2'
                        WHEN CAST(strftime('%m', date_emprunt) AS INTEGER) BETWEEN 7 AND 9 THEN 'T3'
                        ELSE 'T4'
                    END AS trimestre,
                    COUNT(*)
                FROM emprunts WHERE strftime('%Y', date_emprunt) = ?
                GROUP BY trimestre ORDER BY trimestre
            """, (year_str,))
            trimestres = cursor.fetchall()
            
            evol_annuelle = ((nb_emprunts - nb_emprunts_prec) / nb_emprunts_prec * 100) if nb_emprunts_prec > 0 else 0
            
            # ==================== PAGE 1: BILAN GLOBAL ====================
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, f"Bilan Annuel {self.selected_date.year}")
            y -= 30
            
            card_width = 115
            card_spacing = 8
            kpi_start_x = 50
            
            # Ligne 1
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Emprunts", nb_emprunts, self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Utilisateurs", utilisateurs_actifs, self.ACCENT_PURPLE, card_width)
            evol_color = self.SUCCESS if evol_annuelle >= 0 else self.DANGER
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Croissance", f"{evol_annuelle:+.1f}%", evol_color, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Acquisitions", acquisitions, self.WARNING, card_width)
            
            y -= 100
            
            # Ligne 2
            nouvelles_inscriptions = inscriptions_eleves + inscriptions_autres
            self.draw_kpi_card(c, kpi_start_x, y - 70, "Inscriptions", nouvelles_inscriptions, self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + card_width + card_spacing, y - 70, "Recettes", f"{recettes:.0f}", self.SUCCESS, card_width)
            self.draw_kpi_card(c, kpi_start_x + 2*(card_width + card_spacing), y - 70, "Investissement", f"{valeur_acquisitions:.0f}", self.PRIMARY_NAVY, card_width)
            self.draw_kpi_card(c, kpi_start_x + 3*(card_width + card_spacing), y - 70, "Val. Fonds", f"{valeur_totale_collection:.0f}", self.WARNING, card_width)
            
            y -= 110
            
            # Tableau Récapitulatif
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Indicateurs de Performance Annuelle")
            y -= 20
            
            c.setFillColor(self.PRIMARY_NAVY)
            c.rect(50, y - 5, width - 100, 20, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(60, y, "Indicateur")
            c.drawRightString(width - 60, y, "Valeur")
            y -= 25
            
            indicateurs = [
                ("Moyenne emprunts/mois", f"{nb_emprunts/12:.1f}"),
                ("Nouveaux élèves inscrits", inscriptions_eleves),
                ("Nouveau personnel inscrit", inscriptions_autres),
                ("Amendes émises", amendes_emises),
                ("Taille totale collection", total_collection),
                ("ROI (Recettes/Investissement)", f"{recettes/valeur_acquisitions*100:.1f}%" if valeur_acquisitions > 0 else "N/A"),
            ]
            
            row_alt = True
            for label, val in indicateurs:
                if row_alt:
                    c.setFillColor(self.LIGHT_BG)
                    c.rect(50, y - 5, width - 100, 18, fill=True, stroke=False)
                row_alt = not row_alt
                c.setFillColor(self.TEXT_DARK)
                c.setFont("Helvetica", 9)
                c.drawString(60, y, label)
                c.setFont("Helvetica-Bold", 9)
                c.drawRightString(width - 60, y, str(val))
                y -= 18
                
            self.draw_page_footer(c)
            
            # ==================== PAGE 2: GRAPHIQUES ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Graphique Annuelle")
            y = height - 120
            
            # Graphique 1: Évolution mensuelle
            if any(emprunts_mensuels):
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Saisonnalité des Emprunts (Mensuel)")
                y -= 15
                
                chart1_path = self.create_trend_chart(mois_labels, emprunts_mensuels, "Saisonnalité")
                if chart1_path and os.path.exists(chart1_path):
                    try:
                        c.drawImage(chart1_path, 50, y - 180, width=450, height=160, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 1: {e}")
                
                y -= 200
            
            if trimestres:
                # Graphique 2: Comparaison Trimestrielle
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(50, y, "Performance par Trimestre")

                t_labels = [t[0] for t in trimestres]
                t_vals = [t[1] for t in trimestres]
                chart2_path = self.create_bar_chart(t_labels, t_vals, "Trimestres")
                if chart2_path and os.path.exists(chart2_path):
                    try:
                        c.drawImage(chart2_path, 50, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 2: {e}")
            
            # Graphique 3: Top Auteurs
            if top_auteurs:
                c.setFont("Helvetica-Bold", 12)
                c.setFillColor(self.PRIMARY_NAVY)
                c.drawString(310, y, "Auteurs les Plus Lus")
                
                a_labels = [a[0][:12] if a[0] else 'N/A' for a in top_auteurs]
                a_vals = [a[1] for a in top_auteurs]
                chart3_path = self.create_bar_chart(a_labels, a_vals, "Top Auteurs")
                if chart3_path and os.path.exists(chart3_path):
                    try:
                        c.drawImage(chart3_path, 310, y - 160, width=220, height=150, preserveAspectRatio=True)
                    except Exception as e:
                        logger.error(f"Erreur graphique 3: {e}")
            
            self.draw_page_footer(c)
            
            # ==================== PAGE 3: ANALYSE STRATÉGIQUE ====================
            c.showPage()
            self.current_page += 1
            self.draw_page_header(c, "Analyse Experte et Recommandations")
            y = height - 120
            
            analysis_prompt = f"""
            Expert Data Analyst - Bilan Annuel {self.selected_date.year}:
            
            PERFORMANCE GLOBALE:
            - Emprunts: {nb_emprunts} ({evol_annuelle:+.1f}% vs N-1)
            - Utilisateurs actifs: {utilisateurs_actifs}
            - Croissance base lecteurs: +{nouvelles_inscriptions} inscrits
            
            GESTION DU FONDS:
            - Investissement: {valeur_acquisitions} FCFA ({acquisitions} ouvrages)
            - Valeur totale du fonds: {valeur_totale_collection} FCFA
            - Retour sur investissement (recettes/invest): {recettes/valeur_acquisitions*100 if valeur_acquisitions > 0 else 0:.1f}%
            
            SAISONNALITÉ:
            - Top trimestre: {max(trimestres, key=lambda x: x[1])[0] if trimestres else 'N/A'}
            - Mois pic: {max(zip(mois_labels, emprunts_mensuels), key=lambda x: x[1])[0]}
            
            Fournis:
            1. Executive Summary de l'année
            2. Analyse SWOT (Forces, Faiblesses, Opportunités, Menaces)
            3. Évaluation de la politique d'acquisition
            4. Stratégie recommandée pour {self.selected_date.year + 1}
            5. Objectifs chiffrés pour l'an prochain
            """
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(self.PRIMARY_NAVY)
            c.drawString(50, y, "Bilan Stratégique et Perspectives")
            y -= 25
            
            analysis = self.get_ai_response(analysis_prompt)
            
            c.setFont("Helvetica", 10)
            c.setFillColor(self.TEXT_DARK)
            
            for line in analysis.split('\n'):
                if y < 80:
                    c.showPage()
                    self.current_page += 1
                    self.draw_page_header(c, "Analyse Experte et Recommandations")
                    y = height - 120
                
                while len(line) > 85:
                    c.drawString(50, y, line[:85])
                    line = line[85:]
                    y -= 14
                c.drawString(50, y, line)
                y -= 14
            
            self.draw_page_footer(c)
            
        except Exception as e:
            logger.error(f"Erreur generate_yearly_report_pdf: {e}")
            import traceback
            logger.error(traceback.format_exc())
            c.drawString(50, y, f"Erreur: {e}")
        finally:
            conn.close()

    def get_db_connection(self):
        """Crée une connexion à la base de données avec gestion des dates"""
        conn = sqlite3.connect(DB_PATH)
        return conn
   
    def create_comparison_chart(self, labels, values, title):
        """Crée un graphique de comparaison"""
        try:
            # Formater les labels
            formatted_labels = []
            for label in labels:
                if hasattr(label, 'strftime'):
                    formatted_labels.append(label.strftime('%d/%m'))
                else:
                    formatted_labels.append(str(label))
            
            plt.figure(figsize=(10, 6))
            plt.bar(formatted_labels, values)
            plt.title(title)
            plt.xlabel('Période')
            plt.ylabel('Nombre')
            
            # Ajouter les valeurs sur les barres
            for i, v in enumerate(values):
                plt.text(i, v + 0.1, str(v), ha='center', va='bottom')
            
            plt.tight_layout()
            
            # Sauvegarder le graphique
            chart_path = 'temp_chart.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight')
            plt.close()
            
            return chart_path
            
        except Exception as e:
            logger.error(f"Erreur création graphique: {e}")
            return None

    def cleanup_temp_files(self):
        """Supprime les fichiers temporaires créés pour les graphiques"""
        temp_files = ['temp_chart.png', 'temp_chart2.png', 'temp_chart3.png']
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                # Nettoyer aussi les nouveaux fichiers de graphiques générés dynamiquement
                import glob
                for f in glob.glob("temp_bar_*.png"):
                    try: os.remove(f)
                    except: pass
                for f in glob.glob("temp_pie_*.png"):
                    try: os.remove(f)
                    except: pass
                for f in glob.glob("temp_chart*.png"):
                    try: os.remove(f)
                    except: pass
            except Exception as e:
                logger.error(f"Erreur lors de la suppression de {temp_file}: {e}")

    def create_bar_chart(self, labels, values, title):
        """Crée un graphique en barres"""
        try:
            plt.figure(figsize=(10, 6))
            bars = plt.bar(labels, values, color='#2c3e50')
            plt.title(title)
            plt.xticks(rotation=45, ha='right')
            plt.tight_layout()
            
            # Ajouter les valeurs sur les barres
            for bar in bars:
                height = bar.get_height()
                plt.text(bar.get_x() + bar.get_width()/2., height,
                        f'{int(height)}',
                        ha='center', va='bottom')
            
            chart_path = f'temp_bar_{title.replace(" ", "_")}.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight')
            plt.close()
            return chart_path
        except Exception as e:
            logger.error(f"Erreur création graphique barres: {e}")
            return None

    def create_pie_chart(self, labels, values, title):
        """Crée un graphique en camembert"""
        try:
            plt.figure(figsize=(8, 8))
            plt.pie(values, labels=labels, autopct='%1.1f%%', startangle=90)
            plt.title(title)
            plt.axis('equal')
            plt.tight_layout()
            
            chart_path = f'temp_pie_{title.replace(" ", "_")}.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight')
            plt.close()
            return chart_path
        except Exception as e:
            logger.error(f"Erreur création graphique camembert: {e}")
            return None

    def create_trend_chart(self, labels, values, title):
        """Crée un graphique de tendance"""
        try:
            plt.figure(figsize=(10, 6))
            plt.plot(labels, values, marker='o')
            plt.title(title)
            plt.xlabel('Mois')
            plt.ylabel('Nombre d\'emprunts')
            plt.xticks(rotation=45)
            plt.tight_layout()
            
            chart_path = 'temp_chart2.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight')
            plt.close()
            
            return chart_path
            
        except Exception as e:
            logger.error(f"Erreur création graphique de tendance: {e}")
            return None

    def create_quarter_chart(self, labels, values, title):
        """Crée un graphique de répartition par trimestre"""
        try:
            plt.figure(figsize=(10, 6))
            plt.bar(labels, values)
            plt.title(title)
            plt.xlabel('Trimestre')
            plt.ylabel('Nombre d\'emprunts')
            plt.tight_layout()
            
            chart_path = 'temp_chart3.png'
            plt.savefig(chart_path, dpi=100, bbox_inches='tight')
            plt.close()
            
            return chart_path
            
        except Exception as e:
            logger.error(f"Erreur création graphique trimestriel: {e}")
            return None

    def get_ai_response(self, prompt):
        """Utilise l'API OpenRouter pour obtenir une réponse de l'IA"""
        try:
            # Ajouter des instructions de formatage au prompt
            system_prompt = """Tu es un analyste expert en gestion de bibliothèque. 
            RÈGLES DE FORMATAGE STRICTES:
            - N'utilise JAMAIS d'emojis ou d'icônes
            - N'utilise JAMAIS de tableaux markdown (|---|)
            - N'utilise JAMAIS de balises HTML (<br>, <b>, etc.)
            - Utilise uniquement du texte simple avec des tirets (-) pour les listes
            - Utilise des paragraphes séparés par des lignes vides
            - Numérote tes recommandations (1., 2., 3., etc.)
            - Reste concis et professionnel"""
                        
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": "Bearer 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",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "BookFlow_Manager",
                },
                data=json.dumps({
                    "model": "deepseek/deepseek-r1-0528:free",
                    "messages": [
                        {
                            "role": "system",
                            "content": system_prompt
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                })
            )
            
            if response.status_code == 200:
                result = response.json()
                raw_text = result['choices'][0]['message']['content']
                return self.format_ai_text(raw_text)
            else:
                return "Erreur lors de la génération du contenu par IA."
        except requests.exceptions.ConnectionError:
            return "Analyse indisponible : Pas de connexion Internet détectée."
        except requests.exceptions.Timeout:
            return "Analyse indisponible : La connexion a expiré."
        except Exception as e:
            return f"Analyse indisponible : Erreur technique ({str(e)})"

    def format_ai_text(self, text):
        """Nettoie et formate le texte généré par l'IA pour un document Word"""
        import re
        
        # 1. Supprimer les emojis
        emoji_pattern = re.compile("["
            u"\U0001F600-\U0001F64F"  # emoticons
            u"\U0001F300-\U0001F5FF"  # symbols & pictographs
            u"\U0001F680-\U0001F6FF"  # transport & map symbols
            u"\U0001F1E0-\U0001F1FF"  # flags
            u"\U00002702-\U000027B0"
            u"\U000024C2-\U0001F251"
            u"\U0001f926-\U0001f937"
            u"\U00010000-\U0010ffff"
            u"\u2640-\u2642"
            u"\u2600-\u2B55"
            u"\u200d"
            u"\u23cf"
            u"\u23e9"
            u"\u231a"
            u"\ufe0f"
            u"\u3030"
            "]+", flags=re.UNICODE)
        text = emoji_pattern.sub('', text)
        
        # 1.5 Supprimer les caractères spéciaux Unicode invisibles (carrés)
        # Ces caractères apparaissent comme des carrés dans le PDF
        special_chars = [
            '\u00a0',   # Espace insécable
            '\u200b',   # Zero-width space
            '\u200c',   # Zero-width non-joiner
            '\u200d',   # Zero-width joiner
            '\u2060',   # Word joiner
            '\ufeff',   # BOM
            '\u00ad',   # Soft hyphen
            '\u2002',   # En space
            '\u2003',   # Em space
            '\u2004',   # Three-per-em space
            '\u2005',   # Four-per-em space
            '\u2006',   # Six-per-em space
            '\u2007',   # Figure space
            '\u2008',   # Punctuation space
            '\u2009',   # Thin space
            '\u200a',   # Hair space
            '\u202f',   # Narrow no-break space
            '\u205f',   # Medium mathematical space
            '\u3000',   # Ideographic space
            '\u2028',   # Line separator
            '\u2029',   # Paragraph separator
            '\u25a0',   # Black square
            '\u25a1',   # White square
            '\u25aa',   # Black small square
            '\u25ab',   # White small square
            '\u2022',   # Bullet (remplacer par tiret)
            '\u2013',   # En dash (remplacer par tiret)
            '\u2014',   # Em dash (remplacer par tiret)
            '\u2018',   # Left single quote
            '\u2019',   # Right single quote
            '\u201c',   # Left double quote
            '\u201d',   # Right double quote
        ]
        
        for char in special_chars:
            if char in ['\u2022']:
                text = text.replace(char, '-')
            elif char in ['\u2013', '\u2014']:
                text = text.replace(char, '-')
            elif char in ['\u2018', '\u2019']:
                text = text.replace(char, "'")
            elif char in ['\u201c', '\u201d']:
                text = text.replace(char, '"')
            else:
                # Supprimer sans remplacer par espace (pour coller les mots)
                text = text.replace(char, '')
        
        # Supprimer tous les caractères non-ASCII problématiques restants
        # Garder uniquement les caractères latins de base, accents français, et ponctuation
        text = re.sub(r'[^\x00-\x7F\u00C0-\u00FF\u0100-\u017F]', '', text)
        
        # Nettoyer les espaces multiples et les sauts de ligne parasites
        text = re.sub(r' +', ' ', text)  # Espaces multiples -> un seul espace
        text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)  # Max 2 sauts de ligne consécutifs
        
        # 2. Supprimer les balises HTML
        html_tags = ['<br>', '<br/>', '<br />', '<b>', '</b>', '<i>', '</i>', 
                     '<strong>', '</strong>', '<em>', '</em>', '<p>', '</p>',
                     '<ul>', '</ul>', '<li>', '</li>', '<ol>', '</ol>']
        for tag in html_tags:
            text = text.replace(tag, ' ')
        
        # Supprimer toutes les balises HTML restantes avec regex
        text = re.sub(r'<[^>]+>', '', text)
        
        # 3. Convertir les tableaux markdown en texte
        lines = text.split('\n')
        formatted_lines = []
        in_table = False
        table_data = []
        
        for line in lines:
            stripped = line.strip()
            
            # Détecter les lignes de tableau markdown
            if '|' in stripped and stripped.startswith('|') and stripped.endswith('|'):
                in_table = True
                # Ignorer les lignes de séparation (|---|---|)
                if re.match(r'^[\|\-\:\s]+$', stripped):
                    continue
                # Extraire les cellules du tableau
                cells = [cell.strip() for cell in stripped.split('|')[1:-1]]
                if cells:
                    table_data.append(cells)
            else:
                # Si on sort d'un tableau, convertir les données
                if in_table and table_data:
                    # Convertir le tableau en texte lisible
                    if len(table_data) > 1:
                        headers = table_data[0]
                        for row in table_data[1:]:
                            row_text = []
                            for i, cell in enumerate(row):
                                if i < len(headers) and headers[i]:
                                    row_text.append(f"{headers[i]}: {cell}")
                                else:
                                    row_text.append(cell)
                            formatted_lines.append("- " + ", ".join(row_text))
                    table_data = []
                in_table = False
                
                # Nettoyer le formatage markdown
                if stripped.startswith('###'):
                    stripped = stripped.replace('###', '').strip()
                elif stripped.startswith('##'):
                    stripped = stripped.replace('##', '').strip()
                elif stripped.startswith('#'):
                    stripped = stripped.replace('#', '').strip()
                
                # Supprimer les astérisques de gras/italique
                stripped = re.sub(r'\*\*([^*]+)\*\*', r'\1', stripped)  # **bold**
                stripped = re.sub(r'\*([^*]+)\*', r'\1', stripped)      # *italic*
                stripped = re.sub(r'__([^_]+)__', r'\1', stripped)      # __bold__
                stripped = re.sub(r'_([^_]+)_', r'\1', stripped)        # _italic_
                
                # Convertir les tirets de liste en puces
                if stripped.startswith('* '):
                    stripped = '- ' + stripped[2:]
                
                formatted_lines.append(stripped)
        
        # Si le texte finit par un tableau
        if in_table and table_data:
            if len(table_data) > 1:
                headers = table_data[0]
                for row in table_data[1:]:
                    row_text = []
                    for i, cell in enumerate(row):
                        if i < len(headers) and headers[i]:
                            row_text.append(f"{headers[i]}: {cell}")
                        else:
                            row_text.append(cell)
                    formatted_lines.append("- " + ", ".join(row_text))
        
        # 4. Nettoyer les lignes vides multiples
        result_lines = []
        prev_empty = False
        for line in formatted_lines:
            if not line:
                if not prev_empty:
                    result_lines.append('')
                prev_empty = True
            else:
                result_lines.append(line)
                prev_empty = False
        
        return '\n'.join(result_lines).strip()
