import os
from PySide6.QtGui import *
from PySide6.QtCore import *
from PySide6.QtWidgets import *
import PySide6.QtSvg # Force loading of SVG module

class SidebarButton(QPushButton):
    def __init__(self, text, icon_name, parent=None):
        super().__init__(text, parent)
        self.icon_name = icon_name
        self.setCheckable(True)
        self.setIconSize(QSize(24, 24))
        self.setFont(QFont("Roboto", 10, QFont.Weight.Bold))
        
        # Charger l'icône SVG avec méthode robuste (Renderer -> Pixmap)
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        icon_path = os.path.join(base_dir, "Assets", "Svg", icon_name)
        
        if os.path.exists(icon_path):
            # Tentative 1: Chargement standard
            icon = QIcon(icon_path)
            
            # Vérification si le chargement a réussi (QIcon n'est jamais null, mais peut être vide)
            if icon.availableSizes():
                self.setIcon(icon)
            else:
                # Tentative 2: Rendu manuel via QSvgRenderer
                print(f"INFO: Tentative de rendu manuel pour {icon_name}")
                renderer = PySide6.QtSvg.QSvgRenderer(icon_path)
                if renderer.isValid():
                    pixmap = QPixmap(24, 24)
                    pixmap.fill(Qt.GlobalColor.transparent)
                    painter = QPainter(pixmap)
                    renderer.render(painter)
                    painter.end()
                    self.setIcon(QIcon(pixmap))
                else:
                    print(f"ERREUR: SVG invalide ou plugin manquant pour {icon_path}")
                    self.setText(f"[X] {text}") # Marqueur visuel d'erreur
        else:
            print(f"ERREUR: Fichier introuvable: {icon_path}")
            self.setText(f"[?] {text}")
            
    def set_collapsed(self, collapsed):
        """Masque ou affiche le texte selon l'état réduit"""
        if collapsed:
            self.setText("")
            self.setToolTip(self.property("full_text")) # Afficher tooltip quand réduit
        else:
            self.setText(self.property("full_text"))
            self.setToolTip("")

