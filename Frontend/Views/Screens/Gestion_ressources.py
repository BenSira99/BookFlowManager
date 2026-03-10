# Gestion_ressources.py
"""Gestion des ressources de la bibliothèque"""

import sys
import os
import sqlite3
from datetime import datetime
from io import BytesIO
from pathlib import Path
# Ajouter le chemin racine pour les imports (nécessaire pour exécution standalone)
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtPrintSupport import *

try:
    from PySide6.QtPdf import *
except Exception:
    QPdfDocument = None

# External libraries
import qrcode
from PIL import Image
import cv2
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader

# Logger
from Backend.Utils.logger import logger, setup_file_logging

# Local imports avec vérification
try:
    from Frontend.Books.RessourceDialog import RessourceDialog, QRCodeDialog, CameraDialog
    from Frontend.Books.Autres import SelectedQRCodeGenerator, ResourceDetailsDialog
    from Frontend.Books.CatalogueQRDialog import CatalogueQRDialog
    logger.info("Gestion_ressources.py: Tous les dialogues importés avec succès")
except ImportError as e:
    logger.error(f"Gestion_ressources.py: Erreur d'importation des dialogues: {e}")
    raise


from Backend.Utils.paths import get_database_path

# Utilisez cette fonction pour obtenir le chemin de la base de données
DB_PATH = get_database_path()

