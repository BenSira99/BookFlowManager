from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor
from reportlab.lib.units import cm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
import os
from datetime import datetime
from Backend.Utils.logger import logger

class CertificateGenerator:
    """Générateur de certificats PDF pour le Lecteur du Mois"""
    
    def __init__(self):
        pass
        
    def generate_reader_certificate(self, data, output_path):
        """
        Génère un certificat de 'Lecteur du Mois' au format PDF.
        :param data: dict contenant 'nom', 'prenom', 'total_emprunts'
        :param output_path: chemin de sortie du PDF
        :return: True si succès, False sinon
        """
        try:
            c = canvas.Canvas(output_path, pagesize=landscape(A4))
            width, height = landscape(A4)
            
            # Couleurs
            gold_color = HexColor("#D4AF37")
            blue_color = HexColor("#1A365D")
            
            # --- Cadre Décoratif ---
            # Cadre extérieur (Bleu)
            c.setStrokeColor(blue_color)
            c.setLineWidth(5)
            c.rect(1*cm, 1*cm, width-2*cm, height-2*cm)
            
            # Cadre intérieur (Or)
            c.setStrokeColor(gold_color)
            c.setLineWidth(3)
            c.rect(1.5*cm, 1.5*cm, width-3*cm, height-3*cm)
            
            # --- En-tête ---
            c.setFillColor(blue_color)
            c.setFont("Helvetica-Bold", 36)
            c.drawCentredString(width/2, height - 5*cm, "CERTIFICAT D'EXCELLENCE")
            
            c.setFillColor(gold_color)
            c.setFont("Helvetica-Bold", 24)
            c.drawCentredString(width/2, height - 6.5*cm, "LECTEUR DU MOIS")
            
            # --- Corps du certificat ---
            c.setFillColor(HexColor("#2D3748"))
            c.setFont("Helvetica", 16)
            c.drawCentredString(width/2, height - 8.5*cm, "Ce certificat est fièrement décerné à")
            
            # Nom du gagnant
            # Règle : 2 premiers mots du prénom en entier, le reste en initiale.
            # Tronquer si dépassement de bord.
            nom = data.get('nom', '')
            prenom = data.get('prenom', '')
            max_name_width = width - 6*cm  # Marge de 3cm de chaque côté
            
            nom_complet = self._format_and_fit_name(c, nom, prenom, "Helvetica-Bold", 30, max_name_width)
            
            c.setFillColor(blue_color)
            c.setFont("Helvetica-Bold", 30)
            c.drawCentredString(width/2, height - 10.5*cm, nom_complet)


            
            # Texte de félicitations
            total = data.get('total_emprunts', 0)
            c.setFillColor(HexColor("#4A5568"))
            c.setFont("Helvetica", 18)
            text = f"Pour avoir démontré une passion exceptionnelle pour la lecture"
            c.drawCentredString(width/2, height - 12.5*cm, text)
            
            c.setFont("Helvetica-Bold", 18)
            text_stats = f"avec {total} livres empruntés ce mois-ci."
            c.drawCentredString(width/2, height - 13.5*cm, text_stats)
            
            # --- Pied de page ---
            date_str = datetime.now().strftime("%d/%m/%Y")
            
            # Date
            c.setFont("Helvetica", 14)
            c.setFillColor(HexColor("#2D3748"))
            c.drawString(4*cm, 4*cm, f"Date : {date_str}")
            c.line(4*cm, 3.8*cm, 9*cm, 3.8*cm)
            
            # Signature
            c.drawString(width - 9*cm, 4*cm, "Signature du Bibliothécaire")
            c.line(width - 9*cm, 3.8*cm, width - 4*cm, 3.8*cm)
            
            # Sceau (Simulation par un cercle)
            c.setStrokeColor(gold_color)
            c.setLineWidth(2)
            c.circle(width/2, 4*cm, 1.5*cm)
            c.setFont("Helvetica-Bold", 10)
            c.setFillColor(gold_color)
            c.drawCentredString(width/2, 4*cm, "OFFICIEL")
            
            c.save()
            logger.info(f"Certificat généré avec succès : {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Erreur génération certificat: {e}")
            return False

    def _format_and_fit_name(self, c, nom, prenom, font_name, font_size, max_width):
        """
        Formate le nom : 
        1. Essaie d'afficher 2 premiers mots du prénom entiers, le reste en initiales.
        2. Si trop long, passe TOUT le prénom en initiales.
        3. Si encore trop long, tronque.
        """
        # --- Stratégie 1 : Préférée (2 mots entiers) ---
        prenom_parts = prenom.strip().split()
        preferred_parts = []
        for i, part in enumerate(prenom_parts):
            if i < 2:
                preferred_parts.append(part)
            else:
                preferred_parts.append(f"{part[0]}.")
        
        full_name_preferred = f"{nom.strip().upper()} {' '.join(preferred_parts).upper()}"
        
        if c.stringWidth(full_name_preferred, font_name, font_size) <= max_width:
            return full_name_preferred

        # --- Stratégie 2 : Fallback (Tout en initiales) ---
        fallback_parts = [f"{part[0]}." for part in prenom_parts]
        full_name_fallback = f"{nom.strip().upper()} {' '.join(fallback_parts).upper()}"
        
        if c.stringWidth(full_name_fallback, font_name, font_size) <= max_width:
            return full_name_fallback
            
        # --- Stratégie 3 : Tronquer le fallback (si même les initiales dépassent) ---
        # On construit progressivement avec les initiales
        current_text = nom.strip().upper()
        if c.stringWidth(current_text, font_name, font_size) > max_width:
             return current_text # Même le nom est trop long, on rend juste le nom

        for part in fallback_parts:
            test_text = f"{current_text} {part.upper()}"
            if c.stringWidth(test_text, font_name, font_size) <= max_width:
                current_text = test_text
            else:
                break
                
        return current_text
