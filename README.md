# BookFlow Manager

## 📋 Description
**BookFlow Manager** est un système de gestion de bibliothèque premium, sécurisé et robuste, conçu pour les établissements scolaires et les institutions. Il offre une solution complète pour la gestion des ressources, des utilisateurs, des emprunts et des réservations, avec un accent particulier sur la sécurité des données et l'expérience utilisateur.

## 🚀 Fonctionnalités
- **Gestion des Ressources** : Suivi des livres, périodiques, DVD, CD et ressources numériques.
- **Gestion des Utilisateurs** : Gestion des élèves, enseignants, personnel et administrateurs avec authentification sécurisée.
- **Prêts et Circulation** : Processus simplifié pour l'emprunt, le retour, le renouvellement et le suivi des retards.
- **Sécurité Maximale** : 
    - Hachage des mots de passe avec PBKDF2/Bcrypt.
    - Journalisation (logging) durcie avec masquage des données sensibles (CWE-532).
    - Prévention de la traversée de répertoires (CWE-22).
    - Permissions de fichiers sécurisées et écritures atomiques.
- **Tableau de Bord et Analyses** : Statistiques en temps réel et aperçus visuels.
- **Génération de PDF** : Génération de certificats de lecteur officiel et de rapports.
- **Capture Photo** : Capture intégrée des photos de profil pour les utilisateurs.
- **Récupération Portable** : Récupération sécurisée des données à partir d'anciennes installations portables.

## 🛠️ Stack Technique
- **Langage** : Python 3.11+
- **Interface Graphique** : PySide6 (Qt pour Python)
- **Base de Données** : SQLite (Durcie avec paramètres de sécurité PRAGMA)
- **Sécurité** : Bcrypt, Loguru
- **Moteur PDF** : ReportLab
- **Vision par Ordinateur** : OpenCV, NumPy

## 📦 Prérequis
- Python 3.11 ou supérieur
- Windows 10/11 (64-bit recommandé)

## ⚙️ Installation
1. Cloner le dépôt :
   ```bash
   git clone https://github.com/BenSira99/BookFlowManager.git
   cd BookFlowManager
   ```
2. Créer et activer un environnement virtuel :
   ```bash
   python -m venv venv
   source venv/Scripts/activate  # Windows
   ```
3. Installer les dépendances :
   ```bash
   pip install -r requirements.txt
   ```

## 🔧 Configuration (.env)
L'application gère la plupart des configurations automatiquement. La base de données et les rapports sont stockés dans des dossiers système sécurisés (`AppData` sous Windows).

## 🏃 Lancement
Lancez l'application en utilisant le script d'entrée :
```bash
python main.py
```

## 🧪 Tests
Exécutez les tests avec pytest :
```bash
pytest tests/
```

## 📁 Structure du Projet
```text
BookFlow Manager/
├── Backend/          # Logique métier, base de données et utilitaires
├── Core/             # Cycle de vie et initialisation de l'application
├── Frontend/         # Vues UI, composants et ressources
├── Data/             # Ressources packagées (images, icônes)
├── main.py           # Point d'entrée de l'application
├── requirements.txt  # Dépendances du projet
└── README.md         # Documentation
```

## 🔒 Sécurité
Ce projet suit les meilleures pratiques de l'OWASP et corrige plusieurs vulnérabilités CWE (Common Weakness Enumeration), notamment les injections, les défauts de contrôle d'accès et les défaillances cryptographiques.

## 📄 Licence
Ce projet est sous licence **MIT** - voir le fichier [LICENSE](LICENSE) pour plus de détails.

## 👤 Auteur — BenSira99
**Ben Sira** - Ingénieur Senior Full-Stack, DevOps, Sécurité & IA.
[ligbandrohbensira@gmail.com](mailto:ligbandrohbensira@gmail.com)
