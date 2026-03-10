# Camera_reinscription.py
"""Dialogues de capture caméra pour la réinscription des utilisateurs"""

# PySide6 imports spécifiques
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
# OpenCV for camera
import cv2
# Logger
from Backend.Utils.logger import logger
import platform
import time

class CameraCaptureDialogELV(QDialog):
    def __init__(self, camera_index, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self.capture = None
        self.current_frame = None
        self.captured_frame = None
        self.flip_horizontal = False
        self.camera_backend = None
        self.detected_resolution = None
        
        self.setup_ui()
        self.start_camera()
        
    def setup_ui(self):
        self.setWindowTitle("Capture Photo - Caméra")
        self.setFixedSize(640, 580)
        
        layout = QVBoxLayout()
        
        # Video feed label
        self.video_label = QLabel()
        self.video_label.setFixedSize(640, 480)
        self.video_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: black;")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.video_label)
        
        # Status label
        self.status_label = QLabel("Initialisation de la caméra...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.status_label)
        
        # Controls layout
        controls_layout = QHBoxLayout()
    
        self.capture_button = QPushButton("Prendre la photo")
        self.capture_button.clicked.connect(self.capture_photo)
        self.capture_button.setStyleSheet("font-weight: bold; background-color: #4CAF50; color: white;")
        
        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.clicked.connect(self.reject)
    
        controls_layout.addWidget(self.capture_button)
        controls_layout.addWidget(self.cancel_button)
        layout.addLayout(controls_layout)
        
        self.setLayout(layout)
        
        # Timer for video feed update
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        
    def get_available_backends(self):
        """Retourne les backends disponibles selon l'OS"""
        system = platform.system()
        
        if system == "Windows":
            # Windows: DSHOW pour Logitech, MSMF pour moderne
            return [
                cv2.CAP_DSHOW,    # DirectShow - excellent pour Logitech
                cv2.CAP_MSMF,     # Media Foundation
                cv2.CAP_ANY       # Dernier recours
            ]
        elif system == "Darwin":  # macOS
            return [cv2.CAP_AVFOUNDATION]
        else:  # Linux
            return [
                cv2.CAP_V4L2,     # Video4Linux2
                cv2.CAP_GSTREAMER,# GStreamer
                cv2.CAP_ANY
            ]
    
    def configure_camera(self):
        """Configure la caméra pour une compatibilité maximale"""
        if not self.capture or not self.capture.isOpened():
            return False
            
        # Configurations à essayer (codec, largeur, hauteur)
        configs_to_try = [
            # Logitech C270 optimal
            (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),
            # Compatibilité générique
            (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),
            # Codec par défaut
            (-1, 640, 480),
            # Basse résolution pour compatibilité maximale
            (-1, 320, 240),
            # Tentative avec résolution de l'interface (640x480)
            (-1, 640, 480),
        ]
        
        for codec, width, height in configs_to_try:
            try:
                if codec != -1:
                    self.capture.set(cv2.CAP_PROP_FOURCC, codec)
                
                self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                
                # Vérifier si la configuration fonctionne
                for attempt in range(3):
                    ret, frame = self.capture.read()
                    if ret and frame is not None:
                        actual_width = int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH))
                        actual_height = int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        self.detected_resolution = (actual_width, actual_height)
                        
                        backend_name = "DSHOW" if self.camera_backend == cv2.CAP_DSHOW else "MSMF" if self.camera_backend == cv2.CAP_MSMF else "AUTRE"
                        self.status_label.setText(f"Caméra: {actual_width}x{actual_height} ({backend_name})")
                        return True
                    time.sleep(0.05)
                    
            except Exception as e:
                continue
                
        # Dernière tentative sans configuration
        ret, frame = self.capture.read()
        if ret and frame is not None:
            self.status_label.setText("Caméra détectée (configuration par défaut)")
            return True
            
        return False

    def start_camera(self):
        """Démarre la caméra avec détection automatique"""
        # Si un index spécifique est fourni, on essaie d'abord avec celui-ci
        if self.camera_index is not None:
            try:
                # Essayer plusieurs backends pour l'index donné
                backends = self.get_available_backends()
                for backend in backends:
                    try:
                        self.capture = cv2.VideoCapture(self.camera_index, backend)
                        if self.capture.isOpened():
                            self.camera_backend = backend
                            if self.configure_camera():
                                self.timer.start(30)
                                return
                            self.capture.release()
                    except:
                        if self.capture:
                            self.capture.release()
            except Exception as e:
                print(f"Erreur avec l'index {self.camera_index}: {e}")
        
        # Si l'index spécifié ne fonctionne pas, faire une détection automatique
        self.detect_and_start_camera()
    
    def detect_and_start_camera(self):
        """Détecte et démarre automatiquement une caméra"""
        backends = self.get_available_backends()
        max_index = 3 
        
        for backend in backends:
            for index in range(max_index + 1):
                try:
                    print(f"Test caméra index {index}, backend {backend}")
                    self.capture = cv2.VideoCapture(index, backend)
                    
                    if self.capture.isOpened():
                        # Pause pour l'initialisation
                        time.sleep(0.1)
                        
                        # Vérifier si on peut lire une frame
                        ret, frame = self.capture.read()
                        if ret and frame is not None:
                            self.camera_backend = backend
                            self.camera_index = index  # Mettre à jour l'index
                            
                            if self.configure_camera():
                                self.timer.start(30)
                                return
                        
                        self.capture.release()
                        
                except Exception as e:
                    if self.capture:
                        self.capture.release()
                    continue
        
        # Si aucune caméra n'est trouvée
        self.status_label.setText("Aucune caméra détectée")
        self.video_label.setText("Caméra non disponible\nVeuillez vérifier la connexion")
        self.video_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: black; color: white; font-size: 14px;")
        self.capture_button.setEnabled(False)
        QMessageBox.warning(self, "Caméra non disponible", 
                          "Aucune caméra n'a pu être détectée. Veuillez vérifier:\n"
                          "1. Que la caméra est bien branchée\n"
                          "2. Que les pilotes sont installés\n"
                          "3. Qu'aucune autre application n'utilise la caméra")
        
    def update_frame(self):
        """Met à jour le flux vidéo"""
        if self.capture and self.capture.isOpened():
            try:
                ret, frame = self.capture.read()
                if ret:
                    self.current_frame = frame
                    
                    # Appliquer le miroir horizontal si nécessaire
                    if self.flip_horizontal:
                        frame = cv2.flip(frame, 1)
                    else:
                        frame = cv2.flip(frame, 1)  # Par défaut, miroir pour UX
                    
                    # Convert OpenCV BGR to RGB for QImage
                    rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_image.shape
                    bytes_per_line = ch * w
                    
                    qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                    pixmap = QPixmap.fromImage(qt_image)
                    
                    # Scale to fit label while maintaining aspect ratio
                    self.video_label.setPixmap(
                        pixmap.scaled(self.video_label.size(), 
                                    Qt.AspectRatioMode.KeepAspectRatio, 
                                    Qt.TransformationMode.SmoothTransformation)
                    )
                else:
                    self.status_label.setText("Erreur de lecture de la caméra")
                    
            except Exception as e:
                print(f"Erreur dans update_frame: {e}")
                self.status_label.setText("Erreur caméra")
    
    def capture_photo(self):
        """Capture la photo actuelle"""
        if self.current_frame is not None:
            self.captured_frame = self.current_frame.copy()
            self.accept()
        else:
            QMessageBox.warning(self, "Aucune image", "Aucune image disponible à capturer.")
    
    def get_captured_frame(self):
        """Retourne la photo capturée"""
        return self.captured_frame
    
    def closeEvent(self, event):
        """Nettoie les ressources à la fermeture"""
        if self.capture and self.capture.isOpened():
            self.timer.stop()
            self.capture.release()
            print("Caméra libérée")
        event.accept()