class GestionRessources(QWidget):
    def __init__(self, user=""):
        super().__init__()
        self.user = user
        self.setObjectName("gestion_ressources")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 20, 20, 20)
        self.layout.setSpacing(10)

        # Titre
        title = QLabel("Gestion des ressources")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1A365D;")
        self.layout.addWidget(title)

        # Boutons d'action
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(5)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.topbar = QFrame()
        self.container = QHBoxLayout(self.topbar)
        self.topbar.setStyleSheet("""
            QPushButton {
                background-color: #2C5282;
                color: white;
                border: none;
                border-radius: 5px;
                font-family: 'Roboto';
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
            
        """)
        self.add_btn = QPushButton("Ajouter une ressource")
        self.add_btn.setMaximumWidth(250)
        self.weed_btn = QPushButton("Désherber")
        self.weed_btn.setMaximumWidth(250)
        self.refresh_btn = QPushButton("Rafraichir")
        self.refresh_btn.setMaximumWidth(250)
        self.qr_btn = QPushButton("Tirer les codes QR")
        self.qr_btn.setMaximumWidth(250)
        self.catalogue_btn = QPushButton("Exporter le catalogue")
        self.catalogue_btn.setMaximumWidth(250)
        
        self.container.addWidget(self.add_btn)
        self.container.addWidget(self.weed_btn)
        self.container.addWidget(self.refresh_btn)
        self.container.addWidget(self.qr_btn)
        self.container.addWidget(self.catalogue_btn)
        
        btn_layout.addWidget(self.topbar)
        self.layout.addLayout(btn_layout)

        # Configuration du tableau des ressources
        self.table = QTableWidget()
        self.table.setStyleSheet("""
            QTableWidget {
                border: 2px solid #1A365D;
                border-radius: 10px;
                background-color: white;
                gridline-color: #CBD5E0;
                alternate-background-color: #EBF4FF;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #E2E8F0;
            }
            QTableWidget::item:selected {
                background-color: #1A365D;
                color: white;
            }
            QHeaderView::section {
                background-color: #1A365D;
                color: white;
                padding: 8px;
                border: none;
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
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "N°", "Titre", "Auteur", "Type", "Genre", "Etat", "Localisation",
            "Date d'acquisition", "Statut", "QR code"
        ])

        # Rendre le tableau non modifiable mais sélectionnable
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)

        # Mode redimensionnement interactif comme Excel
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.layout.addWidget(self.table, 1)

        # Connecter le double-clic
        self.table.doubleClicked.connect(self.show_resource_details)

        self.load_table()

        # Connexions
        self.add_btn.clicked.connect(self.open_add_dialog)
        self.weed_btn.clicked.connect(self.weed_resource)
        self.refresh_btn.clicked.connect(self.load_table)
        self.qr_btn.clicked.connect(self.on_tirer_codes_qr)
        self.catalogue_btn.clicked.connect(self.on_exporter_catalogue)

    def load_table(self):
        """Charge les données depuis la base de données"""
        try:
            # Récupérer les données depuis la base
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Debug: d'abord compter toutes les ressources
            cursor.execute("SELECT COUNT(*) FROM ressources")
            total_count = cursor.fetchone()[0]
            logger.info(f"Total ressources dans la base: {total_count}")
            
            # Requête simplifiée sans conditions restrictives
            cursor.execute("""
                SELECT id_ressource, titre, auteur, type_ressource, genre, 
                    etat_physique, localisation, date_enregistrement, 
                    statut_general, qr_code
                FROM ressources
                WHERE (desherbage IS NULL OR desherbage = '' ) AND date_mise_en_circulation <= Date('now')
                ORDER BY date_enregistrement DESC, titre ASC
            """)
            
            resources = cursor.fetchall()
            conn.close()
            
            logger.info(f"Ressources récupérées pour affichage: {len(resources)}")
            
            self.table.setRowCount(len(resources))
            
            for row, res in enumerate(resources):
                # Stocker l'ID dans la première colonne
                id_item = QTableWidgetItem(str(res[0]) if res[0] else "")
                id_item.setData(Qt.ItemDataRole.UserRole, res[0])
                
                self.table.setItem(row, 0, id_item)
                self.table.setItem(row, 1, QTableWidgetItem(str(res[1]) if res[1] else ""))  # Titre
                self.table.setItem(row, 2, QTableWidgetItem(str(res[2]) if res[2] else ""))  # Auteur
                self.table.setItem(row, 3, QTableWidgetItem(str(res[3]) if res[3] else ""))  # Type
                self.table.setItem(row, 4, QTableWidgetItem(str(res[4]) if res[4] else ""))  # Genre
                self.table.setItem(row, 5, QTableWidgetItem(str(res[5]) if res[5] else ""))  # Etat
                self.table.setItem(row, 6, QTableWidgetItem(str(res[6]) if res[6] else ""))  # Localisation
                self.table.setItem(row, 7, QTableWidgetItem(str(res[7]) if res[7] else ""))  # Date acquisition
                self.table.setItem(row, 8, QTableWidgetItem(str(res[8]) if res[8] else ""))  # Statut
                self.table.setItem(row, 9, QTableWidgetItem(str(res[9]) if res[9] else ""))  # QR code
            
            logger.info(f"Table mise à jour avec {self.table.rowCount()} lignes")
                
        except Exception as e:
            logger.error(f"Erreur lors du chargement des ressources: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    def show_resource_details(self, index):
        """Affiche les détails de la ressource lors du double-clic"""
        row = index.row()
        resource_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        
        # Récupérer les données complètes depuis la base
        resource_data = self.get_resource_by_id(resource_id)
        if resource_data:
            dialog = ResourceDetailsDialog(resource_data, self)
            dialog.exec()
            self.load_table()

    def get_resource_by_id(self, resource_id):
        """Récupère les données complètes d'une ressource par son ID"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM ressources WHERE id_ressource = ?", (resource_id,))
            resource = cursor.fetchone()
            conn.close()
            
            if resource:
                columns = [desc[0] for desc in cursor.description]
                return dict(zip(columns, resource))
            return None
            
        except Exception as e:
            logger.error(f"Erreur récupération ressource: {e}")
            return None

    def open_add_dialog(self):
        dialog = RessourceDialog(self, user=self.user)
        dialog.exec()

    def weed_resource(self):
        """
        Dialog pour supprimer (désherber) un certain nombre d'exemplaires d'une ressource.
        """
        # Récupérer toutes les lignes sélectionnées
        selected_rows = self.table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "Sélection", "Sélectionnez au moins une ressource à désherber.")
            return

        # Récupérer les données de toutes les lignes sélectionnées
        selected_resources = []
        for model_index in selected_rows:
            row = model_index.row()
            try:
                # Récupération des données depuis la table
                id_item = self.table.item(row, 0)      # Colonne "N°" - ID
                titre_item = self.table.item(row, 1)   # Colonne "Titre"
                auteur_item = self.table.item(row, 2)  # Colonne "Auteur"
                type_item = self.table.item(row, 3)    # Colonne "Type"
                
                # Check d'intégrité
                if id_item and titre_item:
                    resource_id = id_item.data(Qt.ItemDataRole.UserRole)
                    # Fallback si UserRole est vide mais que le texte est un ID
                    if not resource_id and id_item.text().isdigit():
                        resource_id = int(id_item.text())
                        
                    titre = titre_item.text()
                    auteur = auteur_item.text() if auteur_item else ""
                    type_ressource = type_item.text() if type_item else ""
                    
                    if resource_id:
                        selected_resources.append({
                            "id": resource_id, 
                            "titre": titre,
                            "auteur": auteur,
                            "type": type_ressource
                        })
            except Exception as e:
                logger.error(f"Erreur lors de la récupération de la ligne {row}: {e}")
                continue

        if not selected_resources:
            QMessageBox.warning(self, "Erreur", "Impossible de récupérer les données des ressources sélectionnées.")
            return

        # Connexion DB
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
        except Exception as e:
            QMessageBox.critical(self, "Erreur BDD", f"Impossible d'ouvrir la base de données : {e}")
            return

        # Créer le dialogue simplifié
        dlg = QDialog(self)
        dlg.setWindowTitle("Désherbage - Action groupée")
        dlg.setFixedSize(600, 400)
        dlg_layout = QVBoxLayout(dlg)

        # Informations sur les ressources sélectionnées
        info_lbl = QLabel(f"<b>{len(selected_resources)} ressource(s) sélectionnée(s) :</b>")
        dlg_layout.addWidget(info_lbl)

        # Liste des ressources sélectionnées dans un tableau
        list_widget = QListWidget()
        for resource in selected_resources:
            item_text = f"{resource['titre']}"
            if resource['auteur']:
                item_text += f" - {resource['auteur']}"
            if resource['type']:
                item_text += f" ({resource['type']})"
            item_text += f" [ID: {resource['id']}]"
            
            item = QListWidgetItem(item_text)
            list_widget.addItem(item)
        
        list_widget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        dlg_layout.addWidget(list_widget)

        # Radio buttons pour le choix de l'action
        dlg_layout.addWidget(QLabel("<b>Action à effectuer :</b>"))
        
        action_group = QButtonGroup(dlg)
        radio_desherber = QRadioButton("Marquer comme désherbé (conserver dans la base)")
        radio_supprimer = QRadioButton("Supprimer définitivement")
        
        radio_desherber.setChecked(True)  # Action par défaut
        
        dlg_layout.addWidget(radio_desherber)
        dlg_layout.addWidget(radio_supprimer)

        action_group.addButton(radio_desherber)
        action_group.addButton(radio_supprimer)

        # Boutons de validation
        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("Valider l'action")
        cancel_btn = QPushButton("Annuler")
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        dlg_layout.addLayout(btn_layout)

        def on_ok():
            is_delete = radio_supprimer.isChecked()
            
            try:
                success_count = 0
                error_messages = []
                
                for resource in selected_resources:
                    res_id = resource['id']
                    
                    try:
                        if is_delete:
                            # SUPPRESSION DÉFINITIVE
                            delete_sql = "DELETE FROM ressources WHERE id_ressource = ?"
                            cursor.execute(delete_sql, (res_id,))
                        else:
                            # MARQUAGE COMME DÉSHERBÉ
                            # On met aussi à jour statut_general pour être cohérent
                            update_sql = """
                                UPDATE ressources 
                                SET desherbage = 'Oui', statut_general = 'hors usage'
                                WHERE id_ressource = ?
                            """
                            cursor.execute(update_sql, (res_id,))
                        
                        success_count += 1
                        
                    except Exception as e:
                        error_messages.append(f"Ressource ID {res_id}: {str(e)}")
                        continue

                conn.commit()
                dlg.accept()
                
                # Message de résultat
                action = "supprimée(s)" if is_delete else "marquée(s) comme désherbée(s)"
                message = f"{success_count} ressource(s) {action} avec succès."
                logger.info(f"Ressources: {success_count} {action}")
                
                if error_messages:
                    message += f"\n\nErreurs sur {len(error_messages)} ressource(s) :\n"
                    message += "\n".join(error_messages[:5])  # Afficher seulement les 5 premières erreurs
                    if len(error_messages) > 5:
                        message += f"\n... et {len(error_messages) - 5} autre(s) erreur(s)"
                
                QMessageBox.information(self, "Résultat", message)
                
                # Recharger les données
                if hasattr(self, 'load_table'):
                    self.load_table()
                    
            except Exception as e:
                conn.rollback()
                logger.error(f"Erreur opération ressources: {e}")
                QMessageBox.critical(dlg, "Erreur", f"Erreur lors de l'opération : {e}")

        # Connexion des boutons
        cancel_btn.clicked.connect(dlg.reject)
        ok_btn.clicked.connect(on_ok)
        
        dlg.exec()
        conn.close()

    def on_tirer_codes_qr(self):
        selected_items = self.table.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "Info", "Veuillez sélectionner au moins un livre.")
            return

        rows = sorted({item.row() for item in selected_items})
        qr_data_list = []
        for row in rows:
            # essaye d'extraire l'id dans la colonne 0 si elle existe
            id_item = self.table.item(row, 0)
            try:
                rid = int(id_item.text()) if id_item and id_item.text().isdigit() else None
            except Exception:
                rid = None

            code_item = self.table.item(row, 9)   # "QR code"
            loc_item  = self.table.item(row, 6)   # "Localisation"
            etat_item = self.table.item(row, 5)   # "Etat"
            titre_item = self.table.item(row, 1)  # "Titre"

            code = code_item.text() if code_item else ""
            loc = loc_item.text() if loc_item else ""
            etat = etat_item.text() if etat_item else ""
            titre = titre_item.text() if titre_item else "Sans titre"

            # on fournit (code, localisation, etat, rid, titre)
            qr_data_list.append((code, loc, etat, rid, titre))

        dlg = SelectedQRCodeGenerator(self, "Codes QR sélectionnés", qr_data_list, self.user)
        dlg.exec()

    def on_exporter_catalogue(self):
        """Ouvre le dialogue pour exporter le catalogue sous forme de QR codes"""
        dialog = CatalogueQRDialog(self)
        dialog.exec()
