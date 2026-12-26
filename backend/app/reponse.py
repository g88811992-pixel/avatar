"""Formats JSON demandés au LLM.

Le mode strict de Groq impose que tous les champs soient obligatoires et qu'aucun
autre ne soit accepté : d'où l'absence de valeurs par défaut et « extra=forbid ».
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.avatar import Emotion, Geste


class FormatStrict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Demande(FormatStrict):
    """Tâche 1 : ce que veut l'étudiant."""

    intention: Literal["corriger", "expliquer", "question", "conversation"]
    sujet_python: bool


class TestsGeneres(FormatStrict):
    """Tâche 4 : le fichier de tests."""

    tests: str


class PassageParle(FormatStrict):
    """Un petit morceau de la réponse, joué par l'avatar."""

    dit: str
    geste: Geste
    emotion: Emotion
    lignes: list[int]


class Conversation(FormatStrict):
    """Tâche 7 : une salutation ou une petite question du quotidien, sans code."""

    passages: list[PassageParle]


class ReponseLLM(FormatStrict):
    """Tâches 3 et 5. Les résultats des tests n'y figurent pas : le backend les ajoute."""

    passages: list[PassageParle]
    code: str | None
    sources: list[int]