class CameraCaptureDialogPER(QDialog):
    def __init__(self, camera_index, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self.capture = None
        self.current_frame = None
        self.captured_frame = None
        self.flip_horizontal = False
        self.camera_backend = None
        self.detected_resolution = None
        
        self.setup_ui()
        self.start_camera()
        
    def setup_ui(self):
        self.setWindowTitle("Capture Photo - Caméra")
        self.setFixedSize(640, 580)
        
        layout = QVBoxLayout()
        
        # Video feed label
        self.video_label = QLabel()
        self.video_label.setFixedSize(640, 480)
        self.video_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: black;")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.video_label)
        
        # Status label
        self.status_label = QLabel("Initialisation de la caméra...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.status_label)
        
        # Controls layout
        controls_layout = QHBoxLayout()
        
        self.capture_button = QPushButton("Prendre la photo")
        self.capture_button.clicked.connect(self.capture_photo)
        self.capture_button.setStyleSheet("font-weight: bold; background-color: #4CAF50; color: white;")
        
        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.clicked.connect(self.reject)
        
        controls_layout.addWidget(self.capture_button)
        controls_layout.addWidget(self.cancel_button)
        layout.addLayout(controls_layout)
        
        self.setLayout(layout)
        
        # Timer for video feed update
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        
    def get_available_backends(self):
        """Retourne les backends disponibles selon l'OS"""
        system = platform.system()
        
        if system == "Windows":
            # Windows: DSHOW pour Logitech, MSMF pour moderne
            return [
                cv2.CAP_DSHOW,    # DirectShow - excellent pour Logitech
                cv2.CAP_MSMF,     # Media Foundation
                cv2.CAP_ANY       # Dernier recours
            ]
        elif system == "Darwin":  # macOS
            return [cv2.CAP_AVFOUNDATION]
        else:  # Linux
            return [
                cv2.CAP_V4L2,     # Video4Linux2
                cv2.CAP_GSTREAMER,# GStreamer
                cv2.CAP_ANY
            ]
    
    def configure_camera(self):
        """Configure la caméra pour une compatibilité maximale"""
        if not self.capture or not self.capture.isOpened():
            return False
            
        # Configurations à essayer (codec, largeur, hauteur)
        configs_to_try = [
            # Logitech C270 optimal
            (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),
            # Compatibilité générique
            (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),
            # Codec par défaut
            (-1, 640, 480),
            # Basse résolution pour compatibilité maximale
            (-1, 320, 240),
            # Tentative avec résolution de l'interface (640x480)
            (-1, 640, 480),
        ]
        
        for codec, width, height in configs_to_try:
            try:
                if codec != -1:
                    self.capture.set(cv2.CAP_PROP_FOURCC, codec)
                
                self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                
                # Vérifier si la configuration fonctionne
                for attempt in range(3):
                    ret, frame = self.capture.read()
                    if ret and frame is not None:
                        actual_width = int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH))
                        actual_height = int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        self.detected_resolution = (actual_width, actual_height)
                        
                        backend_name = "DSHOW" if self.camera_backend == cv2.CAP_DSHOW else "MSMF" if self.camera_backend == cv2.CAP_MSMF else "AUTRE"
                        self.status_label.setText(f"Caméra: {actual_width}x{actual_height} ({backend_name})")
                        return True
                    time.sleep(0.05)
                    
            except Exception as e:
                continue
                
        # Dernière tentative sans configuration
        ret, frame = self.capture.read()
        if ret and frame is not None:
            self.status_label.setText("Caméra détectée (configuration par défaut)")
            return True
            
        return False

    def start_camera(self):
        """Démarre la caméra avec détection automatique"""
        # Si un index spécifique est fourni, on essaie d'abord avec celui-ci
        if self.camera_index is not None:
            try:
                # Essayer plusieurs backends pour l'index donné
                backends = self.get_available_backends()
                for backend in backends:
                    try:
                        self.capture = cv2.VideoCapture(self.camera_index, backend)
                        if self.capture.isOpened():
                            self.camera_backend = backend
                            if self.configure_camera():
                                self.timer.start(30)
                                return
                            self.capture.release()
                    except:
                        if self.capture:
                            self.capture.release()
            except Exception as e:
                print(f"Erreur avec l'index {self.camera_index}: {e}")
        
        # Si l'index spécifié ne fonctionne pas, faire une détection automatique
        self.detect_and_start_camera()
    
    def detect_and_start_camera(self):
        """Détecte et démarre automatiquement une caméra"""
        backends = self.get_available_backends()
        max_index = 3
        
        for backend in backends:
            for index in range(max_index + 1):
                try:
                    print(f"Test caméra index {index}, backend {backend}")
                    self.capture = cv2.VideoCapture(index, backend)
                    
                    if self.capture.isOpened():
                        # Pause pour l'initialisation
                        time.sleep(0.1)
                        
                        # Vérifier si on peut lire une frame
                        ret, frame = self.capture.read()
                        if ret and frame is not None:
                            self.camera_backend = backend
                            self.camera_index = index  # Mettre à jour l'index
                            
                            if self.configure_camera():
                                self.timer.start(30)
                                return
                        
                        self.capture.release()
                        
                except Exception as e:
                    if self.capture:
                        self.capture.release()
                    continue
        
        # Si aucune caméra n'est trouvée
        self.status_label.setText("Aucune caméra détectée")
        self.video_label.setText("Caméra non disponible\nVeuillez vérifier la connexion")
        self.video_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: black; color: white; font-size: 14px;")
        self.capture_button.setEnabled(False)
        QMessageBox.warning(self, "Caméra non disponible", 
                          "Aucune caméra n'a pu être détectée. Veuillez vérifier:\n"
                          "1. Que la caméra est bien branchée\n"
                          "2. Que les pilotes sont installés\n"
                          "3. Qu'aucune autre application n'utilise la caméra")
        
    def update_frame(self):
        """Met à jour le flux vidéo"""
        if self.capture and self.capture.isOpened():
            try:
                ret, frame = self.capture.read()
                if ret:
                    self.current_frame = frame
                    
                    # Appliquer le miroir horizontal si nécessaire
                    if self.flip_horizontal:
                        frame = cv2.flip(frame, 1)
                    else:
                        frame = cv2.flip(frame, 1)  # Par défaut, miroir pour UX
                    
                    # Convert OpenCV BGR to RGB for QImage
                    rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_image.shape
                    bytes_per_line = ch * w
                    
                    qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                    pixmap = QPixmap.fromImage(qt_image)
                    
                    # Scale to fit label while maintaining aspect ratio
                    self.video_label.setPixmap(
                        pixmap.scaled(self.video_label.size(), 
                                    Qt.AspectRatioMode.KeepAspectRatio, 
                                    Qt.TransformationMode.SmoothTransformation)
                    )
                else:
                    self.status_label.setText("Erreur de lecture de la caméra")
                    
            except Exception as e:
                print(f"Erreur dans update_frame: {e}")
                self.status_label.setText("Erreur caméra")
    
    def capture_photo(self):
        """Capture la photo actuelle"""
        if self.current_frame is not None:
            self.captured_frame = self.current_frame.copy()
            self.accept()
        else:
            QMessageBox.warning(self, "Aucune image", "Aucune image disponible à capturer.")
    
    def get_captured_frame(self):
        """Retourne la photo capturée"""
        return self.captured_frame
    
    def closeEvent(self, event):
        """Nettoie les ressources à la fermeture"""
        if self.capture and self.capture.isOpened():
            self.timer.stop()
            self.capture.release()
            print("Caméra libérée")
        event.accept()

