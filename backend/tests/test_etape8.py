"""Validation des étapes 8 et 9 : le personnage, ses gestes et ses lèvres."""

import json
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from piper_tts.voice import PhonemeAlignment

from app import agent, main
from app.avatar import EMOTIONS, GESTES
from app.main import app
from app.messages import MessageReponse
from app.reponse import PassageParle
from app.voix.levres import SONS, depuis_phonemes, depuis_son
from app.voix.parler import synthetiser

PERSONNAGE = Path(__file__).parents[2] / "frontend/public/avatar/professeur.glb"
client = TestClient(app)


@pytest.fixture(scope="module")
def glb() -> dict:
    """Description JSON placée au début du fichier GLB."""
    if not PERSONNAGE.exists():
        pytest.skip("professeur.glb n'est pas dans frontend/public/avatar")
    contenu = PERSONNAGE.read_bytes()
    taille = struct.unpack("<I", contenu[12:16])[0]
    return json.loads(contenu[20 : 20 + taille])


def test_le_llm_ne_connait_que_les_gestes_du_personnage(glb):
    assert sorted(a["name"] for a in glb["animations"]) == sorted(GESTES)


def test_le_visage_a_toutes_les_formes_utilisees(glb):
    formes = {
        forme
        for maillage in glb["meshes"]
        for forme in maillage.get("extras", {}).get("targetNames", [])
    }
    assert {f"viseme_{viseme}" for viseme in SONS} <= formes
    assert {"mouthSmileLeft", "mouthFrownLeft", "eyeWideLeft", "eyeBlinkLeft"} <= formes


def test_emotions():
    assert EMOTIONS == ("neutre", "joie", "tristesse", "surprise")


def test_phonemes_traduits_en_formes():
    sons = [("^", 1000), ("p", 200), ("a", 3000), ("̃", 1000), ("$", 1000)]
    phonemes = [PhonemeAlignment(son, [0], duree) for son, duree in sons]
    formes = [(f.viseme, f.debut, f.fin) for f in depuis_phonemes(phonemes, 1000)]
    # Le tilde de « ã » prolonge la voyelle
    assert formes == [
        ("sil", 0, 1000), ("PP", 1000, 1200), ("aa", 1200, 5200), ("sil", 5200, 6200),
    ]


def test_fermeture_breve_allongee():
    sons = [("a", 100), ("p", 30), ("a", 100)]
    phonemes = [PhonemeAlignment(son, [0], duree) for son, duree in sons]
    formes = [(f.viseme, f.debut, f.fin) for f in depuis_phonemes(phonemes, 1000)]
    assert formes == [("aa", 0, 80), ("PP", 80, 150), ("aa", 150, 230)]


@pytest.mark.parametrize("source", ["phonemes de Piper", "Rhubarb"])
def test_levres_calees_sur_la_voix(source):
    son, phonemes, frequence = synthetiser("Papa parle beaucoup.")
    if source == "Rhubarb":
        levres = depuis_son(son)
    else:
        levres = depuis_phonemes(phonemes, frequence)
    assert levres[0].debut == 0
    # Chaque forme commence quand la précédente finit
    assert all(a.fin == b.debut for a, b in zip(levres, levres[1:]))
    # WAV de Piper : 22 050 mesures de 2 octets par seconde
    assert abs(levres[-1].fin - len(son) / 44.1) < 50
    # « p » et « b » ferment la bouche, les voyelles l'ouvrent
    formes = {forme.viseme for forme in levres}
    assert "PP" in formes and formes & {"aa", "E"}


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


def test_levres_en_panne_voix_conservee(monkeypatch):
    def en_panne(*_):
        raise OSError("panne")

    monkeypatch.setattr(agent, "repondre", _reponse)
    monkeypatch.setattr(main, "depuis_phonemes", en_panne)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        audio = [ws.receive_json() for _ in range(3)][2]
    assert audio["type"] == "audio"
    assert audio["wav"] and audio["levres"] == []
