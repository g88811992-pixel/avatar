"""Donne le type d'erreur probable d'un programme, sans l'exécuter.

Usage en ligne de commande, depuis le dossier backend :
    python -m app.codebert.classifieur mon_fichier.py
"""

import sys
from functools import lru_cache
from pathlib import Path

import torch
from pydantic import BaseModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.codebert import DOSSIER_MODELE, LONGUEUR_MAX
from app.codebert.normalisation import normaliser

# En dessous, le modèle se trompe trop souvent : son avis n'est pas transmis
CONFIANCE_MIN = 0.8


class ModeleAbsent(Exception):
    """Le modèle entraîné n'est pas sur cet ordinateur."""


class Classement(BaseModel):
    """Type d'erreur probable. Ce n'est qu'un indice statistique."""

    classe: str
    confiance: float

    @property
    def fiable(self) -> bool:
        return self.confiance >= CONFIANCE_MIN


@lru_cache(maxsize=1)
def _charger():
    """Charge le modèle une seule fois, au premier usage."""
    if not (DOSSIER_MODELE / "config.json").exists():
        raise ModeleAbsent("Le modèle CodeBERT entraîné n'est pas installé.")
    jetoniseur = AutoTokenizer.from_pretrained(DOSSIER_MODELE)
    modele = AutoModelForSequenceClassification.from_pretrained(
        DOSSIER_MODELE, dtype=torch.float32
    )
    return jetoniseur, modele.eval()


def classer(code: str) -> Classement:
    """Classe un programme dont la syntaxe est valide."""
    jetoniseur, modele = _charger()
    entrees = jetoniseur(
        normaliser(code),
        truncation=True,
        max_length=LONGUEUR_MAX,
        return_tensors="pt",
    )
    with torch.inference_mode():
        probabilites = modele(**entrees).logits[0].softmax(-1)
    meilleure = int(probabilites.argmax())
    return Classement(
        classe=modele.config.id2label[meilleure],
        confiance=round(float(probabilites[meilleure]), 3),
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m app.codebert.classifieur mon_fichier.py")
    print(classer(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
