"""Construit la base documentaire : collecte, découpage, embeddings, index des mots.

À lancer une fois, depuis le dossier backend :
    python -m app.rag.construire
"""

import shutil
import urllib.request
from pathlib import Path
from zipfile import ZipFile

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection

from app.rag import DOSSIER_DONNEES
from app.rag.decoupage import Passage, decouper_documentation
from app.rag.lexical import NOM_FICHIER, construire_index, situer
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


def _infos(titre: str, url: str) -> dict[str, str]:
    """Informations gardées avec un passage. Partie et module servent aux filtres."""
    partie, module = situer(url)
    return {"titre": titre, "url": url, "partie": partie, "module": module}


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
            metadatas=[_infos(p.titre, p.url) for p in lot],
        )

    # L'ancienne base n'est supprimée que lorsque la nouvelle est complète
    if NOM_COLLECTION in existantes:
        base.delete_collection(NOM_COLLECTION)
    collection.modify(name=NOM_COLLECTION)


def completer(collection: Collection, dossier: Path) -> None:
    """Prépare l'index des mots et les filtres à partir des passages déjà en base.

    Une base faite avant la recherche hybride est ainsi mise à jour en quelques
    secondes, sans recalculer les vecteurs.
    """
    contenu = collection.get(include=["documents", "metadatas"])
    ids, textes, infos = contenu["ids"], contenu["documents"], contenu["metadatas"]
    if any("partie" not in i for i in infos):
        for debut in range(0, len(ids), TAILLE_LOT):
            fin = debut + TAILLE_LOT
            collection.update(
                ids=ids[debut:fin],
                metadatas=[_infos(i["titre"], i["url"]) for i in infos[debut:fin]],
            )
    # Écrit en dernier : sa présence prouve que tout est prêt
    construire_index(
        (
            (identifiant, i["titre"], texte, i["url"])
            for identifiant, i, texte in zip(ids, infos, textes, strict=True)
        ),
        dossier,
    )


def main() -> None:
    print("1/3 Collecte de la documentation officielle de Python 3.12...")
    archive = telecharger(DOSSIER_DONNEES)
    print("2/3 Découpage en passages...")
    with ZipFile(archive) as contenu:
        passages = decouper_documentation(contenu)
    print(f"    {len(passages)} passages")
    print("3/3 Calcul des vecteurs (plusieurs minutes)...")
    # L'index des mots suit la base : l'ancien ne correspond plus aux passages
    (DOSSIER_DONNEES / NOM_FICHIER).unlink(missing_ok=True)
    base = ouvrir_base(DOSSIER_DONNEES)
    indexer(passages, base)
    completer(base.get_collection(NOM_COLLECTION, embedding_function=None), DOSSIER_DONNEES)
    print("Base documentaire prête.")


if __name__ == "__main__":
    main()
