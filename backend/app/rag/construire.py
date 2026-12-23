"""Construit la base documentaire : collecte, découpage, embeddings, ChromaDB.

À lancer une fois, depuis le dossier backend :
    python -m app.rag.construire
"""

import shutil
import urllib.request
from pathlib import Path
from zipfile import ZipFile

import chromadb
from chromadb.api import ClientAPI

from app.rag import DOSSIER_DONNEES
from app.rag.decoupage import Passage, decouper_documentation
from app.rag.modele import NOM_MODELE, REVISION, encoder_passages

URL_ARCHIVE = "https://docs.python.org/3.12/archives/python-3.12-docs-html.zip"
NOM_COLLECTION = "documentation_python"
# ChromaDB limite le nombre de passages ajoutés en une fois
TAILLE_LOT = 2000


def ouvrir_base(dossier: Path) -> ClientAPI:
    """Ouvre la base ChromaDB locale, sans envoi de statistiques d'usage."""
    return chromadb.PersistentClient(
        path=dossier / "chroma",
        settings=chromadb.Settings(anonymized_telemetry=False),
    )


def telecharger(dossier: Path) -> Path:
    """Télécharge l'archive officielle, sauf si elle est déjà là."""
    archive = dossier / "python-3.12-docs-html.zip"
    if not archive.exists():
        dossier.mkdir(parents=True, exist_ok=True)
        # Nom provisoire : un téléchargement interrompu n'est jamais utilisé
        partiel = archive.with_suffix(".partiel")
        with urllib.request.urlopen(URL_ARCHIVE, timeout=60) as source:
            with partiel.open("wb") as cible:
                shutil.copyfileobj(source, cible)
        partiel.replace(archive)
    return archive


def indexer(passages: list[Passage], base: ClientAPI) -> None:
    """Calcule les vecteurs et remplace l'ancienne collection."""
    provisoire = f"{NOM_COLLECTION}_en_cours"
    existantes = {collection.name for collection in base.list_collections()}
    if provisoire in existantes:
        base.delete_collection(provisoire)

    collection = base.create_collection(
        provisoire,
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None,  # les vecteurs sont calculés par notre modèle
        metadata={"modele": NOM_MODELE, "revision": REVISION},
    )
    vecteurs = encoder_passages([f"{p.titre}\n{p.texte}" for p in passages])
    for debut in range(0, len(passages), TAILLE_LOT):
        lot = passages[debut : debut + TAILLE_LOT]
        collection.add(
            ids=[str(debut + i) for i in range(len(lot))],
            embeddings=vecteurs[debut : debut + TAILLE_LOT],
            documents=[p.texte for p in lot],
            metadatas=[{"titre": p.titre, "url": p.url} for p in lot],
        )

    # L'ancienne base n'est supprimée que lorsque la nouvelle est complète
    if NOM_COLLECTION in existantes:
        base.delete_collection(NOM_COLLECTION)
    collection.modify(name=NOM_COLLECTION)


def main() -> None:
    print("1/3 Collecte de la documentation officielle de Python 3.12...")
    archive = telecharger(DOSSIER_DONNEES)
    print("2/3 Découpage en passages...")
    with ZipFile(archive) as contenu:
        passages = decouper_documentation(contenu)
    print(f"    {len(passages)} passages")
    print("3/3 Calcul des vecteurs (plusieurs minutes)...")
    indexer(passages, ouvrir_base(DOSSIER_DONNEES))
    print("Base documentaire prête.")


if __name__ == "__main__":
    main()
