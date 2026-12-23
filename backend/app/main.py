"""Point d'entrée du backend : une route de santé et un WebSocket."""

import asyncio
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError

from app import agent
from app.messages import (
    TAILLE_MAX_CODE,
    TAILLE_MAX_QUESTION,
    MessageAccuse,
    MessageErreur,
    MessageQuestion,
)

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


async def repondre(ws: WebSocket, demande: MessageQuestion) -> None:
    """Envoie l'accusé de réception, les étapes de l'agent, puis sa réponse."""

    async def envoyer(message: BaseModel) -> None:
        await ws.send_text(message.model_dump_json())

    # Un éditeur vide ou rempli d'espaces compte pour zéro ligne de code
    lignes = len(demande.code.splitlines()) if demande.code.strip() else 0
    await envoyer(MessageAccuse(question=demande.question, lignes_de_code=lignes))

    messages = agent.repondre(demande)
    try:
        # Le travail de l'agent est bloquant : un autre fil évite de figer le serveur
        while (message := await asyncio.to_thread(next, messages, None)) is not None:
            await envoyer(message)
    except WebSocketDisconnect:
        raise
    except Exception:
        # Le détail va dans la console du serveur, jamais dans le navigateur
        journal.exception("Erreur inattendue de l'agent")
        await envoyer(MessageErreur(message="Une erreur est survenue sur le serveur."))


@app.websocket("/ws")
async def websocket(ws: WebSocket) -> None:
    """Garde la connexion ouverte et répond à chaque message, l'un après l'autre."""
    await ws.accept()
    try:
        while True:
            demande = lire_demande(await ws.receive_text())
            if isinstance(demande, MessageErreur):
                await ws.send_text(demande.model_dump_json())
            else:
                await repondre(ws, demande)
    except WebSocketDisconnect:
        # L'étudiant a fermé ou rechargé la page : fin normale
        pass
