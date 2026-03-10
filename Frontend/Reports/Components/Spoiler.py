# Spoiler.py
"""Composants Spoiler (accordéon) pour l'interface des rapports"""

# PySide6 imports spécifiques
from PySide6.QtWidgets import (
    QWidget, QToolButton, QFrame, QScrollArea, 
    QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QGridLayout, QSizePolicy
)
from PySide6.QtCore import Qt, QPropertyAnimation, QParallelAnimationGroup, QAbstractAnimation, QSize
from PySide6.QtGui import QPixmap, QIcon

# Logger
from Backend.Utils.logger import logger

class Spoiler_exports(QWidget):
    def __init__(self, title="", animation_duration=300, parent=None):
        super().__init__(parent)
        self.animation_duration = animation_duration
        
        # Configuration du bouton toggle
        self.toggle_button = QToolButton()
        self.toggle_button.setStyleSheet("""
            QToolButton { 
                border: none; 
                font-weight: bold;
                font-size: 16px;
                text-align: left;
                padding: 8px;
                color: #1A365D;
            }
            QToolButton:hover {
                background-color: #f0f0f0;
                border-radius: 5px;
            }
        """)
        self.toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_button.setArrowType(Qt.ArrowType.RightArrow)
        self.toggle_button.setText(title)
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(False)
        
        # Ligne de séparation
        self.header_line = QFrame()
        self.header_line.setFrameShape(QFrame.Shape.HLine)
        self.header_line.setFrameShadow(QFrame.Shadow.Sunken)
        self.header_line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.header_line.setStyleSheet("color: #d0d0d0;")
        
        # Zone de contenu avec défilement horizontal
        self.content_area = QScrollArea()
        self.content_area.setStyleSheet("""
            QScrollArea { 
                background-color: white; 
                border: none;
                border-radius: 5px;
            }
        """)
        self.content_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.content_area.setMaximumHeight(0)
        self.content_area.setMinimumHeight(0)
        self.content_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.content_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.content_area.setWidgetResizable(True)
        
        # Widget interne pour la zone de contenu
        self.content_widget = QWidget()
        self.content_area.setWidget(self.content_widget)
        
        # Layout horizontal pour le contenu
        self.content_layout = QHBoxLayout(self.content_widget)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.content_layout.setSpacing(15)
        self.content_layout.setContentsMargins(10, 10, 10, 10)
        
        # Animation
        self.toggle_animation = QParallelAnimationGroup(self)
        self.height_animation = QPropertyAnimation(self.content_area, b"maximumHeight")
        self.toggle_animation.addAnimation(self.height_animation)
        
        # Layout principal
        self.main_layout = QGridLayout(self)
        self.main_layout.setVerticalSpacing(0)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        row = 0
        self.main_layout.addWidget(self.toggle_button, row, 0, 1, 1, Qt.AlignmentFlag.AlignLeft)
        self.main_layout.addWidget(self.header_line, row, 1, 1, 1)
        row += 1
        self.main_layout.addWidget(self.content_area, row, 0, 1, 2)
        
        # Connexion du signal
        self.toggle_button.toggled.connect(self.on_toggle)

    def on_toggle(self, checked):
        self.toggle_button.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
        )
        self.toggle_animation.setDirection(
            QAbstractAnimation.Direction.Forward if checked 
            else QAbstractAnimation.Direction.Backward
        )
        self.toggle_animation.start()

    def add_button(self, image_path, tooltip_text, callback=None):
        """Ajoute un bouton avec image au spoiler"""
        button_container = QWidget()
        button_container.setFixedSize(120, 120)  # Taille réduite sans le label
        button_container.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
            }
            QWidget:hover {
                border: 2px solid #2C5282;
                background-color: #F7FAFC;
            }
        """)
        
        button_layout = QVBoxLayout(button_container)
        button_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        button_layout.setSpacing(0)
        button_layout.setContentsMargins(5, 5, 5, 5)
        
        # Bouton avec image
        button = QPushButton()
        button.setFixedSize(100, 100)  # Taille ajustée
        button.setStyleSheet("""
            QPushButton {
                border: none;
                background-color: transparent;
            }
            QPushButton:hover {
                background-color: #EBF4FF;
                border-radius: 10px;
            }
            QPushButton:pressed {
                background-color: #E6FFFA;
            }
        """)
        
        # Charger et définir l'image
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(90, 90, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            icon = QIcon(scaled_pixmap)
            button.setIcon(icon)
            button.setIconSize(QSize(90, 90))
        else:
            # Fallback si l'image n'est pas trouvée
            button.setText("?")
            button.setStyleSheet(button.styleSheet() + """
                QPushButton {
                    font-size: 24px;
                    font-weight: bold;
                    color: #2C5282;
                }
            """)
        
        # Définir le tooltip
        button.setToolTip(tooltip_text)
        
        # Connecter le callback si fourni
        if callback:
            button.clicked.connect(callback)
        
        button_layout.addWidget(button)
        self.content_layout.addWidget(button_container)
        
        # Mettre à jour l'animation après l'ajout du contenu
        self.update_animation()

    def update_animation(self):
        """Met à jour l'animation en fonction du contenu"""
        # Calculer la hauteur nécessaire en fonction du contenu
        content_height = self.content_widget.sizeHint().height() + 20  # Marge
        
        # Configurer l'animation de hauteur
        self.height_animation.setDuration(self.animation_duration)
        self.height_animation.setStartValue(0)
        self.height_animation.setEndValue(content_height)
        
        # Si le spoiler est déjà ouvert, ajuster la hauteur immédiatement
        if self.toggle_button.isChecked():
            self.content_area.setMaximumHeight(content_height)

    def clear_content(self):
        """Vide le contenu du spoiler"""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.update_animation()

