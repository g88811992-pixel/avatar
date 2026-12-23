"""Format des messages échangés sur le WebSocket.

Tout message reçu est vérifié ici avant d'être utilisé.
Les mêmes formats sont décrits côté React dans frontend/src/messages.ts.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

# Tailles maximales acceptées, pour refuser un envoi démesuré
TAILLE_MAX_QUESTION = 2_000
TAILLE_MAX_CODE = 20_000


class MessageQuestion(BaseModel):
    """Demande envoyée par le navigateur : une question, avec ou sans code."""

    # Un champ inconnu provoque une erreur au lieu d'être ignoré en silence
    model_config = ConfigDict(extra="forbid")

    type: Literal["question"]
    question: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=TAILLE_MAX_QUESTION
        ),
    ]
    # Le code n'est pas nettoyé : ses espaces et ses numéros de ligne comptent
    code: Annotated[str, StringConstraints(max_length=TAILLE_MAX_CODE)] = ""


class MessageAccuse(BaseModel):
    """Accusé de réception : prouve que le serveur a bien lu la demande."""

    type: Literal["accuse"] = "accuse"
    question: str
    lignes_de_code: int


class MessageErreur(BaseModel):
    """Erreur lisible, affichée telle quelle à l'étudiant."""

    type: Literal["erreur"] = "erreur"
    message: str
