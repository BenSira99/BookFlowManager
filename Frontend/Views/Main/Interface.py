# Interface.py
"""Interface principale de l'application BookFlow Manager"""

import sys
import os
import platform
import sqlite3
from pathlib import Path
from datetime import datetime

# PySide6 imports spécifiques
from PySide6.QtGui import *
from PySide6.QtCore import *
from PySide6.QtWidgets import *

# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = Path(__file__).resolve().parent.parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# Logger
from Backend.Utils.logger import *
from Backend.Utils.paths import *
from Frontend.Views.Main.Sidebar import CollapsibleSidebar

# Local imports avec vérification
try:
    from Frontend.Views.Screens.Gestion_ressources import *
    from Frontend.Views.Screens.Gestion_utilisateurs import *
    from Frontend.Views.Screens.Gestion_circulation import *
    from Frontend.Views.Screens.Gestion_recherche import *
    from Frontend.Views.Screens.Gestion_rapports import *
    from Frontend.Views.Screens.Gestion_administrations import *
    from Backend.Utils.utils import *
    logger.info("Interface.py: Tous les modules locaux importés avec succès")
except ImportError as e:
    logger.error(f"Interface.py: Erreur d'importation des modules locaux: {e}")
    raise

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

class Interface(QMainWindow) :
    def __init__(self, user_name="Ligbana", parent=None) :
        super().__init__(parent)
        self.user_name = user_name
        self.setup_ui_init()

    def setup_ui_init(self) :
        self.setWindowTitle("BookFlow Manager")
        self.setMinimumSize(1200, 800)
        # chemin vers le dossier Assets (remonte de 3 niveaux)
        # Frontend/Views/Main -> Frontend/Views -> Frontend
        assets_root = Path(__file__).resolve().parents[2] / "Assets" / "Icon"
        icon_path = assets_root / "bookflow_manager.ico"

        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        else:
            # fallback simple : ne plante pas si l'icône manque
            logger.warning(f"[Warning] Icon not found: {icon_path}")
            # éventuellement : self.setWindowIcon(QIcon()) ou ne rien faire
        self.showMaximized()

        # Configuration du widget central
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        
        # Layout principal
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        # Création du menu latéral
        self.setup_sidebar()
        
        # Création de la zone de contenu
        self.setup_content_area()
        
        # Ajout des widgets au layout principal
        self.main_layout.addWidget(self.sidebar, 1)
        self.main_layout.addWidget(self.content_area, 5)
        
        # Affichage du tableau de bord par défaut
        self.show_dashboard()

    def setup_sidebar(self):
        # Création du widget pour la barre latérale dynamique
        self.sidebar = CollapsibleSidebar(user_name=self.user_name)
        
        # Connecter les signaux de navigation
        self.sidebar.page_changed.connect(self.navigate_to_page)
        
        # Connecter le signal de déconnexion
        if hasattr(self.sidebar, 'logout_btn'):
            self.sidebar.logout_btn.clicked.connect(self.logout)
            
        # Configurer l'ombre pour la sidebar
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setXOffset(0)
        shadow.setYOffset(0)
        shadow.setColor(QColor(0, 0, 0, 60))
        self.sidebar.setGraphicsEffect(shadow)

    def navigate_to_page(self, page_name):
        """Gère la navigation depuis la sidebar"""
        if page_name == "dashboard":
            self.show_dashboard()
        elif page_name == "resources":
            self.show_resources()
        elif page_name == "users":
            self.show_users()
        elif page_name == "circulation":
            self.show_circulation()
        elif page_name == "catalog":
            self.show_catalog()
        elif page_name == "reports":
            self.show_reports()
        elif page_name == "admin":
            self.show_admin()
        
        # Old code removed

    
    def setup_content_area(self):
        # Création du widget pour la zone de contenu
        self.content_area = QFrame()
        self.content_area.setObjectName("content_area")
        self.content_area.setStyleSheet("""
            #content_area {
                background-color: #F7FAFC;
                border: none;
            }
        """)
        
        # Layout pour la zone de contenu
        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(0)
        
        # Zone de contenu principal
        self.content = QStackedWidget()
        self.content.setObjectName("content")
        self.content.setStyleSheet("""
            #content {
                background-color: white;
            }
        """)
        
        # Création des pages pour chaque section
        self.dashboard_page = QWidget()
        self.resources_page = QWidget()
        self.users_page = QWidget()
        self.circulation_page = QWidget()
        self.catalog_page = QWidget()
        self.reports_page = QWidget()
        self.admin_page = QWidget()
        self.diagnostic_page = QWidget()
        
        # Configuration des pages
        self.setup_dashboard_page()
        # Les autres pages seront configurées ultérieurement
        
        # Ajout des pages au widget empilé
        self.content.addWidget(self.dashboard_page)
        self.content.addWidget(self.resources_page)
        self.content.addWidget(self.users_page)
        self.content.addWidget(self.circulation_page)
        self.content.addWidget(self.catalog_page)
        self.content.addWidget(self.reports_page)
        self.content.addWidget(self.admin_page)
        
        # Ajout des widgets au layout de la zone de contenu
        self.content_layout.addWidget(self.content)
    
    def setup_dashboard_page(self):
        # Vérifier et supprimer l'ancien layout s'il existe
        if self.dashboard_page.layout():
            old_layout = self.dashboard_page.layout()
            while old_layout.count():
                child = old_layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
            old_layout.deleteLater()
        
        # Layout pour la page du tableau de bord
        dashboard_layout = QVBoxLayout(self.dashboard_page)
        dashboard_layout.setContentsMargins(20, 20, 20, 20)
        dashboard_layout.setSpacing(20)
        
        # Titre du tableau de bord
        title_label = QLabel("Tableau de Bord - Statistiques en Temps Réel")
        title_label.setStyleSheet("""
            font-family: 'Roboto';
            font-size: 24px;
            font-weight: bold;
            color: #2C5282;
            margin: 10px;
        """)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dashboard_layout.addWidget(title_label)

        
        # Widgets pour les statistiques rapides
        stats_widget = QFrame()
        stats_widget.setObjectName("stats_widget")
        stats_widget.setMinimumHeight(100)
        stats_widget.setStyleSheet("""
            #stats_widget {
                background-color: white;
                color: white;
                border: 1px solid #CBD5E0;
                border-radius: 8px;
            }
        """)
        
        stats_widget_layout = QVBoxLayout(stats_widget)
        # Scroll area (conteneur défilable du contenu réel)
        scroll_area = QScrollArea()
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: white;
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
        scroll_area.setWidgetResizable(True)
        scroll_area.setFixedHeight(180)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        stats_widget_layout.addWidget(scroll_area)

        # Content widget (toute la mise en page va dedans)
        content = QWidget()
        content.setStyleSheet("""
            background-color: white;
        """)
        stats_layout = QHBoxLayout(content)
        stats_layout.setContentsMargins(12, 12, 12, 12)
        stats_layout.setSpacing(12)

        def get_database_stats():
            """Récupère les statistiques en temps réel depuis la base de données"""
            try:
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                
                stats = {}
                
                # 1. Total des ressources
                cursor.execute("SELECT COUNT(*) FROM ressources WHERE desherbage IS NULL")
                stats['total_ressources'] = cursor.fetchone()[0]
                
                # 2. Utilisateurs actifs (élèves + personnel + admins)
                cursor.execute("""
                    SELECT COUNT(*) FROM eleves 
                    WHERE statut_compte = 'actif' AND date_expiration > ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                eleves_actifs = cursor.fetchone()[0]
                
                cursor.execute("""
                    SELECT COUNT(*) FROM utilisateurs 
                    WHERE statut_compte = 'actif' AND date_expiration > ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                utilisateurs_actifs = cursor.fetchone()[0]
                
                cursor.execute("""
                    SELECT COUNT(*) FROM admins 
                    WHERE statut_compte = 'actif' AND date_expiration > ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                admins_actifs = cursor.fetchone()[0]
                
                stats['utilisateurs_actifs'] = int(eleves_actifs) + int(utilisateurs_actifs) + int(admins_actifs)
                
                # 3. Emprunts en cours
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'actif'")
                stats['emprunts_cours'] = cursor.fetchone()[0]
                
                # 4. Retards (emprunts en retard)
                cursor.execute("""
                    SELECT COUNT(*) FROM emprunts 
                    WHERE statut = 'actif' AND date_retour_prevue < ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                stats['retards'] = cursor.fetchone()[0]
                
                # 5. Statistiques supplémentaires utiles
                cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'en cours'")
                stats['reservations_cours'] = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM amendes WHERE statut = 'impayée'")
                stats['amendes_impayees'] = cursor.fetchone()[0]
                
                conn.close()
                return stats
                
            except Exception as e:
                logger.error(f"Erreur lors de la récupération des statistiques: {e}")
                # Retourner des valeurs par défaut en cas d'erreur
                return {
                    'total_ressources': 0,
                    'utilisateurs_actifs': 0,
                    'emprunts_cours': 0,
                    'retards': 0,
                    'reservations_cours': 0,
                    'amendes_impayees': 0
                }

        # Récupérer les statistiques réelles
        stats_data = get_database_stats()
        
        # Cartes de statistiques avec données réelles
        stats_cards = [
            {
                "title": "Total des ressources", 
                "value": f"{stats_data['total_ressources']:,}".replace(",", " "), 
                "icon": "livres.png", 
                "color": "#2C5282",
                "description": "Ressources disponibles dans la bibliothèque"
            },
            {
                "title": "Utilisateurs actifs", 
                "value": f"{stats_data['utilisateurs_actifs']:,}".replace(",", " "), 
                "icon": "utilisateur.png", 
                "color": "#38A169",
                "description": "Utilisateurs avec compte actif et valide"
            },
            {
                "title": "Emprunts en cours", 
                "value": f"{stats_data['emprunts_cours']:,}".replace(",", " "), 
                "icon": "circulation.png", 
                "color": "#DD6B20",
                "description": "Ressources actuellement empruntées"
            },
            {
                "title": "Retards", 
                "value": f"{stats_data['retards']:,}".replace(",", " "), 
                "icon": "avertissement.png", 
                "color": "#E53E3E",
                "description": "Emprunts en retard de retour"
            },
            {
                "title": "Réservations", 
                "value": f"{stats_data['reservations_cours']:,}".replace(",", " "), 
                "icon": "reservation.png", 
                "color": "#805AD5",
                "description": "Réservations en attente"
            },
            {
                "title": "Amendes impayées", 
                "value": f"{stats_data['amendes_impayees']:,}".replace(",", " "), 
                "icon": "amende.png", 
                "color": "#D69E2E",
                "description": "Amendes non réglées"
            }
        ]
        
        # Stocker les références des cartes pour les mettre à jour
        self.stats_cards_widgets = []
        
        for card_data in stats_cards:
            # Créer un widget conteneur pour l'ombre
            card_container = QWidget()
            card_container.setMinimumSize(220, 130)
            card_container.setMaximumSize(350, 150)
            card_container.setStyleSheet("""
                background-color:white; color: white;
            """)
            
            card_layout = QVBoxLayout(card_container)
            card_layout.setContentsMargins(5, 5, 5, 5)
            
            card = QFrame()
            card.setObjectName("stat_card")
            card.setStyleSheet(f"""
                #stat_card {{
                    background-color: white;
                    border-radius: 10px;
                    border: 1px solid #E2E8F0;
                    padding: 15px;
                }}
                #stat_card:hover {{
                    border: 2px solid {card_data['color']};
                    background-color: #F7FAFC;
                }}
            """)
            
            card_content_layout = QHBoxLayout(card)
            card_content_layout.setSpacing(15)
            card_content_layout.setContentsMargins(10, 10, 10, 10)
            
            # Icône
            icon_container = QFrame()
            icon_container.setFixedSize(40, 40)
            icon_container.setStyleSheet(f"""
                background-color: {card_data['color']};
                border-radius: 10px;
            """)
            
            icon_layout = QVBoxLayout(icon_container)
            icon_layout.setContentsMargins(0, 0, 0, 0)
            icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            icon_label = QLabel()
            icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                    "Assets", "Icon", card_data['icon'])
            
            # Gestion des icônes avec fallback
            if os.path.exists(icon_path):
                icon_pixmap = QPixmap(icon_path)
                icon_label.setPixmap(icon_pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, 
                                                    Qt.TransformationMode.SmoothTransformation))
            else:
                # Fallback avec emojis
                icon_fallbacks = {
                    "livres.png": "📚",
                    "utilisateur.png": "👥", 
                    "circulation.png": "📖",
                    "avertissement.png": "⚠️",
                    "reservation.png": "📅",
                    "amende.png": "💰"
                }
                fallback_icon = icon_fallbacks.get(card_data['icon'], "📊")
                icon_label.setText(fallback_icon)
                icon_label.setStyleSheet("font-size: 24px; color: white;")
            
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_layout.addWidget(icon_label)
            
            # Informations
            info_container = QFrame()
            info_layout = QVBoxLayout(info_container)
            info_layout.setContentsMargins(0, 0, 0, 0)
            info_layout.setSpacing(5)
            
            value_label = QLabel(card_data["value"])
            value_label.setStyleSheet("""
                font-family: 'Montserrat';
                font-size: 24px;
                font-weight: bold;
                color: #1A365D;
                background-color: transparent;
            """)
            
            title_label = QLabel(card_data["title"])
            title_label.setStyleSheet("""
                font-family: 'Roboto';
                font-size: 9px;
                color: #718096;
                background-color: transparent;
            """)
            title_label.setWordWrap(True)
            
            # Description
            desc_label = QLabel(card_data["description"])
            desc_label.setStyleSheet("""
                font-family: 'Roboto';
                font-size: 7px;
                color: #A0AEC0;
                background-color: transparent;
            """)
            desc_label.setWordWrap(True)
            
            info_layout.addWidget(value_label)
            info_layout.addWidget(title_label)
            info_layout.addWidget(desc_label)
            info_layout.addStretch()
            
            card_content_layout.addWidget(icon_container)
            card_content_layout.addWidget(info_container, 1)
            
            # Appliquer l'effet d'ombre
            shadow = QGraphicsDropShadowEffect()
            shadow.setBlurRadius(15)
            shadow.setColor(QColor(0, 0, 0, 80))
            shadow.setOffset(0, 3)
            card.setGraphicsEffect(shadow)
            
            card_layout.addWidget(card)
            stats_layout.addWidget(card_container)
            
            # Stocker les références pour la mise à jour
            self.stats_cards_widgets.append({
                'container': card_container,
                'value_label': value_label,
                'title_label': title_label,
                'desc_label': desc_label,
                'data_key': card_data['title'].lower().replace(' ', '_')
            })
        
        scroll_area.setWidget(content)
        # Ajouter un bouton de rafraîchissement
        refresh_btn = QPushButton("🔄 Actualiser les statistiques")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 10px;
                font-family: 'Roboto';
                font-size: 14px;
                font-weight: bold;
                margin: 10px;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
        """)
        refresh_btn.clicked.connect(self.refresh_dashboard_stats)
        
        refresh_layout = QHBoxLayout()
        refresh_layout.addStretch()
        refresh_layout.addWidget(refresh_btn)
        refresh_layout.addStretch()
        
        dashboard_layout.addWidget(stats_widget)
        dashboard_layout.addLayout(refresh_layout)
        
        # Widgets pour les graphiques et tableaux
        # Création de la zone de défilement pour les tableaux
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: white;
            }
            QScrollBar:vertical {
                background-color: #F1F5F9;
                width: 12px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background-color: #CBD5E1;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #94A3B8;
            }
            QScrollBar:horizontal {
                background-color: #F1F5F9;
                height: 12px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background-color: #CBD5E1;
                border-radius: 6px;
                min-width: 20px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #94A3B8;
            }
        """)

        # Widget conteneur pour les tableaux
        scroll_content = QWidget()
        scroll_content.setStyleSheet("""
            background-color: white;
        """)
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setSpacing(20)
        scroll_layout.setContentsMargins(10, 10, 10, 10)

        # 1. Tableau des derniers emprunts en cours
        emprunts_frame = QFrame()
        emprunts_frame.setObjectName("emprunts_frame")
        emprunts_frame.setStyleSheet("""
            #emprunts_frame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
                padding: 15px;
                min-height: 400px;
            }
        """)

        # Appliquer l'ombre
        emprunts_shadow = QGraphicsDropShadowEffect()
        emprunts_shadow.setBlurRadius(15)
        emprunts_shadow.setColor(QColor(0, 0, 0, 60))
        emprunts_shadow.setOffset(0, 3)
        emprunts_frame.setGraphicsEffect(emprunts_shadow)

        emprunts_layout = QVBoxLayout(emprunts_frame)

        emprunts_title = QLabel("📚 Derniers Emprunts en Cours")
        emprunts_title.setStyleSheet("""
            font-family: 'Lato';
            font-size: 18px;
            font-weight: bold;
            color: #1A365D;
            margin-bottom: 15px;
        """)

        self.emprunts_table = QTableWidget()
        self.emprunts_table.setColumnCount(6)
        self.emprunts_table.setHorizontalHeaderLabels(["Utilisateur", "Ressource", "Type", "Date d'emprunt", "Retour prévu", "Jours restants"])
        self.emprunts_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: white;
                gridline-color: #E2E8F0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #F1F5F9;
                font-family: 'Roboto';
                font-size: 12px;
                color: #1A365D;
            }
            QTableWidget::item:selected {
                background-color: #2C5282;
                color: white;
            }
            QHeaderView::section {
                background-color: #2C5282;
                color: white;
                padding: 10px;
                border: none;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
            }
            QTableWidget::item:last {
                border-bottom: none;
            }
        """)

        # Charger les données des emprunts
        self.load_emprunts_data()

        self.emprunts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.emprunts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.emprunts_table.setAlternatingRowColors(True)

        emprunts_layout.addWidget(emprunts_title)
        emprunts_layout.addWidget(self.emprunts_table)

        # 2. Tableau des retards d'emprunts
        retards_frame = QFrame()
        retards_frame.setObjectName("retards_frame")
        retards_frame.setStyleSheet("""
            #retards_frame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
                padding: 15px;
                min-height: 400px;
            }
        """)

        retards_shadow = QGraphicsDropShadowEffect()
        retards_shadow.setBlurRadius(15)
        retards_shadow.setColor(QColor(0, 0, 0, 60))
        retards_shadow.setOffset(0, 3)
        retards_frame.setGraphicsEffect(retards_shadow)

        retards_layout = QVBoxLayout(retards_frame)

        retards_title = QLabel("⏰ Retards d'Emprunts")
        retards_title.setStyleSheet("""
            font-family: 'Lato';
            font-size: 18px;
            font-weight: bold;
            color: #E53E3E;
            margin-bottom: 15px;
        """)

        self.retards_table = QTableWidget()
        self.retards_table.setColumnCount(6)
        self.retards_table.setHorizontalHeaderLabels(["Utilisateur", "Ressource", "Type", "Date d'emprunt", "Retour prévu", "Jours de retard"])
        self.retards_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: white;
                gridline-color: #E2E8F0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #F1F5F9;
                font-family: 'Roboto';
                font-size: 12px;
                color: #1A365D;
            }
            QTableWidget::item:selected {
                background-color: #E53E3E;
                color: white;
            }
            QHeaderView::section {
                background-color: #E53E3E;
                color: white;
                padding: 10px;
                border: none;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
            }
        """)

        # Charger les données des retards
        self.load_retards_data()

        self.retards_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.retards_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.retards_table.setAlternatingRowColors(True)

        retards_layout.addWidget(retards_title)
        retards_layout.addWidget(self.retards_table)

        # 3. Tableau des retards de réservations
        reservations_frame = QFrame()
        reservations_frame.setObjectName("reservations_frame")
        reservations_frame.setStyleSheet("""
            #reservations_frame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
                padding: 15px;
                min-height: 400px;
            }
        """)

        reservations_shadow = QGraphicsDropShadowEffect()
        reservations_shadow.setBlurRadius(15)
        reservations_shadow.setColor(QColor(0, 0, 0, 60))
        reservations_shadow.setOffset(0, 3)
        reservations_frame.setGraphicsEffect(reservations_shadow)

        reservations_layout = QVBoxLayout(reservations_frame)

        reservations_title = QLabel("📅 Réservations en cours")
        reservations_title.setStyleSheet("""
            font-family: 'Lato';
            font-size: 18px;
            font-weight: bold;
            color: #D69E2E;
            margin-bottom: 15px;
        """)

        self.reservations_table = QTableWidget()
        self.reservations_table.setColumnCount(5)
        self.reservations_table.setHorizontalHeaderLabels(["Utilisateur", "Ressource", "Date réservation", "Date expiration", "Statut"])
        self.reservations_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: white;
                gridline-color: #E2E8F0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #F1F5F9;
                font-family: 'Roboto';
                font-size: 12px;
                color: #1A365D;
            }
            QTableWidget::item:selected {
                background-color: #D69E2E;
                color: white;
            }
            QHeaderView::section {
                background-color: #D69E2E;
                color: white;
                padding: 10px;
                border: none;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
            }
        """)

        # Charger les données des réservations
        self.load_reservations_data()

        self.reservations_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.reservations_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.reservations_table.setAlternatingRowColors(True)

        reservations_layout.addWidget(reservations_title)
        reservations_layout.addWidget(self.reservations_table)

        # 4. Tableau des utilisateurs suspendus
        suspendus_frame = QFrame()
        suspendus_frame.setObjectName("suspendus_frame")
        suspendus_frame.setStyleSheet("""
            #suspendus_frame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
                padding: 15px;
                min-height: 400px;
            }
        """)

        suspendus_shadow = QGraphicsDropShadowEffect()
        suspendus_shadow.setBlurRadius(15)
        suspendus_shadow.setColor(QColor(0, 0, 0, 60))
        suspendus_shadow.setOffset(0, 3)
        suspendus_frame.setGraphicsEffect(suspendus_shadow)

        suspendus_layout = QVBoxLayout(suspendus_frame)

        suspendus_title = QLabel("🚫 Utilisateurs Suspendus")
        suspendus_title.setStyleSheet("""
            font-family: 'Lato';
            font-size: 18px;
            font-weight: bold;
            color: #9B2C2C;
            margin-bottom: 15px;
        """)

        self.suspendus_table = QTableWidget()
        self.suspendus_table.setColumnCount(4)
        self.suspendus_table.setHorizontalHeaderLabels(["Type", "Nom", "Prénom", "Raison"])
        self.suspendus_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: white;
                gridline-color: #E2E8F0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #F1F5F9;
                font-family: 'Roboto';
                font-size: 12px;
                color: #1A365D;
            }
            QTableWidget::item:selected {
                background-color: #9B2C2C;
                color: white;
            }
            QHeaderView::section {
                background-color: #9B2C2C;
                color: white;
                padding: 10px;
                border: none;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
            }
        """)

        # Charger les données des utilisateurs suspendus
        self.load_suspendus_data()

        self.suspendus_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.suspendus_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.suspendus_table.setAlternatingRowColors(True)

        suspendus_layout.addWidget(suspendus_title)
        suspendus_layout.addWidget(self.suspendus_table)

        # 5. Tableau des amendes en cours
        amendes_frame = QFrame()
        amendes_frame.setObjectName("amendes_frame")
        amendes_frame.setStyleSheet("""
            #amendes_frame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
                padding: 15px;
                min-height: 400px;
            }
        """)

        amendes_shadow = QGraphicsDropShadowEffect()
        amendes_shadow.setBlurRadius(15)
        amendes_shadow.setColor(QColor(0, 0, 0, 60))
        amendes_shadow.setOffset(0, 3)
        amendes_frame.setGraphicsEffect(amendes_shadow)

        amendes_layout = QVBoxLayout(amendes_frame)

        amendes_title = QLabel("💰 Amendes en Cours")
        amendes_title.setStyleSheet("""
            font-family: 'Lato';
            font-size: 18px;
            font-weight: bold;
            color: #805AD5;
            margin-bottom: 15px;
        """)

        self.amendes_table = QTableWidget()
        self.amendes_table.setColumnCount(5)
        self.amendes_table.setHorizontalHeaderLabels(["Utilisateur", "Ressource", "Montant", "Motif", "Date émission"])
        self.amendes_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: white;
                gridline-color: #E2E8F0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #F1F5F9;
                font-family: 'Roboto';
                font-size: 12px;
                color: #1A365D;
            }
            QTableWidget::item:selected {
                background-color: #805AD5;
                color: white;
            }
            QHeaderView::section {
                background-color: #805AD5;
                color: white;
                padding: 10px;
                border: none;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
            }
        """)

        # Charger les données des amendes
        self.load_amendes_data()

        self.amendes_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.amendes_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.amendes_table.setAlternatingRowColors(True)

        amendes_layout.addWidget(amendes_title)
        amendes_layout.addWidget(self.amendes_table)

        # 6. Tableau des utilisateurs avec livres
        utilisateurs_livres_frame = QFrame()
        utilisateurs_livres_frame.setObjectName("utilisateurs_livres_frame")
        utilisateurs_livres_frame.setStyleSheet("""
            #utilisateurs_livres_frame {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
                padding: 15px;
                min-height: 400px;
            }
        """)

        utilisateurs_livres_shadow = QGraphicsDropShadowEffect()
        utilisateurs_livres_shadow.setBlurRadius(15)
        utilisateurs_livres_shadow.setColor(QColor(0, 0, 0, 60))
        utilisateurs_livres_shadow.setOffset(0, 3)
        utilisateurs_livres_frame.setGraphicsEffect(utilisateurs_livres_shadow)

        utilisateurs_livres_layout = QVBoxLayout(utilisateurs_livres_frame)

        utilisateurs_livres_title = QLabel("👥 Utilisateurs avec Livres")
        utilisateurs_livres_title.setStyleSheet("""
            font-family: 'Lato';
            font-size: 18px;
            font-weight: bold;
            color: #38A169;
            margin-bottom: 15px;
        """)

        self.utilisateurs_livres_table = QTableWidget()
        self.utilisateurs_livres_table.setColumnCount(4)
        self.utilisateurs_livres_table.setHorizontalHeaderLabels(["Utilisateur", "Type", "Nombre de livres", "Dernier emprunt"])
        self.utilisateurs_livres_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: white;
                gridline-color: #E2E8F0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #F1F5F9;
                font-family: 'Roboto';
                font-size: 12px;
                color: #1A365D;
            }
            QTableWidget::item:selected {
                background-color: #38A169;
                color: white;
            }
            QHeaderView::section {
                background-color: #38A169;
                color: white;
                padding: 10px;
                border: none;
                font-family: 'Roboto';
                font-size: 12px;
                font-weight: bold;
            }
        """)

        # Charger les données des utilisateurs avec livres
        self.load_utilisateurs_livres_data()

        self.utilisateurs_livres_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.utilisateurs_livres_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.utilisateurs_livres_table.setAlternatingRowColors(True)

        utilisateurs_livres_layout.addWidget(utilisateurs_livres_title)
        utilisateurs_livres_layout.addWidget(self.utilisateurs_livres_table)

        # Ajouter tous les tableaux au layout de défilement
        scroll_layout.addWidget(emprunts_frame)
        scroll_layout.addWidget(retards_frame)
        scroll_layout.addWidget(reservations_frame)
        scroll_layout.addWidget(suspendus_frame)
        scroll_layout.addWidget(amendes_frame)
        scroll_layout.addWidget(utilisateurs_livres_frame)

        # Configurer la scroll area
        scroll_area.setWidget(scroll_content)

        # Ajouter la scroll area au layout principal
        dashboard_layout.addWidget(scroll_area, 1)

    def load_emprunts_data(self):
        """Charge les données des emprunts en cours"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    COALESCE(u.nom || ' ' || u.prenom, el.nom || ' ' || el.prenom, a.nom || ' ' || a.prenom) as utilisateur,
                    r.titre as ressource,
                    r.type_ressource as type,
                    e.date_emprunt,
                    e.date_retour_prevue,
                    (JULIANDAY(e.date_retour_prevue) - JULIANDAY('now')) as jours_restants_decimal
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.statut = 'actif' AND e.date_retour_prevue > DATETIME('now')
                ORDER BY e.date_emprunt DESC
                LIMIT 20
            """)
            
            emprunts = cursor.fetchall()
            self.emprunts_table.setRowCount(len(emprunts))
            
            for row, emprunt in enumerate(emprunts):
                for col, value in enumerate(emprunt):
                    # Si c'est la colonne des jours restants (index 5), formater l'affichage
                    if col == 5:
                        jours_restants_decimal = float(value)
                        jours_restants_formates = self.format_days_hours_minutes(jours_restants_decimal)
                        item = QTableWidgetItem(jours_restants_formates)
                    else:
                        item = QTableWidgetItem(str(value))
                    self.emprunts_table.setItem(row, col, item)
                    
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement emprunts: {e}")

    def format_days_hours_minutes(self, decimal_days):
        """Convertit les jours décimaux en format jours, heures, minutes"""
        try:
            # Convertir les jours décimaux en secondes totales
            total_seconds = decimal_days * 24 * 60 * 60
            
            # Calculer les composantes
            jours = int(total_seconds // (24 * 3600))
            reste_seconds = total_seconds % (24 * 3600)
            heures = int(reste_seconds // 3600)
            reste_seconds %= 3600
            minutes = int(reste_seconds // 60)
            
            # Formater l'affichage
            if jours > 0:
                return f"{jours}j {heures}h {minutes}min"
            elif heures > 0:
                return f"{heures}h {minutes}min"
            else:
                return f"{minutes}min"
                
        except (ValueError, TypeError):
            return "N/A"

    def load_retards_data(self):
        """Charge les données des retards d'emprunts avec code couleur détaillé"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    COALESCE(u.nom || ' ' || u.prenom, el.nom || ' ' || el.prenom, a.nom || ' ' || a.prenom) as utilisateur,
                    r.titre as ressource,
                    r.type_ressource as type,
                    e.date_emprunt,
                    e.date_retour_prevue,
                    JULIANDAY('now') - JULIANDAY(e.date_retour_prevue) as jours_retard_decimal,
                    e.id_emprunt
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.statut = 'actif' 
                AND JULIANDAY('now') > JULIANDAY(e.date_retour_prevue)
                ORDER BY jours_retard_decimal DESC
                LIMIT 20
            """)
            
            retards = cursor.fetchall()
            self.retards_table.setRowCount(len(retards))
            
            for row, retard in enumerate(retards):
                for col, value in enumerate(retard):
                    item = QTableWidgetItem(str(value))
                    
                    # Appliquer le formatage et la couleur pour la colonne retard
                    if col == 5:  # Colonne jours_retard_decimal
                        jours_retard_decimal = float(value)
                        retard_formate = self.format_retard_days_hours_minutes(jours_retard_decimal)
                        item.setText(retard_formate)
                        
                        # Appliquer le code couleur en fonction de la gravité
                        self.apply_retard_color(item, jours_retard_decimal)
                    
                    # Colorer toute la ligne en fonction du retard
                    elif col == 0:  # Seulement sur la première colonne pour éviter la répétition
                        self.apply_row_color_based_on_retard(row, float(retard[5]))
                    
                    self.retards_table.setItem(row, col, item)
                    
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement retards: {e}")

    def apply_retard_color(self, item, jours_retard):
        """Applique une couleur en fonction de la gravité du retard"""
        if jours_retard > 30:  # Plus d'un mois - Très grave
            item.setForeground(QColor(139, 0, 0))  # Rouge foncé
            item.setBackground(QColor(255, 200, 200))  # Fond rouge clair
        elif jours_retard > 14:  # Plus de 2 semaines - Grave
            item.setForeground(QColor(178, 34, 34))  # Rouge brique
            item.setBackground(QColor(255, 220, 220))  # Fond rouge très clair
        elif jours_retard > 7:  # Plus d'une semaine - Important
            item.setForeground(QColor(255, 0, 0))  # Rouge
        elif jours_retard > 3:  # Plus de 3 jours - Moyen
            item.setForeground(QColor(255, 140, 0))  # Orange
        else:  # Moins de 3 jours - Léger
            item.setForeground(QColor(255, 165, 0))  # Orange clair

    def apply_row_color_based_on_retard(self, row, jours_retard):
        """Applique une couleur de fond à toute la ligne selon le retard"""
        for col in range(self.retards_table.columnCount()):
            item = self.retards_table.item(row, col)
            if item:
                if jours_retard > 30:
                    item.setBackground(QColor(255, 230, 230))
                elif jours_retard > 14:
                    item.setBackground(QColor(255, 240, 240))

    def format_retard_days_hours_minutes(self, decimal_days):
        """Convertit les jours de retard décimaux en format jours, heures, minutes"""
        try:
            # Convertir les jours décimaux en secondes totales
            total_seconds = decimal_days * 24 * 60 * 60
            
            # Calculer les composantes
            jours = int(total_seconds // (24 * 3600))
            reste_seconds = total_seconds % (24 * 3600)
            heures = int(reste_seconds // 3600)
            reste_seconds %= 3600
            minutes = int(reste_seconds // 60)
            
            # Formater l'affichage avec un indicateur de retard
            if jours > 0:
                return f"+ {jours}j {heures}h {minutes}min"
            elif heures > 0:
                return f"+ {heures}h {minutes}min"
            else:
                return f"+ {minutes}min"
                
        except (ValueError, TypeError):
            return "N/A"

    def load_reservations_data(self):
        """Charge les données des réservations"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    COALESCE(u.nom || ' ' || u.prenom, el.nom || ' ' || el.prenom, a.nom || ' ' || a.prenom) as utilisateur,
                    r.titre as ressource,
                    res.date_reservation,
                    res.date_expiration_reservation,
                    res.statut
                FROM reservations res
                JOIN ressources r ON res.ressource_id = r.id_ressource
                LEFT JOIN utilisateurs u ON res.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON res.eleve_id = el.id_eleve
                LEFT JOIN admins a ON res.admin_id = a.id_admin
                WHERE res.statut = 'en cours'
                ORDER BY res.date_reservation DESC
                LIMIT 20
            """)
            
            reservations = cursor.fetchall()
            self.reservations_table.setRowCount(len(reservations))
            
            for row, reservation in enumerate(reservations):
                for col, value in enumerate(reservation):
                    item = QTableWidgetItem(str(value))
                    self.reservations_table.setItem(row, col, item)
                    
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement réservations: {e}")

    def load_suspendus_data(self):
        """Charge les données des utilisateurs suspendus"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Élèves suspendus
            cursor.execute("""
                SELECT 'Élève' as type, nom, prenom, 'Sanction' as raison 
                FROM eleves 
                WHERE statut_compte = 'suspendu'
            """)
            eleves = cursor.fetchall()
            
            # Utilisateurs suspendus
            cursor.execute("""
                SELECT 'Utilisateur' as type, nom, prenom, 'Sanction' as raison 
                FROM utilisateurs 
                WHERE statut_compte = 'suspendu'
            """)
            utilisateurs = cursor.fetchall()
            
            # Admins suspendus
            cursor.execute("""
                SELECT 'Admin' as type, nom, prenom, 'Sanction' as raison 
                FROM admins 
                WHERE statut_compte = 'suspendu'
            """)
            admins = cursor.fetchall()
            
            suspendus = eleves + utilisateurs + admins
            self.suspendus_table.setRowCount(len(suspendus))
            
            for row, suspendu in enumerate(suspendus):
                for col, value in enumerate(suspendu):
                    item = QTableWidgetItem(str(value))
                    self.suspendus_table.setItem(row, col, item)
                    
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement suspendus: {e}")

    def load_amendes_data(self):
        """Charge les données des amendes en cours"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    COALESCE(u.nom || ' ' || u.prenom, el.nom || ' ' || el.prenom, ad.nom || ' ' || ad.prenom) as utilisateur,
                    r.titre as ressource,
                    a.montant || ' FCFA' as montant,
                    a.motif,
                    a.date_emission
                FROM amendes a
                LEFT JOIN ressources r ON a.ressource = r.id_ressource
                LEFT JOIN utilisateurs u ON a.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON a.eleve_id = el.id_eleve
                LEFT JOIN admins ad ON a.admin_id = ad.id_admin
                WHERE a.statut = 'impayée'
                ORDER BY a.date_emission DESC
                LIMIT 20
            """)
            
            amendes = cursor.fetchall()
            self.amendes_table.setRowCount(len(amendes))
            
            for row, amende in enumerate(amendes):
                for col, value in enumerate(amende):
                    item = QTableWidgetItem(str(value))
                    self.amendes_table.setItem(row, col, item)
                    
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement amendes: {e}")

    def load_utilisateurs_livres_data(self):
        """Charge les données des utilisateurs avec livres"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    COALESCE(u.nom || ' ' || u.prenom, el.nom || ' ' || el.prenom, a.nom || ' ' || a.prenom) as utilisateur,
                    CASE 
                        WHEN u.id_utilisateur IS NOT NULL THEN 'Utilisateur'
                        WHEN el.id_eleve IS NOT NULL THEN 'Élève'
                        WHEN a.id_admin IS NOT NULL THEN 'Admin'
                    END as type,
                    COUNT(e.id_emprunt) as nombre_livres,
                    MAX(e.date_emprunt) as dernier_emprunt
                FROM emprunts e
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.statut = 'actif'
                GROUP BY utilisateur, type
                HAVING COUNT(e.id_emprunt) > 0
                ORDER BY nombre_livres DESC
                LIMIT 20
            """)
            
            utilisateurs = cursor.fetchall()
            self.utilisateurs_livres_table.setRowCount(len(utilisateurs))
            
            for row, utilisateur in enumerate(utilisateurs):
                for col, value in enumerate(utilisateur):
                    item = QTableWidgetItem(str(value))
                    self.utilisateurs_livres_table.setItem(row, col, item)
                    
            conn.close()
            
        except Exception as e:
            logger.error(f"Erreur chargement utilisateurs livres: {e}")

    def refresh_dashboard_stats(self):
        def get_database_stats():
            """Récupère les statistiques en temps réel depuis la base de données"""
            try:
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                
                stats = {}
                
                # 1. Total des ressources
                cursor.execute("SELECT COUNT(*) FROM ressources WHERE desherbage IS NULL")
                stats['total_ressources'] = cursor.fetchone()[0]
                
                # 2. Utilisateurs actifs (élèves + personnel + admins)
                cursor.execute("""
                    SELECT COUNT(*) FROM eleves 
                    WHERE statut_compte = 'actif' AND date_expiration > ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                eleves_actifs = cursor.fetchone()[0]
                
                cursor.execute("""
                    SELECT COUNT(*) FROM utilisateurs 
                    WHERE statut_compte = 'actif' AND date_expiration > ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                utilisateurs_actifs = cursor.fetchone()[0]
                
                cursor.execute("""
                    SELECT COUNT(*) FROM admins 
                    WHERE statut_compte = 'actif' AND date_expiration > ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                admins_actifs = cursor.fetchone()[0]
                
                stats['utilisateurs_actifs'] = int(eleves_actifs) + int(utilisateurs_actifs) + int(admins_actifs)
                
                # 3. Emprunts en cours
                cursor.execute("SELECT COUNT(*) FROM emprunts WHERE statut = 'actif'")
                stats['emprunts_cours'] = cursor.fetchone()[0]
                
                # 4. Retards (emprunts en retard)
                cursor.execute("""
                    SELECT COUNT(*) FROM emprunts 
                    WHERE statut = 'actif' AND date_retour_prevue < ?
                """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
                stats['retards'] = cursor.fetchone()[0]
                
                # 5. Statistiques supplémentaires utiles
                cursor.execute("SELECT COUNT(*) FROM reservations WHERE statut = 'en cours'")
                stats['reservations_cours'] = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM amendes WHERE statut = 'impayée'")
                stats['amendes_impayees'] = cursor.fetchone()[0]
                
                conn.close()
                return stats
                
            except Exception as e:
                logger.error(f"Erreur lors de la récupération des statistiques: {e}")
                # Retourner des valeurs par défaut en cas d'erreur
                return {
                    'total_ressources': 0,
                    'utilisateurs_actifs': 0,
                    'emprunts_cours': 0,
                    'retards': 0,
                    'reservations_cours': 0,
                    'amendes_impayees': 0
                }

        """Rafraîchit les statistiques du tableau de bord sans tout recréer"""
        try:
            # Mettre à jour les données de la base
            stats_data = get_database_stats()
            
            # Mettre à jour les cartes de statistiques
            mapping = {
                'total_des_ressources': 'total_ressources',
                'utilisateurs_actifs': 'utilisateurs_actifs',
                'emprunts_en_cours': 'emprunts_cours',
                'retards': 'retards',
                'réservations': 'reservations_cours',
                'amendes_impayées': 'amendes_impayees'
            }
            
            for card_widget in getattr(self, 'stats_cards_widgets', []):
                data_key = mapping.get(card_widget['data_key'])
                if data_key and data_key in stats_data:
                    value = stats_data[data_key]
                    card_widget['value_label'].setText(f"{value:,}".replace(",", " "))
            
            self.load_emprunts_data()
            self.load_amendes_data()
            self.load_reservations_data()
            self.load_retards_data()
            self.load_suspendus_data()
            self.load_utilisateurs_livres_data()

        except Exception as e:
            QMessageBox.warning(self, "Erreur", f"Erreur lors de l'actualisation: {str(e)}")

    def show_dashboard(self):
        self.content.setCurrentIndex(0)
        
    def show_resources(self):
        self.content.setCurrentIndex(1)
        
        # Si le widget de gestion des ressources n'a pas encore été créé
        if self.resources_page.layout() is None:
            resources_layout = QVBoxLayout(self.resources_page)
            resources_layout.setContentsMargins(0, 0, 0, 0)
            resources_layout.addWidget(GestionRessources(self.user_name))
    
    def show_users(self):
        self.content.setCurrentIndex(2)
        
        # Si le widget de gestion des ressources n'a pas encore été créé
        if self.users_page.layout() is None:
            resources_layout = QVBoxLayout(self.users_page)
            resources_layout.setContentsMargins(0, 0, 0, 0)
            resources_layout.addWidget(GestionUtilisateurs(self.user_name))
    
    def show_circulation(self):
        self.content.setCurrentIndex(3)
        
        if self.circulation_page.layout() is None:
            resources_layout = QVBoxLayout(self.circulation_page)
            resources_layout.setContentsMargins(0, 0, 0, 0)
            resources_layout.addWidget(GestionCirculation(self.user_name))
    
    def show_catalog(self):
        self.content.setCurrentIndex(4)
        if self.catalog_page.layout() is None:
            resources_layout = QVBoxLayout(self.catalog_page)
            resources_layout.setContentsMargins(0, 0, 0, 0)
            resources_layout.addWidget(GestionRecherche())
    
    def show_reports(self):
        self.content.setCurrentIndex(5)
        
        # Vider layout existant si présent
        if self.reports_page.layout():
            layout = self.reports_page.layout()
            while layout.count():
                child = layout.takeAt(0)
                w = child.widget()
                if w:
                    w.deleteLater()

        # S'assurer qu'il y a un layout sur reports_page
        if self.reports_page.layout() is None:
            self.reports_page.setLayout(QVBoxLayout())
            self.reports_page.layout().setContentsMargins(0, 0, 0, 0)

        # Instancier GestionRapports en protégeant contre les exceptions
        try:
            reports_widget = GestionRapports(parent=self, user=self.user_name)  # parent optionnel
            self.reports_page.layout().addWidget(reports_widget)
        except Exception as e:
            # Log clair pour debug plutôt que crash silencieux
            logger.error("Erreur lors de la création de GestionRapports :", e)
            # Afficher un message dans l'UI pour que l'utilisateur sache
            err_label = QLabel(f"Impossible de charger la page Rapports: {e}")
            err_label.setStyleSheet("color: red;")
            self.reports_page.layout().addWidget(err_label)

    def show_admin(self):
        self.content.setCurrentIndex(6)
        
        # Vider le layout existant s'il y en a un
        if self.admin_page.layout():
            # Supprimer tous les widgets existants
            layout = self.admin_page.layout()
            while layout.count():
                child = layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
        
        # Créer et ajouter le widget d'administration
        admin_widget = GestionAdministrations(user_name=self.user_name, db_path=DB_PATH)
        self.admin_page.setLayout(QVBoxLayout())
        self.admin_page.layout().addWidget(admin_widget)
    
    def logout(self):
        # Fermeture de l'interface principale et retour à la page de connexion
        try:
            # 1. Vérifier et mettre à jour les statuts des comptes expirés
            self.verifier_et_mettre_a_jour_statuts_expires()
            
            # 2. Vérifier et mettre à jour les emprunts en retard
            self.verifier_emprunts_en_retard()
            
            # 3. Vérifier et mettre à jour les réservations expirées
            self.verifier_reservations_expirees()
            
            # 4. Fermer l'interface
            self.close()
            
        except Exception as e:
            logger.error(f"Erreur lors de la fermeture: {e}")

    def verifier_et_mettre_a_jour_statuts_expires(self):
        """Vérifie et met à jour les statuts des comptes dont la date d'expiration est dépassée"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Date d'aujourd'hui
            aujourd_hui = datetime.now().strftime("%Y-%m-%d")
            
            # Mettre à jour les élèves expirés
            cursor.execute("""
                UPDATE eleves 
                SET statut_compte = 'inactif' 
                WHERE date_expiration < ? 
                AND statut_compte != 'inactif'
            """, (aujourd_hui,))
            
            # Mettre à jour les utilisateurs expirés
            cursor.execute("""
                UPDATE utilisateurs 
                SET statut_compte = 'inactif' 
                WHERE date_expiration < ? 
                AND statut_compte != 'inactif'
            """, (aujourd_hui,))
            
            # Mettre à jour les admins expirés
            cursor.execute("""
                UPDATE admins 
                SET statut_compte = 'inactif' 
                WHERE date_expiration < ? 
                AND statut_compte != 'inactif'
            """, (aujourd_hui,))
            
            # Compter le nombre de comptes mis à jour
            nb_eleves_expires = cursor.rowcount
            
            cursor.execute("""
                SELECT COUNT(*) FROM utilisateurs 
                WHERE date_expiration < ? 
                AND statut_compte != 'inactif'
            """, (aujourd_hui,))
            nb_utilisateurs_expires = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT COUNT(*) FROM admins 
                WHERE date_expiration < ? 
                AND statut_compte != 'inactif'
            """, (aujourd_hui,))
            nb_admins_expires = cursor.fetchone()[0]
            
            conn.commit()
            conn.close()
            
            # Afficher un message d'information si des comptes ont été mis à jour
            total_expires = nb_eleves_expires + nb_utilisateurs_expires + nb_admins_expires
            if total_expires > 0:
                logger.info(f"Comptes mis à jour en statut 'inactif'")
                
        except Exception as e:
            logger.error(f"Erreur lors de la vérification des dates d'expiration: {e}")

    def verifier_emprunts_en_retard(self):
        """Vérifie et met à jour les emprunts qui ont dépassé la date de retour"""
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Date d'aujourd'hui
            aujourd_hui = datetime.now().strftime("%Y-%m-%d")
            
            # Mettre à jour les emprunts en retard
            cursor.execute("""
                UPDATE emprunts 
                SET statut = 'en retard' 
                WHERE date_retour_prevue < ? 
                AND statut = 'actif'
                AND date_retour_effective IS NULL
            """, (aujourd_hui,))
            
            nb_emprunts_retard = cursor.rowcount
            
            if nb_emprunts_retard > 0:
                logger.info(f" {nb_emprunts_retard} emprunt(s) marqué(s) comme 'en retard'")
                
            
            conn.commit()
            
        except sqlite3.Error as e:
            logger.error(f"Erreur base de données lors de la vérification des emprunts: {e}")
            if conn:
                conn.rollback()
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la vérification des emprunts: {e}")
            if conn:
                conn.rollback()
        finally:
            if conn:
                conn.close()

    def verifier_reservations_expirees(self):
        """Vérifie et met à jour les réservations qui ont expiré"""
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Date d'aujourd'hui
            aujourd_hui = datetime.now().strftime("%Y-%m-%d")
            
            # Mettre à jour les réservations expirées
            cursor.execute("""
                UPDATE reservations 
                SET statut = 'expirée', date_expiration_reservation = datetime('now')
                WHERE date_expiration_reservation < ? 
                AND statut = 'en cours'
            """, (aujourd_hui,))
            
            nb_reservations_expirees = cursor.rowcount
            
            if nb_reservations_expirees > 0:
                logger.info(f" {nb_reservations_expirees} réservation(s) marquée(s) comme 'expirée'")
                
            conn.commit()
            
        except sqlite3.Error as e:
            logger.error(f"Erreur base de données lors de la vérification des réservations: {e}")
            if conn:
                conn.rollback()
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la vérification des réservations: {e}")
            if conn:
                conn.rollback()
        finally:
            if conn:
                conn.close()

    def closeEvent(self, event):
        """
        Surcharge de la méthode de fermeture pour vérifier les dates d'expiration
        des comptes, emprunts et réservations, puis arrêter la surveillance de connexion
        """
        try:
            # 1. Vérifier et mettre à jour les statuts des comptes expirés
            self.verifier_et_mettre_a_jour_statuts_expires()
            
            # 2. Vérifier et mettre à jour les emprunts en retard
            self.verifier_emprunts_en_retard()
            
            # 3. Vérifier et mettre à jour les réservations expirées
            self.verifier_reservations_expirees()

            from Frontend.Views.Auth.Page_de_connexion import PagedeConnexion
            self.login_page = PagedeConnexion()
            self.login_page.show()
            self.close()
            
        except Exception as e:
            logger.error(f"Erreur lors de la fermeture: {e}")
        
        # Continuer le processus de fermeture normal
        event.accept()

