"""Reranking : relit les meilleurs passages pour les remettre dans le bon ordre.

La recherche vectorielle compare deux résumés chiffrés, calculés séparément. Ce
modèle lit la question et le passage ENSEMBLE : il juge mieux, mais il est trop
lent pour les 14 000 passages. Il ne relit donc que les candidats retenus.
"""

import logging
from functools import lru_cache

from sentence_transformers import CrossEncoder

NOM_MODELE = "cross-encoder/ms-marco-MiniLM-L4-v2"
# Version exacte du modèle sur Hugging Face
REVISION = "777b2f369bc1c2f850df8bd367ed1654bda4497b"
# Au-delà, le texte est coupé : le début d'un passage suffit pour le juger
JETONS_MAX = 256

journal = logging.getLogger("uvicorn.error")


@lru_cache(maxsize=1)
def _modele() -> CrossEncoder:
    """Charge le modèle une seule fois. Il n'est téléchargé qu'au premier usage."""
    try:
        # Déjà sur le disque : aucune connexion à Internet
        return CrossEncoder(
            NOM_MODELE, revision=REVISION, max_length=JETONS_MAX, local_files_only=True
        )
    except OSError:
        return CrossEncoder(NOM_MODELE, revision=REVISION, max_length=JETONS_MAX)


def noter(question: str, textes: list[str]) -> list[float] | None:
    """Note chaque texte : plus la note est haute, mieux il répond à la question.

    None : le modèle n'a pas pu être chargé. L'ordre des candidats est alors gardé.
    """
    try:
        modele = _modele()
    except OSError:
        journal.warning("Reranking impossible : le modèle n'a pas pu être téléchargé.")
        return None
    notes = modele.predict([(question, texte) for texte in textes], show_progress_bar=False)
    return [float(note) for note in notes]
