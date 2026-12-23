"""Point d'entrée du backend : une route de santé et un WebSocket."""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.messages import (
    TAILLE_MAX_CODE,
    TAILLE_MAX_QUESTION,
    MessageAccuse,
    MessageErreur,
    MessageQuestion,
)

app = FastAPI(title="Avatar tuteur Python")


@app.get("/api/sante")
def sante() -> dict[str, str]:
    """Indique que le serveur est démarré."""
    return {"statut": "ok"}


def traiter_message(texte: str) -> MessageAccuse | MessageErreur:
    """Vérifie un message reçu et prépare la réponse.

    À cette étape, le serveur accuse seulement réception. Le LLM et les outils
    seront branchés ici dans les étapes suivantes.
    """
    try:
        demande = MessageQuestion.model_validate_json(texte)
    except ValidationError:
        return MessageErreur(
            message=(
                "Demande refusée : la question est obligatoire "
                f"({TAILLE_MAX_QUESTION} caractères au maximum) et le code est "
                f"limité à {TAILLE_MAX_CODE} caractères."
            )
        )

    # Un éditeur vide ou rempli d'espaces compte pour zéro ligne de code
    lignes = len(demande.code.splitlines()) if demande.code.strip() else 0
    return MessageAccuse(question=demande.question, lignes_de_code=lignes)


@app.websocket("/ws")
async def websocket(ws: WebSocket) -> None:
    """Garde la connexion ouverte et répond à chaque message, l'un après l'autre."""
    await ws.accept()
    try:
        while True:
            reponse = traiter_message(await ws.receive_text())
            await ws.send_text(reponse.model_dump_json())
    except WebSocketDisconnect:
        # L'étudiant a fermé ou rechargé la page : fin normale
        pass
