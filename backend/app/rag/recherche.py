"""Recherche des passages de la documentation proches d'une question.

Usage en ligne de commande :
    python -m app.rag.recherche "Comment trier une liste ?"
"""

import sys
from functools import lru_cache
from pathlib import Path

from chromadb.api.models.Collection import Collection
from chromadb.errors import NotFoundError
from pydantic import BaseModel

from app.rag import DOSSIER_DONNEES
from app.rag.construire import NOM_COLLECTION, ouvrir_base
from app.rag.modele import NOM_MODELE, REVISION, encoder_question

# Choisi par mesure : voir ETAPE-4.md
NB_PASSAGES = 8


class BaseAbsente(Exception):
    """La base n'existe pas : l'avatar doit dire qu'il n'a rien pu consulter."""


class PassageTrouve(BaseModel):
    """Un passage avec sa source et sa proximité avec la question."""

    titre: str
    url: str
    texte: str
    # 1 = même sens. Sert à classer les passages, pas à prouver leur pertinence
    similarite: float


@lru_cache(maxsize=1)
def _collection(dossier: Path) -> Collection:
    """Ouvre la base et vérifie qu'elle a été faite avec le même modèle."""
    try:
        collection = ouvrir_base(dossier).get_collection(
            NOM_COLLECTION, embedding_function=None
        )
    except NotFoundError as erreur:
        raise BaseAbsente(
            "Base documentaire absente. Lancez : python -m app.rag.construire"
        ) from erreur
    if collection.metadata != {"modele": NOM_MODELE, "revision": REVISION}:
        raise BaseAbsente(
            "Base faite avec un autre modèle. Lancez : python -m app.rag.construire"
        )
    return collection


def rechercher(
    question: str, nombre: int = NB_PASSAGES, dossier: Path = DOSSIER_DONNEES
) -> list[PassageTrouve]:
    """Retourne les passages les plus proches de la question, du meilleur au moins bon.

    Fonction bloquante : depuis le WebSocket, elle devra être appelée avec
    asyncio.to_thread.
    """
    resultat = _collection(dossier).query(
        query_embeddings=[encoder_question(question)],
        n_results=nombre,
        include=["documents", "metadatas", "distances"],
    )
    return [
        PassageTrouve(
            titre=infos["titre"],
            url=infos["url"],
            texte=texte,
            similarite=1 - distance,  # ChromaDB donne la distance cosinus
        )
        for texte, infos, distance in zip(
            resultat["documents"][0],
            resultat["metadatas"][0],
            resultat["distances"][0],
            strict=True,
        )
    ]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Usage : python -m app.rag.recherche "Votre question"')
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        for rang, passage in enumerate(rechercher(sys.argv[1]), start=1):
            print(f"\n[{rang}] {passage.titre}  (similarité {passage.similarite:.2f})")
            print(f"    {passage.url}")
            print(f"    {passage.texte[:200]}")
    except BaseAbsente as erreur:
        sys.exit(str(erreur))
