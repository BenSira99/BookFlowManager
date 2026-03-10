# Exports.py
"""Dialogues d'export de données (Excel, PDF, CSV)"""

import sys
import os
import re
import sqlite3
import shutil
import tempfile
import zipfile
import subprocess
import csv
from datetime import datetime
from pathlib import Path

# PySide6 imports spécifiques
from PySide6.QtWidgets import *
from PySide6.QtCore import *

import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()

class ExportExcelDialog(QDialog):
    def __init__(self, db_tables, parent=None, user=""):
        """
        db_tables: dict {table_name: [column1, column2, ...]}
        """
        super().__init__(parent)
        self.user = user
        # Filtrer les tables sensibles
        sensitive_tables = ['bibliothecaires', 'sqlite_sequence']
        # Filtrer les colonnes sensibles
        sensitive_columns = ['mot_de_passe_hash', 'photo_profil', 'qr_code', 'num_cni', 'num_nni', 'email', 'url_cover', 'qr_code', 'chemin_fichier']
        
        self.db_tables = {}
        for k, v in db_tables.items():
            if k not in sensitive_tables:
                self.db_tables[k] = [c for c in v if c not in sensitive_columns]
        self.selected_data = {}         # {table_name: set(columns)}
        self.column_checkboxes = {}     # UI references if besoin
        self.table_frames = {}          # UI frames per table
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Exporter vers Excel")
        self.setMinimumSize(900, 640)

        self.setStyleSheet("""
            QDialog { background-color: #f0f0f0; }
            QGroupBox { font-weight: bold; border: 1px solid #cccccc; border-radius: 5px; margin-top: 1ex; padding-top: 10px; background-color: white; }
            QGroupBox::title { left: 10px; color: #2e7d32; }
            QPushButton { background-color: #2e7d32; color: white; padding: 8px 16px; border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background-color: #1b5e20; }
        """)

        layout = QVBoxLayout(self)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        self.tables_widget = QWidget()
        self.tables_layout = QVBoxLayout(self.tables_widget)
        self.tables_layout.setContentsMargins(8, 8, 8, 8)
        self.tables_layout.setSpacing(6)

        # Build UI per table
        for table_name, columns in self.db_tables.items():
            group = QGroupBox(table_name)
            group_layout = QVBoxLayout(group)

            table_checkbox = QCheckBox("Exporter cette table")
            table_checkbox.toggled.connect(lambda checked, tn=table_name: self.on_table_toggled(tn, checked))
            group_layout.addWidget(table_checkbox)

            columns_frame = QFrame()
            columns_frame.setVisible(False)
            columns_layout = QVBoxLayout(columns_frame)
            columns_layout.setContentsMargins(16, 4, 4, 8)

            self.column_checkboxes[table_name] = {}
            self.selected_data[table_name] = set()

            # create checkboxes for each column (keep exact column names)
            for col in columns:
                cb = QCheckBox(col)
                cb.toggled.connect(lambda checked, tn=table_name, col=col: self.on_column_toggled(tn, col, checked))
                columns_layout.addWidget(cb)
                self.column_checkboxes[table_name][col] = cb

            group_layout.addWidget(columns_frame)
            self.tables_layout.addWidget(group)
            self.table_frames[table_name] = columns_frame

        scroll_area.setWidget(self.tables_widget)
        layout.addWidget(scroll_area)

        # Compression options
        compression_layout = QHBoxLayout()
        compression_layout.addWidget(QLabel("Format d'archive:"))
        self.zip_combo = QComboBox()
        self.zip_combo.addItems(["Aucun", "zip", "7z"])
        compression_layout.addWidget(self.zip_combo)

        compression_layout.addWidget(QLabel("Mot de passe:"))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setEnabled(False)
        compression_layout.addWidget(self.password_edit)

        self.zip_combo.currentTextChanged.connect(self.on_zip_format_changed)
        compression_layout.addStretch()
        layout.addLayout(compression_layout)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_button)

        self.export_button = QPushButton("Exporter")
        self.export_button.clicked.connect(self.start_export)
        btn_layout.addWidget(self.export_button)

        layout.addLayout(btn_layout)

    def on_table_toggled(self, table_name, checked):
        if table_name in self.table_frames:
            self.table_frames[table_name].setVisible(checked)
        # if unchecked -> clear selected columns
        if not checked:
            self.selected_data[table_name].clear()
            for cb in self.column_checkboxes.get(table_name, {}).values():
                cb.setChecked(False)

    def on_column_toggled(self, table_name, column, checked):
        if table_name not in self.selected_data:
            self.selected_data[table_name] = set()
        if checked:
            self.selected_data[table_name].add(column)
        else:
            self.selected_data[table_name].discard(column)

    def on_zip_format_changed(self, format_text):
        self.password_edit.setEnabled(format_text != "Aucun")

    def start_export(self):
        # Validate that at least one table has columns selected
        valid = False
        for t, cols in self.selected_data.items():
            if cols:
                valid = True
                break
        if not valid:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner au moins une table et au moins une colonne.")
            return

        self.export_button.setEnabled(False)
        self.export_button.setText("Export en cours...")

        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

        try:
            tmp_result = self.do_export()
            self.export_button.setEnabled(True)
            self.export_button.setText("Exporter")

            if not tmp_result:
                QMessageBox.critical(self, "Erreur", "Aucun fichier n'a été généré.")
                return

            # Ask where to save the generated file
            zip_format = self.zip_combo.currentText()
            default_name = "export.xlsx" if zip_format == "Aucun" else ("export.7z" if zip_format == "7z" else "export.zip")

            file_path, _ = QFileDialog.getSaveFileName(self, "Enregistrer l'export", default_name,
                                                       "Fichiers 7z (*.7z);;Fichiers ZIP (*.zip);;Fichiers Excel (*.xlsx)")
            if not file_path:
                # user cancelled -> cleanup temp dir and return
                temp_dir = os.path.dirname(tmp_result)
                shutil.rmtree(temp_dir, ignore_errors=True)
                QMessageBox.information(self, "Export annulé", "L'export a été annulé.")
                return

            # copy result (tmp_result may be file or archive path)
            shutil.copy2(tmp_result, file_path)

            # cleanup temp dir
            temp_dir = os.path.dirname(tmp_result)
            shutil.rmtree(temp_dir, ignore_errors=True)

            # Save metadata to DB
            file_type = "XLSX" if zip_format == "Aucun" else (zip_format.upper())
            self.save_file_to_db(file_path, file_type)

            QMessageBox.information(self, "Succès", f"Export réalisé avec succès :\n{file_path}")
            logger.info(f"Export réussi: {file_path}")
            self.accept()

        except Exception as e:
            logger.error(f"Erreur export: {e}")
            QMessageBox.critical(self, "Erreur d'export", f"Erreur lors de l'export : {str(e)}")
            self.export_button.setEnabled(True)
            self.export_button.setText("Exporter")

    def save_file_to_db(self, file_path, file_type):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            file_name = os.path.basename(file_path)
            current_date = QDateTime.currentDateTime().toString("yyyy-MM-dd HH:mm:ss")
            cursor.execute("""
                INSERT INTO fichiers (nom_fichier, chemin_fichier, type_de_fichier, date_ajout, utilite, traitee_par)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (file_name, file_path, file_type, current_date, "export", self.user))
            conn.commit()
            conn.close()
            logger.info(f"Export enregistré en BD: {file_name}")
        except Exception as e:
            logger.error("Erreur enregistrement fichier DB:", e)

    def _validate_table_and_columns(self, conn, table_name, selected_columns):
        """
        Vérifie que la table existe et que les colonnes demandées existent dans la DB.
        Retourne la liste de colonnes valides (dans un deterministic order).
        """
        cursor = conn.cursor()
        # Vérifier table existe
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if not cursor.fetchone():
            raise ValueError(f"La table '{table_name}' n'existe pas dans la base.")

        # Récupérer colonnes officielles
        cursor.execute(f"PRAGMA table_info({table_name})")
        cols_info = cursor.fetchall()  # (cid, name, type, notnull, dflt_value, pk)
        official_cols = [c[1] for c in cols_info]

        valid_cols = []
        for col in official_cols:
            if col in selected_columns:
                valid_cols.append(col)

        if not valid_cols:
            raise ValueError(f"Aucune colonne valide sélectionnée pour la table '{table_name}'.")
        return valid_cols

    def _sanitize_sheet_name(self, name):
        # Excel sheet names: max 31 chars and cannot contain : \ / ? * [ ]
        invalid = r'[:\\/?*\[\]]'
        import re
        clean = re.sub(invalid, "_", str(name))
        return clean[:31] if len(clean) > 31 else clean

    def do_export(self):
        """
        - Crée un dossier temporaire
        - Génère UN fichier Excel (un workbook) contenant chaque table sélectionnée comme feuille
        - Si compression demandée, produit un archive (.zip or .7z) contenant ce workbook
        - Retourne le chemin du fichier généré (workbook ou archive) dans le temp dir
        """
        temp_dir = tempfile.mkdtemp(prefix="bookflow_export_")
        try:
            conn = sqlite3.connect(DB_PATH)

            # Path to workbook
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            workbook_path = os.path.join(temp_dir, f"export_{timestamp}.xlsx")

            # Use pandas ExcelWriter (openpyxl engine)
            with pd.ExcelWriter(workbook_path, engine="openpyxl") as writer:
                for table_name, cols in self.selected_data.items():
                    if not cols:
                        continue
                    # Validate table & columns
                    try:
                        valid_cols = self._validate_table_and_columns(conn, table_name, cols)
                    except Exception as e:
                        # skip table on validation error but log
                        logger.warning(f"[Warning] Skip table {table_name}: {e}")
                        continue

                    # Build SQL safely by quoting column names (SQLite accepts "col")
                    quoted_cols = ", ".join([f'"{c}"' for c in valid_cols])
                    query = f"SELECT {quoted_cols} FROM \"{table_name}\""
                    try:
                        df = pd.read_sql_query(query, conn)
                    except Exception as e:
                        logger.warning(f"[Warning] lecture table {table_name} échouée: {e}")
                        continue

                    # Write to sheet with sanitized name
                    sheet_name = self._sanitize_sheet_name(table_name)
                    # If sheet name already exists, append suffix
                    base_sheet = sheet_name
                    idx = 1
                    while sheet_name in writer.sheets:
                        sheet_name = f"{base_sheet[:(28 - len(str(idx)))]}_{idx}"
                        idx += 1

                    df.to_excel(writer, sheet_name=sheet_name, index=False)

            conn.close()

            # Compression handling
            zip_format = self.zip_combo.currentText()
            password = self.password_edit.text().strip()

            if zip_format == "Aucun":
                return workbook_path

            # For zip: create ZIP archive containing workbook
            archive_path = os.path.join(temp_dir, f"export_{timestamp}.zip") if zip_format == "zip" else os.path.join(temp_dir, f"export_{timestamp}.7z")

            if zip_format == "zip":
                # zipfile can't create encrypted archives by default in a portable, robust way.
                # We'll write an ordinary zip; if a password was requested, inform user (no encryption).
                with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    zf.write(workbook_path, arcname=os.path.basename(workbook_path))
                if password:
                    logger.warning("[Warning] Création d'un zip chiffré demandé, mais l'écriture de zip encrypté n'est pas prise en charge nativement. Archive créée sans mot de passe.")
                return archive_path

            # 7z handling: try to call system 7z if available
            if zip_format == "7z":
                seven_path = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
                if not seven_path:
                    # fallback to zip if 7z not found
                    with zipfile.ZipFile(archive_path.replace(".7z", ".zip"), "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(workbook_path, arcname=os.path.basename(workbook_path))
                    logger.warning("[Warning] 7z non trouvé sur le système, exporté en ZIP à la place.")
                    return archive_path.replace(".7z", ".zip")

                # Construct 7z command (supports password)
                cmd = [seven_path, "a", "-t7z", archive_path, workbook_path, "-mx=9"]
                if password:
                    cmd.extend(["-p" + password, "-mem=AES256"])
                try:
                    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return archive_path
                except Exception as e:
                    # fallback to zip
                    with zipfile.ZipFile(archive_path.replace(".7z", ".zip"), "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(workbook_path, arcname=os.path.basename(workbook_path))
                    logger.warning("[Warning] Échec création 7z, fallback zip:", e)
                    return archive_path.replace(".7z", ".zip")

        except Exception:
            # ensure cleanup on unexpected error
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
            raise

class ExportPdfDialog(QDialog):
    def __init__(self, db_tables, parent=None, user=""):
        super().__init__(parent)
        # Filtrer les tables sensibles
        sensitive_tables = ['bibliothecaires', 'sqlite_sequence']
        # Filtrer les colonnes sensibles
        sensitive_columns = ['mot_de_passe_hash', 'photo_profil', 'qr_code', 'num_cni', 'num_nni', 'email', 'url_cover', 'qr_code', 'chemin_fichier']
        
        self.db_tables = {}
        for k, v in db_tables.items():
            if k not in sensitive_tables:
                self.db_tables[k] = [c for c in v if c not in sensitive_columns]
        self.user = user
        self.selected_data = {}      # {table_name: set(columns)}
        self.column_checkboxes = {}
        self.table_frames = {}
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Exporter vers PDF")
        self.setMinimumSize(800, 600)
        
        # Style simplifié rouge
        self.setStyleSheet("""
            QDialog {
                background-color: #fdeaea;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #d32f2f;
                border-radius: 5px;
                margin-top: 1ex;
                padding-top: 10px;
                background-color: white;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #d32f2f;
            }
            QPushButton {
                background-color: #d32f2f;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #b71c1c;
            }
        """)
        
        layout = QVBoxLayout(self)
        
        # Zone de défilement pour les tables
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        # Widget conteneur pour les tables
        self.tables_widget = QWidget()
        self.tables_layout = QVBoxLayout(self.tables_widget)
        
        # Ajouter les tables avec leurs colonnes
        for table_name, columns in self.db_tables.items():
            table_group = QGroupBox(table_name)
            table_layout = QVBoxLayout(table_group)
            
            # Checkbox pour la table
            table_checkbox = QCheckBox("Exporter cette table")
            table_checkbox.toggled.connect(lambda checked, tn=table_name: self.on_table_toggled(tn, checked))
            table_layout.addWidget(table_checkbox)
            
            # Frame pour les colonnes
            columns_frame = QFrame()
            columns_frame.setVisible(False)
            columns_layout = QVBoxLayout(columns_frame)
            columns_layout.setContentsMargins(20, 5, 5, 5)
            
            # Ajouter les colonnes
            self.column_checkboxes[table_name] = {}
            for column in columns:
                col_checkbox = QCheckBox(column)
                col_checkbox.toggled.connect(lambda checked, tn=table_name, col=column: self.on_column_toggled(tn, col, checked))
                columns_layout.addWidget(col_checkbox)
                self.column_checkboxes[table_name][column] = col_checkbox
            
            table_layout.addWidget(columns_frame)
            self.tables_layout.addWidget(table_group)
            
            self.table_frames[table_name] = columns_frame
        
        scroll_area.setWidget(self.tables_widget)
        layout.addWidget(scroll_area)
        
        # Options de compression
        compression_layout = QHBoxLayout()
        
        compression_layout.addWidget(QLabel("Format d'archive:"))
        self.zip_combo = QComboBox()
        self.zip_combo.addItems(["Aucun", "zip", "7z"])
        compression_layout.addWidget(self.zip_combo)
        
        compression_layout.addWidget(QLabel("Mot de passe:"))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setEnabled(False)
        compression_layout.addWidget(self.password_edit)
        
        self.zip_combo.currentTextChanged.connect(self.on_zip_format_changed)
        compression_layout.addStretch()
        
        layout.addLayout(compression_layout)
        
        # Boutons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_button)
        
        self.export_button = QPushButton("Exporter en PDF")
        self.export_button.clicked.connect(self.start_export)
        button_layout.addWidget(self.export_button)
        
        layout.addLayout(button_layout)
    
    def start_export(self):
        """
        Méthode déclenchée par le bouton 'Exporter en PDF'.
        Appelle do_pdf_export(), propose un emplacement de sauvegarde, gère l'archivage
        (zip / 7z) si demandé, copie le fichier final et enregistre l'entrée en BDD.
        """
        # Désactiver le bouton pendant l'opération
        self.export_button.setEnabled(False)
        old_text = self.export_button.text()
        self.export_button.setText("Export en cours...")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

        temp_pdf_path = None
        try:
            # Générer le PDF (fichier temporaire)
            temp_pdf_path = self.do_pdf_export()  # doit retourner le path du .pdf temporaire
            if not temp_pdf_path or not os.path.exists(temp_pdf_path):
                raise RuntimeError("La génération du PDF a échoué (fichier manquant).")

            # Préparer l'archive si demandé
            zip_format = self.zip_combo.currentText()
            password = self.password_edit.text().strip()

            # si l'utilisateur a demandé 'Aucun' -> on proposera directement le .pdf
            # sinon, on empaquette (zip / 7z)
            temp_dir = os.path.dirname(temp_pdf_path)
            final_temp_path = temp_pdf_path  # chemin du fichier temporaire qui sera proposé

            if zip_format != "Aucun":
                # essayer 7z si demandé
                if zip_format == "7z":
                    seven_exe = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
                    archive_path = os.path.join(temp_dir, "export.7z")
                    if seven_exe:
                        cmd = [seven_exe, "a", "-t7z", archive_path, temp_pdf_path, "-mx=9"]
                        if password:
                            cmd += ["-p" + password, "-mem=AES256"]
                        try:
                            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            final_temp_path = archive_path
                        except Exception as e:
                            # fallback to zip
                            logger.warning("[Warning] 7z failed:", e)
                            archive_path = os.path.join(temp_dir, "export.zip")
                            with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                                zf.write(temp_pdf_path, arcname=os.path.basename(temp_pdf_path))
                            final_temp_path = archive_path
                    else:
                        # pas de 7z sur la machine -> fallback zip
                        archive_path = os.path.join(temp_dir, "export.zip")
                        with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                            zf.write(temp_pdf_path, arcname=os.path.basename(temp_pdf_path))
                        final_temp_path = archive_path

                elif zip_format == "zip":
                    archive_path = os.path.join(temp_dir, "export.zip")
                    # zipfile native ne supporte pas mot de passe sécurisé ; on crée l'archive sans mot de passe
                    with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(temp_pdf_path, arcname=os.path.basename(temp_pdf_path))
                    final_temp_path = archive_path

            # Demander où enregistrer le fichier final
            default_name = os.path.basename(final_temp_path)
            if default_name.lower().endswith(".zip"):
                file_filter = "Fichiers ZIP (*.zip)"
            elif default_name.lower().endswith(".7z"):
                file_filter = "Fichiers 7z (*.7z)"
            else:
                file_filter = "Fichiers PDF (*.pdf)"

            file_path, _ = QFileDialog.getSaveFileName(self, "Enregistrer le fichier", default_name, file_filter)
            if not file_path:
                # utilisateur a annulé : nettoyage du temporaire et sortie
                try:
                    shutil.rmtree(temp_dir)
                except Exception:
                    pass
                QMessageBox.information(self, "Export annulé", "L'export a été annulé par l'utilisateur.")
                return

            # Copier le fichier final à l'emplacement choisi
            shutil.copy2(final_temp_path, file_path)

            # Nettoyage des temporaires
            try:
                shutil.rmtree(temp_dir)
            except Exception:
                # si échec, on ignore mais on le signale dans la console
                logger.warning("Warning: impossible de supprimer le répertoire temporaire:", temp_dir)

            # Enregistrer la trace en base de données
            ext = os.path.splitext(file_path)[1].lstrip('.').upper() or ("PDF" if file_path.lower().endswith(".pdf") else "FILE")
            try:
                self.save_file_to_db(file_path, ext)
            except Exception as e:
                logger.warning("Warning: échec enregistrement fichier en base:", e)

            QMessageBox.information(self, "Export réussi", f"Le fichier a été enregistré avec succès :\n{file_path}")
            logger.info(f"Export PDF réussi: {file_path}")
            self.accept()

        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de l'export : {str(e)}")
            logger.error("Erreur start_export:", e)
        finally:
            # réactiver le bouton
            self.export_button.setEnabled(True)
            self.export_button.setText(old_text)

    def save_file_to_db(self, file_path, file_type):
        """
        Enregistre une entrée dans la table 'fichiers' (nom, chemin, type, date, utilite, traitee_par).
        file_type est une string comme 'PDF', 'ZIP', '7Z', 'PDF'...
        """
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            file_name = os.path.basename(file_path)
            current_date = QDateTime.currentDateTime().toString("yyyy-MM-dd HH:mm:ss")
            cursor.execute("""
                INSERT INTO fichiers (nom_fichier, chemin_fichier, type_de_fichier, date_ajout, utilite, traitee_par)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (file_name, file_path, file_type, current_date, "export_pdf", self.user))
            conn.commit()
            conn.close()
        except Exception as e:
            # ne pas faire planter l'UI si la BDD échoue — log dans console
            logger.error("Erreur save_file_to_db:", e)
            try:
                conn.close()
            except Exception:
                pass
            raise

    def on_table_toggled(self, table_name, checked):
        if table_name in self.table_frames:
            self.table_frames[table_name].setVisible(checked)
        
        if not checked and table_name in self.column_checkboxes:
            for checkbox in self.column_checkboxes[table_name].values():
                checkbox.setChecked(False)
    
    def on_column_toggled(self, table_name, column, checked):
        if table_name not in self.selected_data:
            self.selected_data[table_name] = set()
        
        if checked:
            self.selected_data[table_name].add(column)
        elif column in self.selected_data[table_name]:
            self.selected_data[table_name].remove(column)
    
    def on_zip_format_changed(self, format):
        self.password_edit.setEnabled(format != "Aucun")

    def _validate_table_and_columns(self, conn, table_name, columns):
        """Vérifie que la table existe et que les colonnes demandées existent."""
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if not cursor.fetchone():
            raise ValueError(f"La table '{table_name}' n'existe pas.")
        cursor.execute(f"PRAGMA table_info({table_name})")
        cols_info = cursor.fetchall()
        official_cols = [c[1] for c in cols_info]
        valid = [c for c in official_cols if c in columns]
        if not valid:
            raise ValueError(f"Aucune colonne valide pour '{table_name}'.")
        return valid

    def _make_paragraph_cell(self, text, style):
        """Retourne un Paragraph prêt à mettre dans une cellule de tableau (gère None)."""
        if text is None:
            text = ""
        # Échapper caractères problématiques déjà gérés par Paragraph
        return Paragraph(str(text), style)

    def _create_table_flowable(self, headers, rows, page_width_pts, left_right_margin_pts):
        """
        Build a reportlab Table with adaptive font size and column widths that fits page width.
        Retourne (Table, applied_font_size)
        """
        num_cols = len(headers)
        usable_width = page_width_pts - left_right_margin_pts * 2

        # Column width target (equal columns)
        col_width = usable_width / max(1, num_cols)

        # Determine font size: adapt to column width
        # heuristique: larger column width => larger font; keep between 6 and 11
        font_size = int(max(6, min(11, col_width / 7)))  # /7 est heuristique
        # cap more if few columns
        if num_cols <= 4:
            font_size = min(11, font_size + 2)

        # If still tiny, ensure at least 6
        font_size = max(6, font_size)

        # Create paragraph style for cells
        styles = getSampleStyleSheet()
        cell_style = ParagraphStyle(
            'table_cell',
            parent=styles['BodyText'],
            fontName='Helvetica',
            fontSize=font_size,
            leading=int(font_size * 1.15),
        )
        header_style = ParagraphStyle(
            'table_header',
            parent=styles['Heading5'],
            fontName='Helvetica-Bold',
            fontSize=max(8, font_size),
            leading=int(font_size * 1.2),
            alignment=1  # center
        )

        # Convert headers and rows into Paragraph cells (wrapping)
        table_data = []
        header_cells = [Paragraph(str(h), header_style) for h in headers]
        table_data.append(header_cells)

        for r in rows:
            row_cells = [self._make_paragraph_cell(c, cell_style) for c in r]
            table_data.append(row_cells)

        # Column widths list
        col_widths = [col_width] * num_cols

        tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.red),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), max(8, font_size)),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
        ]))

        return tbl, font_size

    def do_pdf_export(self):
        """
        Génère un PDF temporaire (ou une archive si demandé).
        Retourne le chemin vers le fichier généré.
        """
        # Créer un fichier temporaire
        tmp_dir = tempfile.mkdtemp(prefix="bookflow_pdf_export_")
        pdf_path = os.path.join(tmp_dir, "export.pdf")

        try:
            # Page setup
            page_size = landscape(A4)
            page_width, page_height = page_size
            left_margin = right_margin = 36  # points (0.5 inch ~ 36pt)
            top_margin = bottom_margin = 36

            # Setup document
            doc = SimpleDocTemplate(
                pdf_path,
                pagesize=page_size,
                leftMargin=left_margin,
                rightMargin=right_margin,
                topMargin=top_margin,
                bottomMargin=bottom_margin
            )

            elements = []
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'Title',
                parent=styles['Heading1'],
                fontSize=16,
                leading=20,
                alignment=1,
                textColor=colors.red
            )

            # Connexion base
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # pour chaque table demandée
            for table_name, columns in self.selected_data.items():
                if not columns:
                    continue

                # validation
                try:
                    valid_cols = self._validate_table_and_columns(conn, table_name, columns)
                except Exception as e:
                    # ignorer cette table et logguer
                    logger.warning(f"[Warning] Table skipped {table_name}: {e}")
                    continue

                # Title for the table area
                elements.append(Paragraph(f"Table: {table_name}", title_style))
                elements.append(Spacer(1, 6))

                # fetch the data (use cursor to avoid heavy pandas dependency)
                quoted_cols = ", ".join([f'"{c}"' for c in valid_cols])
                query = f"SELECT {quoted_cols} FROM \"{table_name}\""
                cursor.execute(query)
                data_rows = cursor.fetchall()

                # Build header + rows
                headers = valid_cols
                rows = [list(r) for r in data_rows]

                # If no rows, add a small note & continue
                if not rows:
                    elements.append(Paragraph("Aucune donnée disponible pour cette table.", styles['Normal']))
                    elements.append(Spacer(1, 12))
                    continue

                # Create Table flowable with adaptive font and width
                table_flowable, used_font = self._create_table_flowable(headers, rows, page_width, left_margin + right_margin)
                elements.append(table_flowable)
                elements.append(PageBreak())  # ensure next table starts on a new page

            conn.close()

            # Build PDF
            if not elements:
                # Generate a small PDF saying nothing was selected
                elements = [Paragraph("Aucune donnée sélectionnée pour export.", styles['Normal'])]
            doc.build(elements)

            # Si l'utilisateur demande une archive (zip/7z), la créer ici
            zip_format = self.zip_combo.currentText()
            password = self.password_edit.text().strip()

            if zip_format == "Aucun":
                return pdf_path

            # Create archive file path
            if zip_format == "zip":
                archive_path = os.path.join(tmp_dir, "export.zip")
                with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    zf.write(pdf_path, arcname=os.path.basename(pdf_path))
                if password:
                    logger.warning("[Warning] zip password requested but standard zipfile doesn't support modern encryption for writing. Archive created without password.")
                return archive_path

            # 7z: try to use system 7z if available
            if zip_format == "7z":
                archive_path = os.path.join(tmp_dir, "export.7z")
                seven_exe = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
                if not seven_exe:
                    # fallback zip
                    archive_zip = os.path.join(tmp_dir, "export.zip")
                    with zipfile.ZipFile(archive_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(pdf_path, arcname=os.path.basename(pdf_path))
                    logger.warning("[Warning] 7z non trouvé, fallback ZIP.")
                    return archive_zip

                cmd = [seven_exe, "a", "-t7z", archive_path, pdf_path, "-mx=9"]
                if password:
                    cmd += ["-p" + password, "-mem=AES256"]
                try:
                    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return archive_path
                except Exception as e:
                    # fallback zip
                    archive_zip = os.path.join(tmp_dir, "export.zip")
                    with zipfile.ZipFile(archive_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(pdf_path, arcname=os.path.basename(pdf_path))
                    logger.warning("[Warning] Échec 7z, fallback ZIP:", e)
                    return archive_zip

        except Exception as e:
            # nettoyage
            try:
                if os.path.exists(pdf_path):
                    os.unlink(pdf_path)
                shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass
            raise

class ExportCsvDialog(QDialog):
    def __init__(self, db_tables, parent=None, user=""):
        super().__init__(parent)
        self.user = user
        # Filtrer les tables sensibles
        sensitive_tables = ['bibliothecaires', 'sqlite_sequence']
        # Filtrer les colonnes sensibles
        sensitive_columns = ['mot_de_passe_hash', 'photo_profil', 'qr_code', 'num_cni', 'num_nni', 'email', 'url_cover', 'qr_code', 'chemin_fichier']
        
        self.db_tables = {}
        for k, v in db_tables.items():
            if k not in sensitive_tables:
                self.db_tables[k] = [c for c in v if c not in sensitive_columns]
        self.selected_data = {}            # {table_name: set(columns)}
        self.column_checkboxes = {}
        self.table_frames = {}
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Exporter vers CSV")
        self.setMinimumSize(800, 600)
        # style inchangé - tu peux reprendre le tien
        self.setStyleSheet("""
            QDialog { background-color: #f7f8e0; }
            QGroupBox { font-weight: bold; border: 1px solid #9ACD32; border-radius: 5px; background-color: white; }
            QGroupBox::title { left: 10px; color: #556B2F; }
            QPushButton { background-color: #9ACD32; color: white; border: none; padding: 8px 16px; border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background-color: #7cb342; }
        """)

        layout = QVBoxLayout(self)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        self.tables_widget = QWidget()
        self.tables_layout = QVBoxLayout(self.tables_widget)

        for table_name, columns in self.db_tables.items():
            table_group = QGroupBox(table_name)
            table_layout = QVBoxLayout(table_group)

            table_checkbox = QCheckBox("Exporter cette table")
            table_checkbox.toggled.connect(lambda checked, tn=table_name: self.on_table_toggled(tn, checked))
            table_layout.addWidget(table_checkbox)

            columns_frame = QFrame()
            columns_frame.setVisible(False)
            columns_layout = QVBoxLayout(columns_frame)
            columns_layout.setContentsMargins(20, 5, 5, 5)

            self.column_checkboxes[table_name] = {}
            for column in columns:
                col_checkbox = QCheckBox(column)
                col_checkbox.toggled.connect(lambda checked, tn=table_name, col=column: self.on_column_toggled(tn, col, checked))
                columns_layout.addWidget(col_checkbox)
                self.column_checkboxes[table_name][column] = col_checkbox

            table_layout.addWidget(columns_frame)
            self.tables_layout.addWidget(table_group)
            self.table_frames[table_name] = columns_frame

        scroll_area.setWidget(self.tables_widget)
        layout.addWidget(scroll_area)

        # Compression options
        compression_layout = QHBoxLayout()
        compression_layout.addWidget(QLabel("Format d'archive:"))
        self.zip_combo = QComboBox()
        self.zip_combo.addItems(["Aucun", "zip", "7z"])
        compression_layout.addWidget(self.zip_combo)

        compression_layout.addWidget(QLabel("Mot de passe:"))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setEnabled(False)
        compression_layout.addWidget(self.password_edit)

        self.zip_combo.currentTextChanged.connect(self.on_zip_format_changed)
        compression_layout.addStretch()
        layout.addLayout(compression_layout)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_button)

        self.export_button = QPushButton("Exporter en CSV")
        self.export_button.clicked.connect(self.start_export)
        button_layout.addWidget(self.export_button)

        layout.addLayout(button_layout)

    def on_table_toggled(self, table_name, checked):
        if table_name in self.table_frames:
            self.table_frames[table_name].setVisible(checked)
        if not checked and table_name in self.column_checkboxes:
            for cb in self.column_checkboxes[table_name].values():
                cb.setChecked(False)

    def on_column_toggled(self, table_name, column, checked):
        if table_name not in self.selected_data:
            self.selected_data[table_name] = set()
        if checked:
            self.selected_data[table_name].add(column)
        else:
            self.selected_data[table_name].discard(column)

    def on_zip_format_changed(self, _format):
        self.password_edit.setEnabled(_format != "Aucun")
    
    def _validate_table_and_columns(self, conn, table_name, columns):
        """
        Vérifie que la table existe et que les colonnes demandées existent dans la table.
        Retourne la liste de colonnes valides (la intersection).
        Lève ValueError si la table n'existe pas.
        """
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        if not cursor.fetchone():
            raise ValueError(f"La table '{table_name}' n'existe pas.")
        cursor.execute(f"PRAGMA table_info(\"{table_name}\")")
        info = cursor.fetchall()
        valid_cols = [c[1] for c in info]  # nom des colonnes
        # garder uniquement les colonnes demandées et existantes (ordre natif valid_cols)
        selected_ordered = [c for c in valid_cols if c in columns]
        if not selected_ordered:
            raise ValueError(f"Aucune colonne valide trouvée pour la table '{table_name}'.")
        return selected_ordered

    def start_export(self):
        # Vérifier la sélection
        has_selection = any(cols for cols in self.selected_data.values())
        if not has_selection:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner au moins une table avec des colonnes à exporter.")
            return

        self.export_button.setEnabled(False)
        self.export_button.setText("Export CSV en cours...")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()

        try:
            result_path = self.do_csv_export()

            self.export_button.setEnabled(True)
            self.export_button.setText("Exporter en CSV")

            if not result_path:
                QMessageBox.critical(self, "Erreur", "Aucun fichier n'a été généré lors de l'export.")
                return

            # Proposer un nom par défaut basé sur le fichier généré
            default_name = os.path.basename(result_path)
            # Choisir le filtre en fonction de l'extension
            if default_name.lower().endswith(".zip"):
                file_filter = "Fichiers ZIP (*.zip)"
            elif default_name.lower().endswith(".7z"):
                file_filter = "Fichiers 7z (*.7z)"
            else:
                file_filter = "Fichiers CSV (*.csv)"

            file_path, _ = QFileDialog.getSaveFileName(self, "Enregistrer l'export CSV", default_name, file_filter)
            if not file_path:
                # annulation: nettoyage du temp
                temp_dir = os.path.dirname(result_path)
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
                QMessageBox.information(self, "Export annulé", "L'export CSV a été annulé.")
                return

            # Copier fichier/s archive vers l'emplacement choisi
            shutil.copy2(result_path, file_path)

            # Nettoyage temporaire
            temp_dir = os.path.dirname(result_path)
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

            # Enregistrer dans la base
            ext = os.path.splitext(file_path)[1].lstrip('.').upper()
            self.save_file_to_db(file_path, ext or "CSV")

            QMessageBox.information(self, "Export CSV réussi", f"Les données ont été exportées avec succès vers:\n{file_path}")
            self.accept()

        except Exception as e:
            self.export_button.setEnabled(True)
            self.export_button.setText("Exporter en CSV")
            QMessageBox.critical(self, "Erreur d'export CSV", f"Une erreur s'est produite lors de l'export CSV:\n{str(e)}")

    def do_csv_export(self):
        """
        Exporte toutes les tables/colonnes sélectionnées en CSV dans un dossier temporaire.
        Si plusieurs fichiers CSV sont créés, on renvoie un archive (ZIP ou 7z) même si l'utilisateur
        n'a pas demandé une archive (pour éviter de perdre des fichiers).
        Retourne le chemin vers le fichier généré (soit .csv si 1 table & Aucun, soit .zip/.7z).
        """
        temp_dir = tempfile.mkdtemp(prefix="bookflow_csv_export_")
        csv_files = []
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()

            # Parcourir les tables sélectionnées
            for table_name, cols in self.selected_data.items():
                if not cols:
                    continue

                # Valider la table/colonnes
                try:
                    valid_cols = self._validate_table_and_columns(conn, table_name, cols)
                except Exception as e:
                    logger.warning(f"[Warning] Skip table {table_name}: {e}")
                    continue

                csv_path = os.path.join(temp_dir, f"{table_name}.csv")
                with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
                    writer = csv.writer(csvfile)
                    writer.writerow(valid_cols)

                    # Construire query en citant les noms de colonnes
                    quoted_cols = ", ".join([f'"{c}"' for c in valid_cols])
                    query = f'SELECT {quoted_cols} FROM "{table_name}"'
                    cursor.execute(query)
                    for row in cursor.fetchall():
                        writer.writerow(row)

                csv_files.append(csv_path)

            if conn:
                conn.close()

            if not csv_files:
                # rien d'exporté
                shutil.rmtree(temp_dir, ignore_errors=True)
                return ""

            zip_format = self.zip_combo.currentText()
            password = self.password_edit.text().strip()

            # Si plusieurs fichiers -> créer une archive par défaut (même si utilisateur a choisi "Aucun")
            if len(csv_files) > 1:
                # Forcer création d'une archive si plusieurs fichiers générés
                if zip_format == "7z":
                    archive_path = os.path.join(temp_dir, "export.7z")
                    seven_exe = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
                    if seven_exe:
                        cmd = [seven_exe, "a", "-t7z", archive_path] + csv_files + ["-mx=9"]
                        if password:
                            cmd += ["-p" + password, "-mem=AES256"]
                        try:
                            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            return archive_path
                        except Exception as e:
                            logger.warning("[Warning] 7z failed, fallback to zip:", e)
                            # fallback to zip below

                # create ZIP fallback
                archive_zip = os.path.join(temp_dir, "export.zip")
                with zipfile.ZipFile(archive_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                    for f in csv_files:
                        zf.write(f, arcname=os.path.basename(f))
                # note: zipfile doesn't support creating modern encrypted zips with password easily
                return archive_zip

            # Si un seul csv
            single = csv_files[0]
            if len(csv_files) == 1:
                if zip_format == "Aucun":
                    return single
                elif zip_format == "zip":
                    archive_zip = os.path.join(temp_dir, "export.zip")
                    with zipfile.ZipFile(archive_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(single, arcname=os.path.basename(single))
                    return archive_zip
                elif zip_format == "7z":
                    archive_path = os.path.join(temp_dir, "export.7z")
                    seven_exe = shutil.which("7z") or shutil.which("7za") or shutil.which("7zr")
                    if seven_exe:
                        cmd = [seven_exe, "a", "-t7z", archive_path, single, "-mx=9"]
                        if password:
                            cmd += ["-p" + password, "-mem=AES256"]
                        try:
                            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            return archive_path
                        except Exception as e:
                            logger.warning("[Warning] 7z failed, fallback to zip:", e)
                    # fallback zip
                    archive_zip = os.path.join(temp_dir, "export.zip")
                    with zipfile.ZipFile(archive_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                        zf.write(single, arcname=os.path.basename(single))
                    return archive_zip

            return ""
        except Exception:
            if conn:
                conn.close()
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
            raise

    def save_file_to_db(self, file_path, file_type):
        """Enregistre le fichier dans la table fichiers de la base de données"""
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            file_name = os.path.basename(file_path)
            current_date = QDateTime.currentDateTime().toString("yyyy-MM-dd HH:mm:ss")
            cursor.execute("""
                INSERT INTO fichiers (nom_fichier, chemin_fichier, type_de_fichier, date_ajout, utilite, traitee_par)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (file_name, file_path, file_type, current_date, "export_csv", self.user))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Erreur lors de l'enregistrement du fichier dans la base: {str(e)}")
