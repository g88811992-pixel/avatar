"""Point d'entrée du backend : une route de santé et un WebSocket."""

import asyncio
import base64
import logging
from uuid import UUID, uuid4

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError

from app import agent, memoire
from app.messages import (
    TAILLE_MAX_CODE,
    TAILLE_MAX_QUESTION,
    MessageAccuse,
    MessageAudio,
    MessageErreur,
    MessageQuestion,
    MessageReponse,
    MessageTranscription,
)
from app.voix.ecouter import AudioInvalide, transcrire
from app.voix.levres import depuis_phonemes, depuis_son
from app.voix.parler import synthetiser

app = FastAPI(title="Avatar tuteur Python")
journal = logging.getLogger("uvicorn.error")


@app.get("/api/sante")
def sante() -> dict[str, str]:
    """Indique que le serveur est démarré."""
    return {"statut": "ok"}


def lire_demande(texte: str) -> MessageQuestion | MessageErreur:
    """Vérifie un message reçu avant de l'utiliser."""
    try:
        return MessageQuestion.model_validate_json(texte)
    except ValidationError:
        return MessageErreur(
            message=(
                "Demande refusée : la question est obligatoire "
                f"({TAILLE_MAX_QUESTION} caractères au maximum) et le code est "
                f"limité à {TAILLE_MAX_CODE} caractères."
            )
        )


async def envoyer(ws: WebSocket, message: BaseModel) -> None:
    await ws.send_text(message.model_dump_json())


async def ecouter(ws: WebSocket, audio: bytes) -> None:
    """Transcrit l'enregistrement du micro et renvoie le texte à l'étudiant."""
    try:
        texte = await asyncio.to_thread(transcrire, audio)
    except AudioInvalide as erreur:
        await envoyer(ws, MessageErreur(message=str(erreur)))
        return
    except Exception:
        journal.exception("Erreur inattendue de la transcription")
        await envoyer(ws, MessageErreur(message="La transcription a échoué."))
        return
    if texte:
        await envoyer(ws, MessageTranscription(texte=texte[:TAILLE_MAX_QUESTION]))
    else:
        await envoyer(ws, MessageErreur(message="Je n'ai rien entendu. Réessayez."))


async def parler(ws: WebSocket, reponse: MessageReponse) -> None:
    """Envoie la voix passage par passage : la lecture commence dès le premier."""
    for numero, passage in enumerate(reponse.passages):
        try:
            son, phonemes, frequence = await asyncio.to_thread(
                synthetiser, passage.dit
            )
        except Exception:
            # Sans voix, l'étudiant garde la réponse écrite
            journal.exception("Erreur inattendue de la synthèse vocale")
            message = "La voix ne fonctionne pas. La réponse reste affichée."
            await envoyer(ws, MessageErreur(message=message))
            return
        try:
            if phonemes:
                levres = depuis_phonemes(phonemes, frequence)
            else:
                levres = await asyncio.to_thread(depuis_son, son)
        except Exception:
            journal.exception("Voix sans mouvement des lèvres")
            levres = []
        wav = base64.b64encode(son).decode("ascii")
        await envoyer(ws, MessageAudio(passage=numero, wav=wav, levres=levres))


async def se_souvenir(conversation: UUID) -> str:
    """Rend les échanges précédents. Sans mémoire, l'avatar répond quand même."""
    try:
        return await asyncio.to_thread(memoire.rappeler, conversation)
    except Exception:
        journal.exception("Mémoire illisible")
        return ""


async def retenir(
    conversation: UUID, demande: MessageQuestion, reponse: MessageReponse
) -> None:
    try:
        await asyncio.to_thread(
            memoire.retenir, conversation, demande.question, reponse
        )
    except Exception:
        journal.exception("Échange non enregistré dans la mémoire")


async def repondre(
    ws: WebSocket, demande: MessageQuestion, conversation: UUID
) -> None:
    """Envoie l'accusé de réception, les étapes de l'agent, sa réponse et sa voix."""
    # Un éditeur vide ou rempli d'espaces compte pour zéro ligne de code
    lignes = len(demande.code.splitlines()) if demande.code.strip() else 0
    await envoyer(ws, MessageAccuse(question=demande.question, lignes_de_code=lignes))

    messages = agent.repondre(demande, await se_souvenir(conversation))
    try:
        # Le travail de l'agent est bloquant : un autre fil évite de figer le serveur
        while (message := await asyncio.to_thread(next, messages, None)) is not None:
            await envoyer(ws, message)
            if isinstance(message, MessageReponse):
                await retenir(conversation, demande, message)
                await parler(ws, message)
    except WebSocketDisconnect:
        raise
    except Exception:
        # Le détail va dans la console du serveur, jamais dans le navigateur
        journal.exception("Erreur inattendue de l'agent")
        await envoyer(ws, MessageErreur(message="Une erreur est survenue sur le serveur."))


@app.websocket("/ws")
async def websocket(ws: WebSocket, conversation: UUID | None = None) -> None:
    """Garde la connexion ouverte et répond à chaque message, l'un après l'autre.

    « conversation » vient de la page : après une coupure, l'avatar se souvient.
    """
    conversation = conversation or uuid4()
    await ws.accept()
    try:
        while True:
            recu = await ws.receive()
            if recu["type"] == "websocket.disconnect":
                break
            # Le navigateur envoie le son en binaire et tout le reste en texte
            if (audio := recu.get("bytes")) is not None:
                await ecouter(ws, audio)
                continue
            demande = lire_demande(recu["text"])
            if isinstance(demande, MessageErreur):
                await envoyer(ws, demande)
            else:
                await repondre(ws, demande, conversation)
    except WebSocketDisconnect:
        # L'étudiant a fermé ou rechargé la page : fin normale
        pass
