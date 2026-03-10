# Autres.py
"""Composants supplémentaires pour la gestion des ressources"""

import sys
import os
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

# Ajouter le chemin racine pour les imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# PySide6 imports spécifiques
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGridLayout,
    QLabel, QPushButton, QScrollArea, QWidget, QFrame,
    QGroupBox, QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

# External libraries
import qrcode
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm

# Logger
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path, get_images_path


DB_PATH = get_database_path()


class ResourceDetailsDialog(QDialog):
    """Dialogue pour afficher les détails d'une ressource - Design moderne"""
    
    def __init__(self, resource_data: dict, parent=None):
        super().__init__(parent)
        self.resource_data = resource_data
        self.setWindowTitle(f"Détails de {resource_data.get('titre', 'Ressource')}")
        self.setMinimumSize(950, 750)
        self.setStyleSheet("""
            QDialog { 
                background-color: #F7FAFC; 
            }
            QGroupBox {
                font-weight: bold;
                font-size: 13px;
                color: #2C5282;
                border: 2px solid #E2E8F0;
                border-radius: 12px;
                margin-top: 15px;
                padding-top: 15px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 10px;
                background-color: white;
            }
            QLabel { 
                font-size: 13px; 
                color: #2D3748;
            }
            QPushButton {
                border-radius: 8px;
                font-weight: bold;
                min-height: 40px;
                font-size: 13px;
            }
        """)
        logger.debug(f"Affichage détails ressource: {resource_data.get('titre', 'N/A')}")
        self.init_ui()
    
    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # === En-tête fixe ===
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2C5282, stop:1 #1A365D);
                border-bottom: 3px solid #1A365D;
            }
        """)
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(25, 20, 25, 20)
        
        titre = QLabel(f"📚 {self.resource_data.get('titre', 'Ressource')}")
        titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titre.setStyleSheet("font-size: 22px; font-weight: bold; color: white; letter-spacing: 1px;")
        header_layout.addWidget(titre)
        
        auteur = QLabel(f"Par {self.resource_data.get('auteur', 'Auteur inconnu')}")
        auteur.setAlignment(Qt.AlignmentFlag.AlignCenter)
        auteur.setStyleSheet("font-size: 14px; color: #BEE3F8; font-style: italic;")
        header_layout.addWidget(auteur)
        
        main_layout.addWidget(header_frame)
        
        # === Zone de défilement ===
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #F7FAFC;
            }
            QScrollBar:vertical {
                width: 10px;
                background: #F7FAFC;
            }
            QScrollBar::handle:vertical {
                background: #CBD5E0;
                border-radius: 5px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #A0AEC0;
            }
        """)
        
        scroll_content = QWidget()
        scroll_content.setObjectName("scroll_content")
        scroll_content.setStyleSheet("#scroll_content { background-color: #F7FAFC; }")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(25, 25, 25, 25)
        scroll_layout.setSpacing(20)
        
        # === Section image et informations de base ===
        top_layout = QHBoxLayout()
        top_layout.setSpacing(20)
        
        # Image de couverture
        image_group = QGroupBox("🖼️ Couverture")
        image_layout = QVBoxLayout(image_group)
        image_layout.setContentsMargins(15, 25, 15, 15)
        image_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        image_frame = QFrame()
        image_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 3px solid #2C5282;
                border-radius: 12px;
                padding: 8px;
            }
        """)
        image_frame.setFixedSize(280, 380)
        image_frame_layout = QVBoxLayout(image_frame)
        image_frame_layout.setContentsMargins(5, 5, 5, 5)
        
        image_label = QLabel()
        image_label.setFixedSize(260, 360)
        image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        cover_path = self.resource_data.get('url_cover', '')
        if not cover_path:
            title = self.resource_data.get('titre', '')
            cover_path = self.find_cover_by_title(title) if title else None

        if cover_path and os.path.exists(cover_path):
            pixmap = QPixmap(cover_path)
            if not pixmap.isNull():
                image_label.setPixmap(pixmap.scaled(
                    260, 360, 
                    Qt.AspectRatioMode.KeepAspectRatio, 
                    Qt.TransformationMode.SmoothTransformation
                ))
                image_label.setToolTip(os.path.basename(cover_path))
            else:
                self._set_no_image_label(image_label, "Format non supporté")
        else:
            self._set_no_image_label(image_label, "📷 Image non disponible")

        image_frame_layout.addWidget(image_label)
        image_layout.addWidget(image_frame, alignment=Qt.AlignmentFlag.AlignCenter)
        top_layout.addWidget(image_group)

        # Informations de base
        info_group = QGroupBox("📋 Informations générales")
        info_layout = QGridLayout(info_group)
        info_layout.setContentsMargins(20, 30, 20, 20)
        info_layout.setSpacing(12)
        info_layout.setColumnStretch(1, 1)
        
        base_info = [
            ("Titre", self.resource_data.get('titre', 'N/A')),
            ("Auteur", self.resource_data.get('auteur', 'N/A')),
            ("Type", self.resource_data.get('type_ressource', 'N/A')),
            ("Genre", self.resource_data.get('genre', 'N/A')),
            ("Public cible", self.resource_data.get('public_cible', 'N/A')),
            ("État physique", self.resource_data.get('etat_physique', 'N/A')),
            ("Localisation", self.resource_data.get('localisation', 'N/A')),
            ("Statut", self.resource_data.get('statut_general', 'N/A')),
            ("Prix", f"{self.resource_data.get('prix', 0)} F" if self.resource_data.get('prix') else "N/A")
        ]
        
        for row, (label, value) in enumerate(base_info):
            label_widget = QLabel(f"<b>{label}:</b>")
            label_widget.setStyleSheet("font-size: 13px;")
            
            value_widget = QLabel(str(value))
            value_widget.setStyleSheet("font-size: 13px; color: #4A5568; background-color: #EDF2F7; padding: 8px; border-radius: 5px;")
            value_widget.setWordWrap(True)
            
            info_layout.addWidget(label_widget, row, 0)
            info_layout.addWidget(value_widget, row, 1)
        
        top_layout.addWidget(info_group, 1)
        scroll_layout.addLayout(top_layout)
        
        # === Informations complémentaires ===
        details_group = QGroupBox("📅 Informations complémentaires")
        details_layout = QGridLayout(details_group)
        details_layout.setContentsMargins(20, 30, 20, 20)
        details_layout.setSpacing(12)
        details_layout.setColumnStretch(1, 1)
        details_layout.setColumnStretch(3, 1)
        
        details_info = [
            ("Date d'enregistrement", self.resource_data.get('date_enregistrement', 'N/A')),
            ("Date mise en circulation", self.resource_data.get('date_mise_en_circulation', 'N/A')),
            ("Code QR", self.resource_data.get('qr_code', 'N/A')),
            ("Désherbage", self.resource_data.get('desherbage', 'Non')),
            ("Traité par", self.resource_data.get('traitee_par', 'N/A'))
        ]
        
        for i, (label, value) in enumerate(details_info):
            row = i // 2
            col = (i % 2) * 2
            
            label_widget = QLabel(f"<b>{label}:</b>")
            value_widget = QLabel(str(value))
            value_widget.setStyleSheet("background-color: #EDF2F7; padding: 8px; border-radius: 5px;")
            
            details_layout.addWidget(label_widget, row, col)
            details_layout.addWidget(value_widget, row, col + 1)
        
        scroll_layout.addWidget(details_group)
        
        # === Description ===
        desc_group = QGroupBox("📝 Description")
        desc_layout = QVBoxLayout(desc_group)
        desc_layout.setContentsMargins(20, 30, 20, 20)
        
        desc_label = QLabel(self.resource_data.get('description', 'Aucune description disponible'))
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet("""
            background-color: #EDF2F7; 
            padding: 15px; 
            border-radius: 8px;
            font-size: 13px;
            line-height: 1.5;
        """)
        desc_layout.addWidget(desc_label)
        
        scroll_layout.addWidget(desc_group)
        scroll_layout.addStretch()
        
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area, 1)
        
        # === Footer ===
        footer_frame = QFrame()
        footer_frame.setStyleSheet("background-color: white; border-top: 2px solid #E2E8F0;")
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(25, 15, 25, 15)
        
        close_btn = QPushButton("✕ Fermer")
        close_btn.setFixedWidth(150)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C5282;
                color: white;
            }
            QPushButton:hover { 
                background-color: #1A365D; 
            }
        """)
        close_btn.clicked.connect(self.accept)
        footer_layout.addStretch()
        footer_layout.addWidget(close_btn)
        
        main_layout.addWidget(footer_frame)

    def _set_no_image_label(self, label: QLabel, text: str):
        """Configure le label pour afficher un message quand l'image n'est pas disponible"""
        label.setText(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("background-color: #EDF2F7; color: #718096; font-size: 14px; font-weight: bold;")

    def find_cover_by_title(self, title: str) -> str | None:
        """Retourne le chemin de l'image correspondant au titre"""
        if not title:
            return None

        clean_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        if not clean_title:
            return None

        search_dir = get_images_path() / "Ressources"
        if not search_dir.exists() or not search_dir.is_dir():
            return None

        for ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            candidate = search_dir / f"{clean_title}{ext}"
            if candidate.exists() and candidate.is_file():
                return str(candidate)

        target_stem = clean_title.lower()
        for f in search_dir.iterdir():
            if f.is_file() and f.stem.lower() == target_stem:
                return str(f)

        return None


class SelectedQRCodeGenerator(QDialog):
    """Génère des images QR + PDF pour une liste d'éléments - Design moderne"""
    
    def __init__(self, parent, titre: str, items_list: list, user: str = ""):
        super().__init__(parent)
        self.titre = titre or "Codes QR"
        self.user = user
        self.qr_images = []
        self.generated_pdf_path = None
        
        self.items = self._normalize_items(items_list)
        
        logger.info(f"Générateur QR initialisé pour {len(self.items)} éléments")
        
        self.setup_ui()
        self.generate_qr_images()

    def _normalize_items(self, items_list: list) -> list:
        """Normalise la liste d'items en tuples de 5 éléments (code, loc, etat, rid, titre)"""
        normalized = []
        for item in items_list:
            # item = (code, loc, etat, rid, titre)
            code = str(item[0])
            loc = str(item[1]) if len(item) > 1 else ""
            etat = str(item[2]) if len(item) > 2 else ""
            
            rid = None
            if len(item) > 3 and item[3] not in (None, ""):
                try:
                    rid = int(item[3])
                except ValueError:
                    rid = None
            
            titre = str(item[4]) if len(item) > 4 else "Sans titre"
            
            normalized.append((code, loc, etat, rid, titre))
        return normalized

    def setup_ui(self):
        self.setWindowTitle("Générateur Codes QR - Sélection")
        self.setMinimumSize(650, 500)
        self.setStyleSheet("""
            QDialog { 
                background-color: #F7FAFC; 
            }
            QPushButton {
                border-radius: 8px;
                font-weight: bold;
                min-height: 42px;
                font-size: 13px;
            }
        """)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # === En-tête ===
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #805AD5, stop:1 #553C9A);
                border-bottom: 3px solid #44337A;
            }
        """)
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(25, 20, 25, 20)
        
        titre_label = QLabel("🔲 Générateur de Codes QR")
        titre_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titre_label.setStyleSheet("font-size: 20px; font-weight: bold; color: white;")
        header_layout.addWidget(titre_label)
        
        main_layout.addWidget(header_frame)
        
        # === Contenu ===
        content_widget = QWidget()
        content_widget.setStyleSheet("background-color: #F7FAFC;")
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(25, 25, 25, 25)
        content_layout.setSpacing(20)
        
        # Info card
        info_card = QFrame()
        info_card.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 2px solid #E2E8F0;
                border-radius: 12px;
                padding: 15px;
            }
        """)
        info_card_layout = QVBoxLayout(info_card)
        info_card_layout.setSpacing(10)
        
        self.info_label = QLabel(f"📊 {len(self.items)} codes QR prêts à générer")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.info_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #2D3748;")
        info_card_layout.addWidget(self.info_label)
        
        self.preview_label = QLabel("Aperçu du premier QR code")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet("font-size: 12px; color: #718096;")
        info_card_layout.addWidget(self.preview_label)
        
        # Conteneur pour l'aperçu QR
        self.preview_container = QFrame()
        self.preview_container.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 2px solid #805AD5;
                border-radius: 10px;
            }
        """)
        self.preview_container.setFixedSize(350, 350)
        preview_container_layout = QVBoxLayout(self.preview_container)
        preview_container_layout.setContentsMargins(10, 10, 10, 10)
        
        self.qr_preview = QLabel()
        self.qr_preview.setFixedSize(300, 300)
        self.qr_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_preview.setStyleSheet("font-size: 14px; color: #718096;")
        self.qr_preview.setText("⏳ Génération...")
        preview_container_layout.addWidget(self.qr_preview, alignment=Qt.AlignmentFlag.AlignCenter)
        
        info_card_layout.addWidget(self.preview_container, alignment=Qt.AlignmentFlag.AlignCenter)
        
        content_layout.addWidget(info_card)
        content_layout.addStretch()
        
        main_layout.addWidget(content_widget, 1)
        
        # === Footer avec boutons ===
        footer_frame = QFrame()
        footer_frame.setStyleSheet("background-color: white; border-top: 2px solid #E2E8F0;")
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(25, 15, 25, 15)
        footer_layout.setSpacing(15)
        
        self.save_btn = QPushButton("📄 Générer PDF")
        self.save_btn.setStyleSheet("""
            QPushButton {
                background-color: #805AD5;
                color: white;
            }
            QPushButton:hover {
                background-color: #6B46C1;
            }
        """)
        self.save_btn.clicked.connect(self.generate_pdf)
        footer_layout.addWidget(self.save_btn)
        
        self.open_btn = QPushButton("📂 Ouvrir PDF")
        self.open_btn.setEnabled(False)
        self.open_btn.setStyleSheet("""
            QPushButton {
                background-color: #38A169;
                color: white;
            }
            QPushButton:hover {
                background-color: #2F855A;
            }
            QPushButton:disabled {
                background-color: #CBD5E0;
                color: #718096;
            }
        """)
        self.open_btn.clicked.connect(self.open_generated_pdf)
        footer_layout.addWidget(self.open_btn)
        
        footer_layout.addStretch()
        
        cancel_btn = QPushButton("✕ Fermer")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #718096;
                color: white;
            }
            QPushButton:hover {
                background-color: #4A5568;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        footer_layout.addWidget(cancel_btn)
        
        main_layout.addWidget(footer_frame)

    def generate_qr_images(self):
        """Crée des images QR temporaires"""
        self.qr_images = []
        for (code, loc, etat, rid, titre) in self.items:
            try:
                qr = qrcode.QRCode(
                    version=2,
                    error_correction=qrcode.constants.ERROR_CORRECT_M,
                    box_size=15,
                    border=4,
                )
                qr.add_data(code)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")

                tmpf = tempfile.NamedTemporaryFile(prefix="qr_", suffix=".png", delete=False)
                tmpf.close()
                img.save(tmpf.name)
                # Store (path, loc, etat, rid, code, titre)
                self.qr_images.append((tmpf.name, loc or "", etat or "", rid, str(code), titre))
            except Exception as e:
                logger.error(f"Erreur génération QR pour {code}: {e}")

        # Aperçu du premier QR
        if self.qr_images:
            pixmap = QPixmap(self.qr_images[0][0])
            self.qr_preview.setPixmap(pixmap.scaled(300, 300, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.preview_label.setText(f"✅ {len(self.qr_images)} codes QR générés avec succès")
            self.preview_label.setStyleSheet("font-size: 12px; color: #38A169; font-weight: bold;")

    def find_id_by_qr(self, qr_code: str) -> int | None:
        """Cherche id_ressource correspondant au code QR dans la DB"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT id_ressource FROM ressources WHERE qr_code = ? LIMIT 1", (qr_code,))
            row = cursor.fetchone()
            conn.close()
            return int(row[0]) if row and row[0] is not None else None
        except Exception as e:
            logger.error(f"Erreur recherche QR en DB: {e}")
            return None

    def generate_pdf(self):
        """Génère le PDF avec tous les codes QR groupés par localisation/état"""
        if not self.qr_images:
            QMessageBox.warning(self, "Attention", "Aucun code QR à générer.")
            return

        filename = f"{self.titre}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath, _ = QFileDialog.getSaveFileName(self, "Enregistrer le PDF", filename, "PDF Files (*.pdf)")
        if not filepath:
            return

        try:
            c = canvas.Canvas(filepath, pagesize=A4)
            width, height = A4
            margin = 1.0 * cm
            qr_size = 3.6 * cm  # Légèrement plus petit pour laisser place au titre

            spacing_x = 0.5 * cm
            spacing_y = 1.5 * cm  # Espace vertical augmenté pour le titre
            text_height = 0.5 * cm
            header_height = 1.5 * cm

            usable_width = width - 2 * margin
            num_per_line = max(1, int(usable_width // (qr_size + spacing_x)))

            current_y = height - margin
            page_num = 1

            # Titre global
            c.setFont("Helvetica-Bold", 16)
            c.drawCentredString(width / 2, current_y, f"{self.titre}")
            current_y -= header_height

            # Groupement des données : (Localisation, Etat) -> liste de (img, rid, code, titre)
            grouped = {}
            for (img, loc, etat, rid_from_table, code, titre) in self.qr_images:
                key = (loc or "Indéterminé", etat or "Indéterminé")
                grouped.setdefault(key, []).append((img, rid_from_table, code, titre))

            # Trier les clés de groupe (Localisation, Etat)
            sorted_keys = sorted(grouped.keys())

            first_group = True

            for key in sorted_keys:
                loc, etat = key
                entries = grouped[key]
                
                # Trier les entrées par Titre
                entries.sort(key=lambda x: x[3]) # trier par titre (index 3 dans le tuple stocké dans grouped)

                # Saut de page pour chaque nouveau groupe (sauf le tout premier si on est en haut de page)
                if not first_group:
                    c.showPage()
                    page_num += 1
                    current_y = height - margin
                    c.setFont("Helvetica-Bold", 16)
                    c.drawCentredString(width / 2, current_y, f"{self.titre} (Page {page_num})")
                    current_y -= header_height
                
                first_group = False

                # En-tête du groupe
                c.setFillColorRGB(0.2, 0.4, 0.6) # Bleu un peu esthétique
                c.setFont("Helvetica-Bold", 14)
                group_title = f"📍 Localisation : {loc}  |  🏷️ État : {etat}"
                c.drawString(margin, current_y, group_title)
                c.line(margin, current_y - 5, width - margin, current_y - 5) # Ligne sous le titre
                c.setFillColorRGB(0, 0, 0) # Retour au noir
                
                current_y -= (header_height * 0.8)

                # Dessiner les QR codes du groupe
                for i, (img_path, rid_from_table, code, titre) in enumerate(entries):
                    # Gestion du saut de ligne / page
                    if i % num_per_line == 0 and i != 0:
                        current_y -= (qr_size + spacing_y)
                        
                        # Vérifier si on a assez de place pour la prochaine ligne
                        if current_y < margin + qr_size + spacing_y:
                            c.showPage()
                            page_num += 1
                            current_y = height - margin
                            # Répéter le titre du groupe sur la nouvelle page ? Optionnel mais sympa
                            c.setFont("Helvetica-Bold", 11)
                            c.setFillColorRGB(0.5, 0.5, 0.5)
                            c.drawString(margin, current_y, f"(Suite) {group_title}")
                            c.setFillColorRGB(0, 0, 0)
                            current_y -= header_height

                    col = i % num_per_line
                    x = margin + col * (qr_size + spacing_x)

                    # Dessin du Titre (au-dessus)
                    c.setFont("Helvetica-Bold", 10)
                    
                    # Truncate title if too long
                    display_title = titre
                    if len(display_title) > 25:
                        display_title = display_title[:22] + "..."
                    
                    c.drawCentredString(x + qr_size / 2, current_y, display_title)

                    # Dessin de l'Image QR
                    c.drawImage(img_path, x, current_y - text_height - qr_size, width=qr_size, height=qr_size)

                    # Dessin de l'ID / Label (en dessous)
                    resolved_id = self.find_id_by_qr(code) if code else None
                    if resolved_id is not None:
                        label_text = f"Ressource #{resolved_id}"
                    elif rid_from_table is not None:
                        label_text = f"Ressource #{rid_from_table}"
                    else:
                        label_text = "Ressource ?"

                    c.setFont("Helvetica", 8)
                    c.drawCentredString(x + qr_size / 2, current_y - text_height - qr_size - 10, label_text)

                # Espace après le bloc de QR codes avant eventuellement un autre (ici on a showPage donc pas strict nécessaire)
                current_y -= (qr_size + spacing_y)

            c.save()
            self.generated_pdf_path = filepath
            self.open_btn.setEnabled(True)
            logger.info(f"PDF généré: {filepath}")
            QMessageBox.information(self, "Succès", f"✅ PDF généré avec succès!\n\n{filepath}")
        except Exception as e:
            logger.error(f"Erreur génération PDF: {e}")
            import traceback
            logger.error(traceback.format_exc())
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération du PDF : {e}")

    def open_generated_pdf(self):
        """Ouvre le PDF généré"""
        if self.generated_pdf_path and os.path.exists(self.generated_pdf_path):
            os.startfile(self.generated_pdf_path)

    def cleanup(self):
        """Supprime les fichiers temporaires"""
        for entry in self.qr_images:
            try:
                if os.path.exists(entry[0]):
                    os.unlink(entry[0])
            except Exception:
                pass

    def accept(self):
        self.cleanup()
        super().accept()

    def reject(self):
        self.cleanup()
        super().reject()
