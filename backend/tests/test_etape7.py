"""Validation de l'étape 7 : la voix, avec les vrais modèles."""

import base64
import wave
from io import BytesIO

import pytest
from fastapi.testclient import TestClient

from app import agent, main
from app.main import app
from app.messages import MessageReponse
from app.reponse import PassageParle
from app.voix.ecouter import TAILLE_MAX_AUDIO, AudioInvalide, transcrire
from app.voix.parler import preparer, synthetiser

client = TestClient(app)


def silence(secondes: int) -> bytes:
    sortie = BytesIO()
    with wave.open(sortie, "wb") as fichier:
        fichier.setparams((1, 2, 4_000, 0, "NONE", ""))
        fichier.writeframes(bytes(2 * 4_000 * secondes))
    return sortie.getvalue()


def test_texte_prononcable():
    assert preparer("ma_note == [] dans moyenne()") == "ma note égal à liste vide dans moyenne"
    assert preparer("une ZeroDivisionError") == "une Zero Division Error"


def test_la_bouche_puis_les_oreilles():
    son, _, _ = synthetiser("Quelle est la différence entre une liste et un tuple ?")
    with wave.open(BytesIO(son)) as fichier:
        assert 2 < fichier.getnframes() / fichier.getframerate() < 6
    texte = transcrire(son)
    assert "liste" in texte and "tuple" in texte


def test_silence():
    assert transcrire(silence(3)) == ""


@pytest.mark.parametrize(
    "audio",
    [b"", b"pas du son", bytes(TAILLE_MAX_AUDIO + 1), silence(70)],
    ids=["vide", "illisible", "trop_lourd", "trop_long"],
)
def test_enregistrements_refuses(audio):
    with pytest.raises(AudioInvalide):
        transcrire(audio)


def test_micro_par_le_websocket():
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(b"pas du son")
        assert ws.receive_json()["type"] == "erreur"
        ws.send_bytes(synthetiser("Corrige ce code.")[0])
        recu = ws.receive_json()
    assert recu["type"] == "transcription"
    assert "code" in recu["texte"]


def _reponse(demande, historique):
    passages = [
        PassageParle(dit=dit, geste="expliquer", emotion="neutre", lignes=[])
        for dit in ("Bonjour.", "Regarde la ligne cinq.")
    ]
    yield MessageReponse(passages=passages)


def test_reponse_lue_passage_par_passage(monkeypatch):
    monkeypatch.setattr(agent, "repondre", _reponse)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        recus = [ws.receive_json() for _ in range(4)]
    assert [m["type"] for m in recus] == ["accuse", "reponse", "audio", "audio"]
    assert [m["passage"] for m in recus[2:]] == [0, 1]
    assert base64.b64decode(recus[2]["wav"]).startswith(b"RIFF")


def test_voix_en_panne_reponse_conservee(monkeypatch):
    def en_panne(texte):
        raise RuntimeError("panne")

    monkeypatch.setattr(agent, "repondre", _reponse)
    monkeypatch.setattr(main, "synthetiser", en_panne)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        recus = [ws.receive_json() for _ in range(3)]
    assert [m["type"] for m in recus] == ["accuse", "reponse", "erreur"]
    assert "reste affichée" in recus[2]["message"]