class CameraCaptureDialogADM(QDialog):
    def __init__(self, camera_index, parent=None):
        super().__init__(parent)
        self.camera_index = camera_index
        self.capture = None
        self.current_frame = None
        self.captured_frame = None
        self.flip_horizontal = False
        self.camera_backend = None
        self.detected_resolution = None
        
        self.setup_ui()
        self.start_camera()
        
    def setup_ui(self):
        self.setWindowTitle("Capture Photo - Caméra")
        self.setFixedSize(640, 580)
        
        layout = QVBoxLayout()
        
        # Video feed label
        self.video_label = QLabel()
        self.video_label.setFixedSize(640, 480)
        self.video_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: black;")
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.video_label)
        
        # Status label
        self.status_label = QLabel("Initialisation de la caméra...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(self.status_label)
        
        # Controls layout
        controls_layout = QHBoxLayout()
        self.capture_button = QPushButton("Prendre la photo")
        self.capture_button.clicked.connect(self.capture_photo)
        self.capture_button.setStyleSheet("font-weight: bold; background-color: #4CAF50; color: white;")
        
        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.clicked.connect(self.reject)
        
        controls_layout.addWidget(self.capture_button)
        controls_layout.addWidget(self.cancel_button)
        layout.addLayout(controls_layout)
        
        self.setLayout(layout)
        
        # Timer for video feed update
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        
    def get_available_backends(self):
        """Retourne les backends disponibles selon l'OS"""
        system = platform.system()
        
        if system == "Windows":
            # Windows: DSHOW pour Logitech, MSMF pour moderne
            return [
                cv2.CAP_DSHOW,    # DirectShow - excellent pour Logitech
                cv2.CAP_MSMF,     # Media Foundation
                cv2.CAP_ANY       # Dernier recours
            ]
        elif system == "Darwin":  # macOS
            return [cv2.CAP_AVFOUNDATION]
        else:  # Linux
            return [
                cv2.CAP_V4L2,     # Video4Linux2
                cv2.CAP_GSTREAMER,# GStreamer
                cv2.CAP_ANY
            ]
    
    def configure_camera(self):
        """Configure la caméra pour une compatibilité maximale"""
        if not self.capture or not self.capture.isOpened():
            return False
            
        # Configurations à essayer (codec, largeur, hauteur)
        configs_to_try = [
            # Logitech C270 optimal
            (cv2.VideoWriter_fourcc('M','J','P','G'), 1280, 720),
            # Compatibilité générique
            (cv2.VideoWriter_fourcc('Y','U','Y','V'), 640, 480),
            # Codec par défaut
            (-1, 640, 480),
            # Basse résolution pour compatibilité maximale
            (-1, 320, 240),
            # Tentative avec résolution de l'interface (640x480)
            (-1, 640, 480),
        ]
        
        for codec, width, height in configs_to_try:
            try:
                if codec != -1:
                    self.capture.set(cv2.CAP_PROP_FOURCC, codec)
                
                self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                
                # Vérifier si la configuration fonctionne
                for attempt in range(3):
                    ret, frame = self.capture.read()
                    if ret and frame is not None:
                        actual_width = int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH))
                        actual_height = int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        self.detected_resolution = (actual_width, actual_height)
                        
                        backend_name = "DSHOW" if self.camera_backend == cv2.CAP_DSHOW else "MSMF" if self.camera_backend == cv2.CAP_MSMF else "AUTRE"
                        self.status_label.setText(f"Caméra: {actual_width}x{actual_height} ({backend_name})")
                        return True
                    time.sleep(0.05)
                    
            except Exception as e:
                continue
                
        # Dernière tentative sans configuration
        ret, frame = self.capture.read()
        if ret and frame is not None:
            self.status_label.setText("Caméra détectée (configuration par défaut)")
            return True
            
        return False

    def start_camera(self):
        """Démarre la caméra avec détection automatique"""
        # Si un index spécifique est fourni, on essaie d'abord avec celui-ci
        if self.camera_index is not None:
            try:
                # Essayer plusieurs backends pour l'index donné
                backends = self.get_available_backends()
                for backend in backends:
                    try:
                        self.capture = cv2.VideoCapture(self.camera_index, backend)
                        if self.capture.isOpened():
                            self.camera_backend = backend
                            if self.configure_camera():
                                self.timer.start(30)
                                return
                            self.capture.release()
                    except:
                        if self.capture:
                            self.capture.release()
            except Exception as e:
                print(f"Erreur avec l'index {self.camera_index}: {e}")
        
        # Si l'index spécifié ne fonctionne pas, faire une détection automatique
        self.detect_and_start_camera()
    
    def detect_and_start_camera(self):
        """Détecte et démarre automatiquement une caméra"""
        backends = self.get_available_backends()
        max_index = 3
        
        for backend in backends:
            for index in range(max_index + 1):
                try:
                    print(f"Test caméra index {index}, backend {backend}")
                    self.capture = cv2.VideoCapture(index, backend)
                    
                    if self.capture.isOpened():
                        # Pause pour l'initialisation
                        time.sleep(0.1)
                        
                        # Vérifier si on peut lire une frame
                        ret, frame = self.capture.read()
                        if ret and frame is not None:
                            self.camera_backend = backend
                            self.camera_index = index  # Mettre à jour l'index
                            
                            if self.configure_camera():
                                self.timer.start(30)
                                return
                        
                        self.capture.release()
                        
                except Exception as e:
                    if self.capture:
                        self.capture.release()
                    continue
        
        # Si aucune caméra n'est trouvée
        self.status_label.setText("Aucune caméra détectée")
        self.video_label.setText("Caméra non disponible\nVeuillez vérifier la connexion")
        self.video_label.setStyleSheet("border: 2px solid #E2E8F0; background-color: black; color: white; font-size: 14px;")
        self.capture_button.setEnabled(False)
        QMessageBox.warning(self, "Caméra non disponible", 
                          "Aucune caméra n'a pu être détectée. Veuillez vérifier:\n"
                          "1. Que la caméra est bien branchée\n"
                          "2. Que les pilotes sont installés\n"
                          "3. Qu'aucune autre application n'utilise la caméra")
        
    def update_frame(self):
        """Met à jour le flux vidéo"""
        if self.capture and self.capture.isOpened():
            try:
                ret, frame = self.capture.read()
                if ret:
                    self.current_frame = frame
                    
                    # Appliquer le miroir horizontal si nécessaire
                    if self.flip_horizontal:
                        frame = cv2.flip(frame, 1)
                    else:
                        frame = cv2.flip(frame, 1)  # Par défaut, miroir pour UX
                    
                    # Convert OpenCV BGR to RGB for QImage
                    rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb_image.shape
                    bytes_per_line = ch * w
                    
                    qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                    pixmap = QPixmap.fromImage(qt_image)
                    
                    # Scale to fit label while maintaining aspect ratio
                    self.video_label.setPixmap(
                        pixmap.scaled(self.video_label.size(), 
                                    Qt.AspectRatioMode.KeepAspectRatio, 
                                    Qt.TransformationMode.SmoothTransformation)
                    )
                else:
                    self.status_label.setText("Erreur de lecture de la caméra")
                    
            except Exception as e:
                print(f"Erreur dans update_frame: {e}")
                self.status_label.setText("Erreur caméra")
    
    def capture_photo(self):
        """Capture la photo actuelle"""
        if self.current_frame is not None:
            self.captured_frame = self.current_frame.copy()
            self.accept()
        else:
            QMessageBox.warning(self, "Aucune image", "Aucune image disponible à capturer.")
    
    def get_captured_frame(self):
        """Retourne la photo capturée"""
        return self.captured_frame
    
    def closeEvent(self, event):
        """Nettoie les ressources à la fermeture"""
        if self.capture and self.capture.isOpened():
            self.timer.stop()
            self.capture.release()
            print("Caméra libérée")
        event.accept()
