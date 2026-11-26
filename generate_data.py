"""
Génère des données CRM réalistes (avec défauts volontaires) et les charge dans Neon.

Défauts volontaires, pour l'analyse qualité :
  - ~3 % de clients en doublon (même email, casse ou espaces différents)
  - ~2 % d'emails invalides (sans @, sans domaine, vides...)
  - quelques villes manquantes et dates de naissance incohérentes
  - une campagne envoyée par erreur à des clients SANS opt-in (problème RGPD)
"""
import os
import random
import unicodedata
from datetime import datetime, timedelta, timezone

import psycopg
from dotenv import load_dotenv
from faker import Faker

SEED = 42
N_CLIENTS = 10_000
random.seed(SEED)
Faker.seed(SEED)
fake = Faker("fr_FR")

DEBUT = datetime(2024, 1, 1, tzinfo=timezone.utc)
FIN = datetime(2026, 10, 31, tzinfo=timezone.utc)

DOMAINES = ["gmail.com", "yahoo.fr", "hotmail.fr", "orange.fr", "outlook.fr", "free.fr"]
CANAUX_ACQUISITION = ["site web", "magasin", "réseaux sociaux", "parrainage", "jeu concours"]


def date_entre(debut, fin):
    return debut + (fin - debut) * random.random()


def sans_accents(texte):
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return texte.lower().replace(" ", "").replace("'", "")


def email_valide(prenom, nom):
    return f"{sans_accents(prenom)}.{sans_accents(nom)}{random.randint(1, 999)}@{random.choice(DOMAINES)}"


def email_invalide(email):
    defaut = random.choice(["sans_arobase", "sans_domaine", "double_arobase", "vide", "null"])
    if defaut == "sans_arobase":
        return email.replace("@", "")
    if defaut == "sans_domaine":
        return email.split("@")[0] + "@gmail"
    if defaut == "double_arobase":
        return email.replace("@", "@@")
    if defaut == "vide":
        return ""
    return None


def est_valide(email):
    if not email or email.count("@") != 1:
        return False
    domaine = email.split("@")[1]
    return "." in domaine


# ---------------------------------------------------------------- clients
def generer_clients():
    clients = []
    for i in range(1, N_CLIENTS + 1):
        if clients and random.random() < 0.03:
            # Doublon : on recopie un client existant avec un email "presque" identique
            original = random.choice(clients)
            email = original[1]
            if email:
                email = random.choice([email.upper(), f" {email} ", email.capitalize()])
            ville = original[4] if random.random() < 0.5 else fake.city()
            clients.append((i, email, original[2], original[3], ville, original[5],
                            date_entre(original[6], FIN), original[7], random.choice(CANAUX_ACQUISITION)))
            continue

        prenom, nom = fake.first_name(), fake.last_name()
        email = email_valide(prenom, nom)
        if random.random() < 0.02:
            email = email_invalide(email)

        ville = fake.city() if random.random() > 0.04 else None
        naissance = fake.date_of_birth(minimum_age=18, maximum_age=80)
        if random.random() < 0.005:
            naissance = naissance.replace(year=2030)  # date dans le futur : incohérente

        clients.append((i, email, prenom, nom, ville, naissance,
                        date_entre(DEBUT, FIN), random.random() < 0.65,
                        random.choice(CANAUX_ACQUISITION)))
    return clients


# ---------------------------------------------------------------- campagnes
CAMPAGNES = [
    # nom, canal, objet, segment, date, taux d'ouverture, taux de clic
    ("Soldes d'été", "email", "Jusqu'à -50 % sur toute la collection", "tous", datetime(2026, 6, 24, 9), 0.32, 0.12),
    ("Rentrée", "email", "Votre sélection rentrée est arrivée", "tous", datetime(2026, 8, 28, 10), 0.24, 0.08),
    ("Programme fidélité", "email", "Vos points vous attendent", "clients fidèles", datetime(2026, 9, 10, 18), 0.41, 0.15),
    ("Relance panier", "email", "Vous avez oublié quelque chose ?", "paniers abandonnés", datetime(2026, 9, 22, 20), 0.45, 0.20),
    ("Nouveautés automne", "email", "La collection automne est en ligne", "tous", datetime(2026, 10, 3, 9), 0.21, 0.06),
    ("Flash SMS", "sms", "-20 % ce week-end avec le code FLASH20", "tous", datetime(2026, 10, 11, 12), 0.90, 0.05),
    ("Appli mobile", "push", "Votre offre exclusive dans l'appli", "utilisateurs appli", datetime(2026, 10, 18, 19), 0.15, 0.04),
    ("Black Friday teaser", "email", "Préparez-vous : Black Friday arrive", "tous", datetime(2026, 10, 28, 8), 0.28, 0.10),
]
CAMPAGNE_ERREUR_RGPD = "Nouveautés automne"


