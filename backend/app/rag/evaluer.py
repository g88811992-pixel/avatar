"""Compare les techniques de recherche sur 60 questions d'étudiant.

Pour chaque question, questions.json donne ce que le LLM enverrait (requête,
variantes, filtre) et les pages qui contiennent la réponse. On compte les
questions dont une bonne page figure parmi les premiers résultats.

Usage, depuis le dossier backend :
    python -m app.rag.evaluer
"""

import json
import re
import sys
import time
from pathlib import Path

from app.rag import DOSSIER_DONNEES, recherche
from app.rag.decoupage import URL_BASE
from app.rag.lexical import Filtre, chercher_mots
from app.rag.modele import encoder_questions
from app.rag.reclassement import noter

QUESTIONS = Path(__file__).with_name("questions.json")
SEUILS = (1, 3, 5, 8)

# nom : (recherche par mots, variantes, filtre, reranking)
TECHNIQUES = {
    "Avant : vecteurs seuls": (False, False, False, False),
    "+ Query Expansion seule": (False, True, False, False),
    "+ Self-Query seule": (False, False, True, False),
    "+ Hybrid Search seule": (True, False, False, False),
    "+ Reranking seul": (False, False, False, True),
    "Les quatre sauf Reranking": (True, True, True, False),
    "Les quatre ensemble": (True, True, True, True),
}


def _chercher(cas: dict, mots: bool, variantes: bool, filtrer: bool, relire: bool) -> list[str]:
    """Adresses des passages trouvés, avec les seules techniques demandées."""
    collection = recherche._collection(DOSSIER_DONNEES)
    textes = [cas["requete"], *(cas["variantes"] if variantes else [])]
    filtre = Filtre(partie=cas["partie"], module=cas["module"])
    vecteurs = encoder_questions(textes)
    listes = []
    for actif in [Filtre(), filtre] if filtrer and filtre else [Filtre()]:
        listes += collection.query(
            query_embeddings=vecteurs,
            n_results=recherche.NB_PAR_LISTE,
            where=recherche._condition(actif) if actif else None,
            include=[],
        )["ids"]
        if mots:
            listes += [
                chercher_mots(t, recherche.NB_PAR_LISTE, DOSSIER_DONNEES, actif)
                for t in textes
            ]
    candidats = list(recherche.fusionner(listes))[: recherche.NB_CANDIDATS]
    contenu = collection.get(ids=candidats, include=["documents", "metadatas"])
    passages = {
        identifiant: (infos["url"], f"{infos['titre']}\n{texte}")
        for identifiant, texte, infos in zip(
            contenu["ids"], contenu["documents"], contenu["metadatas"], strict=True
        )
    }
    if relire:
        notes = noter(cas["requete"], [passages[i][1] for i in candidats])
        if notes is None:
            sys.exit("Le modèle de reranking n'a pas pu être téléchargé.")
        ordre = dict(zip(candidats, notes, strict=True))
        candidats.sort(key=ordre.__getitem__, reverse=True)
    return [passages[i][0] for i in candidats]


def _rang(urls: list[str], attendus: list[str]) -> float:
    """Rang de la première bonne page. Un attendu finissant par $ est exact."""
    motif = "|".join(re.escape(a).replace(r"\$", "$") for a in attendus)
    for rang, url in enumerate(urls, start=1):
        if re.search(motif, url.removeprefix(URL_BASE)):
            return rang
    return float("inf")


def main() -> None:
    cas = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    # Premier appel à part : le chargement des modèles fausserait les durées
    _chercher(cas[0], True, True, True, True)
    print(f"Bonne page trouvée, sur {len(cas)} questions")
    print(" " * 28 + "".join(f"  top {seuil}" for seuil in SEUILS) + "   durée")
    for nom, options in TECHNIQUES.items():
        debut = time.perf_counter()
        rangs = [_rang(_chercher(c, *options), c["attendus"]) for c in cas]
        duree = (time.perf_counter() - debut) / len(cas) * 1000
        comptes = "".join(f"{sum(r <= seuil for r in rangs):7}" for seuil in SEUILS)
        print(f"{nom:28}{comptes}{duree:5.0f} ms")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    main()
