
import sqlite3
import os
import sys
from pathlib import Path

# Ajouter le chemin racine pour les imports
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from Backend.Utils.logger import logger
from Backend.Utils.paths import get_database_path

DB_PATH = get_database_path()

class RecommendationEngine:
    """
    Moteur de recommandation hors-ligne basé sur l'analyse SQL des co-occurrences d'emprunts.
    Principe : "Les utilisateurs ayant emprunté le livre A ont aussi emprunté le livre B"
    """

    def __init__(self):
        self.db_path = DB_PATH

    def get_recommendations_for_resource(self, resource_id, limit=5):
        """
        Retourne une liste de livres recommandés basés sur un livre donné.
        Algorithme : Item-based Collaborative Filtering (via Co-occurrence SQL).
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # 1. Trouver les utilisateurs qui ont emprunté ce livre
            # 2. Trouver les autres livres empruntés par ces mêmes utilisateurs
            # 3. Compter la fréquence de ces autres livres et trier
            
            # Note: On exclut le livre lui-même (e.ressource_id != ?)
            query = """
                SELECT r.id_ressource, r.titre, r.auteur, COUNT(e2.ressource_id) as frequency
                FROM emprunts e1
                JOIN emprunts e2 ON e1.utilisateur_id = e2.utilisateur_id 
                                 OR e1.eleve_id = e2.eleve_id 
                                 OR e1.admin_id = e2.admin_id
                JOIN ressources r ON e2.ressource_id = r.id_ressource
                WHERE e1.ressource_id = ? 
                  AND e2.ressource_id != ?
                  AND (e1.utilisateur_id IS NOT NULL OR e1.eleve_id IS NOT NULL OR e1.admin_id IS NOT NULL)
                GROUP BY r.id_ressource, r.titre, r.auteur
                ORDER BY frequency DESC
                LIMIT ?
            """
            
            cursor.execute(query, (resource_id, resource_id, limit))
            recommendations = cursor.fetchall()
            
            # Formater le résultat : liste de dicts
            results = []
            for rec in recommendations:
                results.append({
                    "id": rec[0],
                    "titre": rec[1],
                    "auteur": rec[2],
                    "score": rec[3], # Nombre de co-occurrences
                    "type": "co-occurrence"
                })
                
            conn.close()
            
            # Si pas assez de résultats, compléter avec les "Top Populaires"
            if len(results) < limit:
                needed = limit - len(results)
                exclude_ids = [r["id"] for r in results] + [resource_id]
                top_picks = self.get_top_popular(limit=needed, exclude_ids=exclude_ids)
                results.extend(top_picks)

            return results

        except Exception as e:
            logger.error(f"Erreur Recommandations (Resource): {e}")
            return []

    def get_top_popular(self, limit=5, exclude_ids=None):
        """Retourne les livres les plus empruntés globalement (Fallback)"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if exclude_ids is None:
                exclude_ids = []
            
            placeholders = ','.join(['?'] * len(exclude_ids))
            query = f"""
                SELECT r.id_ressource, r.titre, r.auteur, COUNT(e.id_emprunt) as popularity
                FROM emprunts e
                JOIN ressources r ON e.ressource_id = r.id_ressource
                WHERE r.id_ressource NOT IN ({placeholders})
                GROUP BY r.id_ressource, r.titre, r.auteur
                ORDER BY popularity DESC
                LIMIT ?
            """
            
            params = exclude_ids + [limit]
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                results.append({
                    "id": row[0],
                    "titre": row[1],
                    "auteur": row[2],
                    "score": row[3],
                    "type": "populaire"
                })
                
            conn.close()
            return results
            
        except Exception as e:
            logger.error(f"Erreur Recommandations (Top): {e}")
            return []

    def get_user_monthly_stats(self):
        """
        Calcule les statistiques pour le 'Lecteur du Mois'.
        Retourne le top lecteur (Eleve ou Personnel).
        Critères: Nombre d'emprunts dans les 30 derniers jours.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # On cherche le top emprunteur sur le mois glissant
            # Pour simplifier, on joint eleves et utilisateurs avec UNION ALL
            # Attention: optimisation nécessaire si la base est énorme, mais ok pour local.
            
            # Note: SQLite date('now', '-30 days')
            
            query = """
                SELECT 
                    CASE 
                        WHEN e.eleve_id IS NOT NULL THEN el.nom
                        WHEN e.utilisateur_id IS NOT NULL THEN u.nom
                        WHEN e.admin_id IS NOT NULL THEN a.nom
                    END as nom,
                    CASE 
                        WHEN e.eleve_id IS NOT NULL THEN el.prenom
                        WHEN e.utilisateur_id IS NOT NULL THEN u.prenom
                        WHEN e.admin_id IS NOT NULL THEN a.prenom
                    END as prenom,
                    CASE 
                        WHEN e.eleve_id IS NOT NULL THEN 'Elève'
                        WHEN e.utilisateur_id IS NOT NULL THEN 'Personnel'
                        WHEN e.admin_id IS NOT NULL THEN 'Administrateur'
                    END as type_user,
                    COUNT(e.id_emprunt) as total_emprunts
                FROM emprunts e
                LEFT JOIN eleves el ON e.eleve_id = el.id_eleve
                LEFT JOIN utilisateurs u ON e.utilisateur_id = u.id_utilisateur
                LEFT JOIN admins a ON e.admin_id = a.id_admin
                WHERE e.date_emprunt >= date('now', '-30 days')
                GROUP BY 1, 2, 3
                ORDER BY total_emprunts DESC
                LIMIT 1
            """
            
            cursor.execute(query)
            result = cursor.fetchone()
            conn.close()
            
            if result:
                return {
                    "nom": result[0],
                    "prenom": result[1],
                    "type_user": result[2],
                    "total_emprunts": result[3]
                }
            return None

        except Exception as e:
            logger.error(f"Erreur Stats Lecteur du Mois: {e}")
            return None

    def get_recommendations_for_user(self, user_id, user_type, limit=5):
        """
        Recommande des livres pour un utilisateur spécifique basé sur son historique.
        1. Récupère les livres déjà lus.
        2. Trouve des livres similaires (Item-based) ou suggère des livres populaires non lus.
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Déterminer la colonne ID correcte
            id_col = "eleve_id"
            if user_type == "utilisateurs":
                id_col = "utilisateur_id"
            elif user_type == "admins":
                id_col = "admin_id"
                
            # 1. Récupérer les derniers livres empruntés par cet utilisateur
            query_history = f"""
                SELECT ressource_id FROM emprunts 
                WHERE {id_col} = ? 
                ORDER BY date_emprunt DESC 
                LIMIT 3
            """
            cursor.execute(query_history, (user_id,))
            last_books = [row[0] for row in cursor.fetchall()]
            
            if not last_books:
                # Aucun historique : Retourner les plus populaires
                return self.get_top_popular(limit)
                
            # 2. Pour chaque livre lu, trouver des recommandations
            # On utilise get_recommendations_for_resource pour chaque livre récent
            # et on agrège les résultats.
            
            aggregated_recos = {} # {id_ressource: {data, score}}
            
            for book_id in last_books:
                recos = self.get_recommendations_for_resource(book_id, limit=3)
                for rec in recos:
                    rid = rec['id']
                    # On évite de recommander des livres déjà lus (approximatif ici, idéalement faudrait filtrer tout l'historique)
                    if rid in last_books:
                        continue
                        
                    if rid not in aggregated_recos:
                        aggregated_recos[rid] = rec
                        aggregated_recos[rid]['score'] = 1 # Init score
                    else:
                        aggregated_recos[rid]['score'] += 1 # Boost si recommandé par plusieurs livres
            
            # Trier par score
            final_list = sorted(aggregated_recos.values(), key=lambda x: x['score'], reverse=True)
            
            conn.close()
            
            # Si vide, compléter par populaire
            if len(final_list) < limit:
                conn = sqlite3.connect(self.db_path) # Réouverture pour le fallback
                cursor = conn.cursor() # Nécessaire car get_top_popular ouvre sa propre connexion mais propre c'est mieux
                content_popular = self.get_top_popular(limit - len(final_list), exclude_ids=last_books + [r['id'] for r in final_list])
                final_list.extend(content_popular)
                conn.close()
                
            return final_list[:limit]

        except Exception as e:
            logger.error(f"Erreur Recommandations User: {e}")
            return []
