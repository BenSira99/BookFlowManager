# Gestion_recherche.py
"""Gestion de la recherche dans la bibliothèque"""

import sys
import os
import sqlite3
from pathlib import Path

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

try:
    # Logger
    from Backend.Utils.logger import logger, setup_file_logging
    from Backend.Utils.paths import get_database_path
    logger.info("Gestion_recherche.py: Recherche importé avec succès")
except ImportError as e:
    logger.error(f"Gestion_recherche.py: Erreur d'importation de la recherche : {e}")
    raise
# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

class GestionRecherche(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("gestion_recherche")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(10)
        
        # Appliquer le style
        self.setStyleSheet("""
            QWidget {
                font-family: 'Roboto';
            }
            QLabel {
                color: #1A365D;
                font-weight: bold;
            }
            QLineEdit {
                border: 3px solid #E2E8F0;
                border-radius: 5px;
                padding: 8px;
                font-size: 14px;
            }
            QLineEdit:focus {
                border: 3px solid #2C5282;
            }
            QComboBox {
                border: 1px solid #E2E8F0;
                border-radius: 5px;
                padding: 8px;
                background-color: white;
                min-height: 30px;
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
            QTableWidget {
                border: 2px solid #1A365D;
                border-radius: 10px;
                background-color: white;
                gridline-color: #A0AEC0; /* Darker grey for better visibility */
                alternate-background-color: #EBF4FF;
            }
            QTableWidget::item {
                padding: 8px;
                /* border-bottom removed to allow grid lines to show */
            }
            QTableWidget::item:selected {
                background-color: #1A365D;
                color: white;
            }
            QHeaderView::section {
                background-color: #1A365D;
                color: white;
                padding: 8px;
                border: 1px solid #2C5282; /* Added border for headers too */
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
        """)

        # Titre
        title = QLabel("Catalogue & Recherche")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1A365D;")
        self.layout.addWidget(title)

        # Barre de recherche unique
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Recherche:"))
        
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Rechercher par titre, auteur, genre...")
        search_layout.addWidget(self.search_edit)
        
        # Filtre pour le statut
        search_layout.addWidget(QLabel("Statut:"))
        self.statut_combo = QComboBox()
        self.statut_combo.addItems(["Tous", "disponible", "emprunté", "réservé"])
        search_layout.addWidget(self.statut_combo)
        
        # Filtre pour l'état physique
        search_layout.addWidget(QLabel("État:"))
        self.etat_combo = QComboBox()
        self.etat_combo.addItems(["Tous", "neuf", "bon", "moyen", "mauvais"])
        search_layout.addWidget(self.etat_combo)
        
        search_layout.addStretch()
        self.layout.addLayout(search_layout)

        # Résultats de recherche (tableau)
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(10)
        self.results_table.setHorizontalHeaderLabels([
            "N°", "Couverture", "Titre", "Auteur", "Type", "Genre", "Public", "État", "Prix", "Localisation"
        ])
        
        # Configuration de la grille et du style
        self.results_table.setShowGrid(True)
        self.results_table.setGridStyle(Qt.PenStyle.SolidLine)
        
        # Rendre le tableau non modifiable mais sélectionnable
        self.results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.results_table.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)

        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.results_table.horizontalHeader().setStretchLastSection(True)
        self.results_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results_table.setIconSize(QSize(60, 80))
        self.results_table.verticalHeader().setVisible(True)  # Afficher la numérotation des lignes
        self.layout.addWidget(self.results_table, 1)

        self.search_edit.textChanged.connect(self.search_catalog)
        self.statut_combo.currentTextChanged.connect(self.search_catalog)
        self.etat_combo.currentTextChanged.connect(self.search_catalog)

        # Charger les données initiales
        self.load_initial_data()

    def load_initial_data(self):
        """Charge les données initiales depuis la base de données"""
        try:
            # Connexion à la base de données
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Récupérer les données de la table ressources
            cursor.execute("""
                SELECT id_ressource, titre, auteur, type_ressource, genre, public_cible, 
                       url_cover, etat_physique, prix, localisation
                FROM ressources
            """)
            
            self.catalog = []
            for row in cursor.fetchall():
                self.catalog.append({
                    "id": row[0],
                    "titre": row[1],
                    "auteur": row[2],
                    "type": row[3],
                    "genre": row[4],
                    "public": row[5],
                    "couverture": row[6],
                    "etat": row[7],
                    "prix": f"{row[8]} F" if row[8] else "0 F",
                    "localisation": row[9]
                })
            
            conn.close()
            
            # Charger les résultats
            self.load_results(self.catalog)
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des données: {e}")
            # Données d'exemple en cas d'erreur
            self.catalog = [
                {
                    "id": 1,
                    "titre": "Le Petit Prince",
                    "auteur": "Antoine de Saint-Exupéry",
                    "type": "livre",
                    "genre": "Conte",
                    "public": "Ado",
                    "couverture": "livre1.png",
                    "etat": "neuf",
                    "prix": "15.00 €",
                    "localisation": "Rayon A"
                },
                {
                    "id": 2,
                    "titre": "Harry Potter",
                    "auteur": "J.K. Rowling",
                    "type": "livre",
                    "genre": "Fantasy",
                    "public": "Ado",
                    "couverture": "livre2.png",
                    "etat": "bon",
                    "prix": "18.50 €",
                    "localisation": "Rayon B"
                }
            ]
            self.load_results(self.catalog)

    def load_results(self, results):
        """Charge les résultats dans le tableau"""
        self.results_table.setRowCount(len(results))
        
        for row, res in enumerate(results):
            # Numéro de ligne
            self.results_table.setItem(row, 0, QTableWidgetItem(str(row + 1)))
            
            # Couverture
            cover_item = QTableWidgetItem()
            has_valid_cover = False
            
            if res["couverture"]:
                cover_path = Path(DB_PATH).parent.parent / res["couverture"]
                if cover_path.exists():
                    pixmap = QPixmap(str(cover_path))
                    if not pixmap.isNull():
                        pixmap = pixmap.scaled(60, 80, Qt.AspectRatioMode.KeepAspectRatio)
                        cover_item.setIcon(QIcon(pixmap))
                        has_valid_cover = True
            
            if not has_valid_cover:
                cover_item.setText("Pas de photo")
                cover_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                # Optionnel : changer la police pour que ce soit moins "brut"
                font = QFont()
                font.setPointSize(8)
                font.setItalic(True)
                cover_item.setFont(font)

            self.results_table.setItem(row, 1, cover_item)

            
            # Autres colonnes
            self.results_table.setItem(row, 2, QTableWidgetItem(res["titre"]))
            self.results_table.setItem(row, 3, QTableWidgetItem(res["auteur"]))
            self.results_table.setItem(row, 4, QTableWidgetItem(res["type"]))
            self.results_table.setItem(row, 5, QTableWidgetItem(res["genre"]))
            self.results_table.setItem(row, 6, QTableWidgetItem(res["public"]))
            self.results_table.setItem(row, 7, QTableWidgetItem(res["etat"]))
            self.results_table.setItem(row, 8, QTableWidgetItem(res["prix"]))
            self.results_table.setItem(row, 9, QTableWidgetItem(res["localisation"]))
        
        # Ajuster la largeur de la colonne de couverture
        self.results_table.setColumnWidth(1, 70)

    def search_catalog(self):
        """Filtre le catalogue en fonction des critères de recherche"""
        search_text = self.search_edit.text().lower()
        statut_filter = self.statut_combo.currentText()
        etat_filter = self.etat_combo.currentText()
        
        # Séparer les mots de la recherche
        search_words = search_text.split()
        
        # Récupérer les données filtrées depuis la base de données
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Construire la requête en fonction des filtres
            query = """
                SELECT id_ressource, titre, auteur, type_ressource, genre, public_cible, 
                       url_cover, etat_physique, prix, localisation
                FROM ressources
                WHERE 1=1
            """
            params = []
            
            # Filtre par statut
            if statut_filter != "Tous":
                query += " AND statut_general = ?"
                params.append(statut_filter)
            
            # Filtre par état physique
            if etat_filter != "Tous":
                query += " AND etat_physique = ?"
                params.append(etat_filter)
            
            # Filtre par recherche textuelle
            if search_words:
                search_conditions = []
                for word in search_words:
                    search_conditions.append("""
                        (titre LIKE ? OR auteur LIKE ? OR genre LIKE ? OR public_cible LIKE ?)
                    """)
                    params.extend([f"%{word}%", f"%{word}%", f"%{word}%", f"%{word}%"])
                
                query += " AND (" + " AND ".join(search_conditions) + ")"
            
            cursor.execute(query, params)
            
            # Récupérer les résultats
            filtered_results = []
            for row in cursor.fetchall():
                filtered_results.append({
                    "id": row[0],
                    "titre": row[1],
                    "auteur": row[2],
                    "type": row[3],
                    "genre": row[4],
                    "public": row[5],
                    "couverture": row[6],
                    "etat": row[7],
                    "prix": f"{row[8]} F" if row[8] else "0 F",
                    "localisation": row[9]
                })
            
            conn.close()
            
            # Charger les résultats filtrés
            self.load_results(filtered_results)
            
        except Exception as e:
            logger.error(f"Erreur lors de la recherche: {e}")
            # En cas d'erreur, filtrer les données locales
            filtered_results = []
            for res in self.catalog:
                # Filtrer par statut et état (si les données locales les contiennent)
                if statut_filter != "Tous" and res.get("statut") != statut_filter:
                    continue
                if etat_filter != "Tous" and res.get("etat") != etat_filter:
                    continue
                
                # Filtrer par recherche textuelle
                if search_words:
                    search_text = f"{res['titre']} {res['auteur']} {res['genre']} {res['public']}".lower()
                    if not all(word in search_text for word in search_words):
                        continue
                
                filtered_results.append(res)
            
            self.load_results(filtered_results)