def generer_campagnes():
    return [(i, nom, canal, objet, segment, date.replace(tzinfo=timezone.utc))
            for i, (nom, canal, objet, segment, date, _, _) in enumerate(CAMPAGNES, start=1)]


# ---------------------------------------------------------------- envois, ouvertures, clics, achats
def generer_activite(clients, campagnes):
    envois, ouvertures, clics, achats = [], [], [], []
    envoi_id = ouverture_id = clic_id = achat_id = 0

    for (campagne_id, nom, canal, _, _, date_campagne), (*_, taux_ouv, taux_clic) in zip(campagnes, CAMPAGNES):
        inscrits = [c for c in clients if c[6] < date_campagne]
        cibles = [c for c in inscrits if c[7]]  # opt-in uniquement
        cibles = random.sample(cibles, int(len(cibles) * random.uniform(0.4, 0.7)))

        if nom == CAMPAGNE_ERREUR_RGPD:
            sans_optin = [c for c in inscrits if not c[7]]
            cibles += random.sample(sans_optin, 60)  # erreur volontaire

        for client in cibles:
            envoi_id += 1
            date_envoi = date_campagne + timedelta(minutes=random.randint(0, 90))
            if canal == "email" and not est_valide(client[1]):
                statut = "rebond"
            else:
                statut = random.choices(["delivre", "rebond", "spam"], [0.96, 0.03, 0.01])[0]
            envois.append((envoi_id, campagne_id, client[0], date_envoi, statut))

            if statut != "delivre" or random.random() > taux_ouv:
                continue
            ouverture_id += 1
            date_ouv = date_envoi + timedelta(hours=random.expovariate(1 / 6))
            ouvertures.append((ouverture_id, envoi_id, date_ouv))

            if random.random() > taux_clic / taux_ouv:
                continue
            clic_id += 1
            date_clic = date_ouv + timedelta(minutes=random.randint(0, 30))
            clics.append((clic_id, envoi_id, f"https://boutique.exemple.fr/c{campagne_id}", date_clic))

            if random.random() < 0.18:
                achat_id += 1
                montant = round(min(random.lognormvariate(4.0, 0.6), 900), 2)
                achats.append((achat_id, client[0], campagne_id, montant,
                               date_clic + timedelta(minutes=random.randint(2, 120))))

    # Achats hors campagne
    for client in random.sample(clients, 3000):
        achat_id += 1
        montant = round(min(random.lognormvariate(3.8, 0.7), 900), 2)
        achats.append((achat_id, client[0], None, montant, date_entre(client[6], FIN)))

    return envois, ouvertures, clics, achats


# ---------------------------------------------------------------- chargement dans Neon
TABLES = {
    "clients": "id, email, prenom, nom, ville, date_naissance, date_inscription, optin_email, canal_acquisition",
    "campagnes": "id, nom, canal, objet, segment, date_envoi",
    "envois": "id, campagne_id, client_id, date_envoi, statut",
    "ouvertures": "id, envoi_id, date_ouverture",
    "clics": "id, envoi_id, url, date_clic",
    "achats": "id, client_id, campagne_id, montant, date_achat",
}


def charger(donnees):
    load_dotenv()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE " + ", ".join(TABLES) + " RESTART IDENTITY CASCADE;")
            for table, colonnes in TABLES.items():
                with cur.copy(f"COPY {table} ({colonnes}) FROM STDIN") as copy:
                    for ligne in donnees[table]:
                        copy.write_row(ligne)
                # Recale le compteur automatique après l'insertion d'ids explicites
                cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {table}), 1));")
                print(f"  {table:<11} {len(donnees[table]):>6} lignes")


def main():
    print("Génération des données...")
    clients = generer_clients()
    campagnes = generer_campagnes()
    envois, ouvertures, clics, achats = generer_activite(clients, campagnes)
    donnees = {"clients": clients, "campagnes": campagnes, "envois": envois,
               "ouvertures": ouvertures, "clics": clics, "achats": achats}
    print("Chargement dans Neon...")
    charger(donnees)
    print("Terminé ✅")


if __name__ == "__main__":
    main()