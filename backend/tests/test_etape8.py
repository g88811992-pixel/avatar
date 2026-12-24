"""Validation des étapes 8 et 9 : le personnage, ses gestes et ses lèvres."""

import json
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import agent, main
from app.avatar import EMOTIONS, GESTES
from app.main import app
from app.messages import MessageReponse
from app.reponse import PassageParle
from app.voix.levres import VISEMES, animer
from app.voix.parler import synthetiser

PERSONNAGE = Path(__file__).parents[2] / "frontend/public/avatar/claudia.glb"
client = TestClient(app)


@pytest.fixture(scope="module")
def glb() -> dict:
    """Description JSON placée au début du fichier GLB."""
    if not PERSONNAGE.exists():
        pytest.skip("claudia.glb n'est pas dans frontend/public/avatar")
    contenu = PERSONNAGE.read_bytes()
    taille = struct.unpack("<I", contenu[12:16])[0]
    return json.loads(contenu[20 : 20 + taille])


def test_le_llm_ne_connait_que_les_gestes_du_personnage(glb):
    assert sorted(a["name"] for a in glb["animations"]) == sorted(GESTES)


def test_le_visage_a_toutes_les_formes_utilisees(glb):
    formes = set(glb["meshes"][0]["extras"]["targetNames"])
    assert {f"viseme_{v}" for v in VISEMES.values()} <= formes
    assert {"mouthSmileLeft", "mouthFrownLeft", "eyeWideLeft", "eyeBlinkLeft"} <= formes


def test_emotions():
    assert EMOTIONS == ("neutre", "joie", "tristesse", "surprise")


def test_levres_calees_sur_la_voix():
    son = synthetiser("Papa parle beaucoup.")
    levres = animer(son)
    assert levres[0].debut == 0
    # Chaque forme commence quand la précédente finit
    assert all(a.fin == b.debut for a, b in zip(levres, levres[1:]))
    # WAV de Piper : 22 050 mesures de 2 octets par seconde
    assert abs(levres[-1].fin - len(son) / 44.1) < 50
    # « p » et « b » ferment la bouche, les voyelles l'ouvrent
    assert {"PP", "E"} <= {forme.viseme for forme in levres}


def _reponse(demande, historique):
    passage = PassageParle(dit="Bravo !", geste="feliciter", emotion="joie", lignes=[])
    yield MessageReponse(passages=[passage])


def test_geste_emotion_voix_et_levres_envoyes(monkeypatch):
    monkeypatch.setattr(agent, "repondre", _reponse)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        _, reponse, audio = [ws.receive_json() for _ in range(3)]
    assert reponse["passages"][0]["geste"] == "feliciter"
    assert reponse["passages"][0]["emotion"] == "joie"
    assert audio["levres"]


def test_rhubarb_en_panne_voix_conservee(monkeypatch):
    def en_panne(son):
        raise OSError("panne")

    monkeypatch.setattr(agent, "repondre", _reponse)
    monkeypatch.setattr(main, "animer", en_panne)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        audio = [ws.receive_json() for _ in range(3)][2]
    assert audio["type"] == "audio"
    assert audio["wav"] and audio["levres"] == []
