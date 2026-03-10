"""
Script de démarrage principal pour BookFlow Manager.
Point d'entrée unique de l'application.
"""

import sys
import os

# Ajustement du chemin pour les imports
chemin_racine = os.path.dirname(os.path.abspath(__file__))
if chemin_racine not in sys.path:
    sys.path.insert(0, chemin_racine)

from Core.app import BookFlowManagerApp

def DemarrageApplication() -> None:
    """Lance l'application BookFlow Manager."""
    sys.exit(BookFlowManagerApp())

if __name__ == "__main__":
    DemarrageApplication()
