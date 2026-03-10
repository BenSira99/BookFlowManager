# Authentification_dialog.py
"""Dialogue d'authentification pour l'export de base de données"""

# PySide6 - imports spécifiques
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, 
    QLabel, QLineEdit, QPushButton, 
    QCheckBox, QMessageBox
)
from PySide6.QtCore import Qt

# Logger
from Backend.Utils.logger import logger


class AuthentificationDialog(QDialog):
    """Dialogue pour l'authentification - Version améliorée"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Authentification requise")
        self.setFixedSize(400, 200)
        self.setModal(True)
        logger.debug("AuthentificationDialog initialisé")
        
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout()
        
        # Titre
        title = QLabel("Authentification pour exporter la base de données")
        title.setStyleSheet("font-weight: bold; font-size: 14px; margin: 10px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # Nom d'utilisateur
        username_layout = QHBoxLayout()
        username_layout.addWidget(QLabel("Nom d'utilisateur:"))
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Entrez votre nom d'utilisateur")
        username_layout.addWidget(self.username_input)
        layout.addLayout(username_layout)
        
        # Mot de passe
        password_layout = QHBoxLayout()
        password_layout.addWidget(QLabel("Mot de passe:"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Entrez votre mot de passe")
        self.password_input.returnPressed.connect(self.accept)
        password_layout.addWidget(self.password_input)
        layout.addLayout(password_layout)
        
        # Checkbox pour afficher le mot de passe
        self.show_password_cb = QCheckBox("Afficher le mot de passe")
        self.show_password_cb.toggled.connect(self.toggle_password_visibility)
        layout.addWidget(self.show_password_cb)
        
        # Boutons
        button_layout = QHBoxLayout()
        
        btn_ok = QPushButton("Valider")
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 15px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        btn_ok.clicked.connect(self.accept)
        
        btn_cancel = QPushButton("Annuler")
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 15px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
        """)
        btn_cancel.clicked.connect(self.reject)
        
        button_layout.addWidget(btn_ok)
        button_layout.addWidget(btn_cancel)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def toggle_password_visibility(self, checked: bool):
        """Affiche ou masque le mot de passe"""
        if checked:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Normal)
        else:
            self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
    
    def get_credentials(self) -> tuple[str, str]:
        """Retourne les identifiants saisis (username, password)"""
        return self.username_input.text().strip(), self.password_input.text()
    
    def accept(self):
        """Valide les champs avant d'accepter"""
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        
        if not username:
            QMessageBox.warning(self, "Champ manquant", "Veuillez saisir votre nom d'utilisateur")
            self.username_input.setFocus()
            return
        
        if not password:
            QMessageBox.warning(self, "Champ manquant", "Veuillez saisir votre mot de passe")
            self.password_input.setFocus()
            return
        
        logger.info(f"Tentative d'authentification pour: {username}")
        super().accept()
