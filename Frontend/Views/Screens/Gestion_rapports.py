# Gestion_rapports.py
"""Gestion des rapports et statistiques de la bibliothèque"""

import sys
import os
import sqlite3
import traceback
import math
from datetime import datetime, timedelta
from pathlib import Path

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# Logger
from Backend.Utils.logger import logger, setup_file_logging

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtCharts import *


# Local imports avec vérification
try:
    from Frontend.Reports.Docs.Rapports import InventoryReportDialog, ReportDialog
    from Frontend.Reports.Exports.Exports import ExportExcelDialog, ExportPdfDialog, ExportCsvDialog
    from Frontend.Reports.Components.Spoiler import Spoiler_exports, Spoiler_rapports
    logger.info("Gestion_rapports.py: Tous les modules de rapports importés avec succès")
except ImportError as e:
    logger.error(f"Gestion_rapports.py: Erreur d'importation des modules de rapports: {e}")
    raise

from Backend.Utils.paths import get_database_path

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

def get_assets_path():
    """Retourne le chemin correct vers les assets selon l'environnement"""
    if getattr(sys, 'frozen', False):
        # Mode exécutable PyInstaller
        base_path = Path(sys._MEIPASS)
    else:
        # Mode développement
        base_path = Path(__file__).parent.parent.parent.parent
    
    return base_path / 'Frontend' / 'Assets' / 'Images'

# Chemin global vers les assets
ASSETS_PATH = get_assets_path()

