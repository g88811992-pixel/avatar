"""Validation de l'étape 1 : le serveur répond et vérifie les messages."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.messages import TAILLE_MAX_CODE

client = TestClient(app)


def echanger(message: str) -> dict:
    """Envoie un message sur le WebSocket et retourne la réponse."""
    with client.websocket_connect("/ws") as ws:
        ws.send_text(message)
        return ws.receive_json()


def test_sante():
    reponse = client.get("/api/sante")
    assert reponse.status_code == 200
    assert reponse.json() == {"statut": "ok"}


def test_code_et_question():
    message = (
        '{"type": "question", "question": "corrige ce code",'
        ' "code": "def f():\\n    return 1"}'
    )
    assert echanger(message) == {
        "type": "accuse",
        "question": "corrige ce code",
        "lignes_de_code": 2,
    }


def test_question_seule():
    reponse = echanger('{"type": "question", "question": "Que fait len ?"}')
    assert reponse["type"] == "accuse"
    assert reponse["lignes_de_code"] == 0


@pytest.mark.parametrize(
    "message",
    [
        "ceci n'est pas du JSON",
        '{"type": "question", "question": "   "}',
        '{"type": "inconnu", "question": "bonjour"}',
        '{"type": "question", "question": "a", "code": "%s"}'
        % ("x" * (TAILLE_MAX_CODE + 1)),
    ],
    ids=["json_invalide", "question_vide", "type_inconnu", "code_trop_long"],
)
def test_messages_refuses(message):
    assert echanger(message)["type"] == "erreur"


def test_connexion_conservee_apres_une_erreur():
    with client.websocket_connect("/ws") as ws:
        ws.send_text("invalide")
        assert ws.receive_json()["type"] == "erreur"
        assert ws.receive_json()["type"] == "fini"
        ws.send_text('{"type": "question", "question": "toujours là ?"}')
        assert ws.receive_json()["type"] == "accuse"
