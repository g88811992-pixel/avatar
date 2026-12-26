"""Point d'entrée du backend : la santé, la lecture d'une image et un WebSocket."""

import asyncio
import base64
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app import agent, memoire
from app.image import TAILLE_MAX_IMAGE, ImageRefusee, extraire_code
from app.llm import ErreurLLM
from app.messages import (
    TAILLE_MAX_CODE,
    TAILLE_MAX_QUESTION,
    MessageAccueil,
    MessageAccuse,
    MessageAudio,
    MessageCodeImage,
    MessageErreur,
    MessageEtape,
    MessageFini,
    MessageQuestion,
    MessageRaccrocher,
    MessageReponse,
    MessageTranscription,
)
from app.rag.recherche import BaseAbsente, rechercher
from app.voix.ecouter import AudioInvalide, Ecoute, prechauffer
from app.voix.levres import depuis_phonemes, depuis_son
from app.voix.parler import phrases, synthetiser

journal = logging.getLogger("uvicorn.error")

# Le champ « type » dit quel message le navigateur envoie
DEMANDES = TypeAdapter(
    Annotated[
        MessageQuestion | MessageRaccrocher | MessageAccueil,
        Field(discriminator="type"),
    ]
)


async def preparer_la_voix() -> None:
    try:
        await asyncio.gather(
            asyncio.to_thread(synthetiser, "Bonjour."),
            asyncio.to_thread(prechauffer),
        )
        journal.info("La voix et le micro sont prêts.")
    except Exception:
        # Nouvel essai à la première question
        journal.exception("La voix n'a pas pu être préparée")


async def preparer_la_documentation() -> None:
    try:
        await asyncio.to_thread(rechercher, "list")
        journal.info("La documentation est prête.")
    except BaseAbsente as erreur:
        journal.warning("%s", erreur)
    except Exception:
        # Nouvel essai à la première recherche
        journal.exception("La documentation n'a pas pu être préparée")


@asynccontextmanager
async def demarrage(_: FastAPI) -> AsyncIterator[None]:
    """Prépare la voix et la documentation, sans retarder l'ouverture de la page."""
    preparations = [
        asyncio.create_task(preparer_la_voix()),
        asyncio.create_task(preparer_la_documentation()),
    ]
    yield
    for preparation in preparations:
        preparation.cancel()


app = FastAPI(title="Avatar tuteur Python", lifespan=demarrage)


@app.get("/api/sante")
def sante() -> dict[str, str]:
    """Indique que le serveur est démarré."""
    return {"statut": "ok"}


@app.post("/api/image")
async def lire_une_image(requete: Request) -> MessageCodeImage:
    """Rend le code visible dans l'image reçue."""
    # Un autre site ouvert dans le navigateur ne peut pas envoyer ce type de contenu
    if requete.headers.get("content-type") not in ("image/jpeg", "image/png"):
        raise HTTPException(415, "Envoyez une image JPEG ou PNG.")
    image = bytearray()
    async for bloc in requete.stream():
        image += bloc
        if len(image) > TAILLE_MAX_IMAGE:
            raise HTTPException(413, "Cette image est trop lourde.")
    try:
        code = await asyncio.to_thread(extraire_code, bytes(image))
    except ImageRefusee as erreur:
        raise HTTPException(422, str(erreur)) from erreur
    except ErreurLLM as erreur:
        raise HTTPException(503, str(erreur)) from erreur
    except Exception as erreur:
        journal.exception("Erreur inattendue de la lecture d'image")
        raise HTTPException(500, "La lecture de l'image a échoué.") from erreur
    return MessageCodeImage(code=code)


def lire_demande(
    texte: str,
) -> MessageQuestion | MessageRaccrocher | MessageAccueil | MessageErreur:
    """Vérifie un message reçu avant de l'utiliser."""
    try:
        return DEMANDES.validate_json(texte)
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


