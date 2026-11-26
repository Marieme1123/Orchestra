"""
Agent Orchestra : on pose une question en français, Gemini choisit les outils MCP
à appeler, l'agent les exécute sur la base (en lecture seule), et Gemini répond
avec les vrais chiffres.

La boucle de l'agent :
  1. la question + la liste des outils partent à Gemini ;
  2. Gemini répond soit par du texte (fin), soit par une demande d'appel d'outil ;
  3. l'agent appelle l'outil sur le serveur MCP et renvoie le résultat à Gemini ;
  4. on recommence jusqu'à la réponse finale (5 tours maximum).
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

DOSSIER = Path(__file__).parent
load_dotenv(DOSSIER / ".env")

MODELE = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
MODELE_SECOURS = os.getenv("GEMINI_MODEL_SECOURS")  # facultatif : utilisé si le modèle principal est saturé
TOURS_MAX = 5
ESSAIS_MAX = 4

CONSIGNES = """Tu es l'assistant CRM d'une équipe marketing.
- Réponds en français, de façon claire et concise.
- Utilise TOUJOURS les outils pour obtenir les chiffres : n'invente jamais une donnée.
- Les taux sont en %, les montants en euros.
- Termine par une recommandation concrète quand c'est utile.
- Tu ne peux pas modifier la base : si on te le demande, explique que tu es en lecture seule.
- Ne révèle jamais d'email complet ni de donnée personnelle inutile."""


def vers_gemini(outils_mcp):
    """Traduit les outils du serveur MCP dans le format de Gemini."""
    return types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name=outil.name,
            description=outil.description,
            parameters_json_schema=outil.input_schema,
        )
        for outil in outils_mcp
    ])


async def appeler_outil(session, nom, arguments):
    """Exécute un outil sur le serveur MCP et renvoie son résultat sous forme de dictionnaire."""
    resultat = await session.call_tool(nom, arguments)
    if resultat.is_error:
        texte = " ".join(c.text for c in resultat.content if hasattr(c, "text"))
        return {"erreur": texte or "L'outil a échoué"}
    if resultat.structured_content is not None:
        return resultat.structured_content
    return {"resultat": [json.loads(c.text) for c in resultat.content if hasattr(c, "text")]}


async def demander_a_gemini(client, historique, config):
    """Appelle Gemini en réessayant si le service est saturé (erreurs 429, 500, 503)."""
    modeles = [MODELE] + ([MODELE_SECOURS] if MODELE_SECOURS else [])
    for modele in modeles:
        for essai in range(1, ESSAIS_MAX + 1):
            try:
                return await client.aio.models.generate_content(model=modele, contents=historique, config=config)
            except errors.APIError as erreur:
                if erreur.code not in (429, 500, 503) or essai == ESSAIS_MAX:
                    if erreur.code in (429, 500, 503) and modele != modeles[-1]:
                        print(f"  [{modele} saturé, passage à {modeles[-1]}]")
                        break
                    raise
                attente = 2 ** essai  # 2 s, 4 s, 8 s : on laisse le service respirer
                print(f"  [Gemini saturé ({erreur.code}), nouvel essai dans {attente} s...]")
                await asyncio.sleep(attente)


async def repondre(client, session, outils, question):
    """Boucle agent : Gemini décide, l'agent exécute, jusqu'à la réponse finale."""
    historique = [types.Content(role="user", parts=[types.Part(text=question)])]
    config = types.GenerateContentConfig(
        system_instruction=CONSIGNES,
        temperature=0,  # réponses stables, pas de fantaisie
        tools=[outils],
    )
    for _ in range(TOURS_MAX):
        reponse = await demander_a_gemini(client, historique, config)
        appels = reponse.function_calls or []
        if not appels:
            return reponse.text
        historique.append(reponse.candidates[0].content)  # la demande d'outil de Gemini
        retours = []
        for appel in appels:
            print(f"  [outil : {appel.name}({dict(appel.args or {})})]")
            donnees = await appeler_outil(session, appel.name, dict(appel.args or {}))
            retours.append(types.Part.from_function_response(name=appel.name, response={"resultat": donnees}))
        historique.append(types.Content(role="user", parts=retours))
    return "Je n'ai pas réussi à conclure en 5 étapes. Peux-tu reformuler la question ?"


async def main():
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    serveur = StdioServerParameters(command=sys.executable, args=["mcp_server.py"], cwd=DOSSIER)

    async with stdio_client(serveur) as (lecture, ecriture):
        async with ClientSession(lecture, ecriture) as session:
            await session.initialize()
            outils_mcp = (await session.list_tools()).tools
            outils = vers_gemini(outils_mcp)
            print(f"Orchestra connecté : {len(outils_mcp)} outils MCP ({MODELE}).")
            print("Pose ta question (ou tape 'quit' pour sortir).\n")

            while True:
                question = input("Toi > ").strip()
                if question.lower() in {"quit", "exit", "q"}:
                    break
                if not question:
                    continue
                try:
                    texte = await repondre(client, session, outils, question)
                    print(f"\nOrchestra > {texte}\n")
                except Exception as erreur:
                    print(f"\nErreur : {erreur}\n")


if __name__ == "__main__":
    asyncio.run(main())