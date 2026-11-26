# Orchestra
# Orchestra — CRM Copilot

Mini-CRM marketing interrogeable en langage naturel : une base PostgreSQL de clients et de campagnes, des analyses SQL de performance, de qualité des données et de conformité RGPD, exposées à un agent IA (Gemini) via un serveur **MCP**.

> « Quelle campagne a le mieux marché ? » → l'agent appelle l'outil `performance_campagnes`, interroge la base en lecture seule et répond avec les vrais chiffres.

## Architecture

```mermaid
flowchart LR
    U[Utilisateur] -->|question en français| A[agent.py<br/>boucle agent]
    A <-->|choix de l'outil<br/>et réponse rédigée| G[Gemini API]
    A <-->|protocole MCP<br/>stdio| S[mcp_server.py<br/>5 outils]
    S -->|SQL en lecture seule| D[(PostgreSQL<br/>Neon, Francfort)]
    Q[analyses.sql] -.->|requêtes réutilisées| S
```

1. L'utilisateur pose une question.
2. Gemini reçoit la question et la liste des outils MCP, puis choisit le ou les outils utiles.
3. L'agent exécute l'outil sur le serveur MCP, qui interroge la base en lecture seule.
4. Le résultat repart à Gemini, qui rédige une réponse chiffrée et une recommandation.

## Modèle de données

Le schéma suit le parcours client : **campagne → envoi → ouverture → clic → achat**.

| Table | Contenu |
| --- | --- |
| `clients` | email, ville, date d'inscription, consentement (`optin_email`), canal d'acquisition |
| `campagnes` | nom, canal (email, SMS, push), segment, date |
| `envois` | campagne × client, statut (délivré, rebond, spam) |
| `ouvertures`, `clics` | interactions rattachées à un envoi |
| `achats` | montant, lié ou non à une campagne |

Clés étrangères, contraintes `CHECK` et `UNIQUE`, index sur les jointures. L'email n'est volontairement pas unique, pour pouvoir **détecter** les doublons.

## Données

10 000 clients fictifs générés avec Faker (`SEED = 42`, donc reproductibles), environ 25 000 envois, 8 700 ouvertures, 2 400 clics et 3 400 achats, chargés avec `COPY`.

Des défauts réalistes ont été ajoutés volontairement : doublons, emails invalides, villes manquantes, dates incohérentes, et une campagne envoyée à 60 clients sans consentement.

## Outils MCP

| Outil | Rôle |
| --- | --- |
| `performance_campagnes` | Taux d'ouverture, de clic, de conversion et chiffre d'affaires par campagne |
| `qualite_donnees` | Emails invalides, doublons, valeurs manquantes ou incohérentes |
| `controle_rgpd` | Envois email à des clients sans opt-in |
| `performance_acquisition` | Chiffre d'affaires par client selon le canal d'acquisition |
| `historique_client` | Fiche, campagnes reçues et achats d'un client (email masqué) |

## Résultats clés

| Constat | Chiffre |
| --- | --- |
| Meilleure campagne : relance panier | 21 % de clic, 8 570 € de CA |
| SMS : très ouvert, peu converti | 90 % d'ouverture, 0,9 % de conversion |
| Emails invalides | 346 |
| Clients en doublon | 324 |
| Envois sans consentement | 60 |

## Sécurité et RGPD

- **Secrets** dans `.env`, exclu de Git : aucun mot de passe ni clé d'API dans le code.
- **Lecture seule** : le serveur MCP et les analyses ne peuvent pas modifier la base.
- **Requêtes paramétrées** : pas d'injection SQL possible.
- **Minimisation** : les emails sont masqués dans les réponses de l'agent.
- **Hébergement en Europe** (Neon, Francfort) et **données fictives** uniquement.
- **Fiabilité** : nouveaux essais avec délai croissant et modèle de secours si l'API Gemini est saturée.

## Installation

```bash
git clone https://github.com/Marieme1123/Orchestra.git
cd Orchestra
pip install -r requirements.txt
```

Créer un fichier `.env` :

```
DATABASE_URL=postgresql://...
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-3.5-flash
GEMINI_MODEL_SECOURS=gemini-2.5-flash
```

## Utilisation

```bash
python test_connexion.py   # vérifier la connexion à la base
python create_tables.py    # créer les tables
python generate_data.py    # générer et charger les données
python run_analyses.py     # afficher les 5 analyses
python test_serveur.py     # tester le serveur MCP sans IA
python agent.py            # discuter avec l'agent
```

Exemples de questions : « Quelle campagne a le mieux marché ? », « Y a-t-il un problème RGPD ? », « Montre-moi le client 5759 ».

## Stack

Python · PostgreSQL (Neon) · psycopg · Faker · MCP (SDK Python) · Gemini API (google-genai)

## Pistes d'amélioration

- Tableau de bord Power BI branché sur la base.
- Contrôle qualité et RGPD qui bloque une campagne avant l'envoi.
- Segmentation RFM (récence, fréquence, montant) des clients.

---

Projet réalisé par Marième Mbaye Ndiaye.