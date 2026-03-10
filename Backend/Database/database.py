# database.py
"""Modèles de données pour l'application de gestion de bibliothèque.
Utilise SQLite avec durcissement sécurité AppSec."""

import sqlite3
import os
import sys
import stat
from pathlib import Path

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

# ──────────────────────────────────────────────
# CWE-22 : Validation stricte du chemin DB
# ──────────────────────────────────────────────
def _validate_db_path(db_path: str) -> str:
    """Valide et normalise le chemin de la base de données.
    Empêche le path traversal (CWE-22)."""
    resolved = os.path.realpath(os.path.abspath(db_path))

    if not resolved.endswith('.db'):
        raise SecurityError(
            "Extension de fichier de base de données invalide"
        )

    # Interdire les caractères suspects
    basename = os.path.basename(resolved)
    if any(c in basename for c in ['..', '\x00', '|', ';', '&']):
        raise SecurityError(
            "Caractères interdits dans le nom de la base de données"
        )

    return resolved


class SecurityError(Exception):
    """Exception levée pour les violations de sécurité."""
    pass


# ──────────────────────────────────────────────
# CWE-404 / CWE-362 : Connexion sécurisée
# ──────────────────────────────────────────────
class SecureConnection:
    """Gestionnaire de contexte pour connexions SQLite durcies.
    
    Corrige :
      - CWE-404  : fermeture garantie même en cas d'exception
      - CWE-284  : PRAGMA foreign_keys activé
      - CWE-362  : timeout + WAL mode
      - CWE-459  : secure_delete activé
    """

    def __init__(self, db_path: str, timeout: int = 10):
        self.db_path = db_path
        self.timeout = timeout
        self.conn = None

    def __enter__(self) -> sqlite3.Connection:
        self.conn = sqlite3.connect(
            self.db_path,
            timeout=self.timeout,
            isolation_level='DEFERRED'
        )

        cursor = self.conn.cursor()

        # CWE-284 : Activer les contraintes de clés étrangères
        cursor.execute("PRAGMA foreign_keys = ON;")

        # CWE-459 : Écraser les données supprimées avec des zéros
        cursor.execute("PRAGMA secure_delete = ON;")

        # CWE-362 : Mode WAL pour la concurrence
        cursor.execute("PRAGMA journal_mode = WAL;")

        # Durcissement supplémentaire
        cursor.execute("PRAGMA trusted_schema = OFF;")
        cursor.execute("PRAGMA cell_size_check = ON;")

        # Vérifier que foreign_keys est bien activé
        result = cursor.execute("PRAGMA foreign_keys;").fetchone()
        if result[0] != 1:
            raise SecurityError("Impossible d'activer PRAGMA foreign_keys")

        cursor.close()
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.conn:
            if exc_type is None:
                self.conn.commit()
            else:
                self.conn.rollback()
                logger.error("Transaction annulée suite à une erreur")
            self.conn.close()
            self.conn = None
        return False  # Ne pas supprimer l'exception


# ──────────────────────────────────────────────
# CWE-732 : Permissions fichier restrictives
# ──────────────────────────────────────────────
def _secure_file_permissions(file_path: str):
    """Applique des permissions restrictives sur le fichier DB.
    Owner read/write uniquement (600). Corrige CWE-732."""
    try:
        if os.path.exists(file_path):
            os.chmod(file_path, stat.S_IRUSR | stat.S_IWUSR)  # 0o600
            logger.info("Permissions sécurisées appliquées sur la base de données")
    except OSError as e:
        logger.warning(f"Impossible de restreindre les permissions : erreur OS")


def _secure_makedirs(dir_path: str):
    """Crée le répertoire avec des permissions restrictives (CWE-250)."""
    if not os.path.exists(dir_path):
        os.makedirs(dir_path, mode=0o700, exist_ok=True)
        logger.info("Répertoire de données créé avec permissions restreintes")


