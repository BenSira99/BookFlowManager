# Gestion_circulation.py
"""Gestion de la circulation des livres: emprunts, réservations, retours"""

import sys
import os
import sqlite3
from datetime import datetime
from pathlib import Path

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *


try:
    # Logger
    from Backend.Utils.logger import logger, setup_file_logging
    from Backend.Utils.paths import get_database_path
    logger.info("Gestion_circulation.py: Circulation importé avec succès")
except ImportError as e:
    logger.error(f"Gestion_circulation.py: Erreur d'importation de la circulation : {e}")
    raise

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

class GestionCirculation(QWidget):
    def __init__(self, user = ""):
        super().__init__()
        self.user = user
        self.setObjectName("gestion_circulation")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(10)

        # Titre
        title = QLabel("Gestion de la circulation")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1A365D;")
        self.layout.addWidget(title)



        # Remplacer la section du tableau par un QTabWidget
        self.tab_widget = QTabWidget()
        self.tab_widget.setObjectName("loansTabs")
        self.layout.addWidget(self.tab_widget, 1)

        # Créer les onglets
        self.reservations_tab = QWidget()
        self.emprunts_tab = QWidget()

        # Ajouter les onglets au QTabWidget
        self.tab_widget.addTab(self.reservations_tab, "Réservations")
        self.tab_widget.addTab(self.emprunts_tab, "Emprunts")

        # Configurer chaque onglet
        self.setup_reservations_tab()
        self.setup_emprunts_tab()

        # Appliquer le style
        self.apply_loans_tab_style()

    def setup_reservations_tab(self):
        """Configure l'onglet des réservations"""
        layout = QVBoxLayout(self.reservations_tab)
        
        # Barre de recherche générale
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Recherche générale:"))
        self.reservation_search_general = QLineEdit()
        self.reservation_search_general.setPlaceholderText("Rechercher dans toutes les colonnes...")
        search_layout.addWidget(self.reservation_search_general)
        layout.addLayout(search_layout)
        
        # Barre de filtres spécifiques
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filtrer par:"))
        
        self.reservation_filter_nom = QLineEdit()
        self.reservation_filter_nom.setPlaceholderText("Nom")
        filter_layout.addWidget(self.reservation_filter_nom)
        
        self.reservation_filter_type = QComboBox()
        self.reservation_filter_type.addItem("Tous les types")
        self.reservation_filter_type.addItems(["élève", "utilisateur", "admin"])
        filter_layout.addWidget(self.reservation_filter_type)
        
        self.reservation_filter_statut = QComboBox()
        self.reservation_filter_statut.addItem("Tous les statuts")
        self.reservation_filter_statut.addItems(["en cours", "annulée", "expirée", "validée"])
        filter_layout.addWidget(self.reservation_filter_statut)
        
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Tableau des réservations
        self.reservations_table = QTableWidget()
        self.reservations_table.setObjectName("roundedTable")
        self.reservations_table.setColumnCount(9)
        self.reservations_table.setHorizontalHeaderLabels([
            "ID", "Nom", "Prénom", "Type", "Ressource", "Quantité", 
            "Date Réservation", "Date Expiration", "Statut"
        ])
        self.reservations_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.reservations_table.horizontalHeader().setStretchLastSection(True)
        self.reservations_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.reservations_table.setShowGrid(True)
        self.reservations_table.setGridStyle(Qt.PenStyle.SolidLine)
        
        # Rendre le tableau non modifiable mais sélectionnable
        self.reservations_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.reservations_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.reservations_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.reservations_table)
        
        # Connecter les filtres
        self.reservation_search_general.textChanged.connect(self.filter_reservations)
        self.reservation_filter_nom.textChanged.connect(self.filter_reservations)
        self.reservation_filter_type.currentTextChanged.connect(self.filter_reservations)
        self.reservation_filter_statut.currentTextChanged.connect(self.filter_reservations)
        
        # Charger les données
        self.load_reservations_data()

    def setup_emprunts_tab(self):
        """Configure l'onglet des emprunts"""
        layout = QVBoxLayout(self.emprunts_tab)
        
        # Barre de recherche générale
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Recherche générale:"))
        self.emprunt_search_general = QLineEdit()
        self.emprunt_search_general.setPlaceholderText("Rechercher dans toutes les colonnes...")
        search_layout.addWidget(self.emprunt_search_general)
        layout.addLayout(search_layout)
        
        # Barre de filtres spécifiques
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filtrer par:"))
        
        self.emprunt_filter_nom = QLineEdit()
        self.emprunt_filter_nom.setPlaceholderText("Nom")
        filter_layout.addWidget(self.emprunt_filter_nom)
        
        self.emprunt_filter_type = QComboBox()
        self.emprunt_filter_type.addItem("Tous les types")
        self.emprunt_filter_type.addItems(["élève", "utilisateur", "admin"])
        filter_layout.addWidget(self.emprunt_filter_type)
        
        self.emprunt_filter_statut = QComboBox()
        self.emprunt_filter_statut.addItem("Tous les statuts")
        self.emprunt_filter_statut.addItems(["actif", "retourné", "en retard", "remboursé"])
        filter_layout.addWidget(self.emprunt_filter_statut)
        
        filter_layout.addStretch()
        layout.addLayout(filter_layout)
        
        # Tableau des emprunts
        self.emprunts_table = QTableWidget()
        self.emprunts_table.setObjectName("roundedTable")
        self.emprunts_table.setColumnCount(8)
        self.emprunts_table.setHorizontalHeaderLabels([
            "ID", "Nom", "Prénom", "Type", "Ressource", "Date Emprunt", 
            "Date Retour Prévue", "Statut"
        ])
        self.emprunts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.emprunts_table.horizontalHeader().setStretchLastSection(True)
        self.emprunts_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.emprunts_table.setShowGrid(True)
        self.emprunts_table.setGridStyle(Qt.PenStyle.SolidLine)
        
        # Rendre le tableau non modifiable mais sélectionnable
        self.emprunts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.emprunts_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.emprunts_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

        layout.addWidget(self.emprunts_table)
        
        # Connecter les filtres
        self.emprunt_search_general.textChanged.connect(self.filter_emprunts)
        self.emprunt_filter_nom.textChanged.connect(self.filter_emprunts)
        self.emprunt_filter_type.currentTextChanged.connect(self.filter_emprunts)
        self.emprunt_filter_statut.currentTextChanged.connect(self.filter_emprunts)
        
        # Charger les données
        self.load_emprunts_data()

    def apply_loans_tab_style(self):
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
                gridline-color: #A0AEC0;
                alternate-background-color: #EBF4FF;
            }
            QTableWidget#roundedTable::item {
                padding: 8px;
                /* border-bottom removed */
            }
            QTableWidget#roundedTable::item:selected {
                background-color: #1A365D;
                color: white;
            }
            QHeaderView::section {
                background-color: #1A365D;
                color: white;
                padding: 8px;
                border: 1px solid #2C5282;
                font-weight: bold;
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
            QComboBox, QLineEdit {
                border-radius: 3px;
            }
        """)
        
        # Appliquer des couleurs alternées aux lignes
        self.reservations_table.setAlternatingRowColors(True)
        self.emprunts_table.setAlternatingRowColors(True)

    def filter_reservations(self):
        """Filtre les réservations en fonction des critères de recherche"""
        search_text = self.reservation_search_general.text().lower()
        nom_filter = self.reservation_filter_nom.text().lower()
        type_filter = self.reservation_filter_type.currentText().strip().lower()
        statut_filter = self.reservation_filter_statut.currentText().strip().lower()

        search_words = search_text.split()

        for row in range(self.reservations_table.rowCount()):
            should_show = True

            # Recherche générale (vérifie que tous les mots sont présents dans la ligne)
            if search_words:
                row_text = ""
                for col in range(self.reservations_table.columnCount()):
                    item = self.reservations_table.item(row, col)
                    if item and item.text():
                        row_text += item.text().lower() + " "
                for word in search_words:
                    if word not in row_text:
                        should_show = False
                        break

            # Filtrer par nom -> colonne 1 (Nom)
            if should_show and nom_filter:
                nom_item = self.reservations_table.item(row, 1)
                if not nom_item or nom_filter not in nom_item.text().lower():
                    should_show = False

            # Filtrer par type -> colonne 3 (Type)
            if should_show and type_filter != "tous les types":
                type_item = self.reservations_table.item(row, 3)
                val = (type_item.text().strip().lower() if type_item and type_item.text() else "")
                if val != type_filter:
                    should_show = False

            # Filtrer par statut -> colonne 8 (Statut)
            if should_show and statut_filter != "tous les statuts":
                statut_item = self.reservations_table.item(row, 8)
                val = (statut_item.text().strip().lower() if statut_item and statut_item.text() else "")
                if val != statut_filter:
                    should_show = False

            self.reservations_table.setRowHidden(row, not should_show)

    def filter_emprunts(self):
        """Filtre les emprunts en fonction des critères de recherche"""
        search_text = self.emprunt_search_general.text().lower()
        nom_filter = self.emprunt_filter_nom.text().lower()
        type_filter = self.emprunt_filter_type.currentText().strip().lower()
        statut_filter = self.emprunt_filter_statut.currentText().strip().lower()

        search_words = search_text.split()

        for row in range(self.emprunts_table.rowCount()):
            should_show = True

            # Recherche générale
            if search_words:
                row_text = ""
                for col in range(self.emprunts_table.columnCount()):
                    item = self.emprunts_table.item(row, col)
                    if item and item.text():
                        row_text += item.text().lower() + " "
                for word in search_words:
                    if word not in row_text:
                        should_show = False
                        break

            # Filtrer par nom -> colonne 1 (Nom)
            if should_show and nom_filter:
                nom_item = self.emprunts_table.item(row, 1)
                if not nom_item or nom_filter not in nom_item.text().lower():
                    should_show = False

            # Filtrer par type -> colonne 3 (Type)
            if should_show and type_filter != "tous les types":
                type_item = self.emprunts_table.item(row, 3)
                val = (type_item.text().strip().lower() if type_item and type_item.text() else "")
                if val != type_filter:
                    should_show = False

            # Filtrer par statut -> colonne 7 (Statut)
            if should_show and statut_filter != "tous les statuts":
                statut_item = self.emprunts_table.item(row, 7)
                val = (statut_item.text().strip().lower() if statut_item and statut_item.text() else "")
                if val != statut_filter:
                    should_show = False

            self.emprunts_table.setRowHidden(row, not should_show)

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
    
    def load_reservations_data(self):
        """Charge les données des réservations depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête complexe pour récupérer les réservations avec les informations utilisateur
            cursor.execute("""
                SELECT 
                    r.id_reservation,
                    COALESCE(u.nom, e.nom, a.nom) AS nom,
                    COALESCE(u.prenom, e.prenom, a.prenom) AS prenom,
                    CASE 
                        WHEN r.utilisateur_id IS NOT NULL THEN 'utilisateur'
                        WHEN r.eleve_id IS NOT NULL THEN 'élève'
                        WHEN r.admin_id IS NOT NULL THEN 'admin'
                    END AS type_utilisateur,
                    res.titre AS ressource,
                    1 AS quantite,
                    r.date_reservation,
                    r.date_expiration_reservation,
                    r.statut
                FROM reservations r
                LEFT JOIN utilisateurs u ON r.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves e ON r.eleve_id = e.id_eleve
                LEFT JOIN admins a ON r.admin_id = a.id_admin
                LEFT JOIN ressources res ON r.ressource_id = res.id_ressource
                ORDER BY r.date_reservation DESC
            """)
            
            reservations_data = cursor.fetchall()
            
            if not reservations_data:
                self.show_no_data_message(self.reservations_table, "réservations")
                return
            
            # Configurer le tableau
            self.reservations_table.setRowCount(len(reservations_data))
            
            # Remplir le tableau
            for row, reservation in enumerate(reservations_data):
                for col, value in enumerate(reservation):
                    item = QTableWidgetItem(str(value))
                    self.reservations_table.setItem(row, col, item)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des réservations: {e}")
            self.show_no_data_message(self.reservations_table, "réservations")
        finally:
            conn.close()

    def load_emprunts_data(self):
        """Charge les données des emprunts depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Requête complexe pour récupérer les emprunts avec les informations utilisateur
            cursor.execute("""
                SELECT 
                    em.id_emprunt,
                    COALESCE(u.nom, e.nom, a.nom) AS nom,
                    COALESCE(u.prenom, e.prenom, a.prenom) AS prenom,
                    CASE 
                        WHEN em.utilisateur_id IS NOT NULL THEN 'utilisateur'
                        WHEN em.eleve_id IS NOT NULL THEN 'élève'
                        WHEN em.admin_id IS NOT NULL THEN 'admin'
                    END AS type_utilisateur,
                    res.titre AS ressource,
                    em.date_emprunt,
                    em.date_retour_prevue,
                    em.statut
                FROM emprunts em
                LEFT JOIN utilisateurs u ON em.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves e ON em.eleve_id = e.id_eleve
                LEFT JOIN admins a ON em.admin_id = a.id_admin
                LEFT JOIN ressources res ON em.ressource_id = res.id_ressource
                ORDER BY em.date_emprunt DESC
            """)
            
            emprunts_data = cursor.fetchall()
            
            if not emprunts_data:
                self.show_no_data_message(self.emprunts_table, "emprunts")
                return
            
            # Configurer le tableau
            self.emprunts_table.setRowCount(len(emprunts_data))
            
            # Remplir le tableau
            for row, emprunt in enumerate(emprunts_data):
                for col, value in enumerate(emprunt):
                    item = QTableWidgetItem(str(value))
                    self.emprunts_table.setItem(row, col, item)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des emprunts: {e}")
            self.show_no_data_message(self.emprunts_table, "emprunts")
        finally:
            conn.close()
    