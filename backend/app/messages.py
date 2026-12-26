"""Format des messages échangés avec la page.

Tout message reçu est vérifié ici avant d'être utilisé.
Les mêmes formats sont décrits côté React dans frontend/src/messages.ts.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.execution_tests import ResultatTests
from app.reponse import PassageParle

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


class MessageAccueil(BaseModel):
    """La page vient de s'ouvrir : l'avatar souhaite la bienvenue."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["accueil"]


class MessageRaccrocher(BaseModel):
    """Fin de l'appel : une phrase commencée au micro est oubliée."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["raccrocher"]


class MessageAccuse(BaseModel):
    """Accusé de réception : prouve que le serveur a bien lu la demande."""

    type: Literal["accuse"] = "accuse"
    question: str
    lignes_de_code: int


class MessageEtape(BaseModel):
    """Ce que l'agent est en train de faire, affiché pendant l'attente."""

    type: Literal["etape"] = "etape"
    texte: str


class Source(BaseModel):
    """Page de la documentation officielle citée dans la réponse."""

    titre: str
    url: str


class MessageReponse(BaseModel):
    """Réponse, jouée par l'avatar."""

    type: Literal["reponse"] = "reponse"
    passages: list[PassageParle]
    # Programme corrigé, ou exemple pour une question sans code
    code: str | None = None
    sources: list[Source] = []
    # Faux : l'avatar commence à parler, mais les tests du code proposé tournent encore.
    # Une seconde réponse, complète, reprend les mêmes passages et en ajoute à la fin.
    definitive: bool = True
    # Résultats réels de pytest, remplis par le backend et jamais par le LLM
    tests_avant: ResultatTests | None = None
    tests_apres: ResultatTests | None = None


class MessageTranscription(BaseModel):
    """Ce que le serveur a compris de l'enregistrement du micro."""

    type: Literal["transcription"] = "transcription"
    texte: str


class FormeLevres(BaseModel):
    """Une position des lèvres, en millisecondes depuis le début du son."""

    viseme: str
    debut: int
    fin: int


class MessageAudio(BaseModel):
    """Une phrase de la réponse, lue à voix haute."""

    type: Literal["audio"] = "audio"
    # Numéro du passage dans MessageReponse.passages, à partir de 0
    passage: int
    # Vrai : d'autres phrases du même passage suivent, avec le même geste
    suite: bool = False
    # Fichier WAV codé en base64, car le JSON ne transporte que du texte
    wav: str
    # Vide en cas d'échec : la voix est jouée sans mouvement des lèvres
    levres: list[FormeLevres] = []


class MessageCodeImage(BaseModel):
    """Code lu dans une image. Seul message qui ne passe pas par le WebSocket."""

    code: str


class MessageFini(BaseModel):
    """Plus rien n'arrivera pour cette question : le micro peut écouter de nouveau."""

    type: Literal["fini"] = "fini"


class MessageErreur(BaseModel):
    """Erreur lisible, affichée telle quelle à l'étudiant."""

    type: Literal["erreur"] = "erreur"
    message: str


MessageServeur = (
    MessageAccuse
    | MessageEtape
    | MessageReponse
    | MessageTranscription
    | MessageAudio
    | MessageErreur
    | MessageFini
)