class GestionRapports(QWidget):
    def __init__(self, parent=None, user="Ligban"):
        super().__init__(parent)
        self.user = user
        # tout l'UI dans une méthode protégée pour pouvoir try/except autour
        try:
            self.setup_ui()
        except Exception as e:
            # log et re-raise pour debugging (ou garder seulement print pour ne pas casser l'app)
            logger.error("Erreur setup GestionRapports:", e)
            raise

    def setup_ui(self):
        self.setObjectName("gestion_rapports")

        # IMPORTANT: ne pas shadow la méthode layout() de QWidget
        # utilisez un nom d'attribut explicite pour le layout principal
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        self.main_layout.setSpacing(10)

        # Appliquer le style
        self.setStyleSheet("""
            QWidget {
                font-family: 'Roboto';
                background-color: white;
            }
            QFrame {
                background-color: white;
                border-radius: 10px;
                border: none;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 16px;
                font-weight: bold;
                min-height: 30px;
                padding: 5px 15px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QPushButton:pressed {
                background-color: #2A4365;
            }
            QTabWidget::pane {
                border: 2px solid #1A365D;
                border-radius: 10px;
                background: white;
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
                border: none;
                background-color: transparent;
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
            QScrollBar:horizontal {
                height: 12px;
                background: #F7FAFC;
            }
            QScrollBar::handle:horizontal {
                background: #CBD5E0;
                border-radius: 6px;
                min-width: 30px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #A0AEC0;
            }
            QToolButton {
                text-align: left;
                padding: 8px;
            }
            QToolButton:hover {
                background-color: #f0f0f0;
            }
        """)

        # Cadre principal avec bord arrondi
        main_frame = QFrame()
        main_frame.setObjectName("mainFrame")
        main_frame.setStyleSheet("""
            QFrame#mainFrame {
                background-color: white;
                border-radius: 15px;
                border: 1px solid #d8f2fd;
            }
        """)
        main_frame_layout = QVBoxLayout(main_frame)
        main_frame_layout.setContentsMargins(15, 15, 15, 15)
        main_frame_layout.setSpacing(15)

        # Titre
        title = QLabel("Rapports & Statistiques")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1A365D;")
        main_frame_layout.addWidget(title)

        # Nav bar (abrégé ici)
        nav_bar = QFrame()
        nav_bar.setMinimumSize(600, 90)
        nav_bar.setStyleSheet("QFrame { background-color: white; border-radius: 7px; border: none; }")
        nav_layout = QHBoxLayout(nav_bar)

        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)

        self.stats_btn = QPushButton("Statistiques")
        self.stats_btn.setCheckable(True)
        self.stats_btn.setChecked(True)
        self.stats_btn.setFixedSize(140, 70)

        self.reports_btn = QPushButton("Rapports")
        self.reports_btn.setCheckable(True)
        self.reports_btn.setFixedSize(120, 70)

        self.btn_group.addButton(self.stats_btn, 0)
        self.btn_group.addButton(self.reports_btn, 1)

        nav_layout.addWidget(self.stats_btn)
        nav_layout.addWidget(self.reports_btn)
        nav_layout.addStretch()

        main_frame_layout.addWidget(nav_bar)

        # Stacked widget
        self.stacked_widget = QStackedWidget()
        main_frame_layout.addWidget(self.stacked_widget)

        # Page stats
        self.stats_page = QWidget()
        self.stats_page.setLayout(QVBoxLayout())
        self.stats_tabs = QTabWidget()
        # Ajoute tes tabs via des méthodes séparées (création simple pour l'exemple)
        self.create_utilisateurs_tab()
        self.create_ressources_tab()
        self.create_emprunts_tab()
        self.create_reservations_tab()
        self.create_finances_tab()
        self.create_analyse_tab()
        self.create_gestion_tab()

        self.stats_page.layout().addWidget(self.stats_tabs)
        self.stacked_widget.addWidget(self.stats_page)

        # Page rapports
        self.reports_page = QWidget()

        self.reports_page.setLayout(QVBoxLayout())
        reports_title = QLabel("Génération de Rapports")
        reports_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1A365D; margin-bottom: 15px;")
        self.reports_page.layout().addWidget(reports_title)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.reports_page.layout().addWidget(scroll_area)

        # Content widget (toute la mise en page va dedans)
        content_layout = QVBoxLayout(scroll_area)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        content_layout.setContentsMargins(12, 12, 12, 12)
        content_layout.setSpacing(12)

        # Exemples des sections (supposant que Spoiler_exports et Spoiler_rapports existent)
        try:
            self.spoiler_exports = Spoiler_exports("Options d'exportation", parent=self)
            content_layout.addWidget(self.spoiler_exports)
        except Exception:
            # si ces widgets n'existent pas ou lèvent, on continue sans planter
            logger.warning("Warning: Spoiler_exports not available or raised an error")

        try:
            self.analytics_spoiler = Spoiler_rapports("Rapports Analytiques")
            content_layout.addWidget(self.analytics_spoiler)
        except Exception:
            logger.warning("Warning: Spoiler_rapports not available or raised an error")

        self.setup_analytics_section()
        self.setup_exports_section()

        self.reports_page.layout().addStretch()
        self.stacked_widget.addWidget(self.reports_page)

        # Connect buttons to change stacked page
        self.stats_btn.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
        self.reports_btn.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(1))

        # Ajout du main_frame dans le main_layout (self.main_layout)
        self.main_layout.addWidget(main_frame)

    def setup_exports_section(self):
        # Définition des tooltips pour chaque type d'export
        export_tooltips = {
            "Excel": "Exportation au format Excel (.xlsx)\nIdéal pour l'analyse de données dans des tableurs",
            "PDF": "Exportation au format PDF\nParfait pour le partage de documents non modifiables",
            "CSV": "Exportation au format CSV (Comma Separated Values)\nFormat universel pour l'échange de données"
        }

        # Ajout des boutons avec images
        exports = [
            ("Excel", self.export_excel),
            ("PDF", self.export_pdf),
            ("CSV", self.export_csv)
        ]

        for i, (export_type, callback) in enumerate(exports, 1):
            image_path = (ASSETS_PATH / "Image d'export" / f"{i}.png").as_posix()
            tooltip_text = export_tooltips.get(export_type, f"Exportation {export_type}")
            self.spoiler_exports.add_button(image_path, tooltip_text, callback)

    def setup_analytics_section(self):
        """Configure la section des rapports analytiques"""
        reports = [
            ("Rapports d'inventaire", self.generate_stats_report),
            ("Rapports analytique", self.generate_all_report)
        ]
        
        # Chemins des images (compatible PyInstaller)
        image_paths = [
            (ASSETS_PATH / "Image de rapport" / "1.png").as_posix(),
            (ASSETS_PATH / "Image de rapport" / "2.png").as_posix()
        ]
        
        for i, (report_name, callback) in enumerate(reports):
            image_path = image_paths[i] if i < len(image_paths) else None
            self.analytics_spoiler.add_button(report_name, image_path, callback)

    def export_excel(self):
        logger.info("Export Excel déclenché")

        def get_database_tables():
            """Récupère toutes les tables de la base de données avec leurs colonnes"""
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer toutes les tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            
            db_tables = {}
            
            for table in tables:
                table_name = table[0]
                
                # Récupérer les colonnes de chaque table
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                
                # Extraire les noms de colonnes
                column_names = [col[1] for col in columns]
                db_tables[table_name] = column_names
            
            conn.close()
            return db_tables
        # Récupérer les tables de la base de données
        try:
            db_tables = get_database_tables()
            
            # Créer et afficher le dialog d'export
            dialog = ExportExcelDialog(db_tables, self, self.user)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de se connecter à la base de données:\n{str(e)}")
    
    def export_pdf(self):
        logger.info("Export PDF déclenché")
        # Récupérer les tables de la base de données
        try:
            def get_database_tables():
                """Récupère toutes les tables de la base de données avec leurs colonnes"""
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                
                # Récupérer toutes les tables
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = cursor.fetchall()
                
                db_tables = {}
                
                for table in tables:
                    table_name = table[0]
                    
                    # Récupérer les colonnes de chaque table
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    columns = cursor.fetchall()
                    
                    # Extraire les noms de colonnes
                    column_names = [col[1] for col in columns]
                    db_tables[table_name] = column_names
                
                conn.close()
                return db_tables
            db_tables = get_database_tables()
            
            # Créer et afficher le dialog d'export
            dialog = ExportPdfDialog(db_tables, self, self.user)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de se connecter à la base de données:\n{str(e)}")
    
    def export_csv(self):
        logger.info("Export CSV déclenché")
        def get_database_tables():
            """Récupère toutes les tables de la base de données avec leurs colonnes"""
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer toutes les tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            
            db_tables = {}
            
            for table in tables:
                table_name = table[0]
                
                # Récupérer les colonnes de chaque table
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                
                # Extraire les noms de colonnes
                column_names = [col[1] for col in columns]
                db_tables[table_name] = column_names
            
            conn.close()
            return db_tables
        
        # Récupérer les tables de la base de données
        try:
            db_tables = get_database_tables()
            
            # Créer et afficher le dialog d'export
            dialog = ExportCsvDialog(db_tables, self, self.user)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de se connecter à la base de données:\n{str(e)}")

    def generate_all_report(self):
        logger.info("Rapport de tous déclenché")
        dialog = ReportDialog(self)
        dialog.exec()

    def generate_stats_report(self):
        logger.info("Rapport statistiques déclenché")
        dialog = InventoryReportDialog(self)
        dialog.exec()
    
    def create_utilisateurs_tab(self):
        """Crée et ajoute l'onglet 'Utilisateurs' (widget + scrollarea).
        Appelle les fonctions de récupération de données et création de graphiques.
        Ne bloque pas si une fonction auxiliaire manque — affiche un placeholder.
        """
        try:
            # Tab container (le widget réellement ajouté au QTabWidget)
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)
            tab_layout.setSpacing(0)

            # Scroll area (conteneur défilable du contenu réel)
            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            # Content widget (toute la mise en page va dedans)
            content = QWidget()
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            # Titre
            title_label = QLabel("STATISTIQUES SUR LES UTILISATEURS")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # --- Section visualisations (grid) ---
            graphs_section = QGroupBox("Visualisations des données utilisateurs")
            graphs_section.setMinimumHeight(1600)
            graphs_layout = QGridLayout(graphs_section)
            graphs_layout.setSpacing(12)
            graphs_layout.setContentsMargins(12, 12, 12, 12)

            # Récupération des données : encapsuler chaque appel dans try/except pour robustesse
            try:
                user_stats = self.get_user_statistics()
            except Exception as e:
                logger.warning("Warning get_user_statistics failed:", e)
                user_stats = {}

            try:
                gender_data = self.get_gender_distribution()
            except Exception as e:
                logger.warning("Warning get_gender_distribution failed:", e)
                gender_data = {}

            try:
                type_data = self.get_user_type_distribution()
            except Exception as e:
                logger.warning("Warning get_user_type_distribution failed:", e)
                type_data = {}

            try:
                status_data = self.get_account_status_distribution()
            except Exception as e:
                logger.warning("Warning get_account_status_distribution failed:", e)
                status_data = {}

            try:
                timeline_data = self.get_registration_timeline()
            except Exception as e:
                logger.warning("Warning get_registration_timeline failed:", e)
                timeline_data = {}

            try:
                engagement_stats = self.get_engagement_stats()
            except Exception as e:
                logger.warning("Warning get_engagement_stats failed:", e)
                engagement_stats = {}

            try:
                behavioral_stats = self.get_behavioral_stats()
            except Exception as e:
                logger.warning("Warning get_behavioral_stats failed:", e)
                behavioral_stats = {}

            # Création des widgets graphiques : utiliser des placeholders si les fonctions manquent
            try:
                gender_chart = self.create_pie_chart("Répartition par Sexe", gender_data)
                gender_chart.setMinimumHeight(500)
            except Exception:
                gender_chart = QLabel("Graphique sexe (placeholder)")
                gender_chart.setAlignment(Qt.AlignmentFlag.AlignCenter)
                gender_chart.setMinimumHeight(200)

            try:
                type_chart = self.create_bar_chart("Répartition par Type d'Utilisateur", type_data)
                type_chart.setMinimumHeight(500)
            except Exception:
                type_chart = QLabel("Graphique type (placeholder)")
                type_chart.setAlignment(Qt.AlignmentFlag.AlignCenter)
                type_chart.setMinimumHeight(200)

            try:
                status_chart = self.create_bar_chart("Répartition par Statut de Compte", status_data)
            except Exception:
                status_chart = QLabel("Graphique statut (placeholder)")
                status_chart.setAlignment(Qt.AlignmentFlag.AlignCenter)
                status_chart.setMinimumHeight(200)

            try:
                class_data = self.get_class_distribution()
                class_heatmap = self.create_class_heatmap("Répartition des Inscrits par Classe", class_data)
                class_heatmap.setMinimumHeight(800)
            except Exception as e:
                logger.error(f"Erreur création heatmap: {e}")
                class_heatmap = QLabel("Carte thermique des classes (placeholder)")
                class_heatmap.setAlignment(Qt.AlignmentFlag.AlignCenter)
                class_heatmap.setMinimumHeight(700)

            # Ajouter les graphiques dans la grille
            graphs_layout.addWidget(gender_chart, 0, 0)
            graphs_layout.addWidget(type_chart, 0, 1)
            graphs_layout.addWidget(status_chart, 1, 0)
            graphs_layout.addWidget(class_heatmap, 1, 1)

            content_layout.addWidget(graphs_section)

            # --- KPIs ---
            kpi_section = QGroupBox("INDICATEURS DE PERFORMANCE (KPIs)")
            kpi_layout = QVBoxLayout(kpi_section)
            kpi_layout.setContentsMargins(8, 8, 8, 8)
            kpi_layout.setSpacing(10)

            # Démographique
            demo_group = QGroupBox("KPIs Démographiques")
            demo_layout = QHBoxLayout(demo_group)
            demo_layout.setSpacing(8)
            try:
                demo_kpis = [
                    self.create_kpi_card("Total Utilisateurs", user_stats.get('total_users', 0), "#805AD5"),
                    self.create_kpi_card("Utilisateurs Actifs", user_stats.get('active_users', 0), "#38A169"),
                    self.create_kpi_card("Ratio H/F", f"{gender_data.get('masculin', 0)}%/{gender_data.get('féminin', 0)}%", "#D53F8C"),
                    self.create_kpi_card("Taux d'Activation", f"{user_stats.get('activation_rate', 0)}%", "#3182CE")
                ]
            except Exception:
                # fallback si create_kpi_card n'existe pas
                demo_kpis = [QLabel("KPI placeholder") for _ in range(4)]

            for k in demo_kpis:
                demo_layout.addWidget(k)
            kpi_layout.addWidget(demo_group)

            # Engagement
            engagement_group = QGroupBox("KPIs d'Engagement")
            engagement_layout = QHBoxLayout(engagement_group)
            engagement_layout.setSpacing(8)
            try:
                engagement_kpis = [
                    self.create_kpi_card("MAU (30j)", engagement_stats.get('mau', 0), "#DD6B20"),
                    self.create_kpi_card("Taux d'Engagement", f"{engagement_stats.get('engagement_rate', 0)}%", "#319795"),
                    self.create_kpi_card("Fréquence Emprunts", engagement_stats.get('avg_loan_frequency', 0), "#00B5D8"),
                    self.create_kpi_card("Utilisateurs Inactifs", engagement_stats.get('inactive_users', 0), "#D69E2E"),
                    self.create_kpi_card("Taux de Rétention", f"{engagement_stats.get('retention_rate', 0)}%", "#38A169"),
                    self.create_kpi_card("Durée de Vie Moyenne", f"{engagement_stats.get('avg_lifetime_days', 0)}j", "#805AD5")
                ]
            except Exception:
                engagement_kpis = [QLabel("KPI engagement placeholder") for _ in range(6)]

            for k in engagement_kpis:
                engagement_layout.addWidget(k)
            kpi_layout.addWidget(engagement_group)

            # Comportement
            behavior_group = QGroupBox("KPIs Comportementaux")
            behavior_layout = QHBoxLayout(behavior_group)
            try:
                behavior_kpis = [
                    self.create_kpi_card("Moyenne Emprunts/User", behavioral_stats.get('avg_loans_per_user', 0), "#6B46C1"),
                    self.create_kpi_card("Power Users", behavioral_stats.get('power_users', 0), "#D53F8C"),
                    self.create_kpi_card("Taux d'Abandon", f"{behavioral_stats.get('abandonment_rate', 0)}%", "#E53E3E")
                ]
            except Exception:
                behavior_kpis = [QLabel("KPI behavior placeholder") for _ in range(3)]

            for k in behavior_kpis:
                behavior_layout.addWidget(k)
            kpi_layout.addWidget(behavior_group)

            content_layout.addWidget(kpi_section)

            # --- Top users table (optionnel) ---
            if behavioral_stats.get('top_users'):
                top_users_group = QGroupBox("Top 10 Utilisateurs les Plus Actifs")
                top_users_group.setMinimumHeight(500)
                top_users_layout = QVBoxLayout(top_users_group)
                top_table = QTableWidget()
                top_table.setColumnCount(2)
                top_table.setHorizontalHeaderLabels(["Utilisateur", "Nombre d'Emprunts"])
                top_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
                top_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
                top_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
                top_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
                top_table.setRowCount(len(behavioral_stats['top_users']))
                for row_idx, (user_name, loan_count) in enumerate(behavioral_stats['top_users']):
                    top_table.setItem(row_idx, 0, QTableWidgetItem(user_name))
                    top_table.setItem(row_idx, 1, QTableWidgetItem(str(loan_count)))
                top_users_layout.addWidget(top_table)
                content_layout.addWidget(top_users_group)

            # --- Détails tableaux ---
            table_group = QGroupBox("Détails par Catégorie")
            table_group.setMinimumHeight(250)
            table_layout = QVBoxLayout(table_group)
            detail_table = QTableWidget()
            detail_table.setColumnCount(6)
            detail_table.setHorizontalHeaderLabels(["Type", "Total", "Actifs", "Hommes", "Femmes", "% Actifs"])
            detail_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            detail_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            detail_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            detail_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            try:
                table_data = self.get_detailed_user_data()
            except Exception:
                table_data = []
            detail_table.setRowCount(len(table_data))
            for r, row_data in enumerate(table_data):
                for c, val in enumerate(row_data):
                    detail_table.setItem(r, c, QTableWidgetItem(str(val)))
            table_layout.addWidget(detail_table)
            content_layout.addWidget(table_group)

            # set the content widget into the scroll area and add the tab
            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Utilisateurs")

        except Exception as e:
            logger.error("Erreur create_utilisateurs_tab:", e)
            # fallback minimal tab so app ne plante pas
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Utilisateurs: {e}"))
            self.stats_tabs.addTab(fallback, "Utilisateurs")

    def get_user_statistics(self):
        """Récupère les statistiques globales des utilisateurs"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Total utilisateurs (toutes tables confondues)
            cursor.execute("""
                SELECT COUNT(*) FROM (
                    SELECT id_eleve FROM eleves
                    UNION ALL 
                    SELECT id_utilisateur FROM utilisateurs
                    UNION ALL
                    SELECT id_admin FROM admins
                    UNION ALL
                    SELECT id_bibliothecaire FROM bibliothecaires
                )
            """)
            stats['total_users'] = cursor.fetchone()[0]
            
            # Utilisateurs actifs
            cursor.execute("""
                SELECT COUNT(*) FROM (
                    SELECT id_eleve FROM eleves WHERE statut_compte = 'actif'
                    UNION ALL 
                    SELECT id_utilisateur FROM utilisateurs WHERE statut_compte = 'actif'
                    UNION ALL
                    SELECT id_admin FROM admins WHERE statut_compte = 'actif'
                    UNION ALL
                    SELECT id_bibliothecaire FROM bibliothecaires WHERE 1=1
                )
            """)
            stats['active_users'] = cursor.fetchone()[0]
            
            # Taux d'activation
            if stats['total_users'] > 0:
                stats['activation_rate'] = round((stats['active_users'] / stats['total_users']) * 100, 1)
            else:
                stats['activation_rate'] = 0
            conn.close()
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des stats: {e}")
            # Valeurs par défaut en cas d'erreur
            stats = {
                'total_users': 0, 
                'active_users': 0, 
                'activation_rate': 0
            }
        
        return stats

    def get_gender_distribution(self):
        """Récupère la répartition par genre"""
        gender_data = {'masculin': 0, 'féminin': 0}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Comptage par genre pour chaque table
            for table in ['eleves', 'utilisateurs', 'admins', 'bibliothecaires']:
                if table == 'bibliothecaires':
                    cursor.execute(f"SELECT sexe, COUNT(*) FROM {table} GROUP BY sexe")
                else:
                    cursor.execute(f"SELECT sexe, COUNT(*) FROM {table} GROUP BY sexe")
                
                for row in cursor.fetchall():
                    if row[0] in gender_data:
                        gender_data[row[0]] += row[1]
            
            # Conversion en pourcentages
            total = sum(gender_data.values())
            if total > 0:
                for key in gender_data:
                    gender_data[key] = round((gender_data[key] / total) * 100, 1)
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition genre: {e}")
        
        return gender_data

    def get_user_type_distribution(self):
        """Récupère la répartition par type d'utilisateur"""
        type_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Comptage pour chaque type
            cursor.execute("SELECT COUNT(*) FROM eleves")
            type_data['Élèves'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE type_utilisateur = 'enseignant'")
            type_data['Enseignants'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM utilisateurs WHERE type_utilisateur = 'personnel'")
            type_data['Personnel'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM admins")
            type_data['Admins'] = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM bibliothecaires")
            type_data['Bibliothécaires'] = cursor.fetchone()[0]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition type: {e}")
            type_data = {'Élèves': 0, 'Enseignants': 0, 'Personnel': 0, 'Admins': 0, 'Bibliothécaires': 0}
        
        return type_data
    
    def create_pie_chart(self, title, data):
        """Crée un graphique en secteurs"""
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)
        
        # Graphique
        chart_view = QChartView()
        chart = QChart()
        chart.setTitle("Répartition")
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        
        series = QPieSeries()
        
        for key, value in data.items():
            if value > 0:  # N'afficher que les segments non nuls
                slice = QPieSlice(f"{key}: {value}%", value)
                series.append(slice)
        
        chart.addSeries(series)
        chart_view.setChart(chart)
        chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        layout.addWidget(chart_view)
        return chart_frame

    def create_bar_chart(self, title, data):
        """Crée un graphique en barres"""
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)
        
        # Graphique
        chart_view = QChartView()
        chart = QChart()
        chart.setTitle("Distribution")
        
        series = QBarSeries()
        bar_set = QBarSet("Quantité")
        
        categories = []
        for key, value in data.items():
            bar_set.append(value)
            categories.append(key)
        
        series.append(bar_set)
        chart.addSeries(series)
        
        # Axe des categories
        axis_x = QBarCategoryAxis()
        axis_x.append(categories)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(axis_x)
        
        # Axe des valeurs
        axis_y = QValueAxis()
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)
        
        chart_view.setChart(chart)
        chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        layout.addWidget(chart_view)
        return chart_frame
    
    def get_class_distribution(self):
        """Récupère le nombre d'inscrits par classe depuis la table eleves"""
        class_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer le nombre d'élèves par classe
            cursor.execute("""
                SELECT nom_classe, COUNT(*) as count 
                FROM classes
                WHERE nom_classe IS NOT NULL AND nom_classe != ''
                GROUP BY nom_classe 
                ORDER BY count DESC
            """)
            
            results = cursor.fetchall()
            for row in results:
                classe_name = row[0]
                count = row[1]
                if classe_name:  # Ignorer les valeurs nulles ou vides
                    class_data[classe_name] = count
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur récupération classes: {e}")
            # Données d'exemple si erreur
            class_data = {
                '6ème': 45, '5ème': 38, '4ème': 42,
                '3ème': 35, '2nde': 28, '1ère': 25,
                'Tle': 20
            }
        
        return class_data
    
    def create_class_heatmap(self, title, data):
        """Crée une carte thermique (treemap) pour visualiser les inscrits par classe
        
        Les blocs sont proportionnels au nombre d'inscrits.
        Couleurs: Vert pour les valeurs élevées, Rouge pour les faibles.
        """
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        chart_frame.setMinimumHeight(550)
        main_layout = QVBoxLayout(chart_frame)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(5)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; font-size: 14px; margin: 5px; color: #1A365D;")
        main_layout.addWidget(title_label)
        
        # Conteneur pour la carte thermique
        heatmap_widget = QWidget()
        heatmap_widget.setMinimumHeight(280)
        heatmap_layout = QGridLayout(heatmap_widget)
        heatmap_layout.setContentsMargins(2, 2, 2, 2)
        heatmap_layout.setSpacing(2)
        
        if not data:
            no_data_label = QLabel("Aucune donnée disponible")
            no_data_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            heatmap_layout.addWidget(no_data_label, 0, 0)
            main_layout.addWidget(heatmap_widget)
            return chart_frame
        
        # Trier les données par nombre d'inscrits (décroissant)
        sorted_data = sorted(data.items(), key=lambda x: x[1], reverse=True)
        
        # Calculer le total et les valeurs min/max pour la normalisation des couleurs
        total = sum(data.values())
        max_val = max(data.values()) if data else 1
        min_val = min(data.values()) if data else 0
        val_range = max_val - min_val if max_val != min_val else 1
        
        # Fonction pour calculer la couleur en fonction de la valeur
        def get_color(value):
            """Retourne une couleur de rouge à vert selon la valeur normalisée"""
            normalized = (value - min_val) / val_range
            
            if normalized >= 0.7:  # Élevé -> Vert
                return "#38A169"  # Vert
            elif normalized >= 0.4:  # Moyen -> Orange/Jaune
                return "#D69E2E"  # Jaune-Orange
            elif normalized >= 0.2:  # Faible -> Rose/Rouge clair
                return "#F687B3"  # Rose
            else:  # Très faible -> Rouge
                return "#E53E3E"  # Rouge
        
        # Créer la disposition treemap-like
        num_items = len(sorted_data)
        
        # Déterminer le nombre de colonnes basé sur le nombre d'items
        if num_items <= 3:
            cols = num_items
        elif num_items <= 6:
            cols = 3
        elif num_items <= 12:
            cols = 4
        else:
            cols = 5
        
        row = 0
        col = 0
        
        for i, (classe_name, count) in enumerate(sorted_data):
            # Créer le bloc pour cette classe
            block = QFrame()
            block.setFrameStyle(QFrame.Shape.Box)
            
            # Couleur basée sur la valeur
            bg_color = get_color(count)
            
            # Déterminer si le texte doit être blanc ou noir selon la luminosité
            text_color = "white" if bg_color in ["#38A169", "#E53E3E", "#D69E2E"] else "#1A365D"
            
            block.setStyleSheet(f"""
                QFrame {{
                    background-color: {bg_color};
                    border-radius: 4px;
                    border: 1px solid rgba(0,0,0,0.1);
                }}
            """)
            
            # Layout vertical pour le contenu du bloc
            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(8, 8, 8, 8)
            block_layout.setSpacing(2)
            block_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            # Nom de la classe
            class_label = QLabel(str(classe_name))
            class_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            class_label.setStyleSheet(f"""
                font-weight: bold;
                font-size: 13px;
                color: {text_color};
            """)
            block_layout.addWidget(class_label)
            
            # Nombre d'inscrits
            count_label = QLabel(f"{count}")
            count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            count_label.setStyleSheet(f"""
                font-size: 18px;
                font-weight: bold;
                color: {text_color};
            """)
            block_layout.addWidget(count_label)
            
            # Pourcentage
            percentage = round((count / total) * 100, 1) if total > 0 else 0
            pct_label = QLabel(f"{percentage}%")
            pct_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pct_label.setStyleSheet(f"""
                font-size: 11px;
                color: {text_color};
                opacity: 0.8;
            """)
            block_layout.addWidget(pct_label)
            
            # Calculer le span en fonction de la proportion (pour les gros items)
            proportion = count / max_val
            col_span = 2 if proportion >= 0.8 and i < 2 else 1
            row_span = 1
            
            # S'assurer de ne pas dépasser les colonnes
            if col + col_span > cols:
                row += 1
                col = 0
            
            # Définir la taille minimum basée sur la proportion
            min_height = 60 + int(proportion * 40)
            block.setMinimumHeight(min_height)
            
            heatmap_layout.addWidget(block, row, col, row_span, col_span)
            
            col += col_span
            if col >= cols:
                row += 1
                col = 0
        
        # Étirer les colonnes et lignes de manière égale
        for c in range(cols):
            heatmap_layout.setColumnStretch(c, 1)
        for r in range(row + 1):
            heatmap_layout.setRowStretch(r, 1)
        
        main_layout.addWidget(heatmap_widget)
        
        # Légende
        legend_layout = QHBoxLayout()
        legend_layout.setContentsMargins(0, 5, 0, 0)
        legend_layout.setSpacing(15)
        
        legend_items = [
            ("#38A169", "Élevé"),
            ("#D69E2E", "Moyen"),
            ("#F687B3", "Faible"),
            ("#E53E3E", "Très faible")
        ]
        
        legend_layout.addStretch()
        for color, label_text in legend_items:
            legend_item = QHBoxLayout()
            
            color_box = QFrame()
            color_box.setFixedSize(16, 16)
            color_box.setStyleSheet(f"background-color: {color}; border-radius: 3px;")
            legend_item.addWidget(color_box)
            
            item_label = QLabel(label_text)
            item_label.setStyleSheet("font-size: 10px; color: #4A5568;")
            legend_item.addWidget(item_label)
            
            legend_layout.addLayout(legend_item)
        legend_layout.addStretch()
        
        main_layout.addLayout(legend_layout)
        
        return chart_frame

    def get_account_status_distribution(self):
        """Récupère la répartition par statut de compte"""
        status_data = {'actif': 0, 'suspendu': 0, 'inactif': 0}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Comptage par statut pour chaque table
            for table in ['eleves', 'utilisateurs', 'admins']:
                cursor.execute(f"SELECT statut_compte, COUNT(*) FROM {table} GROUP BY statut_compte")
                
                for row in cursor.fetchall():
                    if row[0] in status_data:
                        status_data[row[0]] += row[1]
            
            # Pour les bibliothécaires, tous sont considérés comme actifs
            cursor.execute("SELECT COUNT(*) FROM bibliothecaires")
            status_data['actif'] += cursor.fetchone()[0]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition statut: {e}")
        
        return status_data

    def get_registration_timeline(self):
        """Récupère l'évolution des inscriptions par mois"""
        timeline_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer les dates d'inscription de toutes les tables
            queries = [
                "SELECT date_inscription FROM eleves WHERE date_inscription IS NOT NULL",
                "SELECT date_inscription FROM utilisateurs WHERE date_inscription IS NOT NULL",
                "SELECT date_inscription FROM admins WHERE date_inscription IS NOT NULL",
                "SELECT date_inscription FROM bibliothecaires WHERE date_inscription IS NOT NULL"
            ]
            
            all_dates = []
            for query in queries:
                cursor.execute(query)
                dates = cursor.fetchall()
                all_dates.extend([date[0] for date in dates])
            
            # Grouper par mois
            for date_str in all_dates:
                try:
                    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                    month_year = date_obj.strftime('%Y-%m')
                    timeline_data[month_year] = timeline_data.get(month_year, 0) + 1
                except:
                    continue
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur timeline: {e}")
            # Données d'exemple si erreur
            timeline_data = {
                '2023-01': 15,
                '2023-02': 20,
                '2023-03': 25,
                '2023-04': 30,
                '2023-05': 35
            }
        
        return timeline_data

    def get_detailed_user_data(self):
        """Récupère les données détaillées par catégorie d'utilisateur"""
        detailed_data = []
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Données pour les élèves
            cursor.execute("""
                SELECT 
                    'Élèves' as type,
                    COUNT(*) as total,
                    COALESCE(SUM(CASE WHEN statut_compte = 'actif' THEN 1 ELSE 0 END), 0) as actifs,
                    COALESCE(SUM(CASE WHEN sexe = 'masculin' THEN 1 ELSE 0 END), 0) as hommes,
                    COALESCE(SUM(CASE WHEN sexe = 'féminin' THEN 1 ELSE 0 END), 0) as femmes
                FROM eleves
            """)
            eleves_data = cursor.fetchone()
            if eleves_data:
                total = eleves_data[1]
                actifs_pct = round((eleves_data[2] / total * 100), 1) if total > 0 else 0
                detailed_data.append([*eleves_data, f"{actifs_pct}%"])
            
            # Données pour les enseignants
            cursor.execute("""
                SELECT 
                    'Enseignants' as type,
                    COUNT(*) as total,
                    COALESCE(SUM(CASE WHEN statut_compte = 'actif' THEN 1 ELSE 0 END), 0) as actifs,
                    COALESCE(SUM(CASE WHEN sexe = 'masculin' THEN 1 ELSE 0 END), 0) as hommes,
                    COALESCE(SUM(CASE WHEN sexe = 'féminin' THEN 1 ELSE 0 END), 0) as femmes
                FROM utilisateurs
                WHERE type_utilisateur = 'enseignant'
            """)
            enseignants_data = cursor.fetchone()
            if enseignants_data:
                total = enseignants_data[1]
                actifs_pct = round((enseignants_data[2] / total * 100), 1) if total > 0 else 0
                detailed_data.append([*enseignants_data, f"{actifs_pct}%"])
            
            # Données pour le personnel
            cursor.execute("""
                SELECT 
                    'Personnel' as type,
                    COUNT(*) as total,
                    COALESCE(SUM(CASE WHEN statut_compte = 'actif' THEN 1 ELSE 0 END), 0) as actifs,
                    COALESCE(SUM(CASE WHEN sexe = 'masculin' THEN 1 ELSE 0 END), 0) as hommes,
                    COALESCE(SUM(CASE WHEN sexe = 'féminin' THEN 1 ELSE 0 END), 0) as femmes
                FROM utilisateurs
                WHERE type_utilisateur = 'personnel'
            """)
            personnel_data = cursor.fetchone()
            if personnel_data:
                total = personnel_data[1]
                actifs_pct = round((personnel_data[2] / total * 100), 1) if total > 0 else 0
                detailed_data.append([*personnel_data, f"{actifs_pct}%"])
            
            # Données pour les admins
            cursor.execute("""
                SELECT 
                    'Admins' as type,
                    COUNT(*) as total,
                    COALESCE(SUM(CASE WHEN statut_compte = 'actif' THEN 1 ELSE 0 END), 0) as actifs,
                    COALESCE(SUM(CASE WHEN sexe = 'masculin' THEN 1 ELSE 0 END), 0) as hommes,
                    COALESCE(SUM(CASE WHEN sexe = 'féminin' THEN 1 ELSE 0 END), 0) as femmes
                FROM admins
            """)
            admins_data = cursor.fetchone()
            if admins_data:
                total = admins_data[1]
                actifs_pct = round((admins_data[2] / total * 100), 1) if total > 0 else 0
                detailed_data.append([*admins_data, f"{actifs_pct}%"])
            
            # Données pour les bibliothécaires
            cursor.execute("""
                SELECT 
                    'Bibliothécaires' as type,
                    COUNT(*) as total,
                    COUNT(*) as actifs,
                    COALESCE(SUM(CASE WHEN sexe = 'masculin' THEN 1 ELSE 0 END), 0) as hommes,
                    COALESCE(SUM(CASE WHEN sexe = 'féminin' THEN 1 ELSE 0 END), 0) as femmes
                FROM bibliothecaires
            """)
            biblio_data = cursor.fetchone()
            if biblio_data:
                total = biblio_data[1]
                actifs_pct = round((biblio_data[2] / total * 100), 1) if total > 0 else 0
                detailed_data.append([*biblio_data, f"{actifs_pct}%"])
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur données détaillées: {e}")
            # Données d'exemple en cas d'erreur
            detailed_data = [
                ["Élèves", "850", "800", "400", "450", "94.1%"],
                ["Enseignants", "120", "115", "60", "60", "95.8%"],
                ["Personnel", "85", "80", "40", "45", "94.1%"],
                ["Admins", "15", "15", "8", "7", "100%"],
                ["Bibliothécaires", "25", "25", "10", "15", "100%"]
            ]
        
        return detailed_data

    def create_line_chart(self, title, data):
        """Crée un graphique linéaire pour l'évolution temporelle"""
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)
        
        # Graphique
        chart_view = QChartView()
        chart = QChart()
        chart.setTitle("Évolution")
        
        series = QLineSeries()
        
        # Trier les données par mois
        sorted_months = sorted(data.keys())
        for i, month in enumerate(sorted_months):
            series.append(i, data[month])
        
        chart.addSeries(series)
        
        # Axe des catégories (mois)
        axis_x = QBarCategoryAxis()
        axis_x.append(sorted_months)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(axis_x)
        
        # Axe des valeurs
        axis_y = QValueAxis()
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)
        
        chart_view.setChart(chart)
        chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        layout.addWidget(chart_view)
        return chart_frame

    def get_engagement_stats(self):
        """Récupère les statistiques d'engagement des utilisateurs"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Utilisateurs actifs mensuels (MAU) - utilisateurs ayant emprunté dans les 30 derniers jours
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id) FROM (
                    SELECT eleve_id as user_id FROM emprunts 
                    WHERE date_emprunt >= date('now', '-30 days')
                    UNION
                    SELECT utilisateur_id as user_id FROM emprunts 
                    WHERE date_emprunt >= date('now', '-30 days')
                    UNION
                    SELECT admin_id as user_id FROM emprunts 
                    WHERE date_emprunt >= date('now', '-30 days')
                )
            """)
            stats['mau'] = cursor.fetchone()[0]
            
            # Total des utilisateurs
            cursor.execute("""
                SELECT COUNT(*) FROM (
                    SELECT id_eleve FROM eleves
                    UNION ALL 
                    SELECT id_utilisateur FROM utilisateurs
                    UNION ALL
                    SELECT id_admin FROM admins
                    UNION ALL
                    SELECT id_bibliothecaire FROM bibliothecaires
                )
            """)
            total_users = cursor.fetchone()[0]
            
            # Taux d'engagement
            if total_users > 0:
                stats['engagement_rate'] = round((stats['mau'] / total_users) * 100, 1)
            else:
                stats['engagement_rate'] = 0
                
            # Fréquence moyenne d'emprunt
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT user_id, COUNT(*) as loan_count FROM (
                        SELECT eleve_id as user_id FROM emprunts
                        UNION ALL
                        SELECT utilisateur_id as user_id FROM emprunts
                        UNION ALL
                        SELECT admin_id as user_id FROM emprunts
                    ) GROUP BY user_id
                )
            """)
            stats['avg_loan_frequency'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Utilisateurs inactifs (sans emprunt depuis 90 jours)
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id) FROM (
                    SELECT id_eleve as user_id FROM eleves 
                    WHERE id_eleve NOT IN (
                        SELECT eleve_id FROM emprunts WHERE date_emprunt >= date('now', '-90 days')
                    )
                    UNION
                    SELECT id_utilisateur as user_id FROM utilisateurs 
                    WHERE id_utilisateur NOT IN (
                        SELECT utilisateur_id FROM emprunts WHERE date_emprunt >= date('now', '-90 days')
                    )
                    UNION
                    SELECT id_admin as user_id FROM admins 
                    WHERE id_admin NOT IN (
                        SELECT admin_id FROM emprunts WHERE date_emprunt >= date('now', '-90 days')
                    )
                )
            """)
            stats['inactive_users'] = cursor.fetchone()[0]
            
            # Taux de rétention (utilisateurs actifs après 6 mois)
            cursor.execute("""
                SELECT COUNT(*) FROM (
                    SELECT id_eleve, date_inscription FROM eleves 
                    WHERE date_inscription <= date('now', '-6 months')
                    AND id_eleve IN (
                        SELECT eleve_id FROM emprunts WHERE date_emprunt >= date('now', '-30 days')
                    )
                    UNION
                    SELECT id_utilisateur, date_inscription FROM utilisateurs 
                    WHERE date_inscription <= date('now', '-6 months')
                    AND id_utilisateur IN (
                        SELECT utilisateur_id FROM emprunts WHERE date_emprunt >= date('now', '-30 days')
                    )
                    UNION
                    SELECT id_admin, date_inscription FROM admins 
                    WHERE date_inscription <= date('now', '-6 months')
                    AND id_admin IN (
                        SELECT admin_id FROM emprunts WHERE date_emprunt >= date('now', '-30 days')
                    )
                )
            """)
            retained_users = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT COUNT(*) FROM (
                    SELECT id_eleve FROM eleves WHERE date_inscription <= date('now', '-6 months')
                    UNION
                    SELECT id_utilisateur FROM utilisateurs WHERE date_inscription <= date('now', '-6 months')
                    UNION
                    SELECT id_admin FROM admins WHERE date_inscription <= date('now', '-6 months')
                )
            """)
            total_old_users = cursor.fetchone()[0]
            
            if total_old_users > 0:
                stats['retention_rate'] = round((retained_users / total_old_users) * 100, 1)
            else:
                stats['retention_rate'] = 0
                
            # Durée de vie moyenne utilisateur
            cursor.execute("""
                SELECT AVG(julianday('now') - julianday(date_inscription)) 
                FROM (
                    SELECT date_inscription FROM eleves WHERE statut_compte = 'actif'
                    UNION ALL
                    SELECT date_inscription FROM utilisateurs WHERE statut_compte = 'actif'
                    UNION ALL
                    SELECT date_inscription FROM admins WHERE statut_compte = 'actif'
                )
            """)
            stats['avg_lifetime_days'] = round(cursor.fetchone()[0] or 0, 1)
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats engagement: {e}")
            stats = {
                'mau': 0,
                'engagement_rate': 0,
                'avg_loan_frequency': 0,
                'inactive_users': 0,
                'retention_rate': 0,
                'avg_lifetime_days': 0
            }
        
        return stats

    def get_behavioral_stats(self):
        """Récupère les statistiques comportementales des utilisateurs"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Top 10 utilisateurs les plus actifs
            cursor.execute("""
                SELECT user_name, loan_count FROM (
                    SELECT 
                        e.nom || ' ' || e.prenom as user_name,
                        COUNT(*) as loan_count
                    FROM emprunts emp
                    JOIN eleves e ON emp.eleve_id = e.id_eleve
                    GROUP BY emp.eleve_id
                    UNION ALL
                    SELECT 
                        u.nom || ' ' || u.prenom as user_name,
                        COUNT(*) as loan_count
                    FROM emprunts emp
                    JOIN utilisateurs u ON emp.utilisateur_id = u.id_utilisateur
                    GROUP BY emp.utilisateur_id
                    UNION ALL
                    SELECT 
                        a.nom || ' ' || a.prenom as user_name,
                        COUNT(*) as loan_count
                    FROM emprunts emp
                    JOIN admins a ON emp.admin_id = a.id_admin
                    GROUP BY emp.admin_id
                ) ORDER BY loan_count DESC LIMIT 10
            """)
            stats['top_users'] = cursor.fetchall()
            
            # Moyenne d'emprunts par utilisateur
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT user_id, COUNT(*) as loan_count FROM (
                        SELECT eleve_id as user_id FROM emprunts
                        UNION ALL
                        SELECT utilisateur_id as user_id FROM emprunts
                        UNION ALL
                        SELECT admin_id as user_id FROM emprunts
                    ) GROUP BY user_id
                )
            """)
            stats['avg_loans_per_user'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Utilisateurs "power users" (plus de 5 emprunts/mois)
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id) FROM (
                    SELECT user_id, COUNT(*) as monthly_loans FROM (
                        SELECT 
                            eleve_id as user_id,
                            strftime('%Y-%m', date_emprunt) as month
                        FROM emprunts
                        UNION ALL
                        SELECT 
                            utilisateur_id as user_id,
                            strftime('%Y-%m', date_emprunt) as month
                        FROM emprunts
                        UNION ALL
                        SELECT 
                            admin_id as user_id,
                            strftime('%Y-%m', date_emprunt) as month
                        FROM emprunts
                    ) GROUP BY user_id, month
                    HAVING monthly_loans > 5
                )
            """)
            stats['power_users'] = cursor.fetchone()[0]
            
            # Taux d'abandon (inactifs depuis plus de 6 mois)
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id) FROM (
                    SELECT id_eleve as user_id FROM eleves 
                    WHERE id_eleve NOT IN (
                        SELECT eleve_id FROM emprunts WHERE date_emprunt >= date('now', '-6 months')
                    )
                    UNION
                    SELECT id_utilisateur as user_id FROM utilisateurs 
                    WHERE id_utilisateur NOT IN (
                        SELECT utilisateur_id FROM emprunts WHERE date_emprunt >= date('now', '-6 months')
                    )
                    UNION
                    SELECT id_admin as user_id FROM admins 
                    WHERE id_admin NOT IN (
                        SELECT admin_id FROM emprunts WHERE date_emprunt >= date('now', '-6 months')
                    )
                )
            """)
            abandoned_users = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT COUNT(*) FROM (
                    SELECT id_eleve FROM eleves
                    UNION ALL 
                    SELECT id_utilisateur FROM utilisateurs
                    UNION ALL
                    SELECT id_admin FROM admins
                )
            """)
            total_users = cursor.fetchone()[0]
            
            if total_users > 0:
                stats['abandonment_rate'] = round((abandoned_users / total_users) * 100, 1)
            else:
                stats['abandonment_rate'] = 0
                
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats comportementales: {e}")
            stats = {
                'top_users': [],
                'avg_loans_per_user': 0,
                'power_users': 0,
                'abandonment_rate': 0
            }
        
        return stats

    def create_kpi_card(self, title, value, color):
        """Crée une carte d'indicateur visuel"""
        frame = QFrame()
        frame.setFrameStyle(QFrame.Shape.Box)
        frame.setLineWidth(1)
        frame.setStyleSheet(f"background-color: {color}; color: white; border-radius: 5px; padding: 5px;")
        layout = QVBoxLayout(frame)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; font-size: 10pt;")
        layout.addWidget(title_label)
        
        # Valeur
        value_label = QLabel(str(value))
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setStyleSheet("font-size: 14pt; font-weight: bold;")
        layout.addWidget(value_label)
        
        return frame

    def create_ressources_tab(self):
        """Crée et ajoute l'onglet 'Ressources' (widget + scrollarea), version robuste."""
        try:
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)
            tab_layout.setSpacing(0)

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            content = QWidget()
            content.setMinimumWidth(1100)
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            title_label = QLabel("STATISTIQUES SUR LES RESSOURCES")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # Récupération des données (sécurisée)
            ressources_stats = self.safe_call(self.get_ressources_statistics, default={})
            type_data = self.safe_call(self.get_ressource_type_distribution, default={})
            genre_data = self.safe_call(self.get_ressource_genre_distribution, default={})
            status_data = self.safe_call(self.get_ressource_status_distribution, default={})
            physical_state_data = self.safe_call(self.get_ressource_physical_state_distribution, default={})
            financial_stats = self.safe_call(self.get_financial_stats, default={})

            # KPI row (création sécurisée)
            indicators_layout = QHBoxLayout()
            try:
                indicator1 = self.safe_widget(lambda: self.create_kpi_card("Total Ressources", ressources_stats.get('total_ressources', 0), "#805AD5"))
                indicator2 = self.safe_widget(lambda: self.create_kpi_card("Nouvelles (Mois)", ressources_stats.get('new_this_month', 0), "#38A169"))
                indicator3 = self.safe_widget(lambda: self.create_kpi_card("Taux Disponibilité", f"{ressources_stats.get('availability_rate', 0)}%", "#3182CE"))
                indicator4 = self.safe_widget(lambda: self.create_kpi_card("Valeur Totale", f"{financial_stats.get('total_value', 0)} FCFA", "#D53F8C"))
                for w in (indicator1, indicator2, indicator3, indicator4):
                    indicators_layout.addWidget(w)
            except Exception as e:
                logger.error("[create_ressources_tab] KPI creation error:", e)
                indicators_layout.addWidget(QLabel("KPI placeholder"))

            content_layout.addLayout(indicators_layout)

            # Graphs section (chaque chart est créé en "safe_widget")
            graphs_section = QGroupBox("Visualisations des données ressources")
            graphs_section.setMinimumHeight(1100)
            graphs_layout = QGridLayout(graphs_section)
            graphs_layout.setSpacing(12)

            type_chart = self.safe_widget(lambda: self.create_pie_chart("Répartition par Type de Ressource", type_data))
            genre_chart = self.safe_widget(lambda: self.create_bar_chart("Distribution par Genre", genre_data))
            status_chart = self.safe_widget(lambda: self.create_bar_chart("Ressources par Statut", status_data))
            physical_chart = self.safe_widget(lambda: self.create_pie_chart("État Physique des Ressources", physical_state_data))

            graphs_layout.addWidget(type_chart, 0, 0)
            graphs_layout.addWidget(genre_chart, 0, 1)
            graphs_layout.addWidget(status_chart, 1, 0)
            graphs_layout.addWidget(physical_chart, 1, 1)
            content_layout.addWidget(graphs_section)

            # Finance section
            finance_section = QGroupBox("Statistiques Financières")
            finance_section.setMinimumHeight(200)
            finance_layout = QVBoxLayout(finance_section)
            finance_indicators_layout = QHBoxLayout()
            try:
                finance_kpis = [
                    self.safe_widget(lambda: self.create_kpi_card("Valeur Totale", f"{financial_stats.get('total_value', 0)} FCFA", "#805AD5")),
                    self.safe_widget(lambda: self.create_kpi_card("Prix Moyen", f"{financial_stats.get('avg_price', 0)} FCFA", "#38A169")),
                    self.safe_widget(lambda: self.create_kpi_card("Budget Mensuel", f"{financial_stats.get('monthly_budget', 0)} FCFA", "#3182CE")),
                    self.safe_widget(lambda: self.create_kpi_card("Dépense Annuelle", f"{financial_stats.get('yearly_spending', 0)} FCFA", "#D53F8C"))
                ]
                for k in finance_kpis:
                    finance_indicators_layout.addWidget(k)
            except Exception:
                finance_indicators_layout.addWidget(QLabel("Finance KPI placeholder"))

            finance_layout.addLayout(finance_indicators_layout)
            content_layout.addWidget(finance_section)

            # KPI section summary (abrégé) - tu peux remplir de la même manière que ci-dessus
            kpi_section = QGroupBox("INDICATEURS DE PERFORMANCE (KPIs)")
            kpi_layout = QVBoxLayout(kpi_section)
            # KPIs de Volume 
            volume_group = QGroupBox("KPIs de Volume")
            volume_layout = QHBoxLayout(volume_group)
            volume_kpis = [ 
                self.create_kpi_card("Total Ressources", ressources_stats.get('total_ressources', 0), "#805AD5"),
                self.create_kpi_card("Nouvelles (Mois)", ressources_stats.get('new_this_month', 0), "#38A169"),
                self.create_kpi_card("Croissance", f"{ressources_stats.get('growth_rate', 0)}%", "#3182CE"),
                self.create_kpi_card("Ressources Hors Usage", ressources_stats.get('out_of_service', 0), "#D53F8C") ]
            for kpi in volume_kpis:
                volume_layout.addWidget(kpi)
            kpi_layout.addWidget(volume_group)
            # KPIs d'État
            state_group = QGroupBox("KPIs d'État")
            state_layout = QHBoxLayout(state_group)
            state_kpis = [ self.create_kpi_card("Disponibilité", f"{ressources_stats.get('availability_rate', 0)}%", "#805AD5"),
                          self.create_kpi_card("Neuf", f"{physical_state_data.get('neuf', 0)}%", "#38A169"),
                          self.create_kpi_card("Livres désherbés", ressources_stats.get('to_weed', 0), "#3182CE"),
                          self.create_kpi_card("Taux Dégradation", f"{ressources_stats.get('degradation_rate', 0)}%", "#D53F8C") ]
            for kpi in state_kpis:
                state_layout.addWidget(kpi)
            kpi_layout.addWidget(state_group)
            # KPIs de Popularité
            popularity_group = QGroupBox("KPIs de Popularité")
            popularity_layout = QHBoxLayout(popularity_group)
            popularity_kpis = [
                self.create_kpi_card("Jamais Empruntées", ressources_stats.get('never_borrowed', 0), "#805AD5"),
                self.create_kpi_card("Top Emprunts", ressources_stats.get('top_borrowed', 0), "#38A169"),
                self.create_kpi_card("Taux Rotation", f"{ressources_stats.get('rotation_rate', 0)}%", "#3182CE"),
                self.create_kpi_card("Réservations", ressources_stats.get('reservations_count', 0), "#D53F8C") ]
            for kpi in popularity_kpis:
                popularity_layout.addWidget(kpi)
            
            kpi_layout.addWidget(popularity_group)
            content_layout.addWidget(kpi_section)

            # Table détaillée (sécurisée)
            table_group = QGroupBox("Détails par Type de Ressource")
            table_group.setMinimumHeight(200)
            table_layout = QVBoxLayout(table_group)
            detail_table = QTableWidget()
            detail_table.setColumnCount(6)
            detail_table.setHorizontalHeaderLabels(["Type", "Total", "Disponibles", "Valeur Totale", "Valeur Moyenne", "Plus Populaire"])
            detail_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            detail_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            detail_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            detail_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

            table_data = self.safe_call(self.get_detailed_ressource_data, default=[])
            detail_table.setRowCount(len(table_data))
            for r, row_data in enumerate(table_data):
                # protège la longueur des colonnes
                for c in range(6):
                    val = row_data[c] if c < len(row_data) else ""
                    detail_table.setItem(r, c, QTableWidgetItem(str(val)))
            table_layout.addWidget(detail_table)
            content_layout.addWidget(table_group)

            # finalize
            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Ressources")

        except Exception as e:
            # Catch-all: n'autorise pas le plantage, affiche l'erreur dans l'onglet
            logger.error("Erreur create_ressources_tab (catch-all):", e)
            traceback.print_exc()
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Ressources: {e}"))
            self.stats_tabs.addTab(fallback, "Ressources")

    def safe_call(self, fn, *args, default=None, **kwargs):
        """Appel sécurisé d'une fonction : renvoie default si exception."""
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            logger.debug(f"[safe_call] {fn.__name__} a levé {e}")
            traceback.print_exc()
            return default

    def safe_widget(self, factory):
        """Crée un widget via factory() ou retourne un placeholder en cas d'erreur."""
        try:
            w = factory()
            if w is None:
                return self.create_placeholder_chart("Widget vide")
            return w
        except Exception as e:
            logger.debug(f"[safe_widget] Erreur widget: {e}")
            traceback.print_exc()
            return self.create_placeholder_chart(f"Erreur widget : {e}")

    def safe_query(self, query, params=(), single=False):
        """Exécute une requête sqlite de façon sûre et retourne rows (ou row si single)."""
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute(query, params)
            if single:
                row = cursor.fetchone()
                return row
            rows = cursor.fetchall()
            return rows
        except Exception as e:
            logger.debug(f"[safe_query] Erreur SQL: {e} -- query:{query} params:{params}")
            traceback.print_exc()
            return None if single else []
        finally:
            try:
                if conn:
                    conn.close()
            except Exception:
                pass

    def get_ressources_statistics(self):
        stats = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # Total resources
            row = cursor.execute("SELECT COUNT(*) FROM ressources WHERE desherbage IS NULL").fetchone()
            stats['total_ressources'] = int(row[0]) if row and row[0] is not None else 0

            # New this month - parsing manuel des dates
            today = datetime.now()
            first_day_this_month = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            first_day_last_month = (first_day_this_month - timedelta(days=1)).replace(day=1)
            
            # Récupérer toutes les dates d'enregistrement
            cursor.execute("""
                SELECT date_enregistrement FROM ressources 
                WHERE date_enregistrement IS NOT NULL AND desherbage IS NULL
            """)
            all_dates = cursor.fetchall()
            
            new_this_month = 0
            last_month_count = 0
            
            for (date_str,) in all_dates:
                parsed_date = None
                try:
                    # Format ISO: YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS
                    if '-' in str(date_str):
                        parts = str(date_str).split(' ')[0].split('-')
                        if len(parts) >= 3:
                            parsed_date = datetime(int(parts[0]), int(parts[1]), int(parts[2]))
                    # Format DD/MM/YYYY
                    elif '/' in str(date_str):
                        parts = str(date_str).split('/')
                        if len(parts) >= 3:
                            parsed_date = datetime(int(parts[2]), int(parts[1]), int(parts[0]))
                except:
                    continue
                
                if parsed_date:
                    # Vérifier si c'est ce mois-ci
                    if parsed_date >= first_day_this_month:
                        new_this_month += 1
                    # Vérifier si c'est le mois dernier
                    elif parsed_date >= first_day_last_month and parsed_date < first_day_this_month:
                        last_month_count += 1
            
            stats['new_this_month'] = new_this_month

            # Available
            row = cursor.execute("SELECT COUNT(*) FROM ressources WHERE statut_general = 'disponible' AND desherbage IS NULL").fetchone()
            available = int(row[0]) if row and row[0] is not None else 0

            # availability rate
            total = stats['total_ressources']
            stats['availability_rate'] = round((available / total) * 100, 0) if total > 0 else 0

            # out_of_service
            row = cursor.execute("SELECT COUNT(*) FROM ressources WHERE statut_general = 'hors usage' AND desherbage IS NULL").fetchone()
            stats['out_of_service'] = int(row[0]) if row and row[0] is not None else 0

            # growth_rate (calculé avec last_month_count déjà obtenu)
            stats['growth_rate'] = round(((new_this_month - last_month_count) / last_month_count) * 100, 0) if last_month_count > 0 else 0

            # to_weed
            row = cursor.execute("SELECT COUNT(*) FROM ressources WHERE desherbage = 'oui'").fetchone()
            stats['to_weed'] = int(row[0]) if row and row[0] is not None else 0

            # degradation rate (count 'mauvais' or 'en réparation' if present)
            row = cursor.execute("SELECT COUNT(*) FROM ressources WHERE etat_physique IN ('mauvais', 'en réparation')").fetchone()
            degraded = int(row[0]) if row and row[0] is not None else 0
            stats['degradation_rate'] = round((degraded / total) * 100, 0) if total > 0 else 0

            # never_borrowed
            row = cursor.execute("""SELECT COUNT(*) FROM ressources WHERE id_ressource NOT IN (SELECT ressource_id FROM emprunts) AND desherbage IS NULL""").fetchone()
            stats['never_borrowed'] = int(row[0]) if row and row[0] is not None else 0

            # top_borrowed (count)
            row = cursor.execute("""
                SELECT ressource_id, COUNT(*) as count
                FROM emprunts
                GROUP BY ressource_id
                ORDER BY count DESC
                LIMIT 1
            """).fetchone()
            stats['top_borrowed'] = int(row[1]) if row and len(row) > 1 and row[1] is not None else 0

            # rotation rate
            row = cursor.execute("SELECT COUNT(*) FROM emprunts").fetchone()
            total_loans = int(row[0]) if row and row[0] is not None else 0
            stats['rotation_rate'] = round((total_loans / total), 1) if total > 0 else 0

            # reservations_count
            row = cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut IN ('en cours', 'validée')").fetchone()
            stats['reservations_count'] = int(row[0]) if row and row[0] is not None else 0

        except Exception as e:
            logger.error("Erreur stats ressources:", e)
            traceback.print_exc()
            stats = {
                'total_ressources': 0,
                'new_this_month': 0,
                'availability_rate': 0,
                'out_of_service': 0,
                'growth_rate': 0,
                'to_weed': 0,
                'degradation_rate': 0,
                'never_borrowed': 0,
                'top_borrowed': 0,
                'rotation_rate': 0,
                'reservations_count': 0
            }
        finally:
            if conn:
                conn.close()
        return stats

    def get_ressource_type_distribution(self):
        data = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT type_ressource, COUNT(*) FROM ressources WHERE desherbage IS NULL GROUP BY type_ressource")
            rows = cursor.fetchall()
            for k, v in rows:
                data[k if k is not None else "Inconnu"] = int(v or 0)
            total = sum(data.values())
            if total > 0:
                for key in list(data.keys()):
                    data[key] = round((data[key] / total) * 100, 1)
        except Exception as e:
            logger.error("Erreur répartition type:", e)
            traceback.print_exc()
            data = {'livre': 65, 'periodique': 15, 'DVD': 10, 'CD': 5, 'ressource numérique': 5}
        finally:
            if conn:
                conn.close()
        return data

    def get_ressource_genre_distribution(self):
        genre_data = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT genre, COUNT(*) FROM ressources
                WHERE desherbage IS NULL
                GROUP BY genre
                ORDER BY COUNT(*) DESC
                LIMIT 20
            """)
            for row in cursor.fetchall():
                key = row[0] or "Inconnu"
                genre_data[key] = int(row[1] or 0)
        except Exception as e:
            logger.error("Erreur distribution genre:", e)
            traceback.print_exc()
            genre_data = {'Roman': 120, 'Science-Fiction': 85, 'Histoire': 75, 'Science': 60, 'Informatique': 45}
        finally:
            if conn:
                conn.close()
        return genre_data

    def get_ressource_status_distribution(self):
        status_data = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT statut_general, COUNT(*) FROM ressources WHERE desherbage IS NULL GROUP BY statut_general")
            for row in cursor.fetchall():
                key = row[0] or "Inconnu"
                status_data[key] = int(row[1] or 0)
        except Exception as e:
            logger.error("Erreur répartition statut:", e)
            traceback.print_exc()
            status_data = {'disponible': 500, 'emprunté': 100, 'hors usage': 20, 'reservé': 30}
        finally:
            if conn:
                conn.close()
        return status_data

    def get_ressource_physical_state_distribution(self):
        physical_data = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT etat_physique, COUNT(*) FROM ressources WHERE desherbage IS NULL GROUP BY etat_physique")
            for row in cursor.fetchall():
                key = row[0] or "Inconnu"
                physical_data[key] = int(row[1] or 0)
            total = sum(physical_data.values())
            if total > 0:
                for k in list(physical_data.keys()):
                    physical_data[k] = round((physical_data[k] / total) * 100, 0)
        except Exception as e:
            logger.error("Erreur répartition état physique:", e)
            traceback.print_exc()
            physical_data = {'neuf': 30, 'bon': 50, 'moyen': 15, 'mauvais': 5}
        finally:
            if conn:
                conn.close()
        return physical_data

    def get_acquisition_timeline(self):
        """Récupère la timeline des acquisitions avec le total des prix par mois"""
        timeline = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # D'abord, vérifier les données brutes
            cursor.execute("""
                SELECT date_enregistrement, prix 
                FROM ressources 
                WHERE date_enregistrement IS NOT NULL AND desherbage IS NULL AND prix IS NOT NULL
            """)
            
            all_rows = cursor.fetchall()
            logger.info(f"[Timeline] Nombre de ressources avec date et prix: {len(all_rows)}")
            
            # Parser les dates manuellement (car strftime peut ne pas fonctionner avec certains formats)
            for row in all_rows:
                date_str = row[0]
                prix = row[1] if row[1] else 0
                
                # Essayer différents formats de date
                month_key = None
                try:
                    # Format ISO: YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS
                    if '-' in str(date_str):
                        parts = str(date_str).split('-')
                        if len(parts) >= 2:
                            year = parts[0][:4]
                            month = parts[1][:2]
                            month_key = f"{year}-{month}"
                    # Format DD/MM/YYYY
                    elif '/' in str(date_str):
                        parts = str(date_str).split('/')
                        if len(parts) >= 3:
                            year = parts[2][:4]
                            month = parts[1][:2]
                            month_key = f"{year}-{month}"
                except Exception as parse_err:
                    logger.warning(f"[Timeline] Erreur parsing date '{date_str}': {parse_err}")
                    continue
                
                if month_key:
                    timeline[month_key] = timeline.get(month_key, 0) + int(prix)
            
            # Trier le dictionnaire par clé (mois)
            timeline = dict(sorted(timeline.items()))
            
            logger.info(f"[Timeline] Résultat final: {timeline}")
            
        except Exception as e:
            logger.error(f"Erreur timeline acquisitions: {e}")
            traceback.print_exc()
            timeline = {'2023-01': 1500, '2023-02': 1800, '2023-03': 2200}
        finally:
            if conn:
                conn.close()
        return timeline

    def get_financial_stats(self):
        financial_data = {}
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            row = cursor.execute("SELECT SUM(COALESCE(prix,0)) FROM ressources WHERE desherbage IS NULL").fetchone()
            financial_data['total_value'] = int(row[0] or 0)

            row = cursor.execute("SELECT AVG(prix) FROM ressources WHERE prix IS NOT NULL AND desherbage IS NULL").fetchone()
            financial_data['avg_price'] = int(row[0] or 0)

            row = cursor.execute("""
                SELECT AVG(monthly_sum) FROM (
                    SELECT SUM(COALESCE(prix,0)) as monthly_sum
                    FROM ressources
                    WHERE date_enregistrement >= date('now','-12 months') AND desherbage IS NULL
                    GROUP BY strftime('%Y-%m', date_enregistrement)
                )
            """).fetchone()
            financial_data['monthly_budget'] = int(row[0] or 0)

            row = cursor.execute("""
                SELECT SUM(COALESCE(prix,0))
                FROM ressources
                WHERE date_enregistrement >= date('now','-12 months')
            """).fetchone()
            financial_data['yearly_spending'] = int(row[0] or 0)

        except Exception as e:
            logger.error("Erreur stats financières:", e)
            traceback.print_exc()
            financial_data = {'total_value':0, 'avg_price':0, 'monthly_budget':0, 'yearly_spending':0}
        finally:
            if conn:
                conn.close()
        return financial_data

    def get_detailed_ressource_data(self):
        detailed_data = []
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT type_ressource,
                    COUNT(*) as total,
                    SUM(CASE WHEN statut_general = 'disponible' THEN 1 ELSE 0 END) as disponibles,
                    SUM(COALESCE(prix,0)) as valeur_totale,
                    AVG(COALESCE(prix,0)) as valeur_moyenne
                FROM ressources
                WHERE desherbage IS NULL
                GROUP BY type_ressource
            """)
            type_stats = cursor.fetchall()
            for type_row in type_stats:
                type_name = type_row[0] or "Inconnu"
                total = int(type_row[1] or 0)
                disponibles = int(type_row[2] or 0)
                valeur_totale = int(type_row[3] or 0)
                valeur_moyenne = int(type_row[4] or 0)

                cursor.execute("""
                    SELECT r.titre, COUNT(e.id_emprunt) as nb_emprunts
                    FROM ressources r
                    LEFT JOIN emprunts e ON r.id_ressource = e.ressource_id
                    WHERE r.type_ressource = ?
                    GROUP BY r.id_ressource
                    ORDER BY nb_emprunts DESC
                    LIMIT 1
                """, (type_name,))
                popular = cursor.fetchone()
                popular_name = popular[0] if popular and popular[0] else "Aucun"

                detailed_data.append([
                    type_name,
                    total,
                    disponibles,
                    f"{valeur_totale} F",
                    f"{valeur_moyenne} F",
                    popular_name
                ])
        except Exception as e:
            logger.error("Erreur données détaillées:", e)
            traceback.print_exc()
            detailed_data = [
                ["livre", 6542, 5120, "81775F", "12F", "Harry Potter"]
            ]
        finally:
            if conn:
                conn.close()
        return detailed_data

    def create_emprunts_tab(self):
        """Crée et ajoute l'onglet 'Emprunts' (QWidget + QScrollArea)."""
        try:
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)
            tab_layout.setSpacing(0)

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            content = QWidget()
            content.setMinimumWidth(1200)
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            # Titre
            title_label = QLabel("STATISTIQUES D'EMPRUNTS")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # Récupération des données (robuste)
            try:
                emprunts_stats = self.get_emprunts_statistics()
            except Exception as e:
                logger.warning("Warning get_emprunts_statistics failed:", e)
                emprunts_stats = {}

            try:
                monthly_data = self.get_emprunts_monthly_trend()
            except Exception as e:
                logger.warning("Warning get_emprunts_monthly_trend failed:", e)
                monthly_data = {}

            try:
                user_type_data = self.get_emprunts_by_user_type()
            except Exception as e:
                logger.warning("Warning get_emprunts_by_user_type failed:", e)
                user_type_data = {}

            try:
                status_data = self.get_emprunts_status_distribution()
            except Exception as e:
                logger.warning("Warning get_emprunts_status_distribution failed:", e)
                status_data = {}

            try:
                weekday_data = self.get_emprunts_by_weekday()
            except Exception as e:
                logger.warning("Warning get_emprunts_by_weekday failed:", e)
                weekday_data = {}

            try:
                hourly_data = self.get_emprunts_by_hour()
            except Exception as e:
                logger.warning("Warning get_emprunts_by_hour failed:", e)
                hourly_data = {}

            # Indicateurs clés (KPI)
            indicators_layout = QHBoxLayout()
            try:
                indicator1 = self.create_kpi_card("Emprunts (Mois)", emprunts_stats.get('monthly_loans', 0), "#805AD5")
                indicator2 = self.create_kpi_card("Taux de Retard", f"{emprunts_stats.get('late_rate', 0)}%", "#38A169")
                indicator3 = self.create_kpi_card("Durée Moyenne", f"{emprunts_stats.get('avg_duration', 0)} jours", "#3182CE")
                indicator4 = self.create_kpi_card("Prolongations", emprunts_stats.get('total_prolongations', 0), "#D53F8C")
                for w in (indicator1, indicator2, indicator3, indicator4):
                    indicators_layout.addWidget(w)
            except Exception:
                # fallback : labels simples
                for text in ("Emprunts (Mois)", "Taux de Retard", "Durée Moyenne", "Prolongations"):
                    lbl = QLabel(f"{text} (KPI)")
                    lbl.setFixedHeight(60)
                    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    indicators_layout.addWidget(lbl)

            content_layout.addLayout(indicators_layout)

            # Graphiques
            graphs_section = QGroupBox("Visualisations des données d'emprunts")
            graphs_section.setMinimumHeight(1100)
            graphs_layout = QGridLayout(graphs_section)
            graphs_layout.setSpacing(12)
            graphs_layout.setContentsMargins(8, 8, 8, 8)

            # Emprunts par type d'utilisateur
            try:
                user_chart = self.create_bar_chart("Emprunts par Type d'Utilisateur", user_type_data)
            except Exception:
                user_chart = QLabel("Graphique par type utilisateur (placeholder)")
                user_chart.setMinimumHeight(220)
                user_chart.setAlignment(Qt.AlignmentFlag.AlignCenter)

            # Statut (stacked)
            try:
                status_chart = self.create_stacked_bar_chart("Statut des Emprunts", status_data)
            except Exception:
                status_chart = QLabel("Graphique statut (placeholder)")
                status_chart.setMinimumHeight(220)
                status_chart.setAlignment(Qt.AlignmentFlag.AlignCenter)

            # Heatmap / activité journalière
            try:
                activity_chart = self.create_heatmap_chart("Activité par Jour", weekday_data)
            except Exception:
                activity_chart = QLabel("Graphique activité (placeholder)")
                activity_chart.setMinimumHeight(220)
                activity_chart.setAlignment(Qt.AlignmentFlag.AlignTop)

            
            graphs_layout.addWidget(user_chart, 0, 0, 1, 2)
            graphs_layout.addWidget(status_chart, 1, 0)
            graphs_layout.addWidget(activity_chart, 1, 1)

            content_layout.addWidget(graphs_section)

            # KPIs détaillés
            kpi_section = QGroupBox("INDICATEURS DE PERFORMANCE (KPIs)")
            kpi_layout = QVBoxLayout(kpi_section)
            kpi_layout.setContentsMargins(8, 8, 8, 8)

            # Volume
            volume_group = QGroupBox("KPIs de Volume")
            volume_layout = QHBoxLayout(volume_group)
            try:
                volume_kpis = [
                    self.create_kpi_card("Emprunts Actifs", emprunts_stats.get('active_loans', 0), "#805AD5"),
                    self.create_kpi_card("Emprunts Mensuels", emprunts_stats.get('monthly_loans', 0), "#38A169"),
                    self.create_kpi_card("Moyenne Quotidienne", emprunts_stats.get('daily_avg', 0), "#3182CE"),
                    self.create_kpi_card("Emprunts Élèves", user_type_data.get('élève', 0), "#D53F8C")
                ]
                for k in volume_kpis:
                    volume_layout.addWidget(k)
            except Exception:
                volume_layout.addWidget(QLabel("KPIs volume (placeholder)"))
            kpi_layout.addWidget(volume_group)

            # Performance
            performance_group = QGroupBox("KPIs de Performance")
            performance_layout = QHBoxLayout(performance_group)
            try:
                performance_kpis = [
                    self.create_kpi_card("Taux Retour à Temps", f"{emprunts_stats.get('on_time_rate', 0)}%", "#805AD5"),
                    self.create_kpi_card("Taux de Retard", f"{emprunts_stats.get('late_rate', 0)}%", "#38A169"),
                    self.create_kpi_card("Durée Moyenne", f"{emprunts_stats.get('avg_duration', 0)}j", "#3182CE"),
                    self.create_kpi_card("Taux Prolongation", f"{emprunts_stats.get('prolongation_rate', 0)}%", "#D53F8C")
                ]
                for k in performance_kpis:
                    performance_layout.addWidget(k)
            except Exception:
                performance_layout.addWidget(QLabel("KPIs perf (placeholder)"))
            kpi_layout.addWidget(performance_group)

            # Temporal
            temporal_group = QGroupBox("KPIs Temporels")
            temporal_layout = QHBoxLayout(temporal_group)
            try:
                temporal_kpis = [
                    self.create_kpi_card("Heure de Pointe", f"{emprunts_stats.get('peak_hour', 0)}h", "#805AD5"),
                    self.create_kpi_card("Jour le Plus Actif", emprunts_stats.get('busiest_day', ''), "#38A169"),
                    self.create_kpi_card("Saisonnalité", f"{emprunts_stats.get('seasonality', 0)}%", "#3182CE"),
                    self.create_kpi_card("Tendance Hebdo", f"{emprunts_stats.get('weekly_trend', 0)}%", "#D53F8C")
                ]
                for k in temporal_kpis:
                    temporal_layout.addWidget(k)
            except Exception:
                temporal_layout.addWidget(QLabel("KPIs temporels (placeholder)"))
            kpi_layout.addWidget(temporal_group)

            content_layout.addWidget(kpi_section)

            # Tableau détaillé
            table_group = QGroupBox("Détails des Emprunts par Période")
            table_group.setMinimumHeight(250)
            table_layout = QVBoxLayout(table_group)
            detail_table = QTableWidget()
            detail_table.setColumnCount(6)
            detail_table.setHorizontalHeaderLabels(["Période", "Total", "En Retard", "Retournés", "Prolongations", "Ressource Populaire"])
            detail_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            detail_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            detail_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            detail_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

            try:
                table_data = self.get_detailed_emprunts_data()
            except Exception:
                table_data = []
            detail_table.setRowCount(len(table_data))
            for r, row_data in enumerate(table_data):
                for c, val in enumerate(row_data):
                    detail_table.setItem(r, c, QTableWidgetItem(str(val)))
            table_layout.addWidget(detail_table)
            content_layout.addWidget(table_group)

            # Finaliser
            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Emprunts")

        except Exception as e:
            logger.error("Erreur create_emprunts_tab:", e)
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Emprunts: {e}"))
            self.stats_tabs.addTab(fallback, "Emprunts")

    def get_emprunts_statistics(self):
        """Récupère les statistiques globales des emprunts"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Emprunts du mois en cours
            cursor.execute("""
                SELECT COUNT(*) FROM emprunts 
                WHERE date_emprunt >= date('now', 'start of month')
            """)
            stats['monthly_loans'] = cursor.fetchone()[0]
            
            # Emprunts actifs
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'actif'")
            stats['active_loans'] = cursor.fetchone()[0]
            
            # Taux de retard
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'en retard'")
            late_loans = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut IN ('retourné', 'en retard')")
            returned_loans = cursor.fetchone()[0]
            
            if returned_loans > 0:
                stats['late_rate'] = round((late_loans / returned_loans) * 100, 1)
            else:
                stats['late_rate'] = 0
                
            # Taux de retour à temps
            if returned_loans > 0:
                stats['on_time_rate'] = round(((returned_loans - late_loans) / returned_loans) * 100, 1)
            else:
                stats['on_time_rate'] = 0
                
            # Durée moyenne d'emprunt
            cursor.execute("""
                SELECT AVG(julianday(date_retour_effective) - julianday(date_emprunt)) 
                FROM emprunts 
                WHERE date_retour_effective IS NOT NULL
            """)
            stats['avg_duration'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Total des prolongations
            cursor.execute("SELECT SUM(prolongations_effectuees) FROM emprunts")
            stats['total_prolongations'] = cursor.fetchone()[0] or 0
            
            # Taux de prolongation
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE prolongations_effectuees > 0")
            prolonged_loans = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM emprunts")
            total_loans = cursor.fetchone()[0]
            
            if total_loans > 0:
                stats['prolongation_rate'] = round((prolonged_loans / total_loans) * 100, 1)
            else:
                stats['prolongation_rate'] = 0
                
            # Moyenne quotidienne d'emprunts
            cursor.execute("""
                SELECT COUNT(*) / COUNT(DISTINCT date(date_emprunt)) 
                FROM emprunts 
                WHERE date_emprunt >= date('now', '-30 days')
            """)
            stats['daily_avg'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Heure de pointe
            cursor.execute("""
                SELECT strftime('%H', date_emprunt) as hour, COUNT(*) as count
                FROM emprunts
                WHERE date_emprunt IS NOT NULL
                GROUP BY hour
                ORDER BY count DESC
                LIMIT 1
            """)
            peak = cursor.fetchone()
            stats['peak_hour'] = peak[0] if peak else "N/A"
            
            # Jour le plus actif
            cursor.execute("""
                SELECT strftime('%w', date_emprunt) as weekday, COUNT(*) as count
                FROM emprunts
                WHERE date_emprunt IS NOT NULL
                GROUP BY weekday
                ORDER BY count DESC
                LIMIT 1
            """)
            busiest = cursor.fetchone()
            weekdays = ['Dimanche', 'Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi']
            stats['busiest_day'] = weekdays[int(busiest[0])] if busiest else "N/A"
            # Saisonnalité (variation mensuelle) - avec parsing manuel
            # Récupérer toutes les dates d'emprunt des 12 derniers mois
            cursor.execute("""
                SELECT date_emprunt FROM emprunts 
                WHERE date_emprunt IS NOT NULL
            """)
            all_loan_dates = cursor.fetchall()
            
            # Calculer la date d'il y a 12 mois
            twelve_months_ago = datetime.now() - timedelta(days=365)
            seven_days_ago = datetime.now() - timedelta(days=7)
            fourteen_days_ago = datetime.now() - timedelta(days=14)
            
            monthly_counts = {}
            this_week_count = 0
            last_week_count = 0
            
            for (date_str,) in all_loan_dates:
                parsed_date = None
                month_key = None
                try:
                    # Format ISO: YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS
                    if '-' in str(date_str):
                        parts = str(date_str).split(' ')[0].split('-')
                        if len(parts) >= 3:
                            parsed_date = datetime(int(parts[0]), int(parts[1]), int(parts[2]))
                            month_key = f"{parts[0]}-{parts[1]}"
                    # Format DD/MM/YYYY
                    elif '/' in str(date_str):
                        parts = str(date_str).split('/')
                        if len(parts) >= 3:
                            parsed_date = datetime(int(parts[2]), int(parts[1]), int(parts[0]))
                            month_key = f"{parts[2]}-{parts[1]}"
                except:
                    continue
                
                if parsed_date:
                    # Compter pour la saisonnalité (12 derniers mois)
                    if parsed_date >= twelve_months_ago and month_key:
                        monthly_counts[month_key] = monthly_counts.get(month_key, 0) + 1
                    
                    # Compter pour la tendance hebdomadaire
                    if parsed_date >= seven_days_ago:
                        this_week_count += 1
                    elif parsed_date >= fourteen_days_ago and parsed_date < seven_days_ago:
                        last_week_count += 1
            
            # Calcul de la saisonnalité
            if monthly_counts:
                max_count = max(monthly_counts.values())
                min_count = min(monthly_counts.values())
                seasonality_range = max_count - min_count
                monthly_avg = sum(monthly_counts.values()) / len(monthly_counts)
                if monthly_avg > 0:
                    stats['seasonality'] = round((seasonality_range / monthly_avg) * 100, 1)
                else:
                    stats['seasonality'] = 0
            else:
                stats['seasonality'] = 0
            
            # Tendance hebdomadaire
            weekly_change = this_week_count - last_week_count
            if last_week_count > 0:
                stats['weekly_trend'] = round((weekly_change / last_week_count) * 100, 1)
            else:
                stats['weekly_trend'] = 0
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats emprunts: {e}")
            # Valeurs par défaut en cas d'erreur
            stats = {
                'monthly_loans': 0,
                'active_loans': 0,
                'late_rate': 0,
                'on_time_rate': 0,
                'avg_duration': 0,
                'total_prolongations': 0,
                'prolongation_rate': 0,
                'daily_avg': 0,
                'peak_hour': "N/A",
                'busiest_day': "N/A",
                'seasonality': 0,
                'weekly_trend': 0
            }
        
        return stats

    def get_emprunts_monthly_trend(self):
        """Récupère l'évolution des emprunts par mois (nombre d'emprunts par mois)"""
        monthly_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer toutes les dates d'emprunt
            cursor.execute("""
                SELECT date_emprunt 
                FROM emprunts 
                WHERE date_emprunt IS NOT NULL AND statut = 'actif'
            """)
            
            all_dates = cursor.fetchall()
            
            # Parser manuellement les dates
            for (date_str,) in all_dates:
                month_key = None
                try:
                    # Format ISO: YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS
                    if '-' in str(date_str):
                        parts = str(date_str).split(' ')[0].split('-')
                        if len(parts) >= 2:
                            month_key = f"{parts[0]}-{parts[1]}"
                    # Format DD/MM/YYYY
                    elif '/' in str(date_str):
                        parts = str(date_str).split('/')
                        if len(parts) >= 3:
                            month_key = f"{parts[2]}-{parts[1]}"
                except:
                    continue
                
                if month_key:
                    monthly_data[month_key] = monthly_data.get(month_key, 0) + 1
            
            # Trier par mois
            monthly_data = dict(sorted(monthly_data.items()))
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur tendance mensuelle: {e}")
            # Données d'exemple en cas d'erreur
            monthly_data = {
                '2023-01': 120,
                '2023-02': 145,
                '2023-03': 160,
                '2023-04': 180,
                '2023-05': 200
            }
        
        return monthly_data

    def get_emprunts_by_user_type(self):
        """Récupère la répartition des emprunts par type d'utilisateur"""
        user_type_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Élèves
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE eleve_id IS NOT NULL")
            user_type_data['élève'] = cursor.fetchone()[0]
            
            # Enseignants
            cursor.execute("""
                SELECT COUNT(*) FROM emprunts e
                JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                WHERE u.type_utilisateur = 'enseignant'
            """)
            user_type_data['enseignant'] = cursor.fetchone()[0]
            
            # Personnel
            cursor.execute("""
                SELECT COUNT(*) FROM emprunts e
                JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                WHERE u.type_utilisateur = 'personnel'
            """)
            user_type_data['personnel'] = cursor.fetchone()[0]
            
            # Admins
            cursor.execute("SELECT COUNT(*) FROM emprunts WHERE admin_id IS NOT NULL")
            user_type_data['admin'] = cursor.fetchone()[0]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition type utilisateur: {e}")
            # Données d'exemple en cas d'erreur
            user_type_data = {'élève': 850, 'enseignant': 120, 'personnel': 85, 'admin': 15}
        
        return user_type_data

    def get_emprunts_status_distribution(self):
        """Récupère la répartition par statut d'emprunt"""
        status_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT statut, COUNT(*) 
                FROM emprunts 
                GROUP BY statut
            """)
            
            for row in cursor.fetchall():
                status_data[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition statut: {e}")
            # Données d'exemple en cas d'erreur
            status_data = {'actif': 150, 'retourné': 1200, 'en retard': 50}
        
        return status_data

    def get_emprunts_by_weekday(self):
        """Récupère l'activité d'emprunt par jour de la semaine"""
        weekday_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT strftime('%w', date_emprunt) as weekday, COUNT(*) 
                FROM emprunts 
                WHERE date_emprunt IS NOT NULL
                GROUP BY weekday
                ORDER BY weekday
            """)
            
            weekdays = ['Dimanche', 'Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi']
            for row in cursor.fetchall():
                weekday_data[weekdays[int(row[0])]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur activité par jour: {e}")
            # Données d'exemple en cas d'erreur
            weekday_data = {
                'Lundi': 120,
                'Mardi': 145,
                'Mercredi': 160,
                'Jeudi': 180,
                'Vendredi': 200,
                'Samedi': 80,
                'Dimanche': 40
            }
        
        return weekday_data

    def get_emprunts_by_hour(self):
        """Récupère l'activité d'emprunt par heure de la journée"""
        hourly_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT strftime('%H', date_emprunt) as hour, COUNT(*) 
                FROM emprunts 
                WHERE date_emprunt IS NOT NULL
                GROUP BY hour
                ORDER BY hour
            """)
            
            for row in cursor.fetchall():
                hourly_data[f"{row[0]}h"] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur activité par heure: {e}")
            # Données d'exemple en cas d'erreur
            hourly_data = {
                '08h': 10, '09h': 25, '10h': 40, '11h': 35,
                '12h': 20, '13h': 30, '14h': 45, '15h': 50,
                '16h': 40, '17h': 30, '18h': 20
            }
        
        return hourly_data

    def get_detailed_emprunts_data(self):
        """Récupère les données détaillées des emprunts par période"""
        detailed_data = []
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Jour
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN statut = 'en retard' THEN 1 ELSE 0 END) as late,
                    SUM(CASE WHEN statut = 'retourné' THEN 1 ELSE 0 END) as returned,
                    SUM(prolongations_effectuees) as prolongations
                FROM emprunts 
                WHERE date_emprunt >= date('now', '-1 day')
            """)
            day_data = cursor.fetchone()
            
            # Ressource la plus populaire du jour
            cursor.execute("""
                SELECT r.titre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.date_emprunt >= date('now', '-1 day')
                GROUP BY e.ressource_id
                ORDER BY count DESC
                LIMIT 1
            """)
            day_popular = cursor.fetchone()
            day_popular_name = day_popular[0] if day_popular else "Aucun"
            
            detailed_data.append([
                "Jour",
                day_data[0] if day_data else 0,
                day_data[1] if day_data else 0,
                day_data[2] if day_data else 0,
                day_data[3] if day_data else 0,
                day_popular_name
            ])
            
            # Semaine
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN statut = 'en retard' THEN 1 ELSE 0 END) as late,
                    SUM(CASE WHEN statut = 'retourné' THEN 1 ELSE 0 END) as returned,
                    SUM(prolongations_effectuees) as prolongations
                FROM emprunts 
                WHERE date_emprunt >= date('now', '-7 days')
            """)
            week_data = cursor.fetchone()
            
            # Ressource la plus populaire de la semaine
            cursor.execute("""
                SELECT r.titre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.date_emprunt >= date('now', '-7 days')
                GROUP BY e.ressource_id
                ORDER BY count DESC
                LIMIT 1
            """)
            week_popular = cursor.fetchone()
            week_popular_name = week_popular[0] if week_popular else "Aucun"
            
            detailed_data.append([
                "Semaine",
                week_data[0] if week_data else 0,
                week_data[1] if week_data else 0,
                week_data[2] if week_data else 0,
                week_data[3] if week_data else 0,
                week_popular_name
            ])
            
            # Mois
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN statut = 'en retard' THEN 1 ELSE 0 END) as late,
                    SUM(CASE WHEN statut = 'retourné' THEN 1 ELSE 0 END) as returned,
                    SUM(prolongations_effectuees) as prolongations
                FROM emprunts 
                WHERE date_emprunt >= date('now', '-30 days')
            """)
            month_data = cursor.fetchone()
            
            # Ressource la plus populaire du mois
            cursor.execute("""
                SELECT r.titre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.date_emprunt >= date('now', '-30 days')
                GROUP BY e.ressource_id
                ORDER BY count DESC
                LIMIT 1
            """)
            month_popular = cursor.fetchone()
            month_popular_name = month_popular[0] if month_popular else "Aucun"
            
            detailed_data.append([
                "Mois",
                month_data[0] if month_data else 0,
                month_data[1] if month_data else 0,
                month_data[2] if month_data else 0,
                month_data[3] if month_data else 0,
                month_popular_name
            ])
            
            # Trimestre
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN statut = 'en retard' THEN 1 ELSE 0 END) as late,
                    SUM(CASE WHEN statut = 'retourné' THEN 1 ELSE 0 END) as returned,
                    SUM(prolongations_effectuees) as prolongations
                FROM emprunts 
                WHERE date_emprunt >= date('now', '-90 days')
            """)
            quarter_data = cursor.fetchone()
            
            # Ressource la plus populaire du trimestre
            cursor.execute("""
                SELECT r.titre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.date_emprunt >= date('now', '-90 days')
                GROUP BY e.ressource_id
                ORDER BY count DESC
                LIMIT 1
            """)
            quarter_popular = cursor.fetchone()
            quarter_popular_name = quarter_popular[0] if quarter_popular else "Aucun"
            
            detailed_data.append([
                "Trimestre",
                quarter_data[0] if quarter_data else 0,
                quarter_data[1] if quarter_data else 0,
                quarter_data[2] if quarter_data else 0,
                quarter_data[3] if quarter_data else 0,
                quarter_popular_name
            ])
            
            # Année
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN statut = 'en retard' THEN 1 ELSE 0 END) as late,
                    SUM(CASE WHEN statut = 'retourné' THEN 1 ELSE 0 END) as returned,
                    SUM(prolongations_effectuees) as prolongations
                FROM emprunts 
                WHERE date_emprunt >= date('now', '-365 days')
            """)
            year_data = cursor.fetchone()
            
            # Ressource la plus populaire de l'année
            cursor.execute("""
                SELECT r.titre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE e.date_emprunt >= date('now', '-365 days')
                GROUP BY e.ressource_id
                ORDER BY count DESC
                LIMIT 1
            """)
            year_popular = cursor.fetchone()
            year_popular_name = year_popular[0] if year_popular else "Aucun"
            
            detailed_data.append([
                "Année",
                year_data[0] if year_data else 0,
                year_data[1] if year_data else 0,
                year_data[2] if year_data else 0,
                year_data[3] if year_data else 0,
                year_popular_name
            ])
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur données détaillées emprunts: {e}")
            # Données d'exemple en cas d'erreur
            detailed_data = [
                ["Jour", "38", "5", "30", "3", "Le Petit Prince"],
                ["Semaine", "210", "18", "180", "25", "Harry Potter"],
                ["Mois", "1245", "106", "1100", "327", "1984"],
                ["Trimestre", "3685", "312", "3300", "980", "Les Misérables"],
                ["Année", "14892", "1265", "13500", "3942", "Encyclopédie"]
            ]
        
        return detailed_data
    
    def create_stacked_bar_chart(self, title, data):
        """Crée un graphique en barres empilées"""
        chart_frame = QFrame()
        chart_frame.setMaximumWidth(500)
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)
        
        # Graphique
        chart_view = QChartView()
        chart = QChart()
        chart.setTitle("Répartition")
        
        series = QStackedBarSeries()
        
        # Créer un ensemble de barres pour chaque catégorie
        for category, value in data.items():
            bar_set = QBarSet(category)
            bar_set.append(value)
            series.append(bar_set)
        
        chart.addSeries(series)
        
        # Axe des catégories
        axis_x = QBarCategoryAxis()
        axis_x.append(["Statuts"])
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(axis_x)
        
        # Axe des valeurs
        axis_y = QValueAxis()
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)
        
        chart_view.setChart(chart)
        chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        layout.addWidget(chart_view)
        return chart_frame

    def create_heatmap_chart(self, title, data):
        """Crée une représentation de heatmap"""
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)
        
        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)
        
        # Créer une grille pour simuler une heatmap
        grid_widget = QWidget()
        grid_layout = QGridLayout(grid_widget)
        grid_layout.setSpacing(2)
        
        # Trouver la valeur maximale pour la normalisation des couleurs
        max_value = max(data.values()) if data else 1
        
        # Créer des cases colorées pour chaque jour
        weekdays = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
        for i, day in enumerate(weekdays):
            value = data.get(day, 0)
            # Calculer l'intensité de la couleur (0-255)
            intensity = int((value / max_value) * 255) if max_value > 0 else 0
            
            day_label = QLabel(day)
            day_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            day_label.setStyleSheet(f"background-color: rgba(0, 128, 0, {intensity/255}); padding: 5px;")
            
            value_label = QLabel(str(value))
            value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            grid_layout.addWidget(day_label, 0, i)
            grid_layout.addWidget(value_label, 1, i)
        
        layout.addWidget(grid_widget)
        return chart_frame

    def create_reservations_tab(self):
        """Crée et ajoute l'onglet 'Réservations' (QWidget + QScrollArea)."""
        try:
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            content = QWidget()
            content.setMinimumWidth(1200)
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            title_label = QLabel("STATISTIQUES DE RÉSERVATIONS")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # Récupération sûre des données
            try:
                reservations_stats = self.get_reservations_statistics()
            except Exception as e:
                logger.warning("Warning get_reservations_statistics failed:", e)
                reservations_stats = {}

            try:
                status_data = self.get_reservations_status_distribution()
            except Exception:
                status_data = {}

            try:
                timeline_data = self.get_reservations_timeline()
            except Exception:
                timeline_data = {}

            try:
                top_reserved_data = self.get_top_reserved_resources()
            except Exception:
                top_reserved_data = {}

            try:
                wait_time_data = self.get_wait_time_stats()
            except Exception:
                wait_time_data = {}

            # KPIs
            indicators_layout = QHBoxLayout()
            try:
                indicator1 = self.create_kpi_card("Réservations Actives", reservations_stats.get('active_reservations', 0), "#4C6EF5")
                indicator2 = self.create_kpi_card("Taux de Validation", f"{reservations_stats.get('validation_rate', 0)}%", "#40C057")
                indicator3 = self.create_kpi_card("Temps Attente Moyen", f"{wait_time_data.get('avg_wait_time', 0)} jours", "#FD7E14")
                for w in (indicator1, indicator2, indicator3):
                    indicators_layout.addWidget(w)
            except Exception:
                for text in ("Réservations Actives", "Taux de Validation", "Temps Attente Moyen"):
                    lbl = QLabel(f"{text} (KPI)")
                    lbl.setFixedHeight(60)
                    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    indicators_layout.addWidget(lbl)
            content_layout.addLayout(indicators_layout)

            # Graphiques
            graphs_section = QGroupBox("Visualisations des données de réservations")
            graphs_section.setMinimumHeight(1100)
            graphs_layout = QGridLayout(graphs_section)

            try:
                status_chart = self.create_bar_chart("Réservations par Statut", status_data)
            except Exception:
                status_chart = QLabel("Graphique statut réservations (placeholder)"); status_chart.setMinimumHeight(200)

            try:
                top_chart = self.create_bar_chart("Top 10 Ressources les Plus Réservées", top_reserved_data)
            except Exception:
                top_chart = QLabel("Graphique top réservées (placeholder)"); top_chart.setMinimumHeight(200)

            try:
                wait_time_chart = self.create_bar_chart("Temps d'Attente Moyen par Statut", wait_time_data.get('wait_by_status', {}))
            except Exception:
                wait_time_chart = QLabel("Graphique temps attente (placeholder)"); wait_time_chart.setMinimumHeight(200)

            graphs_layout.addWidget(status_chart, 0, 0, 1, 2)
            graphs_layout.addWidget(top_chart, 1, 0)
            graphs_layout.addWidget(wait_time_chart, 1, 1)
            content_layout.addWidget(graphs_section)

            # KPIs détaillés
            kpi_section = QGroupBox("INDICATEURS DE PERFORMANCE (KPIs)")
            kpi_layout = QVBoxLayout(kpi_section)

            demand_group = QGroupBox("KPIs de Demande")
            demand_layout = QHBoxLayout(demand_group)
            try:
                demand_kpis = [
                    self.create_kpi_card("Réservations Actives", reservations_stats.get('active_reservations', 0), "#4C6EF5"),
                    self.create_kpi_card("Ressources en Attente", reservations_stats.get('resources_with_queue', 0), "#E64980")
                ]
                for k in demand_kpis: demand_layout.addWidget(k)
            except Exception:
                demand_layout.addWidget(QLabel("KPIs demande (placeholder)"))
            kpi_layout.addWidget(demand_group)

            performance_group = QGroupBox("KPIs de Performance")
            performance_layout = QHBoxLayout(performance_group)
            try:
                performance_kpis = [
                    self.create_kpi_card("Temps Attente Moy.", f"{wait_time_data.get('avg_wait_time', 0)}j", "#4C6EF5"),
                    self.create_kpi_card("Taux Annulation", f"{reservations_stats.get('cancellation_rate', 0)}%", "#40C057"),
                    self.create_kpi_card("Taux Expiration", f"{reservations_stats.get('expiration_rate', 0)}%", "#FD7E14"),
                ]
                for k in performance_kpis: performance_layout.addWidget(k)
            except Exception:
                performance_layout.addWidget(QLabel("KPIs performance (placeholder)"))
            kpi_layout.addWidget(performance_group)

            content_layout.addWidget(kpi_section)

            # Tableau top réservations si data dispo
            if top_reserved_data:
                top_group = QGroupBox("Top 10 des Ressources les Plus Réservées")
                top_group.setMinimumHeight(500)
                top_layout = QVBoxLayout(top_group)
                top_table = QTableWidget()
                top_table.setColumnCount(2)
                top_table.setHorizontalHeaderLabels(["Ressource", "Nombre de Réservations"])
                top_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
                top_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
                top_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
                top_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

                table_data = []
                for resource_name, count in list(top_reserved_data.items())[:10]:
                    table_data.append([resource_name, count])
                top_table.setRowCount(len(table_data))
                for r, row in enumerate(table_data):
                    for c, val in enumerate(row):
                        top_table.setItem(r, c, QTableWidgetItem(str(val)))
                top_layout.addWidget(top_table)
                content_layout.addWidget(top_group)

            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Réservations")

        except Exception as e:
            logger.error("Erreur create_reservations_tab:", e)
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Réservations: {e}"))
            self.stats_tabs.addTab(fallback, "Réservations")

    def get_reservations_statistics(self):
        """Récupère les statistiques globales des réservations"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Réservations actives
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'en cours'")
            stats['active_reservations'] = cursor.fetchone()[0]
            
            # Total des réservations
            cursor.execute("SELECT COUNT(*) FROM reservations")
            total_reservations = cursor.fetchone()[0]
            
            # Réservations validées
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'validée'")
            validated = cursor.fetchone()[0]
            
            # Taux de validation
            if total_reservations > 0:
                stats['validation_rate'] = round((validated / total_reservations) * 100, 1)
            else:
                stats['validation_rate'] = 0
                
            # Réservations annulées
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'annulée'")
            cancelled = cursor.fetchone()[0]
            
            # Taux d'annulation
            if total_reservations > 0:
                stats['cancellation_rate'] = round((cancelled / total_reservations) * 100, 1)
            else:
                stats['cancellation_rate'] = 0
                
            # Réservations expirées
            cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'expirée'")
            expired = cursor.fetchone()[0]
            
            # Taux d'expiration
            if total_reservations > 0:
                stats['expiration_rate'] = round((expired / total_reservations) * 100, 1)
            else:
                stats['expiration_rate'] = 0
                
            # Ressources avec file d'attente
            cursor.execute("SELECT COUNT(DISTINCT ressource_id) FROM reservations WHERE statut = 'en cours'")
            stats['resources_with_queue'] = cursor.fetchone()[0]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats réservations: {e}")
            # Valeurs par défaut en cas d'erreur
            stats = {
                'active_reservations': 0,
                'validation_rate': 0,
                'cancellation_rate': 0,
                'expiration_rate': 0,
                'resources_with_queue': 0
            }
        
        return stats

    def get_reservations_status_distribution(self):
        """Récupère la répartition des réservations par statut"""
        status_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT statut, COUNT(*) 
                FROM reservations 
                GROUP BY statut
            """)
            
            for row in cursor.fetchall():
                status_data[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition statut: {e}")
            # Données d'exemple en cas d'erreur
            status_data = {'en cours': 50, 'validée': 120, 'annulée': 30, 'expirée': 20}
        
        return status_data

    def get_reservations_timeline(self):
        """Récupère l'évolution des réservations par mois"""
        timeline_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT strftime('%Y-%m', date_reservation) as month, COUNT(*) 
                FROM reservations 
                WHERE date_reservation IS NOT NULL
                GROUP BY month
                ORDER BY month
            """)
            
            for row in cursor.fetchall():
                timeline_data[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur timeline réservations: {e}")
            # Données d'exemple en cas d'erreur
            timeline_data = {
                '2023-01': 15,
                '2023-02': 20,
                '2023-03': 25,
                '2023-04': 30,
                '2023-05': 35
            }
        
        return timeline_data

    def get_top_reserved_resources(self):
        """Récupère les ressources les plus réservées"""
        top_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT r.titre, COUNT(*) as count
                FROM reservations res
                JOIN ressources r ON res.ressource_id = r.id_ressource
                GROUP BY res.ressource_id
                ORDER BY count DESC
                LIMIT 10
            """)
            
            for row in cursor.fetchall():
                top_data[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur top réservations: {e}")
            # Données d'exemple en cas d'erreur
            top_data = {
                'Harry Potter': 25,
                'Le Petit Prince': 20,
                '1984': 18,
                'Les Misérables': 15,
                'Encyclopédie Universelle': 12
            }
        
        return top_data

    def get_wait_time_stats(self):
        """Récupère les statistiques sur les temps d'attente"""
        wait_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Temps d'attente moyen
            cursor.execute("""
                SELECT AVG(julianday(date_expiration_reservation) - julianday(date_reservation))
                FROM reservations 
                WHERE date_expiration_reservation IS NOT NULL AND date_reservation IS NOT NULL
            """)
            wait_data['avg_wait_time'] = round(cursor.fetchone()[0] or 0, 1)
            

            # Temps d'attente par statut
            wait_data['wait_by_status'] = {}
            cursor.execute("""
                SELECT statut, AVG(julianday(date_expiration_reservation) - julianday(date_reservation))
                FROM reservations 
                WHERE date_expiration_reservation IS NOT NULL AND date_reservation IS NOT NULL
                GROUP BY statut
            """)
            
            for row in cursor.fetchall():
                wait_data['wait_by_status'][row[0]] = round(row[1] or 0, 1)
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats temps attente: {e}")
            # Valeurs par défaut en cas d'erreur
            wait_data = {
                'avg_wait_time': 0,
                'wait_by_status': {'en cours': 5.0, 'validée': 3.0, 'expirée': 7.0}
            }
        
        return wait_data

    def create_finances_tab(self):
        """Crée et ajoute l'onglet 'Finances' (QWidget + QScrollArea)."""
        try:
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            content = QWidget()
            content.setMinimumWidth(1200)
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            title_label = QLabel("STATISTIQUES FINANCIÈRES (AMENDES)")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # Récupération des données
            try:
                fines_stats = self.get_fines_statistics()
            except Exception:
                fines_stats = {}

            try:
                motif_data = self.get_fines_by_motif()
            except Exception:
                motif_data = {}

            try:
                timeline_data = self.get_fines_timeline()
            except Exception:
                timeline_data = {}

            try:
                user_data = self.get_fines_by_user()
            except Exception:
                user_data = {}

            try:
                status_data = self.get_fines_status_distribution()
            except Exception:
                status_data = {}

            try:
                collection_stats = self.get_collection_financial_stats()
            except Exception:
                collection_stats = {}

            # KPIs
            indicators_layout = QHBoxLayout()
            try:
                indicator1 = self.create_kpi_card("Total Amendes", f"{fines_stats.get('total_fines', 0)} F", "#805AD5")
                indicator2 = self.create_kpi_card("Amendes Payées", f"{fines_stats.get('paid_fines', 0)} F", "#38A169")
                indicator3 = self.create_kpi_card("Taux Recouvrement", f"{fines_stats.get('recovery_rate', 0)} F", "#3182CE")
                indicator4 = self.create_kpi_card("Moyenne par Amende", f"{fines_stats.get('avg_fine', 0)} F", "#D53F8C")
                for w in (indicator1, indicator2, indicator3, indicator4):
                    indicators_layout.addWidget(w)
            except Exception:
                for text in ("Total Amendes", "Amendes Payées", "Taux Recouvrement", "Moyenne par Amende"):
                    lbl = QLabel(f"{text} (KPI)")
                    lbl.setFixedHeight(60)
                    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    indicators_layout.addWidget(lbl)
            content_layout.addLayout(indicators_layout)

            # Graphiques
            graphs_section = QGroupBox("Visualisations des données financières")
            graphs_section.setMinimumHeight(800)
            graphs_layout = QGridLayout(graphs_section)

            try:
                motif_chart = self.create_pie_chart("Répartition par Motif", motif_data)
            except Exception:
                motif_chart = QLabel("Graphique motifs (placeholder)"); motif_chart.setMinimumHeight(200)

            try:
                recouvrement_chart = self.create_line_chart("Évolution des Recouvrements", timeline_data)
            except Exception:
                recouvrement_chart = QLabel("Graphique recouvrements (placeholder)"); recouvrement_chart.setMinimumHeight(200)

            try:
                user_chart = self.create_bar_chart("Amendes par Utilisateur", user_data)
            except Exception:
                user_chart = QLabel("Graphique amendes par utilisateur (placeholder)"); user_chart.setMinimumHeight(200)

            try:
                status_chart = self.create_bar_chart("Statut des Amendes", status_data)
            except Exception:
                status_chart = QLabel("Graphique statut amendes (placeholder)"); status_chart.setMinimumHeight(200)

            graphs_layout.addWidget(motif_chart, 0, 0, 2, 1)
            graphs_layout.addWidget(user_chart, 2, 0)
            graphs_layout.addWidget(status_chart, 2, 1)
            content_layout.addWidget(graphs_section)

            # KPIs détaillés
            kpi_section = QGroupBox("INDICATEURS DE PERFORMANCE (KPIs)")
            kpi_layout = QVBoxLayout(kpi_section)

            fines_group = QGroupBox("KPIs d'Amendes")
            fines_layout = QHBoxLayout(fines_group)
            try:
                fines_kpis = [
                    self.create_kpi_card("Amendes Impayées", f"{fines_stats.get('unpaid_amount', 0)} F", "#805AD5"),
                    self.create_kpi_card("Collecte Mensuelle", f"{fines_stats.get('monthly_collection', 0)} F", "#38A169"),
                    self.create_kpi_card("Taux Recouvrement", f"{fines_stats.get('recovery_rate', 0)}%", "#3182CE"),
                    self.create_kpi_card("Amende Moyenne", f"{fines_stats.get('avg_fine', 0)} F", "#D53F8C")
                ]
                for k in fines_kpis: fines_layout.addWidget(k)
            except Exception:
                fines_layout.addWidget(QLabel("KPIs amendes (placeholder)"))
            kpi_layout.addWidget(fines_group)

            collection_group = QGroupBox("KPIs de Collection")
            collection_layout = QHBoxLayout(collection_group)
            try:
                collection_kpis = [
                    self.create_kpi_card("Valeur Collection", f"{collection_stats.get('total_value', 0)} F", "#4C6EF5"),
                    self.create_kpi_card("Valeur Moyenne", f"{collection_stats.get('avg_value', 0)} F", "#40C057"),
                    self.create_kpi_card("Coût par Emprunt", f"{collection_stats.get('cost_per_loan', 0)} F", "#FD7E14"),
                    self.create_kpi_card("ROI Collection", f"{collection_stats.get('roi', 0)}%", "#E64980")
                ]
                for k in collection_kpis: collection_layout.addWidget(k)
            except Exception:
                collection_layout.addWidget(QLabel("KPIs collection (placeholder)"))
            kpi_layout.addWidget(collection_group)

            content_layout.addWidget(kpi_section)

            # Tableau détaillé
            table_group = QGroupBox("Détails des Amendes par Période")
            table_group.setMinimumHeight(250)
            table_layout = QVBoxLayout(table_group)
            detail_table = QTableWidget()
            detail_table.setColumnCount(7)
            detail_table.setHorizontalHeaderLabels(["Période", "Total", "Retard", "Perte", "Dégât", "Montant Moyen", "Taux Recouvrement"])
            detail_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            detail_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            detail_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            detail_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

            try:
                table_data = self.get_detailed_fines_data()
            except Exception:
                table_data = []
            detail_table.setRowCount(len(table_data))
            for r, row_data in enumerate(table_data):
                for c, val in enumerate(row_data):
                    detail_table.setItem(r, c, QTableWidgetItem(str(val)))
            table_layout.addWidget(detail_table)
            content_layout.addWidget(table_group)

            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Finances")

        except Exception as e:
            logger.error("Erreur create_finances_tab:", e)
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Finances: {e}"))
            self.stats_tabs.addTab(fallback, "Finances")

    def get_fines_statistics(self):
        """Récupère les statistiques globales des amendes"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Montant total des amendes
            cursor.execute("SELECT SUM(montant) FROM amendes")
            stats['total_fines'] = cursor.fetchone()[0] or 0
            
            # Amendes payées
            cursor.execute("SELECT SUM(montant) FROM amendes WHERE statut = 'payée'")
            stats['paid_fines'] = cursor.fetchone()[0] or 0
            
            # Taux de recouvrement
            if stats['total_fines'] > 0:
                stats['recovery_rate'] = round((stats['paid_fines'] / stats['total_fines']) * 100, 0)
            else:
                stats['recovery_rate'] = 0
                
            # Amendes impayées
            cursor.execute("SELECT SUM(montant) FROM amendes WHERE statut = 'impayée'")
            stats['unpaid_amount'] = cursor.fetchone()[0] or 0
            
            # Montant moyen par amende
            cursor.execute("SELECT AVG(montant) FROM amendes WHERE montant > 0")
            stats['avg_fine'] = round(cursor.fetchone()[0] or 0, 0)
            
            # Collecte mensuelle (amendes payées ce mois-ci)
            cursor.execute("""
                SELECT SUM(montant) FROM amendes 
                WHERE statut = 'payée' AND date_paiement >= date('now', 'start of month')
            """)
            stats['monthly_collection'] = int(cursor.fetchone()[0] or 0)
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats amendes: {e}")
            # Valeurs par défaut en cas d'erreur
            stats = {
                'total_fines': 0,
                'paid_fines': 0,
                'recovery_rate': 0,
                'unpaid_amount': 0,
                'avg_fine': 0,
                'monthly_collection': 0
            }
        
        return stats

    def get_fines_by_motif(self):
        """Récupère la répartition des amendes par motif"""
        motif_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT motif, SUM(montant) 
                FROM amendes 
                GROUP BY motif
            """)
            
            for row in cursor.fetchall():
                motif_data[row[0]] = row[1]
            
            # Conversion en pourcentages
            total = sum(motif_data.values())
            if total > 0:
                for key in motif_data:
                    motif_data[key] = round((motif_data[key] / total) * 100, 0)
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition motif: {e}")
            # Données d'exemple en cas d'erreur
            motif_data = {'retard de livre': 65, 'perte de livre': 25, 'degat quasi du livre': 10, 'degat total du livre': 10}
        
        return motif_data

    def get_fines_timeline(self):
        """Récupère l'évolution des recouvrements par mois (somme des montants payés)"""
        timeline_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer toutes les dates de paiement et montants
            cursor.execute("""
                SELECT date_paiement, montant 
                FROM amendes 
                WHERE date_paiement IS NOT NULL AND statut = 'payée'
            """)
            
            all_rows = cursor.fetchall()
            
            # Parser manuellement les dates
            for date_str, montant in all_rows:
                month_key = None
                try:
                    # Format ISO: YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS
                    if '-' in str(date_str):
                        parts = str(date_str).split(' ')[0].split('-')
                        if len(parts) >= 2:
                            month_key = f"{parts[0]}-{parts[1]}"
                    # Format DD/MM/YYYY
                    elif '/' in str(date_str):
                        parts = str(date_str).split('/')
                        if len(parts) >= 3:
                            month_key = f"{parts[2]}-{parts[1]}"
                except:
                    continue
                
                if month_key and montant:
                    timeline_data[month_key] = timeline_data.get(month_key, 0) + float(montant)
            
            # Trier par mois
            timeline_data = dict(sorted(timeline_data.items()))
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur timeline amendes: {e}")
            # Données d'exemple en cas d'erreur
            timeline_data = {
                '2023-01': 450,
                '2023-02': 520,
                '2023-03': 480,
                '2023-04': 550,
                '2023-05': 600
            }
        
        return timeline_data

    def get_fines_by_user(self):
        """Récupère les amendes par utilisateur (top 10)"""
        user_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    CASE 
                        WHEN a.eleve_id IS NOT NULL THEN e.nom || ' ' || e.prenom
                        WHEN a.utilisateur_id IS NOT NULL THEN u.nom || ' ' || u.prenom
                        WHEN a.admin_id IS NOT NULL THEN ad.nom || ' ' || ad.prenom
                        ELSE 'Inconnu'
                    END as user_name,
                    SUM(a.montant) as total
                FROM amendes a
                LEFT JOIN eleves e ON a.eleve_id = e.id_eleve
                LEFT JOIN utilisateurs u ON a.utilisateur_id = u.id_utilisateur
                LEFT JOIN admins ad ON a.admin_id = ad.id_admin
                GROUP BY user_name
                ORDER BY total DESC
                LIMIT 10
            """)
            
            for row in cursor.fetchall():
                user_data[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur amendes par utilisateur: {e}")
            # Données d'exemple en cas d'erreur
            user_data = {
                'Jean Dupont': 85.50,
                'Marie Martin': 72,
                'Pierre Durand': 65.25,
                'Sophie Lambert': 58.75,
                'Luc Moreau': 52
            }
        
        return user_data

    def get_fines_status_distribution(self):
        """Récupère la répartition des amendes par statut"""
        status_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT statut, COUNT(*) 
                FROM amendes 
                GROUP BY statut
            """)
            
            for row in cursor.fetchall():
                status_data[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition statut: {e}")
            # Données d'exemple en cas d'erreur
            status_data = {'impayée': 45, 'payée': 120}
        
        return status_data

    def get_collection_financial_stats(self):
        """Récupère les statistiques financières de la collection"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Valeur totale de la collection
            cursor.execute("SELECT SUM(prix) FROM ressources")
            stats['total_value'] = int(cursor.fetchone()[0] or 0)
            
            # Valeur moyenne par ressource
            cursor.execute("SELECT AVG(prix) FROM ressources WHERE prix IS NOT NULL")
            stats['avg_value'] = int(cursor.fetchone()[0] or 0)
            
            # Nombre total d'emprunts
            cursor.execute("SELECT COUNT(*) FROM emprunts")
            total_loans = cursor.fetchone()[0] or 1  # Éviter division par zéro
            
            # Coût par emprunt
            if total_loans > 0:
                stats['cost_per_loan'] = int(stats['total_value'] / total_loans)
            else:
                stats['cost_per_loan'] = 0
                
            # ROI (Return on Investment) - approximation basée sur les amendes
            cursor.execute("SELECT SUM(montant) FROM amendes WHERE statut = 'payée'")
            total_revenue = int(cursor.fetchone()[0] or 0)
            
            if stats['total_value'] > 0:
                stats['roi'] = round((total_revenue / stats['total_value']) * 100, 1)
            else:
                stats['roi'] = 0
                
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats financières collection: {e}")
            stats = {
                'total_value': 0,
                'avg_value': 0,
                'cost_per_loan': 0,
                'roi': 0
            }
        
        return stats

    def get_detailed_fines_data(self):
        """Récupère les données détaillées des amendes par période"""
        detailed_data = []
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Jour
            cursor.execute("""
                SELECT 
                    SUM(montant) as total,
                    SUM(CASE WHEN motif = 'retard de livre' THEN montant ELSE 0 END) as retard,
                    SUM(CASE WHEN motif = 'perte de livre' THEN montant ELSE 0 END) as perte,
                    SUM(CASE WHEN motif IN ('degat quasi du livre', 'degat total du livre') THEN montant ELSE 0 END) as degat,
                    AVG(montant) as moyenne,
                    (SELECT SUM(montant) FROM amendes WHERE date_paiement >= date('now', '-1 day') AND statut = 'payée') / 
                    NULLIF(SUM(montant), 0) * 100 as taux_recouvrement
                FROM amendes 
                WHERE date_emission >= date('now', '-1 day')
            """)
            day_data = cursor.fetchone()
            
            detailed_data.append([
                "Jour",
                f"{day_data[0]}F" if day_data and day_data[0] else "0F",
                f"{day_data[1]}F" if day_data and day_data[1] else "0F",
                f"{day_data[2]}F" if day_data and day_data[2] else "0F",
                f"{day_data[3]}F" if day_data and day_data[3] else "0F",
                f"{day_data[4]}F" if day_data and day_data[4] else "0F",
                f"{day_data[5]}%" if day_data and day_data[5] else "0.0%"
            ])
            
            # Semaine
            cursor.execute("""
                SELECT 
                    SUM(montant) as total,
                    SUM(CASE WHEN motif = 'retard de livre' THEN montant ELSE 0 END) as retard,
                    SUM(CASE WHEN motif = 'perte de livre' THEN montant ELSE 0 END) as perte,
                    SUM(CASE WHEN motif IN ('degat quasi du livre', 'degat total du livre') THEN montant ELSE 0 END) as degat,
                    AVG(montant) as moyenne,
                    (SELECT SUM(montant) FROM amendes WHERE date_paiement >= date('now', '-7 days') AND statut = 'payée') / 
                    NULLIF(SUM(montant), 0) * 100 as taux_recouvrement
                FROM amendes 
                WHERE date_emission >= date('now', '-7 days')
            """)
            week_data = cursor.fetchone()
            
            detailed_data.append([
                "Semaine",
                f"{week_data[0]}F" if week_data and week_data[0] else "0F",
                f"{week_data[1]}F" if week_data and week_data[1] else "0F",
                f"{week_data[2]}F" if week_data and week_data[2] else "0F",
                f"{week_data[3]}F" if week_data and week_data[3] else "0F",
                f"{week_data[4]}F" if week_data and week_data[4] else "0F",
                f"{week_data[5]:.1f}%" if week_data and week_data[5] else "0.0%"
            ])
            
            # Mois
            cursor.execute("""
                SELECT 
                    SUM(montant) as total,
                    SUM(CASE WHEN motif = 'retard de livre' THEN montant ELSE 0 END) as retard,
                    SUM(CASE WHEN motif = 'perte de livre' THEN montant ELSE 0 END) as perte,
                    SUM(CASE WHEN motif IN ('degat quasi du livre', 'degat total du livre') THEN montant ELSE 0 END) as degat,
                    AVG(montant) as moyenne,
                    (SELECT SUM(montant) FROM amendes WHERE date_paiement >= date('now', '-30 days') AND statut = 'payée') / 
                    NULLIF(SUM(montant), 0) * 100 as taux_recouvrement
                FROM amendes 
                WHERE date_emission >= date('now', '-30 days')
            """)
            month_data = cursor.fetchone()
            
            detailed_data.append([
                "Mois",
                f"{month_data[0]}F" if month_data and month_data[0] else "0F",
                f"{month_data[1]}F" if month_data and month_data[1] else "0F",
                f"{month_data[2]}F" if month_data and month_data[2] else "0F",
                f"{month_data[3]}F" if month_data and month_data[3] else "0F",
                f"{month_data[4]}F" if month_data and month_data[4] else "0F",
                f"{month_data[5]:.1f}%" if month_data and month_data[5] else "0.0%"
            ])
            
            # Trimestre
            cursor.execute("""
                SELECT 
                    SUM(montant) as total,
                    SUM(CASE WHEN motif = 'retard de livre' THEN montant ELSE 0 END) as retard,
                    SUM(CASE WHEN motif = 'perte de livre' THEN montant ELSE 0 END) as perte,
                    SUM(CASE WHEN motif IN ('degat quasi du livre', 'degat total du livre') THEN montant ELSE 0 END) as degat,
                    AVG(montant) as moyenne,
                    (SELECT SUM(montant) FROM amendes WHERE date_paiement >= date('now', '-90 days') AND statut = 'payée') / 
                    NULLIF(SUM(montant), 0) * 100 as taux_recouvrement
                FROM amendes 
                WHERE date_emission >= date('now', '-90 days')
            """)
            quarter_data = cursor.fetchone()
            
            detailed_data.append([
                "Trimestre",
                f"{quarter_data[0]}F" if quarter_data and quarter_data[0] else "0F",
                f"{quarter_data[1]}F" if quarter_data and quarter_data[1] else "0F",
                f"{quarter_data[2]}F" if quarter_data and quarter_data[2] else "0F",
                f"{quarter_data[3]}F" if quarter_data and quarter_data[3] else "0F",
                f"{quarter_data[4]}F" if quarter_data and quarter_data[4] else "0F",
                f"{quarter_data[5]:.1f}%" if quarter_data and quarter_data[5] else "0.0%"
            ])
            
            # Année
            cursor.execute("""
                SELECT 
                    SUM(montant) as total,
                    SUM(CASE WHEN motif = 'retard de livre' THEN montant ELSE 0 END) as retard,
                    SUM(CASE WHEN motif = 'perte de livre' THEN montant ELSE 0 END) as perte,
                    SUM(CASE WHEN motif IN ('degat quasi du livre', 'degat total du livre') THEN montant ELSE 0 END) as degat,
                    AVG(montant) as moyenne,
                    (SELECT SUM(montant) FROM amendes WHERE date_paiement >= date('now', '-365 days') AND statut = 'payée') / 
                    NULLIF(SUM(montant), 0) * 100 as taux_recouvrement
                FROM amendes 
                WHERE date_emission >= date('now', '-365 days')
            """)
            year_data = cursor.fetchone()
            
            detailed_data.append([
                "Année",
                f"{year_data[0]}F" if year_data and year_data[0] else "0F",
                f"{year_data[1]}F" if year_data and year_data[1] else "0F",
                f"{year_data[2]}F" if year_data and year_data[2] else "0F",
                f"{year_data[3]}F" if year_data and year_data[3] else "0F",
                f"{year_data[4]}F" if year_data and year_data[4] else "0F",
                f"{year_data[5]:.1f}%" if year_data and year_data[5] else "0.0%"
            ])
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur données détaillées amendes: {e}")
            # Données d'exemple en cas d'erreur
            detailed_data = [
                ["Jour", "42F", "32F", "8F", "2F", "4.20F", "78.6%"],
                ["Semaine", "285F", "215F", "52F", "18F", "5.15F", "80.4%"],
                ["Mois", "1245F", "945F", "215F", "85F", "5.80F", "79.2%"],
                ["Trimestre", "3685F", "2785F", "625F", "275F", "5.95F", "81.1%"],
                ["Année", "14250F", "10850F", "2425F", "975F", "6.20F", "82.5%"]
            ]
        
        return detailed_data

    def create_analyse_tab(self):
        """Crée l'onglet d'analyse comportementale (QWidget + QScrollArea)."""
        try:
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)
            tab_layout.setSpacing(0)

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            content = QWidget()
            content.setMinimumWidth(1200)
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            # Titre
            title_label = QLabel("ANALYSE COMPORTEMENTALE")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # --- Récupération des données (sécurisée) ---
            try:
                behavior_stats = self.get_behavior_statistics()
            except Exception as e:
                logger.warning("Warning get_behavior_statistics failed:", e)
                behavior_stats = {}

            try:
                top_users_data = self.get_top_active_users()
            except Exception as e:
                logger.warning("Warning get_top_active_users failed:", e)
                top_users_data = {}

            try:
                top_resources_data = self.get_top_borrowed_resources()
            except Exception as e:
                logger.warning("Warning get_top_borrowed_resources failed:", e)
                top_resources_data = {}

            try:
                user_type_profile_data = self.get_borrowing_profile_by_type()
            except Exception as e:
                logger.warning("Warning get_borrowing_profile_by_type failed:", e)
                user_type_profile_data = {}

            try:
                age_correlation_data = self.get_age_genre_correlation()
            except Exception as e:
                logger.warning("Warning get_age_genre_correlation failed:", e)
                age_correlation_data = []

            try:
                genre_popularity_data = self.get_genre_popularity_by_audience()
            except Exception as e:
                logger.warning("Warning get_genre_popularity_by_audience failed:", e)
                genre_popularity_data = {}

            # --- KPI row ---
            indicators_layout = QHBoxLayout()
            try:
                indicators = [
                    self.create_kpi_card("Utilisateurs Actifs", behavior_stats.get('active_users', 0), "#805AD5"),
                    self.create_kpi_card("Taux Rotation", f"{behavior_stats.get('rotation_rate', 0)}%", "#38A169"),
                    self.create_kpi_card("Moyenne Emprunts", f"{behavior_stats.get('avg_loans_per_user', 0)}", "#3182CE"),
                    self.create_kpi_card("Genre Populaire", behavior_stats.get('popular_genre', 'N/A'), "#D53F8C"),
                ]
                for w in indicators:
                    indicators_layout.addWidget(w)
            except Exception:
                # fallback simple
                for txt in ("Utilisateurs Actifs", "Taux Rotation", "Moyenne Emprunts", "Genre Populaire"):
                    l = QLabel(txt + " (KPI)")
                    l.setFixedHeight(60)
                    l.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    indicators_layout.addWidget(l)
            content_layout.addLayout(indicators_layout)

            # --- Graphiques ---
            graphs_section = QGroupBox("Analyse des Comportements d'Usage")
            graphs_section.setMinimumHeight(1100)
            graphs_layout = QGridLayout(graphs_section)
            graphs_layout.setSpacing(12)
            graphs_layout.setContentsMargins(8, 8, 8, 8)

            # Chart 1: Top users
            try:
                top_users_chart = self.create_bar_chart("Top 10 Utilisateurs Actifs", top_users_data)
            except Exception:
                top_users_chart = self.create_placeholder_chart("Top 10 Utilisateurs Actifs")

            # Chart 2: Top resources
            try:
                top_resources_chart = self.create_bar_chart("Top 10 Ressources Empruntées", top_resources_data)
            except Exception:
                top_resources_chart = self.create_placeholder_chart("Top 10 Ressources Empruntées")

            # Chart 3: Profil d'emprunt par type (radar)
            try:
                profile_chart = self.create_radar_chart("Profil d'Emprunt par Type", user_type_profile_data)
            except Exception:
                profile_chart = self.create_placeholder_chart("Profil d'Emprunt par Type")

            
            graphs_layout.addWidget(top_users_chart, 0, 0)
            graphs_layout.addWidget(top_resources_chart, 0, 1)
            graphs_layout.addWidget(profile_chart, 1, 0, 1, 2)
            
            content_layout.addWidget(graphs_section)

            # finalize
            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Analyse Comportementale")

        except Exception as e:
            logger.error("Erreur create_analyse_tab:", e)
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Analyse: {e}"))
            self.stats_tabs.addTab(fallback, "Analyse Comportementale")

    def get_behavior_statistics(self):
        """Récupère les statistiques comportementales"""
        stats = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Utilisateurs actifs (ayant emprunté dans les 30 derniers jours)
            cursor.execute("""
                SELECT COUNT(DISTINCT user_id) FROM (
                    SELECT eleve_id as user_id FROM emprunts WHERE date_emprunt >= date('now', '-30 days')
                    UNION
                    SELECT utilisateur_id as user_id FROM emprunts WHERE date_emprunt >= date('now', '-30 days')
                    UNION
                    SELECT admin_id as user_id FROM emprunts WHERE date_emprunt >= date('now', '-30 days')
                )
            """)
            stats['active_users'] = cursor.fetchone()[0]
            
            # Taux de rotation (nombre moyen d'emprunts par ressource)
            cursor.execute("SELECT COUNT(*) FROM emprunts")
            total_loans = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM ressources")
            total_resources = cursor.fetchone()[0]
            
            if total_resources > 0:
                stats['rotation_rate'] = round(total_loans / total_resources, 1)
            else:
                stats['rotation_rate'] = 0
                
            # Nombre moyen d'emprunts par utilisateur
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT user_id, COUNT(*) as loan_count FROM (
                        SELECT eleve_id as user_id FROM emprunts
                        UNION ALL
                        SELECT utilisateur_id as user_id FROM emprunts
                        UNION ALL
                        SELECT admin_id as user_id FROM emprunts
                    ) GROUP BY user_id
                )
            """)
            stats['avg_loans_per_user'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Genre le plus populaire
            cursor.execute("""
                SELECT genre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                GROUP BY r.genre
                ORDER BY count DESC
                LIMIT 1
            """)
            popular_genre = cursor.fetchone()
            stats['popular_genre'] = popular_genre[0] if popular_genre else "N/A"
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats comportementales: {e}")
            # Valeurs par défaut en cas d'erreur
            stats = {
                'active_users': 0,
                'rotation_rate': 0,
                'avg_loans_per_user': 0,
                'popular_genre': "N/A"
            }
        
        return stats

    def get_top_active_users(self):
        """Récupère les utilisateurs les plus actifs"""
        top_users = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT user_name, COUNT(*) as loan_count FROM (
                    SELECT 
                        e.nom || ' ' || e.prenom as user_name,
                        emp.id_emprunt
                    FROM emprunts emp
                    JOIN eleves e ON emp.eleve_id = e.id_eleve
                    UNION ALL
                    SELECT 
                        u.nom || ' ' || u.prenom as user_name,
                        emp.id_emprunt
                    FROM emprunts emp
                    JOIN utilisateurs u ON emp.utilisateur_id = u.id_utilisateur
                    UNION ALL
                    SELECT 
                        a.nom || ' ' || a.prenom as user_name,
                        emp.id_emprunt
                    FROM emprunts emp
                    JOIN admins a ON emp.admin_id = a.id_admin
                ) GROUP BY user_name
                ORDER BY loan_count DESC
                LIMIT 10
            """)
            
            for row in cursor.fetchall():
                top_users[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur top utilisateurs: {e}")
            # Données d'exemple en cas d'erreur
            top_users = {
                'Jean Dupont': 42,
                'Marie Martin': 38,
                'Pierre Durand': 35,
                'Sophie Lambert': 32,
                'Luc Moreau': 28
            }
        
        return top_users

    def get_top_borrowed_resources(self):
        """Récupère les ressources les plus empruntées"""
        top_resources = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT r.titre, COUNT(*) as borrow_count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                GROUP BY e.ressource_id
                ORDER BY borrow_count DESC
                LIMIT 10
            """)
            
            for row in cursor.fetchall():
                top_resources[row[0]] = row[1]
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur top ressources: {e}")
            # Données d'exemple en cas d'erreur
            top_resources = {
                'Harry Potter à l\'école des sorciers': 25,
                'Le Petit Prince': 22,
                '1984': 18,
                'Les Misérables': 16,
                'Encyclopédie Universelle': 14
            }
        
        return top_resources

    def get_borrowing_profile_by_type(self):
        """Récupère le profil d'emprunt par type d'utilisateur"""
        profile_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Élèves
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT COUNT(*) as loan_count
                    FROM emprunts
                    WHERE eleve_id IS NOT NULL
                    GROUP BY eleve_id
                )
            """)
            profile_data['Élèves'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Enseignants
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT COUNT(*) as loan_count
                    FROM emprunts e
                    JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                    WHERE u.type_utilisateur = 'enseignant'
                    GROUP BY e.utilisateur_id
                )
            """)
            profile_data['Enseignants'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Personnel
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT COUNT(*) as loan_count
                    FROM emprunts e
                    JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                    WHERE u.type_utilisateur = 'personnel'
                    GROUP BY e.utilisateur_id
                )
            """)
            profile_data['Personnel'] = round(cursor.fetchone()[0] or 0, 1)
            
            # Admins
            cursor.execute("""
                SELECT AVG(loan_count) FROM (
                    SELECT COUNT(*) as loan_count
                    FROM emprunts
                    WHERE admin_id IS NOT NULL
                    GROUP BY admin_id
                )
            """)
            profile_data['Admins'] = round(cursor.fetchone()[0] or 0, 1)
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur profil emprunt: {e}")
            # Données d'exemple en cas d'erreur
            profile_data = {'Élèves': 4.2, 'Enseignants': 3.8, 'Personnel': 2.5, 'Admins': 1.2}
        
        return profile_data

    def get_age_genre_correlation(self):
        """Récupère les données de corrélation âge/type de lecture"""
        correlation_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Pour chaque public cible, récupérer les genres les plus populaires
            cursor.execute("""
                SELECT r.public_cible, r.genre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                GROUP BY r.public_cible, r.genre
                ORDER BY r.public_cible, count DESC
            """)
            
            for row in cursor.fetchall():
                public, genre, count = row
                if public not in correlation_data:
                    correlation_data[public] = {}
                correlation_data[public][genre] = count
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur corrélation âge/genre: {e}")
            # Données d'exemple en cas d'erreur
            correlation_data = {
                '6-10 ans': {'Roman': 125, 'Fantasy': 85, 'Documentaire': 65},
                'Ado': {'Roman': 485, 'Fantasy': 325, 'Science-fiction': 185},
                'Adulte': {'Roman': 215, 'Science-fiction': 125, 'Biographie': 125}
            }
        
        return correlation_data

    def get_genre_popularity_by_audience(self):
        """Récupère la popularité des genres par public cible"""
        popularity_data = {}
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT public_cible, genre, COUNT(*) as count
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                GROUP BY public_cible, genre
                ORDER BY public_cible, count DESC
            """)
            
            for row in cursor.fetchall():
                public, genre, count = row
                if public not in popularity_data:
                    popularity_data[public] = {}
                popularity_data[public][genre] = count
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur popularité genre: {e}")
            # Données d'exemple en cas d'erreur
            popularity_data = {
                '6-10 ans': {'Roman': 125, 'Fantasy': 85, 'Documentaire': 65},
                'Ado': {'Roman': 485, 'Fantasy': 325, 'Science-fiction': 185},
                'Adulte': {'Roman': 215, 'Science-fiction': 125, 'Biographie': 125}
            }
        
        return popularity_data

    def get_genre_audience_data(self):
        """Récupère les données pour le tableau genre/public"""
        table_data = []
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer tous les genres distincts
            cursor.execute("SELECT DISTINCT genre FROM ressources")
            genres = [row[0] for row in cursor.fetchall()]
            
            # Pour chaque genre, compter les emprunts par public cible
            for genre in genres:
                cursor.execute("""
                    SELECT 
                        r.public_cible,
                        COUNT(*) as count
                    FROM emprunts e
                    JOIN ressources r ON e.ressource_id = r.id_ressource
                    WHERE r.genre = ?
                    GROUP BY r.public_cible
                """, (genre,))
                
                counts = {'Enfant': 0, 'Adolescent': 0, 'Adulte': 0, 'Total': 0}
                for row in cursor.fetchall():
                    public, count = row
                    counts[public] = count
                    counts['Total'] += count
                
                if counts['Total'] > 0:  # N'afficher que les genres avec des emprunts
                    table_data.append([
                        genre,
                        counts['Enfant'],
                        counts['Adolescent'],
                        counts['Adulte'],
                        counts['Total']
                    ])
            
            conn.close()
        except Exception as e:
            logger.error(f"Erreur données genre/public: {e}")
            # Données d'exemple en cas d'erreur
            table_data = [
                ["Roman", "125", "485", "215", "825"],
                ["Fantasy", "85", "325", "95", "505"],
                ["Science-fiction", "45", "185", "125", "355"],
                ["Documentaire", "65", "85", "145", "295"],
                ["Biographie", "15", "45", "125", "185"]
            ]
        
        return table_data
    
    def create_radar_chart(self, title, data):
        """Crée un graphique radar (radar chart)"""
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)

        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)

        try:
            # Valider les données
            if not data:
                raise ValueError("Aucune donnée disponible pour le graphique radar.")

            # Créer un graphique polaire (pour le radar chart)
            chart = QChart()
            chart.setTitle("Profil d'emprunt")
            chart.legend().setVisible(True)
            chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
            
            # Créer une série de ligne pour le radar chart
            series = QLineSeries()
            series.setName("Profil par type")
            
            # Convertir les données en points pour le radar
            categories = list(data.keys())
            values = list(data.values())
            
            max_value = max(values) if values else 1
            num_categories = len(categories)
            
            for i, (category, value) in enumerate(data.items()):
                # Convertir en coordonnées polaires
                angle = i * (360 / num_categories)
                radius = (value / max_value) * 100  # Normaliser à 100%
                
                # Convertir les coordonnées polaires en cartésiennes
                x = radius * math.cos(math.radians(angle))
                y = radius * math.sin(math.radians(angle))
                
                series.append(x, y)
            
            # Fermer le polygone en ajoutant le premier point à la fin
            if num_categories > 0:
                first_angle = 0
                first_value = values[0]
                first_x = (first_value / max_value) * 100 * math.cos(math.radians(first_angle))
                first_y = (first_value / max_value) * 100 * math.sin(math.radians(first_angle))
                series.append(first_x, first_y)
            
            chart.addSeries(series)
            
            # Configurer les axes
            axis_x = QValueAxis()
            axis_x.setRange(-120, 120)
            axis_x.setTitleText("Catégories")
            
            axis_y = QValueAxis()
            axis_y.setRange(-120, 120)
            axis_y.setTitleText("Valeurs")
            
            chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
            chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
            series.attachAxis(axis_x)
            series.attachAxis(axis_y)
            
            chart_view = QChartView(chart)
            chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
            layout.addWidget(chart_view)
            return chart_frame

        except Exception as e:
            # Ne pas planter l'app : afficher message de fallback
            fallback = QLabel(f"Impossible d'afficher le graphique radar : {str(e)}")
            fallback.setWordWrap(True)
            fallback.setStyleSheet("color: red; padding: 8px;")
            layout.addWidget(fallback)
            return chart_frame

    def create_scatter_chart(self, title, data):
        """Crée un graphique en nuage de points (scatter chart)"""
        chart_frame = QFrame()
        chart_frame.setFrameStyle(QFrame.Shape.Box)
        chart_frame.setLineWidth(1)
        layout = QVBoxLayout(chart_frame)

        # Titre
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; margin: 5px;")
        layout.addWidget(title_label)

        try:
            # Vérifier les données
            if not data:
                raise ValueError("Aucune donnée disponible pour le graphique en nuage de points.")

            # Créer le graphique
            chart = QChart()
            chart.setTitle(title)
            chart.legend().setVisible(True)
            chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)

            # Créer une série
            series = QScatterSeries()
            series.setName("Corrélation")
            series.setMarkerSize(10.0)
            series.setColor(QColor(0, 0, 255, 150))  # bleu semi-transparent

            # Ajouter les points
            for point_data in data:
                if len(point_data) >= 2:
                    try:
                        x = float(point_data[0])  # conversion explicite
                        y = float(point_data[1])
                        series.append(x, y)
                    except ValueError:
                        logger.warning(f"[Warning] Impossible de convertir {point_data} en float, ignoré.")

            chart.addSeries(series)

            # Configurer les axes
            axis_x = QValueAxis()
            axis_x.setTitleText("Âge")

            axis_y = QValueAxis()
            axis_y.setTitleText("Types de lecture")

            if series.count() > 0:
                points = [series.at(i) for i in range(series.count())]
                x_values = [point.x() for point in points]
                y_values = [point.y() for point in points]

                if x_values:
                    axis_x.setRange(min(x_values) - 1, max(x_values) + 1)
                if y_values:
                    axis_y.setRange(min(y_values) - 1, max(y_values) + 1)

            chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
            chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
            series.attachAxis(axis_x)
            series.attachAxis(axis_y)

            chart_view = QChartView(chart)
            chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
            layout.addWidget(chart_view)
            return chart_frame

        except Exception as e:
            # fallback si erreur
            return self.create_placeholder_chart(f"Impossible d'afficher le graphique : {str(e)}")

    def create_placeholder_chart(self, message="Aucune donnée disponible"):
        """Retourne un widget placeholder quand le graphique ne peut pas être affiché"""
        placeholder_frame = QFrame()
        placeholder_frame.setFrameStyle(QFrame.Shape.Box)
        placeholder_frame.setLineWidth(1)
        layout = QVBoxLayout(placeholder_frame)

        label = QLabel(message)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("color: red; padding: 8px;")
        layout.addWidget(label)

        return placeholder_frame

    def create_gestion_tab(self):
        """Crée et ajoute l'onglet 'Gestion' (QWidget + QScrollArea)."""
        try:
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.setContentsMargins(0, 0, 0, 0)
            tab_layout.setSpacing(0)

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            tab_layout.addWidget(scroll_area)

            content = QWidget()
            content.setMinimumWidth(1200)
            content_layout = QVBoxLayout(content)
            content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            content_layout.setContentsMargins(12, 12, 12, 12)
            content_layout.setSpacing(12)

            # Titre
            title_label = QLabel("STATISTIQUES DE GESTION")
            title_label.setStyleSheet("font-size: 16pt; font-weight: bold; margin: 10px;")
            content_layout.addWidget(title_label)

            # Récupération des données
            try:
                gestion_stats = self.get_gestion_statistics()
            except Exception as e:
                logger.warning("Warning get_gestion_statistics failed:", e)
                gestion_stats = {}

            try:
                activity_data = self.get_activity_by_type()
            except Exception:
                activity_data = {}

            try:
                timeline_data = self.get_activity_timeline()
            except Exception:
                timeline_data = {}

            try:
                user_data = self.get_actions_by_user()
            except Exception:
                user_data = {}

            try:
                type_data = self.get_action_type_distribution()
            except Exception:
                type_data = {}

            try:
                error_data = self.get_system_errors()
            except Exception:
                error_data = {}

            # KPI row
            indicators_layout = QHBoxLayout()
            try:
                indicators = [
                    self.create_kpi_card("Actions (Mois)", gestion_stats.get('monthly_actions', 0), "#805AD5"),
                    self.create_kpi_card("Activité Moyenne", f"{gestion_stats.get('daily_avg', 0)}/jour", "#38A169"),
                ]
                for w in indicators:
                    indicators_layout.addWidget(w)
            except Exception:
                for txt in ("Actions (Mois)", "Activité Moyenne", "Temps Moyen Trait."):
                    l = QLabel(txt + " (KPI)")
                    l.setFixedHeight(60)
                    l.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    indicators_layout.addWidget(l)
            content_layout.addLayout(indicators_layout)

            # Graphiques
            graphs_section = QGroupBox("Analyse des Opérations de Gestion")
            graphs_section.setMinimumHeight(1100)
            graphs_layout = QGridLayout(graphs_section)

            try:
                activity_chart = self.create_bar_chart("Activité par Type d'Action", activity_data)
            except Exception:
                activity_chart = self.create_placeholder_chart("Activité par Type d'Action")

            try:
                evolution_chart = self.create_line_chart("Évolution des Actions", timeline_data)
            except Exception:
                evolution_chart = self.create_placeholder_chart("Évolution des Actions")

            try:
                user_chart = self.create_bar_chart("Actions par Utilisateur", user_data)
            except Exception:
                user_chart = self.create_placeholder_chart("Actions par Utilisateur")

            try:
                type_chart = self.create_pie_chart("Répartition des Types d'Actions", type_data)
            except Exception:
                type_chart = self.create_placeholder_chart("Répartition des Types d'Actions")

            graphs_layout.addWidget(activity_chart, 0, 0)
            graphs_layout.addWidget(evolution_chart, 0, 1)
            graphs_layout.addWidget(user_chart, 1, 0)
            graphs_layout.addWidget(type_chart, 1, 1)

            content_layout.addWidget(graphs_section)

            # KPIs détaillés
            kpi_section = QGroupBox("INDICATEURS DE PERFORMANCE (KPIs)")
            kpi_layout = QVBoxLayout(kpi_section)

            system_group = QGroupBox("KPIs d'Activité Système")
            system_layout = QHBoxLayout(system_group)
            try:
                system_kpis = [
                    self.create_kpi_card("Actions Quotidiennes", gestion_stats.get('daily_actions', 0), "#805AD5"),
                    self.create_kpi_card("Utilisateurs Simultanés", gestion_stats.get('peak_users', 0), "#38A169"),
                    self.create_kpi_card("Taux d'Utilisation", f"{gestion_stats.get('usage_rate', 0)}%", "#3182CE"),
                    self.create_kpi_card("Erreurs Système", error_data.get('total_errors', 0), "#D53F8C")
                ]
                for k in system_kpis:
                    system_layout.addWidget(k)
            except Exception:
                system_layout.addWidget(QLabel("KPIs système (placeholder)"))
            kpi_layout.addWidget(system_group)

            management_group = QGroupBox("KPIs de Gestion")
            management_layout = QHBoxLayout(management_group)
            try:
                management_kpis = [
                    self.create_kpi_card("Charge de Travail", gestion_stats.get('workload', 0), "#4C6EF5"),
                    self.create_kpi_card("Temps Réponse Moyen", f"{gestion_stats.get('avg_response_time', 0)}s", "#40C057"),
                    self.create_kpi_card("Taux Résolution", f"{gestion_stats.get('resolution_rate', 0)}%", "#FD7E14"),
                    self.create_kpi_card("Productivité Équipe", gestion_stats.get('team_productivity', 0), "#E64980")
                ]
                for k in management_kpis:
                    management_layout.addWidget(k)
            except Exception:
                management_layout.addWidget(QLabel("KPIs gestion (placeholder)"))
            kpi_layout.addWidget(management_group)

            content_layout.addWidget(kpi_section)

            # Tableau détaillé
            table_group = QGroupBox("Logs d'Activité Détail")
            table_group.setMinimumHeight(270)
            table_layout = QVBoxLayout(table_group)
            detail_table = QTableWidget()
            detail_table.setColumnCount(6)
            detail_table.setHorizontalHeaderLabels(["Période", "Total", "Emprunts", "Retours", "Réservations", "Autres"])
            detail_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            detail_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            detail_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            detail_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

            try:
                table_data = self.get_detailed_activity_data()
            except Exception:
                table_data = []

            detail_table.setRowCount(len(table_data))
            for r, row_data in enumerate(table_data):
                for c, val in enumerate(row_data):
                    detail_table.setItem(r, c, QTableWidgetItem(str(val)))

            table_layout.addWidget(detail_table)
            content_layout.addWidget(table_group)

            # finalize
            scroll_area.setWidget(content)
            self.stats_tabs.addTab(tab_widget, "Gestion")

        except Exception as e:
            logger.error("Erreur create_gestion_tab:", e)
            fallback = QWidget()
            fallback.setLayout(QVBoxLayout())
            fallback.layout().addWidget(QLabel(f"Erreur chargement onglet Gestion: {e}"))
            self.stats_tabs.addTab(fallback, "Gestion")

    def get_gestion_statistics(self):
        """Récupère les statistiques de gestion en agrégeant plusieurs tables via traitee_par
        Utilise le parsing manuel des dates pour compatibilité avec différents formats.
        """
        stats = {}
        
        def parse_date(date_str):
            """Parse une date en objet datetime, supporte plusieurs formats"""
            if not date_str:
                return None
            try:
                # Format ISO: YYYY-MM-DD ou YYYY-MM-DD HH:MM:SS
                if '-' in str(date_str):
                    parts = str(date_str).split(' ')[0].split('-')
                    if len(parts) >= 3:
                        return datetime(int(parts[0]), int(parts[1]), int(parts[2]))
                # Format DD/MM/YYYY
                elif '/' in str(date_str):
                    parts = str(date_str).split('/')
                    if len(parts) >= 3:
                        return datetime(int(parts[2]), int(parts[1]), int(parts[0]))
            except:
                pass
            return None
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Dates de référence
            now = datetime.now()
            start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            thirty_days_ago = now - timedelta(days=30)
            
            # Collecter toutes les actions depuis différentes tables
            all_actions = []  # Liste de tuples (action_date, action_type, traitee_par)
            
            # Emprunts
            cursor.execute("SELECT date_emprunt, 'emprunt', traitee_par FROM emprunts WHERE date_emprunt IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Retours
            cursor.execute("SELECT date_retour_effective, 'retour', traitee_par FROM emprunts WHERE date_retour_effective IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Réservations
            cursor.execute("SELECT date_reservation, 'reservation', traitee_par FROM reservations WHERE date_reservation IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Ressources enregistrées
            cursor.execute("SELECT date_enregistrement, 'ressource', traitee_par FROM ressources WHERE date_enregistrement IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Amendes émises
            cursor.execute("SELECT date_emission, 'amende', traitee_par FROM amendes WHERE date_emission IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Fichiers ajoutés
            cursor.execute("SELECT date_ajout, 'fichier', traitee_par FROM fichiers WHERE date_ajout IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Inscriptions utilisateurs
            cursor.execute("SELECT date_inscription, 'inscription_utilisateur', traitee_par FROM utilisateurs WHERE date_inscription IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Inscriptions élèves
            cursor.execute("SELECT date_inscription, 'inscription_eleve', traitee_par FROM eleves WHERE date_inscription IS NOT NULL")
            for row in cursor.fetchall():
                parsed = parse_date(row[0])
                if parsed:
                    all_actions.append((parsed, row[1], row[2]))
            
            # Filtrer les actions selon les périodes
            monthly_actions = [a for a in all_actions if a[0] >= start_of_month]
            last_30_days_actions = [a for a in all_actions if a[0] >= thirty_days_ago]
            
            # monthly_actions count
            stats['monthly_actions'] = len(monthly_actions)
            
            # daily_avg: total actions sur 30 jours / nombre de jours distincts
            if last_30_days_actions:
                distinct_days = len(set(a[0].date() for a in last_30_days_actions))
                stats['daily_avg'] = round(len(last_30_days_actions) / max(distinct_days, 1), 1)
            else:
                stats['daily_avg'] = 0.0
            
            # peak_users: max d'utilisateurs distincts par jour sur 30 jours
            if last_30_days_actions:
                users_per_day = {}
                for action_date, _, traitee_par in last_30_days_actions:
                    day_key = action_date.date()
                    if day_key not in users_per_day:
                        users_per_day[day_key] = set()
                    if traitee_par:
                        users_per_day[day_key].add(traitee_par)
                stats['peak_users'] = max(len(users) for users in users_per_day.values()) if users_per_day else 0
            else:
                stats['peak_users'] = 0
            
            # active_users: nombre d'utilisateurs distincts sur 30 jours
            active_users = len(set(a[2] for a in last_30_days_actions if a[2]))
            active_users = max(active_users, 1)  # Éviter division par 0
            
            # usage_rate: (monthly_actions / active_users) / 30 * 100
            stats['usage_rate'] = round((stats['monthly_actions'] / active_users) / 30 * 100, 1) if active_users else 0.0
            
            # workload: actions par bibliothécaire
            cursor.execute("SELECT nom || ' ' || prenom FROM bibliothecaires")
            biblio_names = set(row[0] for row in cursor.fetchall())
            
            actions_by_biblio = len([a for a in last_30_days_actions if a[2] in biblio_names])
            
            cursor.execute("SELECT COUNT(*) FROM bibliothecaires")
            nb_biblio = cursor.fetchone()[0] or 1
            stats['workload'] = round(actions_by_biblio / nb_biblio, 1)
            
            # avg_response_time: moyenne (date_retour - date_emprunt) en jours
            cursor.execute("""
                SELECT date_emprunt, date_retour_effective 
                FROM emprunts 
                WHERE date_retour_effective IS NOT NULL AND date_emprunt IS NOT NULL
            """)
            durations = []
            for date_emprunt, date_retour in cursor.fetchall():
                d1 = parse_date(date_emprunt)
                d2 = parse_date(date_retour)
                if d1 and d2:
                    durations.append((d2 - d1).days)
            
            stats['avg_response_time'] = round(sum(durations) / len(durations), 1) if durations else 0.0
            
            # resolution_rate: (retournés + validées + payées) / total sur 30 jours
            # Emprunts retournés dans les 30 derniers jours
            cursor.execute("SELECT date_emprunt FROM emprunts WHERE statut = 'retourné'")
            returned_count = sum(1 for (d,) in cursor.fetchall() if parse_date(d) and parse_date(d) >= thirty_days_ago)
            
            # Réservations validées dans les 30 derniers jours
            cursor.execute("SELECT date_reservation FROM reservations WHERE statut = 'validée'")
            validated_count = sum(1 for (d,) in cursor.fetchall() if parse_date(d) and parse_date(d) >= thirty_days_ago)
            
            # Amendes payées dans les 30 derniers jours
            cursor.execute("SELECT date_emission FROM amendes WHERE statut = 'payée'")
            paid_count = sum(1 for (d,) in cursor.fetchall() if parse_date(d) and parse_date(d) >= thirty_days_ago)
            
            resolved = returned_count + validated_count + paid_count
            
            # Total des demandes sur 30 jours
            cursor.execute("SELECT date_emprunt FROM emprunts")
            total_emprunts = sum(1 for (d,) in cursor.fetchall() if parse_date(d) and parse_date(d) >= thirty_days_ago)
            
            cursor.execute("SELECT date_reservation FROM reservations")
            total_reservations = sum(1 for (d,) in cursor.fetchall() if parse_date(d) and parse_date(d) >= thirty_days_ago)
            
            cursor.execute("SELECT date_emission FROM amendes")
            total_amendes = sum(1 for (d,) in cursor.fetchall() if parse_date(d) and parse_date(d) >= thirty_days_ago)
            
            total_requests = total_emprunts + total_reservations + total_amendes
            total_requests = max(total_requests, 1)  # Éviter division par 0
            
            stats['resolution_rate'] = round((resolved / total_requests) * 100, 1)
            
            # team_productivity: actions par personne par jour
            stats['team_productivity'] = round((actions_by_biblio / nb_biblio) / 30, 1) if nb_biblio else 0.0
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur stats gestion: {e}")
            import traceback
            traceback.print_exc()
            stats = {
                'monthly_actions': 0,
                'daily_avg': 0,
                'peak_users': 0,
                'usage_rate': 0,
                'workload': 0,
                'avg_response_time': 0,
                'resolution_rate': 0,
                'team_productivity': 0
            }
        
        return stats

    def get_activity_by_type(self):
        """Récupère l'activité par type d'action en agrégeant les tables principales"""
        activity_data = {}
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT action_type, COUNT(*) FROM (
                    SELECT 'emprunt' as action_type FROM emprunts WHERE date_emprunt IS NOT NULL
                    UNION ALL
                    SELECT 'retour' FROM emprunts WHERE date_retour_effective IS NOT NULL
                    UNION ALL
                    SELECT 'reservation' FROM reservations WHERE date_reservation IS NOT NULL
                    UNION ALL
                    SELECT 'ressource_enregistrement' FROM ressources WHERE date_enregistrement IS NOT NULL
                    UNION ALL
                    SELECT 'amende' FROM amendes WHERE date_emission IS NOT NULL
                    UNION ALL
                    SELECT 'fichier_ajout' FROM fichiers WHERE date_ajout IS NOT NULL
                    UNION ALL
                    SELECT 'inscription' FROM (
                        SELECT date_inscription FROM utilisateurs WHERE date_inscription IS NOT NULL
                        UNION ALL
                        SELECT date_inscription FROM eleves WHERE date_inscription IS NOT NULL
                    )
                )
                GROUP BY action_type
                ORDER BY COUNT(*) DESC
                LIMIT 10
            """)

            for row in cursor.fetchall():
                activity_data[row[0]] = row[1]

            conn.close()
        except Exception as e:
            logger.error(f"Erreur activité par type: {e}")
            activity_data = {
                'emprunt': 850,
                'retour': 720,
                'reservation': 450,
                'ressource_enregistrement': 120,
                'amende': 95
            }
        return activity_data

    def get_activity_timeline(self):
        """Récupère l'évolution de l'activité par jour (30 derniers jours)"""
        timeline_data = {}
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT action_date as day, COUNT(*) FROM (
                    SELECT date(date_emprunt) as action_date FROM emprunts WHERE date_emprunt IS NOT NULL
                    UNION ALL
                    SELECT date(date_retour_effective) FROM emprunts WHERE date_retour_effective IS NOT NULL
                    UNION ALL
                    SELECT date(date_reservation) FROM reservations WHERE date_reservation IS NOT NULL
                    UNION ALL
                    SELECT date(date_enregistrement) FROM ressources WHERE date_enregistrement IS NOT NULL
                    UNION ALL
                    SELECT date(date_emission) FROM amendes WHERE date_emission IS NOT NULL
                    UNION ALL
                    SELECT date(date_ajout) FROM fichiers WHERE date_ajout IS NOT NULL
                    UNION ALL
                    SELECT date(date_inscription) FROM utilisateurs WHERE date_inscription IS NOT NULL
                    UNION ALL
                    SELECT date(date_inscription) FROM eleves WHERE date_inscription IS NOT NULL
                )
                WHERE action_date >= date('now','-30 days')
                GROUP BY day
                ORDER BY day
            """)

            for row in cursor.fetchall():
                timeline_data[row[0]] = row[1]

            conn.close()
        except Exception as e:
            logger.error(f"Erreur timeline activité: {e}")
            timeline_data = {
                '2023-05-01': 45,
                '2023-05-02': 52,
                '2023-05-03': 48,
                '2023-05-04': 61,
                '2023-05-05': 55
            }
        return timeline_data

    def get_actions_by_user(self):
        """Récupère les actions par utilisateur (top 10) à partir du champ traitee_par"""
        user_data = {}
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # agrège toutes les actions et groupe par traitee_par (nom de la personne qui a fait l'action)
            cursor.execute("""
                SELECT traitee_par as user_name, COUNT(*) as action_count FROM (
                    SELECT traitee_par FROM emprunts WHERE traitee_par IS NOT NULL
                    UNION ALL
                    SELECT traitee_par FROM reservations WHERE traitee_par IS NOT NULL
                    UNION ALL
                    SELECT traitee_par FROM ressources WHERE traitee_par IS NOT NULL
                    UNION ALL
                    SELECT traitee_par FROM amendes WHERE traitee_par IS NOT NULL
                    UNION ALL
                    SELECT traitee_par FROM fichiers WHERE traitee_par IS NOT NULL
                    UNION ALL
                    SELECT traitee_par FROM utilisateurs WHERE traitee_par IS NOT NULL
                    UNION ALL
                    SELECT traitee_par FROM eleves WHERE traitee_par IS NOT NULL
                )
                GROUP BY user_name
                ORDER BY action_count DESC
                LIMIT 10
            """)

            for row in cursor.fetchall():
                user_data[row[0]] = row[1]

            conn.close()
        except Exception as e:
            logger.error(f"Erreur actions par utilisateur: {e}")
            user_data = {
                'Jean Dupont (Bibliothécaire)': 285,
                'Marie Martin (Bibliothécaire)': 245,
                'Pierre Durand (Enseignant)': 185,
                'Sophie Lambert (Élève)': 165,
                'Luc Moreau (Admin)': 125
            }
        return user_data

    def get_action_type_distribution(self):
        """Récupère la répartition des types d'actions en pourcentages"""
        type_data = {}
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT action_type, COUNT(*) FROM (
                    SELECT 'emprunt' as action_type FROM emprunts WHERE date_emprunt IS NOT NULL
                    UNION ALL
                    SELECT 'retour' FROM emprunts WHERE date_retour_effective IS NOT NULL
                    UNION ALL
                    SELECT 'reservation' FROM reservations WHERE date_reservation IS NOT NULL
                    UNION ALL
                    SELECT 'ressource_enregistrement' FROM ressources WHERE date_enregistrement IS NOT NULL
                    UNION ALL
                    SELECT 'amende' FROM amendes WHERE date_emission IS NOT NULL
                    UNION ALL
                    SELECT 'fichier_ajout' FROM fichiers WHERE date_ajout IS NOT NULL
                    UNION ALL
                    SELECT 'inscription' FROM utilisateurs WHERE date_inscription IS NOT NULL
                    UNION ALL
                    SELECT 'inscription' FROM eleves WHERE date_inscription IS NOT NULL
                )
                GROUP BY action_type
            """)
            rows = cursor.fetchall()
            total = sum(r[1] for r in rows) or 1
            for r in rows:
                type_data[r[0]] = round((r[1] / total) * 100, 1)

            conn.close()
        except Exception as e:
            logger.error(f"Erreur répartition types: {e}")
            type_data = {'emprunt': 40.0, 'retour': 35.0, 'reservation': 15.0, 'autres': 10.0}
        return type_data

    def get_system_errors(self):
        """Recherche les occurrences textuelles d'erreur ('erreur' / 'error') dans plusieurs champs"""
        error_data = {}
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # Total errors searching common text fields for 'erreur' or 'error' (case-insensitive)
            cursor.execute("""
                SELECT 
                    (SELECT COUNT(*) FROM ressources WHERE lower(coalesce(description,'') ) LIKE '%erreur%' OR lower(coalesce(description,'')) LIKE '%error%')
                    + (SELECT COUNT(*) FROM fichiers WHERE lower(coalesce(nom_fichier,'')) LIKE '%erreur%' OR lower(coalesce(nom_fichier,'')) LIKE '%error%')
                    + (SELECT COUNT(*) FROM utilisateurs WHERE lower(coalesce(nom,'')) LIKE '%erreur%' OR lower(coalesce(prenom,'')) LIKE '%error%')
                    + (SELECT COUNT(*) FROM admins WHERE lower(coalesce(nom,'')) LIKE '%erreur%' OR lower(coalesce(prenom,'')) LIKE '%error%')
                ;
            """)
            error_data['total_errors'] = cursor.fetchone()[0] or 0

            # Par "type" (par table)
            cursor.execute("""
                SELECT 'ressources' as source, COUNT(*) FROM ressources WHERE lower(coalesce(description,'')) LIKE '%erreur%' OR lower(coalesce(description,'')) LIKE '%error%'
                UNION ALL
                SELECT 'fichiers', COUNT(*) FROM fichiers WHERE lower(coalesce(nom_fichier,'')) LIKE '%erreur%' OR lower(coalesce(nom_fichier,'')) LIKE '%error%'
                UNION ALL
                SELECT 'utilisateurs', COUNT(*) FROM utilisateurs WHERE lower(coalesce(nom,'')) LIKE '%erreur%' OR lower(coalesce(prenom,'')) LIKE '%error%'
                UNION ALL
                SELECT 'admins', COUNT(*) FROM admins WHERE lower(coalesce(nom,'')) LIKE '%erreur%' OR lower(coalesce(prenom,'')) LIKE '%error%'
            """)
            for row in cursor.fetchall():
                error_data[row[0]] = row[1]

            # Moyenne journalière d'erreurs sur 30 jours (approx)
            cursor.execute("""
                SELECT 
                    (
                        (SELECT COUNT(*) FROM ressources WHERE (lower(coalesce(description,'')) LIKE '%erreur%' OR lower(coalesce(description,'')) LIKE '%error%') AND date(date_enregistrement) >= date('now','-30 days'))
                        + (SELECT COUNT(*) FROM fichiers WHERE (lower(coalesce(nom_fichier,'')) LIKE '%erreur%' OR lower(coalesce(nom_fichier,'')) LIKE '%error%') AND date(date_ajout) >= date('now','-30 days'))
                    ) / 30.0
            """)
            error_data['daily_avg'] = round(cursor.fetchone()[0] or 0, 1)

            conn.close()
        except Exception as e:
            logger.error(f"Erreur stats erreurs: {e}")
            error_data = {
                'total_errors': 0,
                'daily_avg': 0,
                'erreur_systeme': 0,
                'erreur_base_donnees': 0
            }
        return error_data

    def get_detailed_activity_data(self):
        """Récupère des données détaillées (Jour / Semaine / Mois / Trimestre / Année)"""
        detailed_data = []
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # Helper: retourne totaux pour un intervalle donné
            def totals_for(interval_spec, label):
                q = f"""
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN action_type = 'emprunt' THEN 1 ELSE 0 END) as emprunts,
                    SUM(CASE WHEN action_type = 'retour' THEN 1 ELSE 0 END) as retours,
                    SUM(CASE WHEN action_type = 'reservation' THEN 1 ELSE 0 END) as reservations,
                    SUM(CASE WHEN action_type NOT IN ('emprunt','retour','reservation') THEN 1 ELSE 0 END) as autres
                FROM (
                    SELECT date(date_emprunt) as action_date, 'emprunt' as action_type FROM emprunts WHERE date_emprunt IS NOT NULL
                    UNION ALL
                    SELECT date(date_retour_effective), 'retour' FROM emprunts WHERE date_retour_effective IS NOT NULL
                    UNION ALL
                    SELECT date(date_reservation), 'reservation' FROM reservations WHERE date_reservation IS NOT NULL
                    UNION ALL
                    SELECT date(date_enregistrement), 'ressource_enregistrement' FROM ressources WHERE date_enregistrement IS NOT NULL
                    UNION ALL
                    SELECT date(date_emission), 'amende' FROM amendes WHERE date_emission IS NOT NULL
                    UNION ALL
                    SELECT date(date_ajout), 'fichier_ajout' FROM fichiers WHERE date_ajout IS NOT NULL
                )
                WHERE action_date >= date('now',{interval_spec})
                """
                cursor.execute(q)
                return cursor.fetchone()

            # Jour (last 1 day)
            day_data = totals_for("'-1 day'", "Jour")
            detailed_data.append([
                "Jour",
                day_data[0] if day_data and day_data[0] is not None else 0,
                day_data[1] if day_data else 0,
                day_data[2] if day_data else 0,
                day_data[3] if day_data else 0,
                day_data[4] if day_data else 0
            ])

            # Semaine (7 days)
            week_data = totals_for("'-7 days'", "Semaine")
            detailed_data.append([
                "Semaine",
                week_data[0] if week_data and week_data[0] is not None else 0,
                week_data[1] if week_data else 0,
                week_data[2] if week_data else 0,
                week_data[3] if week_data else 0,
                week_data[4] if week_data else 0
            ])

            # Mois (30 days)
            month_data = totals_for("'-30 days'", "Mois")
            detailed_data.append([
                "Mois",
                month_data[0] if month_data and month_data[0] is not None else 0,
                month_data[1] if month_data else 0,
                month_data[2] if month_data else 0,
                month_data[3] if month_data else 0,
                month_data[4] if month_data else 0
            ])

            # Trimestre (90 days)
            quarter_data = totals_for("'-90 days'", "Trimestre")
            detailed_data.append([
                "Trimestre",
                quarter_data[0] if quarter_data and quarter_data[0] is not None else 0,
                quarter_data[1] if quarter_data else 0,
                quarter_data[2] if quarter_data else 0,
                quarter_data[3] if quarter_data else 0,
                quarter_data[4] if quarter_data else 0
            ])

            # Année (365 days)
            year_data = totals_for("'-365 days'", "Année")
            detailed_data.append([
                "Année",
                year_data[0] if year_data and year_data[0] is not None else 0,
                year_data[1] if year_data else 0,
                year_data[2] if year_data else 0,
                year_data[3] if year_data else 0,
                year_data[4] if year_data else 0
            ])

            conn.close()
        except Exception as e:
            logger.error(f"Erreur données détaillées activité: {e}")
            detailed_data = [
                ["Jour", 62, 25, 20, 17, 0],
                ["Semaine", 425, 185, 142, 98, 0],
                ["Mois", 1842, 785, 625, 432, 0],
                ["Trimestre", 5425, 2325, 1845, 1255, 0],
                ["Année", 21850, 9425, 7485, 4940, 0]
            ]
        return detailed_data

    def create_indicator(self, title, value, color):
        """Crée un indicateur avec ombre"""
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: white;
                border-radius: 10px;
                border: none;
            }}
        """)
        frame.setFixedHeight(100)
        
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(15, 15, 15, 15)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 14px; color: #718096;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        value_label = QLabel(value)
        value_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        
        # Ajouter une ombre
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(10)
        shadow.setColor(Qt.GlobalColor.gray)
        shadow.setOffset(0, 2)
        frame.setGraphicsEffect(shadow)
        
        return frame

    def create_chart_frame(self, title, height):
        """Crée un cadre pour un graphique"""
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
            }
        """)
        frame.setFixedHeight(height)
        
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(15, 15, 15, 15)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #2D3748;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Zone pour le graphique (simulé)
        chart_area = QFrame()
        chart_area.setStyleSheet("""
            QFrame {
                background-color: #F7FAFC;
                border-radius: 5px;
                border: 1px dashed #CBD5E0;
            }
        """)
        chart_area.setFixedHeight(height - 50)
        
        chart_label = QLabel("Graphique: " + title)
        chart_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chart_label.setStyleSheet("color: #718096;")
        
        chart_layout = QVBoxLayout(chart_area)
        chart_layout.addWidget(chart_label)
        
        layout.addWidget(title_label)
        layout.addWidget(chart_area)
        
        # Ajouter une ombre
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(10)
        shadow.setColor(Qt.GlobalColor.gray)
        shadow.setOffset(0, 2)
        frame.setGraphicsEffect(shadow)
        
        return frame
