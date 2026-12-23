"""Gestes et émotions que l'avatar possède. Le LLM ne peut en choisir aucun autre."""

from typing import Literal, get_args

# Une animation Mixamo sera associée à chaque geste à l'étape 8
Geste = Literal["repos", "expliquer", "montrer", "reflechir", "feliciter", "rire"]

# Expressions prêtes dans l'avatar VRM choisi (neutral, happy, sad, relaxed, surprised)
Emotion = Literal["neutre", "joie", "tristesse", "detente", "surprise"]

GESTES: tuple[str, ...] = get_args(Geste)
EMOTIONS: tuple[str, ...] = get_args(Emotion)
