"""Modèle d'embedding : transforme un texte en vecteur de 384 nombres.

Deux textes de sens proche donnent des vecteurs proches, même si l'un est en
français et l'autre en anglais. Le modèle tourne sur l'ordinateur, sans clé API.
"""

from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

NOM_MODELE = "intfloat/multilingual-e5-small"
# Version exacte du modèle sur Hugging Face
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


@lru_cache(maxsize=1)
def _modele() -> SentenceTransformer:
    """Charge le modèle une seule fois. Il n'est téléchargé qu'au premier usage."""
    try:
        # Déjà sur le disque : aucune connexion à Internet
        return SentenceTransformer(NOM_MODELE, revision=REVISION, local_files_only=True)
    except OSError:
        return SentenceTransformer(NOM_MODELE, revision=REVISION)


def encoder_passages(textes: list[str]) -> np.ndarray:
    """Vecteurs des passages. Le préfixe « passage: » est exigé par le modèle E5."""
    return _modele().encode(
        [f"passage: {texte}" for texte in textes],
        normalize_embeddings=True,
        show_progress_bar=True,
    )


def encoder_questions(questions: list[str]) -> np.ndarray:
    """Vecteurs des questions. Le préfixe « query: » est exigé par le modèle E5."""
    return _modele().encode(
        [f"query: {question}" for question in questions],
        normalize_embeddings=True,
        show_progress_bar=False,
    )
