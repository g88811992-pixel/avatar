"""Déroule le scénario de démonstration et montre une preuve pour chaque point.

Le backend doit être démarré avec une vraie clé Groq, et Docker aussi.
Depuis le dossier backend :
    python demonstration.py
"""

import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

from websockets.asyncio.client import connect

from app.avatar import EMOTIONS, GESTES
from app.codebert import DOSSIER_MODELE
from app.outils import ANNONCES

PROGRAMME = Path(__file__).parent / "exemples" / "panier.py"
QUESTION = "Détecte et corrige les problèmes de ce code."
SUITE = "Et pourquoi c'était un problème ?"

echecs = 0


def point(numero: str, titre: str, reussi: bool, preuve: str) -> None:
    global echecs
    echecs += not reussi
    print(f"[{'OK' if reussi else 'ÉCHEC'}] {numero:>5}. {titre}\n        {preuve}", flush=True)


async def demander(ws, question: str, code: str) -> tuple[list[str], dict, list[dict]]:
    """Rend les étapes annoncées, la réponse, puis le son de chaque phrase."""
    await ws.send(json.dumps({"type": "question", "question": question, "code": code}))
    etapes, reponse, sons = [], None, []
    # La réponse arrive avant la fin des tests, puis une seconde fois, complète
    while (message := json.loads(await asyncio.wait_for(ws.recv(), timeout=300)))["type"] != "fini":
        if message["type"] == "erreur":
            sys.exit(f"Le serveur répond : {message['message']}")
        if message["type"] == "etape":
            etapes.append(message["texte"])
        elif message["type"] == "reponse":
            reponse = message
        elif message["type"] == "audio":
            sons.append(message)
    return etapes, reponse, sons


def raconter(tests: dict | None) -> str:
    if tests is None:
        return "aucun test"
    reussis = sum(t["statut"] == "reussi" for t in tests["tests"])
    return f"{tests['statut']}, {reussis} sur {len(tests['tests'])} {tests['raison']}".rstrip()


async def main() -> None:
    code = PROGRAMME.read_text(encoding="utf-8")
    # Le son d'un passage dépasse 1 Mo si la phrase est longue
    adresse = f"ws://127.0.0.1:8000/ws?conversation={uuid4()}"
    async with connect(adresse, max_size=None) as ws:
        etapes, reponse, sons = await demander(ws, QUESTION, code)
        passages = reponse["passages"]
        avant, apres = reponse["tests_avant"], reponse["tests_apres"]
        faits = {nom: annonce in etapes for nom, annonce in ANNONCES.items()}
        lignes = sorted({n for p in passages for n in p["lignes"]})

        point("1-2", "Code défectueux et demande envoyés", True, f"{PROGRAMME.name} : {QUESTION}")
        point("3-4", "Analyseurs appelés", faits["analyser_code"] and faits["classer_defauts"],
              "ast, pylint, flake8 et CodeBERT"
              + ("" if DOSSIER_MODELE.exists() else " (modèle CodeBERT non installé)"))
        consultee = faits["rechercher_documentation"]
        titres = ", ".join(s["titre"] for s in reponse["sources"])
        point("5", "Documentation Python consultée et citée", consultee and bool(titres),
              titres or ("consultée, mais non citée" if consultee else "non consultée"))
        point("6-7", "Tests écrits, puis exécutés dans Docker",
              avant is not None and avant["statut"] == "echec",
              f"code de l'étudiant : {raconter(avant)}")
        point("8-9", "Réponse et code corrigé, vérifiés par pytest",
              bool(reponse["code"]) and apres is not None and apres["statut"] == "reussi",
              f"code corrigé : {raconter(apres)}")
        point("10", "Lignes à surligner", bool(lignes), f"lignes {lignes}")
        point("11", "Texte, geste et émotion",
              all(p["geste"] in GESTES and p["emotion"] in EMOTIONS for p in passages),
              ", ".join(f"{p['geste']}/{p['emotion']}" for p in passages))
        point("12", "Voix", all(s["wav"] for s in sons), f"{len(sons)} phrases lues")
        point("13", "Lèvres", all(s["levres"] for s in sons),
              f"{sum(len(s['levres']) for s in sons)} formes de bouche")
        print("[À VOIR]  14. Le professeur parle et bouge : dans la page, http://localhost:5173\n")
        for passage in passages:
            print(f"    [{passage['geste']}, {passage['emotion']}] « {passage['dit']} »")

        _, suite, _ = await demander(ws, SUITE, code)
        print(f"\nMémoire. Question de suite : {SUITE}")
        for passage in suite["passages"]:
            print(f"    « {passage['dit']} »")
    if echecs:
        print(f"{echecs} point(s) en échec.")
        sys.exit(1)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