class Spoiler_rapports(QWidget):
    def __init__(self, title="", animation_duration=300, parent=None):
        super().__init__(parent)
        self.animation_duration = animation_duration
        
        # Configuration du bouton toggle
        self.toggle_button = QToolButton()
        self.toggle_button.setStyleSheet("""
            QToolButton { 
                border: none; 
                font-weight: bold;
                font-size: 16px;
                text-align: left;
                padding: 8px;
                color: #1A365D;
            }
            QToolButton:hover {
                background-color: #f0f0f0;
                border-radius: 5px;
            }
        """)
        self.toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_button.setArrowType(Qt.ArrowType.RightArrow)
        self.toggle_button.setText(title)
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(False)
        
        # Ligne de séparation
        self.header_line = QFrame()
        self.header_line.setFrameShape(QFrame.Shape.HLine)
        self.header_line.setFrameShadow(QFrame.Shadow.Sunken)
        self.header_line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.header_line.setStyleSheet("color: #d0d0d0;")
        
        # Zone de contenu - On utilise un QWidget standard au lieu de QScrollArea
        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("""
            QWidget { 
                background-color: white; 
                border: none;
                border-radius: 5px;
            }
        """)
        self.content_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.content_widget.setMaximumHeight(0)
        self.content_widget.setMinimumHeight(0)
        
        # Layout horizontal pour le contenu
        self.content_layout = QHBoxLayout(self.content_widget)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.content_layout.setSpacing(15)
        self.content_layout.setContentsMargins(10, 10, 10, 10)
        
        # Animation
        self.toggle_animation = QParallelAnimationGroup(self)
        self.height_animation = QPropertyAnimation(self.content_widget, b"maximumHeight")
        self.toggle_animation.addAnimation(self.height_animation)
        
        # Layout principal
        self.main_layout = QGridLayout(self)
        self.main_layout.setVerticalSpacing(0)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        row = 0
        self.main_layout.addWidget(self.toggle_button, row, 0, 1, 1, Qt.AlignmentFlag.AlignLeft)
        self.main_layout.addWidget(self.header_line, row, 1, 1, 1)
        row += 1
        self.main_layout.addWidget(self.content_widget, row, 0, 1, 2)
        
        # Connexion du signal
        self.toggle_button.toggled.connect(self.on_toggle)

    def on_toggle(self, checked):
        self.toggle_button.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
        )
        self.toggle_animation.setDirection(
            QAbstractAnimation.Direction.Forward if checked 
            else QAbstractAnimation.Direction.Backward
        )
        self.toggle_animation.start()

    def add_button(self, text, icon_path=None, callback=None):
        """Ajoute un bouton avec logo au spoiler"""
        button_container = QWidget()
        # Ajuster la taille du conteneur pour les images 350x350
        button_container.setFixedSize(120, 120)  # Légèrement plus grand que l'image pour la marge
        button_container.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 10px;
                border: 1px solid #E2E8F0;
            }
            QWidget:hover {
                border: 2px solid #2C5282;
                background-color: #F7FAFC;
            }
        """)
        
        button_layout = QVBoxLayout(button_container)
        button_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        button_layout.setSpacing(10)
        button_layout.setContentsMargins(10, 10, 10, 10)
        
        # Bouton avec image
        button = QPushButton()
        button.setFixedSize(100, 100)  # Taille adaptée aux images 350x350
        button.setStyleSheet("""
            QPushButton {
                border: 2px solid #CBD5E0;
                border-radius: 10px;
                background-color: white;
            }
            QPushButton:hover {
                border-color: #2C5282;
                background-color: #EBF4FF;
            }
            QPushButton:pressed {
                background-color: #E6FFFA;
            }
        """)
        
        # Ajouter l'icône si disponible
        if icon_path:
            icon = QIcon(icon_path)
            button.setIcon(icon)
            button.setIconSize(QSize(90, 90))  # Taille d'icône légèrement plus petite que le bouton
        else:
            # Fallback si pas d'image - utiliser la première lettre du texte
            button.setText(text[0])
            button.setStyleSheet(button.styleSheet() + """
                QPushButton {
                    font-size: 48px;
                    font-weight: bold;
                    color: #2C5282;
                }
            """)
        
        # Label pour le texte
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("""
            QLabel {
                font-size: 14px;
                color: #4A5568;
                font-weight: 500;
                border: transparent;
            }
        """)
        label.setWordWrap(True)
        label.setMaximumWidth(100)  # Limiter la largeur pour forcer le retour à la ligne
        
        # Connecter le callback si fourni
        if callback:
            button.clicked.connect(callback)
        
        button_layout.addWidget(button)
        button_layout.addWidget(label)
        
        self.content_layout.addWidget(button_container)
        
        # Mettre à jour l'animation après l'ajout du contenu
        self.update_animation()

    def update_animation(self):
        """Met à jour l'animation en fonction du contenu"""
        # Calculer la hauteur nécessaire en fonction du contenu
        content_height = self.content_widget.sizeHint().height()
        
        # Configurer l'animation de hauteur
        self.height_animation.setDuration(self.animation_duration)
        self.height_animation.setStartValue(0)
        self.height_animation.setEndValue(content_height)
        
        # Si le spoiler est déjà ouvert, ajuster la hauteur immédiatement
        if self.toggle_button.isChecked():
            self.content_widget.setMaximumHeight(content_height)

    def clear_content(self):
        """Vide le contenu du spoiler"""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.update_animation()
