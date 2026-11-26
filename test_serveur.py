"""Vérifie le serveur MCP sans Gemini : liste les outils et en appelle deux."""
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    serveur = StdioServerParameters(command=sys.executable, args=["mcp_server.py"], cwd=Path(__file__).parent)
    async with stdio_client(serveur) as (lecture, ecriture):
        async with ClientSession(lecture, ecriture) as session:
            await session.initialize()
            outils = (await session.list_tools()).tools
            print("Outils disponibles :", ", ".join(o.name for o in outils))
            for nom, arguments in [("controle_rgpd", {}), ("historique_client", {"client_id": 5759})]:
                resultat = await session.call_tool(nom, arguments)
                print(f"\n--- {nom} ---")
                print(resultat.content[0].text[:500])


asyncio.run(main())