"""Gestes et émotions que l'avatar possède. Le LLM ne peut en choisir aucun autre."""

from typing import Literal, get_args

# Chaque geste est une animation du même nom dans professeur.glb
Geste = Literal["repos", "expliquer", "montrer", "reflechir", "feliciter", "rire"]

# Expressions composées avec les formes du visage (voir frontend/src/useAvatar.ts)
Emotion = Literal["neutre", "joie", "tristesse", "surprise"]

GESTES: tuple[str, ...] = get_args(Geste)
EMOTIONS: tuple[str, ...] = get_args(Emotion)
