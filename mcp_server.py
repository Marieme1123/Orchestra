"""
Serveur MCP d'Orchestra : expose la base CRM à un agent IA sous forme d'outils.

Sécurité :
  - connexion en LECTURE SEULE : aucun outil ne peut modifier la base ;
  - requêtes paramétrées : pas d'injection SQL possible ;
  - emails masqués dans les réponses : minimisation des données (RGPD).
"""
import os
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from run_analyses import lire_requetes

DOSSIER = Path(__file__).parent
load_dotenv(DOSSIER / ".env")

# Les requêtes viennent de analyses.sql : une seule source de vérité
REQUETES = dict(lire_requetes(DOSSIER / "analyses.sql"))
LECTURE_SEULE = ToolAnnotations(readOnlyHint=True, destructiveHint=False)

mcp = MCPServer(
    "orchestra-crm",
    instructions="Outils d'analyse d'une base CRM marketing (campagnes, clients, achats). Lecture seule.",
)


def en_json(valeur):
    """Convertit les types PostgreSQL (montants, dates) en types JSON simples."""
    if isinstance(valeur, Decimal):
        return int(valeur) if valeur == valeur.to_integral_value() else float(valeur)
    if isinstance(valeur, (date, datetime)):
        return valeur.isoformat()
    return valeur


def executer(sql, params=None):
    """Exécute une requête en lecture seule et renvoie une liste de dictionnaires."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.read_only = True
        cur = conn.execute(sql, params)
        colonnes = [d.name for d in cur.description]
        return [{c: en_json(v) for c, v in zip(colonnes, ligne)} for ligne in cur.fetchall()]


def masquer_email(email):
    """gaelle.martin42@gmail.com -> g***@gmail.com"""
    if not email or "@" not in email:
        return email
    nom, domaine = email.strip().split("@", 1)
    return f"{nom[:1]}***@{domaine}"


@mcp.tool(annotations=LECTURE_SEULE)
def performance_campagnes() -> list[dict]:
    """Performance de chaque campagne marketing : envois, taux d'ouverture, taux de clic,
    taux de conversion (en %) et chiffre d'affaires (en euros), triées par chiffre d'affaires."""
    return executer(REQUETES["Performance des campagnes"])


@mcp.tool(annotations=LECTURE_SEULE)
def qualite_donnees() -> list[dict]:
    """Contrôles qualité de la base clients : emails invalides, doublons,
    villes manquantes, dates de naissance incohérentes."""
    return executer(REQUETES["Qualité des données clients"])


@mcp.tool(annotations=LECTURE_SEULE)
def controle_rgpd() -> list[dict]:
    """Campagnes email envoyées à des clients qui n'ont PAS donné leur consentement (opt-in).
    Une liste vide signifie qu'aucun problème n'a été détecté."""
    return executer(REQUETES["Contrôle RGPD : envois sans consentement"])


@mcp.tool(annotations=LECTURE_SEULE)
def performance_acquisition() -> list[dict]:
    """Nombre de clients, achats et chiffre d'affaires par client selon le canal d'acquisition."""
    return executer(REQUETES["Performance par canal d'acquisition"])


@mcp.tool(annotations=LECTURE_SEULE)
def historique_client(client_id: int) -> dict:
    """Fiche et historique d'un client à partir de son identifiant (id) :
    profil, campagnes reçues avec ouverture/clic, et achats."""
    profil = executer(
        """SELECT id, prenom, nom, email, ville, date_inscription::date AS inscription,
                  optin_email, canal_acquisition
           FROM clients WHERE id = %s""",
        (client_id,),  # paramètre séparé de la requête : pas d'injection SQL
    )
    if not profil:
        return {"erreur": f"Aucun client avec l'id {client_id}"}
    profil[0]["email"] = masquer_email(profil[0]["email"])

    campagnes = executer(
        """SELECT c.nom AS campagne, c.canal, e.statut,
                  EXISTS (SELECT 1 FROM ouvertures o WHERE o.envoi_id = e.id) AS ouvert,
                  EXISTS (SELECT 1 FROM clics k WHERE k.envoi_id = e.id)      AS clique
           FROM envois e JOIN campagnes c ON c.id = e.campagne_id
           WHERE e.client_id = %s ORDER BY e.date_envoi""",
        (client_id,),
    )
    achats = executer(
        """SELECT a.date_achat::date AS date, a.montant, COALESCE(c.nom, 'hors campagne') AS origine
           FROM achats a LEFT JOIN campagnes c ON c.id = a.campagne_id
           WHERE a.client_id = %s ORDER BY a.date_achat""",
        (client_id,),
    )
    return {"profil": profil[0], "campagnes_recues": campagnes, "achats": achats,
            "total_depense": round(sum(a["montant"] for a in achats), 2)}


if __name__ == "__main__":
    mcp.run()  # communication par stdio (entrée/sortie standard)