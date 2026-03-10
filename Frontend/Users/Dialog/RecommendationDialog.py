import sys
import os
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                               QPushButton, QScrollArea, QWidget, QFrame, QGridLayout)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QColor, QFont

# Ajouter le chemin racine pour les imports
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from Backend.Utils.logger import logger

class RecommendationDialog(QDialog):
    """Dialogue pour afficher les recommandations de livres pour un utilisateur"""
    
    def __init__(self, user_data, recommendations, parent=None):
        super().__init__(parent)
        self.user_data = user_data
        self.recommendations = recommendations
        
        self.setWindowTitle(f"Recommandations pour {user_data.get('prenom', '')} {user_data.get('nom', '')}")
        self.setMinimumSize(800, 600)
        self.setStyleSheet("""
            QDialog {
                background-color: #F7FAFC;
            }
            QLabel {
                color: #2D3748;
            }
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A365D;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QFrame#BookCard {
                background-color: white;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
            QFrame#BookCard:hover {
                border: 1px solid #3182CE;
                background-color: #EBF8FF;
            }
        """)
        
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # En-tête
        header = QLabel("Suggestions de lecture")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #2C5282;")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        sub_header = QLabel("Basé sur vos emprunts précédents et les tendances actuelles")
        sub_header.setStyleSheet("font-size: 14px; color: #718096; font-style: italic;")
        sub_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sub_header)
        
        # Zone de contenu (Scroll)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        content_widget = QWidget()
        self.grid_layout = QGridLayout(content_widget)
        self.grid_layout.setSpacing(15)
        self.grid_layout.setContentsMargins(10, 10, 10, 10)
        
        if not self.recommendations:
            no_rec_label = QLabel("Aucune recommandation disponible pour le moment.")
            no_rec_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid_layout.addWidget(no_rec_label, 0, 0)
        else:
            self.populate_recommendations()
            
        scroll_area.setWidget(content_widget)
        layout.addWidget(scroll_area)
        
        # Bouton Fermer
        close_btn = QPushButton("Fermer")
        close_btn.setFixedSize(120, 40)
        close_btn.clicked.connect(self.accept)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        btn_layout.addStretch()
        
        layout.addLayout(btn_layout)
        
    def populate_recommendations(self):
        """Remplit la grille avec des cartes de livres"""
        row = 0
        col = 0
        max_cols = 2  # 2 colonnes pour une bonne lisibilité
        
        for rec in self.recommendations:
            card = self.create_book_card(rec)
            self.grid_layout.addWidget(card, row, col)
            
            col += 1
            if col >= max_cols:
                col = 0
                row += 1
                
    def create_book_card(self, book_data):
        """Crée une carte visuelle pour un livre recommandé"""
        frame = QFrame()
        frame.setObjectName("BookCard")
        frame.setMinimumHeight(150)
        
        layout = QHBoxLayout(frame)
        layout.setSpacing(15)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # Placeholder pour la couverture (ou image si dispo)
        cover_label = QLabel()
        cover_label.setFixedSize(80, 120)
        cover_label.setStyleSheet("background-color: #CBD5E0; border-radius: 5px; color: white; font-weight: bold;")
        cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cover_label.setText("📖")  # Fallback icon
        
        # Tenter de charger l'image si chemin existe (à implémenter si url_cover est un chemin local valide)
        # if book_data.get('url_cover') and os.path.exists(book_data['url_cover']): ...
        
        layout.addWidget(cover_label)
        
        # Infos du livre
        info_layout = QVBoxLayout()
        info_layout.setSpacing(5)
        
        titre = QLabel(book_data.get('titre', 'Titre inconnue'))
        titre.setStyleSheet("font-size: 16px; font-weight: bold; color: #2D3748;")
        titre.setWordWrap(True)
        
        auteur = QLabel(f"par {book_data.get('auteur', 'Auteur inconnu')}")
        auteur.setStyleSheet("font-size: 13px; color: #4A5568;")
        
        # Raison de la recommandation / Score
        reason_text = "Recommandé pour vous"
        score = book_data.get('score', 0)
        if score > 0:
            reason_text += f" (Pertinence: {score:.1f})"
            
        reason = QLabel(reason_text)
        reason.setStyleSheet("font-size: 11px; color: #38A169; font-weight: bold; margin-top: 5px;")
        
        type_res = QLabel(book_data.get('type_ressource', 'Livre'))
        type_res.setStyleSheet("font-size: 11px; color: #718096; background-color: #EDF2F7; padding: 2px 5px; border-radius: 3px;")
        type_res.setFixedSize(type_res.sizeHint())
        
        info_layout.addWidget(titre)
        info_layout.addWidget(auteur)
        info_layout.addWidget(type_res)
        info_layout.addWidget(reason)
        info_layout.addStretch()
        
        layout.addLayout(info_layout)
        
        return frame
