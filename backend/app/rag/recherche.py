"""Recherche des passages de la documentation qui répondent à une question.

Quatre techniques se complètent :
1. Query Expansion : la question est posée avec plusieurs formulations.
2. Self-Query : un filtre limite une partie de la recherche à un module.
3. Hybrid Search : chaque formulation est cherchée par le sens et par les mots.
4. Reranking : un modèle relit les candidats et garde les meilleurs.

Les formulations et le filtre viennent du LLM, dans son appel d'outil : aucune
requête de plus n'est envoyée à Groq.

Usage en ligne de commande :
    python -m app.rag.recherche "sort list descending order"
"""

import sys
from collections import defaultdict
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from threading import Lock

from chromadb.api.models.Collection import Collection
from chromadb.errors import NotFoundError
from pydantic import BaseModel

from app.rag import DOSSIER_DONNEES
from app.rag.construire import NOM_COLLECTION, completer, ouvrir_base
from app.rag.lexical import NOM_FICHIER, Filtre, chercher_mots
from app.rag.modele import NOM_MODELE, REVISION, encoder_questions
from app.rag.reclassement import noter

# Choisis par mesure : voir RAG-AVANCE.md
NB_PASSAGES = 5
NB_CANDIDATS = 10
# Longueur de chaque liste avant la fusion
NB_PAR_LISTE = 30
# Constante habituelle de la fusion par rangs : évite qu'un seul premier rang
# l'emporte sur un passage bien classé dans plusieurs listes
K_FUSION = 60

# Deux recherches en même temps ne doivent pas préparer la base deux fois
_VERROU = Lock()


class BaseAbsente(Exception):
    """La base n'existe pas : l'avatar doit dire qu'il n'a rien pu consulter."""


class PassageTrouve(BaseModel):
    """Un passage avec sa source et sa note."""

    titre: str
    url: str
    texte: str
    # Sert à classer les passages d'une même recherche, pas à prouver leur pertinence
    note: float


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
    if not (dossier / NOM_FICHIER).exists():
        completer(collection, dossier)
    return collection


def _condition(filtre: Filtre) -> dict:
    """Écrit le filtre dans le format de ChromaDB."""
    egalites = [{nom: valeur} for nom, valeur in filtre if valeur]
    return egalites[0] if len(egalites) == 1 else {"$and": egalites}


def _listes(
    formulations: list[str], filtre: Filtre, collection: Collection, dossier: Path
) -> list[list[str]]:
    """Cherche chaque formulation par le sens et par les mots, sans puis avec filtre.

    La recherche sans filtre reste toujours faite : si le LLM se trompe de module,
    le bon passage peut encore être trouvé.
    """
    vecteurs = encoder_questions(formulations)
    listes = []
    for actif in [Filtre(), filtre] if filtre else [Filtre()]:
        listes += collection.query(
            query_embeddings=vecteurs,
            n_results=NB_PAR_LISTE,
            where=_condition(actif) if actif else None,
            include=[],
        )["ids"]
        listes += [
            chercher_mots(texte, NB_PAR_LISTE, dossier, actif) for texte in formulations
        ]
    return listes


def fusionner(listes: list[list[str]]) -> dict[str, float]:
    """Fusionne des classements (Reciprocal Rank Fusion), du meilleur au moins bon.

    Les notes des deux recherches ne se comparent pas ; les rangs, si. Un passage
    gagne 1 / (60 + rang) point par liste où il apparaît.
    """
    points: dict[str, float] = defaultdict(float)
    for liste in listes:
        for rang, identifiant in enumerate(liste, start=1):
            points[identifiant] += 1 / (K_FUSION + rang)
    return dict(sorted(points.items(), key=lambda paire: paire[1], reverse=True))


def rechercher(
    question: str,
    variantes: Sequence[str] = (),
    filtre: Filtre | None = None,
    nombre: int = NB_PASSAGES,
    dossier: Path = DOSSIER_DONNEES,
) -> list[PassageTrouve]:
    """Retourne les passages qui répondent le mieux, du meilleur au moins bon.

    « question » et « variantes » sont en anglais, comme la documentation : le modèle
    de reranking ne lit que cette langue.

    Fonction bloquante : depuis le WebSocket, elle doit être appelée avec
    asyncio.to_thread.
    """
    with _VERROU:
        collection = _collection(dossier)
    # Une variante identique à la question compterait deux fois
    formulations = list(dict.fromkeys([question, *variantes]))
    points = fusionner(
        _listes(formulations, filtre or Filtre(), collection, dossier)
    )
    candidats = list(points)[:NB_CANDIDATS]
    contenu = collection.get(ids=candidats, include=["documents", "metadatas"])
    # ChromaDB ne garde pas l'ordre demandé
    trouves = {
        identifiant: PassageTrouve(
            titre=infos["titre"],
            url=infos["url"],
            texte=texte,
            note=points[identifiant],
        )
        for identifiant, texte, infos in zip(
            contenu["ids"], contenu["documents"], contenu["metadatas"], strict=True
        )
    }
    passages = [trouves[identifiant] for identifiant in candidats]

    notes = noter(question, [f"{p.titre}\n{p.texte}" for p in passages])
    if notes is not None:
        passages = [
            passage.model_copy(update={"note": note})
            for passage, note in zip(passages, notes, strict=True)
        ]
        passages.sort(key=lambda passage: passage.note, reverse=True)
    return passages[:nombre]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Usage : python -m app.rag.recherche "Your question"')
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        for rang, passage in enumerate(rechercher(sys.argv[1]), start=1):
            print(f"\n[{rang}] {passage.titre}  (note {passage.note:.2f})")
            print(f"    {passage.url}")
            print(f"    {passage.texte[:200]}")
    except BaseAbsente as erreur:
        sys.exit(str(erreur))