# ──────────────────────────────────────────────
# Création des tables
# ──────────────────────────────────────────────
_TABLE_DEFINITIONS = [
    # ── Table eleves ──
    """
    CREATE TABLE IF NOT EXISTS eleves (
        id_eleve INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        sexe TEXT CHECK(sexe IN ('masculin', 'féminin')) NOT NULL,
        numero_telephone TEXT,
        numero_telephone_second TEXT,
        nom_parent TEXT NOT NULL,
        prenom_parent TEXT NOT NULL,
        numero_telephone_parent TEXT NOT NULL,
        numero_telephone_parent_second TEXT,
        date_inscription DATETIME NOT NULL,
        date_expiration DATETIME NOT NULL,
        statut_compte TEXT CHECK(statut_compte IN ('actif', 'suspendu', 'inactif'))
            NOT NULL DEFAULT 'actif',
        photo_profil TEXT,
        traitee_par TEXT NOT NULL,
        inscrit_sur TEXT CHECK(inscrit_sur IN ('android', 'ios', 'carte physique'))
            NOT NULL DEFAULT 'carte physique',
        qr_code TEXT NOT NULL,
        est_anonymise TEXT CHECK(est_anonymise IN ('Oui', 'Non'))
            NOT NULL DEFAULT 'Non'
    );
    """,

    # ── Table classes ──
    """
    CREATE TABLE IF NOT EXISTS classes (
        id_classe INTEGER PRIMARY KEY AUTOINCREMENT,
        id_utilisateur_second INTEGER,
        nom_classe TEXT NOT NULL,
        numero_classe TEXT NOT NULL,
        FOREIGN KEY (id_utilisateur_second) REFERENCES eleves(id_eleve)
            ON DELETE SET NULL ON UPDATE CASCADE
    );
    """,

    # ── Table utilisateurs ──
    """
    CREATE TABLE IF NOT EXISTS utilisateurs (
        id_utilisateur INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        sexe TEXT CHECK(sexe IN ('masculin', 'féminin')) NOT NULL,
        numero_telephone TEXT NOT NULL,
        numero_telephone_second TEXT,
        nom_proche_urgence TEXT,
        numero_telephone_proche TEXT,
        numero_telephone_proche_second TEXT,
        type_utilisateur TEXT CHECK(type_utilisateur IN ('enseignant', 'personnel'))
            NOT NULL,
        date_inscription DATETIME NOT NULL,
        date_expiration DATETIME NOT NULL,
        statut_compte TEXT CHECK(statut_compte IN ('actif', 'suspendu', 'inactif'))
            NOT NULL DEFAULT 'actif',
        photo_profil TEXT,
        traitee_par TEXT NOT NULL,
        inscrit_sur TEXT CHECK(inscrit_sur IN ('android', 'ios', 'carte physique'))
            NOT NULL DEFAULT 'carte physique',
        qr_code TEXT NOT NULL,
        est_anonymise TEXT CHECK(est_anonymise IN ('Oui', 'Non'))
            NOT NULL DEFAULT 'Non'
    );
    """,

    # ── Table departements ──
    """
    CREATE TABLE IF NOT EXISTS departements (
        id_departement INTEGER PRIMARY KEY AUTOINCREMENT,
        id_personnel INTEGER,
        role_administrative TEXT NOT NULL,
        FOREIGN KEY (id_personnel) REFERENCES utilisateurs(id_utilisateur)
            ON DELETE SET NULL ON UPDATE CASCADE
    );
    """,

    # ── Table admins ──
    """
    CREATE TABLE IF NOT EXISTS admins (
        id_admin INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        sexe TEXT CHECK(sexe IN ('masculin', 'féminin')) NOT NULL,
        email TEXT NOT NULL,
        email_second TEXT,
        numero_telephone TEXT NOT NULL,
        numero_telephone_second TEXT,
        date_inscription DATETIME NOT NULL,
        date_expiration DATETIME NOT NULL,
        num_cni TEXT NOT NULL,
        num_nni TEXT NOT NULL,
        statut_compte TEXT CHECK(statut_compte IN ('actif', 'suspendu', 'inactif'))
            NOT NULL DEFAULT 'actif',
        photo_profil TEXT,
        traitee_par TEXT NOT NULL,
        inscrit_sur TEXT CHECK(inscrit_sur IN ('android', 'ios', 'carte physique'))
            NOT NULL DEFAULT 'carte physique',
        qr_code TEXT NOT NULL,
        est_anonymise TEXT CHECK(est_anonymise IN ('Oui', 'Non'))
            NOT NULL DEFAULT 'Non'
    );
    """,

    # ── Table bibliothecaires ──
    """
    CREATE TABLE IF NOT EXISTS bibliothecaires (
        id_bibliothecaire INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        prenom TEXT NOT NULL,
        sexe TEXT CHECK(sexe IN ('masculin', 'féminin')) NOT NULL,
        email TEXT NOT NULL,
        email_second TEXT,
        numero_telephone TEXT NOT NULL,
        numero_telephone_second TEXT,
        mot_de_passe_hash TEXT NOT NULL,
        date_inscription DATETIME NOT NULL,
        date_suppression DATETIME,
        num_cni TEXT NOT NULL,
        num_nni TEXT NOT NULL,
        photo_profil TEXT
    );
    """,

    # ── Table ressources ──
    """
    CREATE TABLE IF NOT EXISTS ressources (
        id_ressource INTEGER PRIMARY KEY AUTOINCREMENT,
        titre TEXT NOT NULL,
        auteur TEXT NOT NULL,
        type_ressource TEXT CHECK(type_ressource IN
            ('livre', 'periodique', 'DVD', 'CD', 'ressource numérique')) NOT NULL,
        genre TEXT NOT NULL,
        public_cible TEXT NOT NULL,
        date_enregistrement DATE NOT NULL,
        description TEXT,
        url_cover TEXT,
        statut_general TEXT CHECK(statut_general IN
            ('disponible', 'emprunté', 'hors usage', 'reservé'))
            NOT NULL DEFAULT 'disponible',
        qr_code TEXT NOT NULL,
        etat_physique TEXT CHECK(etat_physique IN
            ('neuf', 'bon', 'moyen', 'mauvais')) NOT NULL DEFAULT 'neuf',
        date_mise_en_circulation DATE NOT NULL,
        localisation TEXT NOT NULL,
        desherbage TEXT,
        traitee_par TEXT NOT NULL,
        prix REAL
    );
    """,

    # ── Table emprunts ──
    """
    CREATE TABLE IF NOT EXISTS emprunts (
        id_emprunt INTEGER PRIMARY KEY AUTOINCREMENT,
        ressource_id INTEGER NOT NULL,
        utilisateur_id INTEGER,
        eleve_id INTEGER,
        admin_id INTEGER,
        date_emprunt DATETIME,
        date_retour_prevue DATETIME,
        date_retour_effective DATETIME,
        date_d_amende DATETIME,
        date_de_remboursement DATETIME,
        statut TEXT CHECK(statut IN
            ('actif', 'retourné', 'en retard', 'remboursé', 'amendé'))
            DEFAULT 'actif',
        prolongations_effectuees INTEGER DEFAULT 0,
        traitee_par TEXT NOT NULL,
        donnee_scannee TEXT CHECK(donnee_scannee IN ('oui', 'non')),
        FOREIGN KEY (ressource_id) REFERENCES ressources(id_ressource)
            ON DELETE RESTRICT ON UPDATE CASCADE,
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id_utilisateur)
            ON DELETE SET NULL ON UPDATE CASCADE,
        FOREIGN KEY (admin_id) REFERENCES admins(id_admin)
            ON DELETE SET NULL ON UPDATE CASCADE,
        FOREIGN KEY (eleve_id) REFERENCES eleves(id_eleve)
            ON DELETE SET NULL ON UPDATE CASCADE
    );
    """,

    # ── Table reservations ──
    """
    CREATE TABLE IF NOT EXISTS reservations (
        id_reservation INTEGER PRIMARY KEY AUTOINCREMENT,
        ressource_id INTEGER NOT NULL,
        utilisateur_id INTEGER,
        eleve_id INTEGER,
        admin_id INTEGER,
        date_reservation DATETIME,
        date_expiration_reservation DATETIME,
        date_annulation_reservation DATETIME,
        date_validation_reservation DATETIME,
        position_file INTEGER,
        prolongations_effectuees INTEGER DEFAULT 0,
        statut TEXT CHECK(statut IN
            ('en cours', 'annulée', 'expirée', 'validée'))
            NOT NULL DEFAULT 'en cours',
        traitee_par TEXT NOT NULL,
        donnee_scannee TEXT CHECK(donnee_scannee IN ('oui', 'non')),
        FOREIGN KEY (ressource_id) REFERENCES ressources(id_ressource)
            ON DELETE RESTRICT ON UPDATE CASCADE,
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id_utilisateur)
            ON DELETE SET NULL ON UPDATE CASCADE,
        FOREIGN KEY (admin_id) REFERENCES admins(id_admin)
            ON DELETE SET NULL ON UPDATE CASCADE,
        FOREIGN KEY (eleve_id) REFERENCES eleves(id_eleve)
            ON DELETE SET NULL ON UPDATE CASCADE
    );
    """,

    # ── Table amendes ──
    """
    CREATE TABLE IF NOT EXISTS amendes (
        id_amende INTEGER PRIMARY KEY AUTOINCREMENT,
        utilisateur_id INTEGER,
        ressource INTEGER NOT NULL,
        eleve_id INTEGER,
        admin_id INTEGER,
        emprunt_id INTEGER NOT NULL,
        montant REAL,
        date_emission DATETIME,
        date_paiement DATETIME,
        motif TEXT CHECK(motif IN
            ('retard de livre', 'perte de livre',
             'degat quasi du livre', 'degat total du livre')),
        description TEXT,
        statut TEXT CHECK(statut IN ('impayée', 'payée', 'pas payant'))
            DEFAULT 'impayée',
        traitee_par TEXT NOT NULL,
        donnee_scannee TEXT CHECK(donnee_scannee IN ('oui', 'non')),
        FOREIGN KEY (utilisateur_id) REFERENCES utilisateurs(id_utilisateur)
            ON DELETE SET NULL ON UPDATE CASCADE,
        FOREIGN KEY (ressource) REFERENCES ressources(id_ressource)
            ON DELETE RESTRICT ON UPDATE CASCADE,
        FOREIGN KEY (emprunt_id) REFERENCES emprunts(id_emprunt)
            ON DELETE RESTRICT ON UPDATE CASCADE,
        FOREIGN KEY (admin_id) REFERENCES admins(id_admin)
            ON DELETE SET NULL ON UPDATE CASCADE,
        FOREIGN KEY (eleve_id) REFERENCES eleves(id_eleve)
            ON DELETE SET NULL ON UPDATE CASCADE
    );
    """,

    # ── Table fichiers ──
    """
    CREATE TABLE IF NOT EXISTS fichiers (
        id_fichier INTEGER PRIMARY KEY AUTOINCREMENT,
        nom_fichier TEXT NOT NULL,
        chemin_fichier TEXT NOT NULL,
        type_de_fichier TEXT NOT NULL,
        date_ajout DATETIME,
        traitee_par TEXT NOT NULL,
        utilite TEXT NOT NULL
    );
    """,
]

