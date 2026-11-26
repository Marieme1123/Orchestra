"""Exécute les requêtes de analyses.sql et affiche les résultats sous forme de tableaux."""
import os

import psycopg
from dotenv import load_dotenv


def lire_requetes(chemin="analyses.sql"):
    """Découpe le fichier en requêtes nommées grâce aux lignes '-- name: ...'."""
    requetes, nom, lignes = [], None, []
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if ligne.startswith("-- name:"):
                if nom:
                    requetes.append((nom, "".join(lignes)))
                nom, lignes = ligne.removeprefix("-- name:").strip(), []
            else:
                lignes.append(ligne)
    if nom:
        requetes.append((nom, "".join(lignes)))
    return requetes


def afficher(titre, colonnes, lignes):
    valeurs = [[("" if v is None else str(v)) for v in ligne] for ligne in lignes]
    largeurs = [max([len(c)] + [len(l[i]) for l in valeurs]) for i, c in enumerate(colonnes)]
    print(f"\n=== {titre} ===")
    print(" | ".join(c.ljust(w) for c, w in zip(colonnes, largeurs)))
    print("-+-".join("-" * w for w in largeurs))
    for l in valeurs:
        print(" | ".join(v.ljust(w) for v, w in zip(l, largeurs)))


def main():
    load_dotenv()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.read_only = True  # les analyses ne doivent jamais modifier la base
        for titre, sql in lire_requetes():
            cur = conn.execute(sql)
            afficher(titre, [d.name for d in cur.description], cur.fetchall())


if __name__ == "__main__":
    main()