class CollapsibleSidebar(QFrame):
    # Signaux pour la navigation
    page_changed = Signal(str) # Emmet le nom de la page (ex: "dashboard")

    def __init__(self, user_name="Utilisateur", parent=None):
        super().__init__(parent)
        
        # Debug: Vérifier les formats supportés
        formats = [fmt.data().decode() for fmt in QImageReader.supportedImageFormats()]
        if 'svg' not in formats:
            print("ATTENTION: Le format SVG n'est pas listé dans les formats supportés !")

        self.user_name = user_name
        self.collapsed_width = 80  # Largeur réduite (icônes seules)
        self.expanded_width = 250  # Largeur étendue
        self.is_collapsed = True   # État initial : réduit
        
        self.setup_ui()
        self.setup_animation()
        
        # Initialiser en mode réduit
        self.setFixedWidth(self.collapsed_width)
        self.update_buttons_state()

    def setup_ui(self):
        self.setObjectName("sidebar")
        self.setStyleSheet("""
            #sidebar {
                background-color: #1A365D;
                border: none;
            }
            QPushButton {
                color: #E2E8F0;
                border: none;
                text-align: left;
                padding: 12px 20px;
                border-radius: 4px;
                margin: 4px 6px;
            }
            QPushButton:hover {
                background-color: #2C5282;
            }
            QPushButton:checked {
                background-color: #2C5282;
                border-left: 4px solid #38A169;
                border-bottom: 2px solid #38A169;
            }
            QLabel {
                color: #F7FAFC;
            }
        """)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        # 1. En-tête (Logo + Titre)
        self.header_widget = QWidget()
        self.header_layout = QHBoxLayout(self.header_widget)
        self.header_layout.setContentsMargins(20, 20, 20, 20)
        
        # Logo
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        logo_path = os.path.join(base_dir, "Assets", "Images", "Logo", "bookflow_manager.png")
        if os.path.exists(logo_path):
            self.logo = QLabel()
            self.logo.setPixmap(QPixmap(logo_path).scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.logo.setFixedSize(40, 40)
            self.header_layout.addWidget(self.logo)
        
        # Titre (masqué par défaut car sidebar réduite)
        self.app_title = QLabel("BookFlow Manager")
        self.app_title.setStyleSheet("font-family: 'Montserrat'; font-size: 16px; font-weight: bold;")
        self.app_title.setVisible(False) 
        self.header_layout.addWidget(self.app_title)
        
        self.layout.addWidget(self.header_widget)

        # 2. Boutons de navigation
        self.buttons_group = QButtonGroup(self)
        self.buttons_group.setExclusive(True)
        
        self.buttons_data = [
            ("Tableau de bord", "dashboard.svg", "dashboard"),
            ("Ressources", "resources.svg", "resources"),
            ("Utilisateurs", "users.svg", "users"),
            ("Circulation", "circulation.svg", "circulation"),
            ("Catalogue", "catalog.svg", "catalog"),
            ("Rapports", "reports.svg", "reports"),
            ("Administration", "admin.svg", "admin")
        ]
        
        self.buttons = {}
        
        for text, icon, key in self.buttons_data:
            btn = SidebarButton(text, icon, self)
            btn.setProperty("full_text", text) # Stocker le texte complet
            btn.setProperty("page_key", key)
            btn.clicked.connect(lambda checked=False, k=key: self.page_changed.emit(k))
            
            self.layout.addWidget(btn)
            self.buttons_group.addButton(btn)
            self.buttons[key] = btn
            
        # Sélectionner le tableau de bord par défaut
        if "dashboard" in self.buttons:
            self.buttons["dashboard"].setChecked(True)

        self.layout.addStretch()

        # 3. Pied de page (Utilisateur + Déconnexion)
        self.footer_widget = QWidget()
        self.footer_layout = QHBoxLayout(self.footer_widget)
        self.footer_layout.setContentsMargins(20, 20, 20, 20)
        
        # Avatar (initiale)
        self.avatar = QLabel(self.user_name[0].upper() if self.user_name else "U")
        self.avatar.setFixedSize(32, 32)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setStyleSheet("background-color: #2C5282; border-radius: 16px; color: white; font-weight: bold;")
        self.footer_layout.addWidget(self.avatar)
        
        # Infos utilisateur (masquées par défaut)
        self.user_info = QWidget()
        user_info_layout = QVBoxLayout(self.user_info)
        user_info_layout.setContentsMargins(10, 0, 0, 0)
        user_info_layout.setSpacing(0)
        
        name_label = QLabel(self.user_name)
        name_label.setStyleSheet("font-weight: bold;")
        role_label = QLabel("Admin")
        role_label.setStyleSheet("color: #A0AEC0; font-size: 11px;")
        
        user_info_layout.addWidget(name_label)
        user_info_layout.addWidget(role_label)
        
        self.user_info.setVisible(False) 
        self.footer_layout.addWidget(self.user_info)
        self.footer_layout.addStretch()
        
        # Bouton déconnexion
        self.logout_btn = QPushButton()
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        logout_icon_path = os.path.join(base_dir, "Assets", "Svg", "logout.svg")
        
        if os.path.exists(logout_icon_path):
            # Même logique robuste pour logout
            renderer = PySide6.QtSvg.QSvgRenderer(logout_icon_path)
            if renderer.isValid():
                pixmap = QPixmap(24, 24)
                pixmap.fill(Qt.GlobalColor.transparent)
                painter = QPainter(pixmap)
                renderer.render(painter)
                painter.end()
                self.logout_btn.setIcon(QIcon(pixmap))
            else:
                 self.logout_btn.setIcon(QIcon(logout_icon_path)) # Fallback standard
        else:
            print(f"ERREUR: Icône logout introuvable: {logout_icon_path}")
            self.logout_btn.setText("X")
        #self.logout_btn.setFixedSize(32, 32)
        self.logout_btn.setIconSize(QSize(24, 24)) # Fix explicit size for SVG visibility
        self.logout_btn.setStyleSheet("background-color: transparent; border-radius: 16px;")
        self.logout_btn.setVisible(False) # Masqué en mode réduit pour simplifier, ou à adapter
        
        self.footer_layout.addWidget(self.logout_btn)
        
        self.layout.addWidget(self.footer_widget)

    def setup_animation(self):
        self.animation = QPropertyAnimation(self, b"minimumWidth")
        self.animation.setDuration(300) # 300ms
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic) # EaseOut

    def enterEvent(self, event):
        """Survol de la souris : ouvrir le menu"""
        self.expand_sidebar()
        super().enterEvent(event)

    def leaveEvent(self, event):
        """Sortie de la souris : fermer le menu"""
        self.collapse_sidebar()
        super().leaveEvent(event)

    def expand_sidebar(self):
        if self.is_collapsed:
            self.animation.stop()
            self.animation.setStartValue(self.width())
            self.animation.setEndValue(self.expanded_width)
            self.animation.start()
            
            self.is_collapsed = False
            self.update_buttons_state()
            
            # Afficher les textes et infos après un court délai ou immédiatement
            QTimer.singleShot(100, lambda: self.set_content_visible(True))

    def collapse_sidebar(self):
        if not self.is_collapsed:
            self.animation.stop()
            self.animation.setStartValue(self.width())
            self.animation.setEndValue(self.collapsed_width)
            self.animation.start()
            
            self.is_collapsed = True
            self.update_buttons_state()
            self.set_content_visible(False)

    def set_content_visible(self, visible):
        self.app_title.setVisible(visible)
        self.user_info.setVisible(visible)
        self.logout_btn.setVisible(visible)

    def update_buttons_state(self):
        for btn in self.buttons_group.buttons():
            if isinstance(btn, SidebarButton):
                btn.set_collapsed(self.is_collapsed)