# ──────────────────────────────────────────────
# Index (liste déclarative, pas de SQL dynamique)
# ──────────────────────────────────────────────
_INDEX_DEFINITIONS = [
    # eleves
    "CREATE INDEX IF NOT EXISTS idx_eleves_nom_prenom ON eleves(nom, prenom);",
    "CREATE INDEX IF NOT EXISTS idx_eleves_telephone ON eleves(numero_telephone);",
    "CREATE INDEX IF NOT EXISTS idx_eleves_statut ON eleves(statut_compte);",
    "CREATE INDEX IF NOT EXISTS idx_eleves_date_expiration ON eleves(date_expiration);",
    "CREATE INDEX IF NOT EXISTS idx_eleves_qrcode ON eleves(qr_code);",
    # classes
    "CREATE INDEX IF NOT EXISTS idx_classes_nom ON classes(nom_classe, numero_classe);",
    "CREATE INDEX IF NOT EXISTS idx_classes_utilisateur_second ON classes(id_utilisateur_second);",
    # utilisateurs
    "CREATE INDEX IF NOT EXISTS idx_utilisateurs_nom_prenom ON utilisateurs(nom, prenom);",
    "CREATE INDEX IF NOT EXISTS idx_utilisateurs_telephone ON utilisateurs(numero_telephone);",
    "CREATE INDEX IF NOT EXISTS idx_utilisateurs_type ON utilisateurs(type_utilisateur);",
    "CREATE INDEX IF NOT EXISTS idx_utilisateurs_statut ON utilisateurs(statut_compte);",
    "CREATE INDEX IF NOT EXISTS idx_utilisateurs_date_expiration ON utilisateurs(date_expiration);",
    "CREATE INDEX IF NOT EXISTS idx_utilisateurs_qrcode ON utilisateurs(qr_code);",
    # departements
    "CREATE INDEX IF NOT EXISTS idx_departements_personnel ON departements(id_personnel);",
    "CREATE INDEX IF NOT EXISTS idx_departements_role ON departements(role_administrative);",
    # admins
    "CREATE INDEX IF NOT EXISTS idx_admins_nom_prenom ON admins(nom, prenom);",
    "CREATE INDEX IF NOT EXISTS idx_admins_email ON admins(email);",
    "CREATE INDEX IF NOT EXISTS idx_admins_telephone ON admins(numero_telephone);",
    "CREATE INDEX IF NOT EXISTS idx_admins_statut ON admins(statut_compte);",
    "CREATE INDEX IF NOT EXISTS idx_admins_cni ON admins(num_cni);",
    "CREATE INDEX IF NOT EXISTS idx_admins_nni ON admins(num_nni);",
    # bibliothecaires
    "CREATE INDEX IF NOT EXISTS idx_bibliothecaires_nom_prenom ON bibliothecaires(nom, prenom);",
    "CREATE INDEX IF NOT EXISTS idx_bibliothecaires_email ON bibliothecaires(email);",
    "CREATE INDEX IF NOT EXISTS idx_bibliothecaires_telephone ON bibliothecaires(numero_telephone);",
    # ressources
    "CREATE INDEX IF NOT EXISTS idx_ressources_titre_auteur ON ressources(titre, auteur);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_type ON ressources(type_ressource);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_genre ON ressources(genre);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_public ON ressources(public_cible);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_statut ON ressources(statut_general);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_localisation ON ressources(localisation);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_date_circulation ON ressources(date_mise_en_circulation);",
    "CREATE INDEX IF NOT EXISTS idx_ressources_qrcode ON ressources(qr_code);",
    # emprunts
    "CREATE INDEX IF NOT EXISTS idx_emprunts_ressource ON emprunts(ressource_id);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_utilisateur ON emprunts(utilisateur_id);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_eleve ON emprunts(eleve_id);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_admin ON emprunts(admin_id);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_date_emprunt ON emprunts(date_emprunt);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_date_retour_prevue ON emprunts(date_retour_prevue);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_statut ON emprunts(statut);",
    "CREATE INDEX IF NOT EXISTS idx_emprunts_traitee_par ON emprunts(traitee_par);",
    # reservations
    "CREATE INDEX IF NOT EXISTS idx_reservations_ressource ON reservations(ressource_id);",
    "CREATE INDEX IF NOT EXISTS idx_reservations_utilisateur ON reservations(utilisateur_id);",
    "CREATE INDEX IF NOT EXISTS idx_reservations_eleve ON reservations(eleve_id);",
    "CREATE INDEX IF NOT EXISTS idx_reservations_admin ON reservations(admin_id);",
    "CREATE INDEX IF NOT EXISTS idx_reservations_date ON reservations(date_reservation);",
    "CREATE INDEX IF NOT EXISTS idx_reservations_statut ON reservations(statut);",
    # amendes
    "CREATE INDEX IF NOT EXISTS idx_amendes_utilisateur ON amendes(utilisateur_id);",
    "CREATE INDEX IF NOT EXISTS idx_amendes_eleve ON amendes(eleve_id);",
    "CREATE INDEX IF NOT EXISTS idx_amendes_admin ON amendes(admin_id);",
    "CREATE INDEX IF NOT EXISTS idx_amendes_emprunt ON amendes(emprunt_id);",
    "CREATE INDEX IF NOT EXISTS idx_amendes_ressource ON amendes(ressource);",
    "CREATE INDEX IF NOT EXISTS idx_amendes_statut ON amendes(statut);",
    # fichiers
    "CREATE INDEX IF NOT EXISTS idx_fichiers_traitee_par ON fichiers(traitee_par);",
    "CREATE INDEX IF NOT EXISTS idx_fichiers_utilite ON fichiers(utilite);",
]