async def comprendre(ws: WebSocket, ecoute: Ecoute) -> None:
    """Envoie la question entendue. La page la renvoie aussitôt, avec le code."""
    transcription = ecoute.terminer()
    texte = ""
    if transcription:
        if not transcription.done():
            await envoyer(ws, MessageEtape(texte="Je transcris ta question…"))
        try:
            texte = await asyncio.wrap_future(transcription)
        except Exception:
            journal.exception("Erreur inattendue de la transcription")
            await envoyer(ws, MessageErreur(message="La transcription a échoué."))
    if texte:
        await envoyer(ws, MessageTranscription(texte=texte[:TAILLE_MAX_QUESTION]))
    else:
        await envoyer(ws, MessageFini())


async def parler(ws: WebSocket, reponse: MessageReponse, deja_lus: int) -> bool:
    """Envoie la voix phrase par phrase : la lecture commence dès la première.

    « deja_lus » passages sont ignorés. Faux : la voix est en panne.
    """
    for numero, passage in enumerate(reponse.passages[deja_lus:], start=deja_lus):
        textes = phrases(passage.dit)
        for rang, texte in enumerate(textes, start=1):
            try:
                son, phonemes, frequence = await asyncio.to_thread(synthetiser, texte)
            except Exception:
                journal.exception("Erreur inattendue de la synthèse vocale")
                return False
            try:
                if phonemes:
                    levres = depuis_phonemes(phonemes, frequence)
                else:
                    levres = await asyncio.to_thread(depuis_son, son)
            except Exception:
                journal.exception("Voix sans mouvement des lèvres")
                levres = []
            audio = MessageAudio(
                passage=numero,
                suite=rang < len(textes),
                wav=base64.b64encode(son).decode("ascii"),
                levres=levres,
            )
            await envoyer(ws, audio)
    return True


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
    lus, voix = 0, True
    try:
        # Le travail de l'agent est bloquant : un autre fil évite de figer le serveur
        while (message := await asyncio.to_thread(next, messages, None)) is not None:
            await envoyer(ws, message)
            if isinstance(message, MessageReponse):
                voix = voix and await parler(ws, message, lus)
                lus = len(message.passages)
                if message.definitive:
                    await retenir(conversation, demande, message)
                    if not voix:
                        # Sans voix, l'étudiant reçoit la réponse par écrit
                        texte = " ".join(passage.dit for passage in message.passages)
                        panne = f"La voix ne fonctionne pas. Voici la réponse : {texte}"
                        await envoyer(ws, MessageErreur(message=panne))
    except WebSocketDisconnect:
        raise
    except Exception:
        # Le détail va dans la console du serveur, jamais dans le navigateur
        journal.exception("Erreur inattendue de l'agent")
        await envoyer(ws, MessageErreur(message="Une erreur est survenue sur le serveur."))
    await envoyer(ws, MessageFini())


@app.websocket("/ws")
async def websocket(ws: WebSocket, conversation: UUID | None = None) -> None:
    """Garde la connexion ouverte et répond à chaque message, l'un après l'autre.

    « conversation » vient de la page : après une coupure, l'avatar se souvient.
    """
    conversation = conversation or uuid4()
    await ws.accept()
    ecoute = Ecoute()
    try:
        while True:
            recu = await ws.receive()
            if recu["type"] == "websocket.disconnect":
                break
            # Le navigateur envoie le son en binaire et tout le reste en texte
            if (audio := recu.get("bytes")) is not None:
                try:
                    phrase_finie = ecoute.ajouter(audio)
                except AudioInvalide as erreur:
                    await envoyer(ws, MessageErreur(message=str(erreur)))
                    continue
                if phrase_finie:
                    await comprendre(ws, ecoute)
                    ecoute = Ecoute()
                continue
            demande = lire_demande(recu["text"])
            if isinstance(demande, MessageErreur):
                await envoyer(ws, demande)
                await envoyer(ws, MessageFini())
            elif isinstance(demande, MessageRaccrocher):
                ecoute = Ecoute()
            elif isinstance(demande, MessageAccueil):
                accueil = MessageReponse(passages=[agent.ACCUEIL])
                await envoyer(ws, accueil)
                await parler(ws, accueil, 0)
            else:
                # Un mot entendu juste avant la question n'en fait plus partie
                ecoute = Ecoute()
                await repondre(ws, demande, conversation)
    except WebSocketDisconnect:
        # L'étudiant a fermé ou rechargé la page : fin normale
        pass