# ──────────────────────────────────────────────
# Fonctions publiques
# ──────────────────────────────────────────────
def create_tables(db_path: str) -> None:
    """Crée toutes les tables de la base de données de manière sécurisée."""
    validated_path = _validate_db_path(db_path)

    _secure_makedirs(os.path.dirname(validated_path))

    try:
        with SecureConnection(validated_path) as conn:
            cursor = conn.cursor()

            for ddl in _TABLE_DEFINITIONS:
                cursor.execute(ddl)

            cursor.close()

        # CWE-732 : permissions restrictives après création
        _secure_file_permissions(validated_path)

        logger.info("Tables créées et vérifiées avec succès")

    except sqlite3.Error:
        logger.error("Erreur lors de la création des tables")
        raise
    except SecurityError:
        logger.error("Violation de sécurité lors de la création des tables")
        raise
    except Exception:
        logger.error("Erreur inattendue lors de la création des tables")
        raise


def create_indexes(db_path: str) -> None:
    """Crée tous les index nécessaires de manière sécurisée."""
    validated_path = _validate_db_path(db_path)

    try:
        with SecureConnection(validated_path) as conn:
            cursor = conn.cursor()

            for idx_sql in _INDEX_DEFINITIONS:
                cursor.execute(idx_sql)

            cursor.close()

        logger.info("Tous les index ont été créés avec succès")

    except sqlite3.Error:
        logger.error("Erreur lors de la création des index")
        raise
    except Exception:
        logger.error("Erreur inattendue lors de la création des index")
        raise


def verify_integrity(db_path: str) -> bool:
    """Vérifie l'intégrité de la base de données (CWE-477)."""
    validated_path = _validate_db_path(db_path)

    try:
        with SecureConnection(validated_path) as conn:
            cursor = conn.cursor()
            result = cursor.execute("PRAGMA integrity_check;").fetchone()
            cursor.close()

            if result[0] == 'ok':
                logger.info("Vérification d'intégrité réussie")
                return True
            else:
                logger.error("Échec de la vérification d'intégrité")
                return False

    except sqlite3.Error:
        logger.error("Erreur lors de la vérification d'intégrité")
        return False


def initialize_database(db_path: str) -> None:
    """Point d'entrée unique pour l'initialisation sécurisée complète."""
    logger.info("Initialisation sécurisée de la base de données...")

    create_tables(db_path)
    create_indexes(db_path)

    if not verify_integrity(db_path):
        raise SecurityError("La base de données a échoué au contrôle d'intégrité")

    logger.info("Base de données initialisée avec succès")


# ──────────────────────────────────────────────
# CWE-665 : Plus d'exécution automatique à l'import
# ──────────────────────────────────────────────
DB_PATH = get_database_path()

if __name__ == "__main__":
    initialize_database(DB_PATH)