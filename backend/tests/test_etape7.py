"""Validation de l'étape 7 : la voix, avec les vrais modèles."""

import base64
from io import BytesIO

import numpy as np
import pytest
from fastapi.testclient import TestClient
from faster_whisper.audio import decode_audio

from app import agent, main
from app.main import app
from app.messages import MessageReponse
from app.reponse import PassageParle
from app.voix.ecouter import (
    ECHANTILLONS_PAR_SECONDE,
    TAILLE_MAX_BLOC,
    AudioInvalide,
    Ecoute,
    transcrire,
)
from app.voix.parler import phrases, preparer, synthetiser

client = TestClient(app)


def dire(texte: str) -> np.ndarray:
    """Un étudiant simulé : la voix de Piper, à la fréquence du micro."""
    wav, _, _ = synthetiser(texte)
    return decode_audio(BytesIO(wav), sampling_rate=ECHANTILLONS_PAR_SECONDE)


def silence(secondes: float) -> np.ndarray:
    return np.zeros(int(secondes * ECHANTILLONS_PAR_SECONDE), dtype=np.float32)


def blocs(*sons: np.ndarray) -> list[bytes]:
    """Découpe le son comme le navigateur : 64 ms par message, sur 16 bits."""
    son = (np.concatenate(sons) * 32767).astype("<i2")
    return [son[i : i + 1024].tobytes() for i in range(0, len(son) - 1023, 1024)]


def test_texte_prononcable():
    assert preparer("ma_note == [] dans moyenne()") == "ma note égal à liste vide dans moyenne"
    assert preparer("une ZeroDivisionError") == "une Zero Division Error"


def test_decoupage_en_phrases():
    assert phrases("Bonjour ! Que vaut x.y ? Il vaut 3.14.") == [
        "Bonjour !", "Que vaut x.y ?", "Il vaut 3.14.",
    ]


def test_la_bouche_puis_les_oreilles():
    son = dire("Quelle est la différence entre une liste et un tuple ?")
    assert 2 < len(son) / ECHANTILLONS_PAR_SECONDE < 6
    texte = transcrire(son)
    assert "liste" in texte and "tuple" in texte


def test_longue_question():
    """Au-delà de 30 secondes, le début et la fin sont transcrits."""
    texte = transcrire(
        np.concatenate(
            [
                dire("Ma fonction moyenne plante quand la liste est vide."),
                silence(28),
                dire("Quelle est la différence entre une liste et un tuple ?"),
            ]
        )
    )
    assert "moyenne" in texte and "tuple" in texte


def test_silence():
    assert transcrire(silence(3)) == ""


def test_fin_de_phrase_detectee():
    ecoute = Ecoute()
    son = blocs(silence(2), dire("Corrige ce code."), silence(2))
    fin = next(i for i, bloc in enumerate(son) if ecoute.ajouter(bloc))
    # La phrase finit 2 secondes avant la fin : on l'a su 0,5 à 1,2 seconde après
    assert 0.8 < (len(son) - 1 - fin) * 0.064 < 1.5
    assert "code" in ecoute.terminer().result()


def test_une_hesitation_ne_coupe_pas_la_question():
    ecoute = Ecoute()
    debut, suite = dire("Explique-moi"), dire("les listes en Python.")
    son = blocs(debut, silence(0.4), suite, silence(1.2))
    fin = next(i for i, bloc in enumerate(son) if ecoute.ajouter(bloc))
    assert fin * 1024 > len(debut) + len(suite)
    texte = ecoute.terminer().result()
    assert "xplique" in texte and "liste" in texte


def test_personne_ne_parle():
    ecoute = Ecoute()
    assert not any(ecoute.ajouter(bloc) for bloc in blocs(silence(5)))
    assert ecoute.terminer() is None
    assert len(ecoute._son) < 2 * ECHANTILLONS_PAR_SECONDE  # mémoire bornée


@pytest.mark.parametrize(
    "bloc",
    [b"", b"abc", bytes(TAILLE_MAX_BLOC + 2)],
    ids=["vide", "incomplet", "trop_lourd"],
)
def test_sons_refuses(bloc):
    with pytest.raises(AudioInvalide):
        Ecoute().ajouter(bloc)


def recevoir_jusqua_fini(ws) -> list[dict]:
    recus = [ws.receive_json()]
    while recus[-1]["type"] != "fini":
        recus.append(ws.receive_json())
    return recus


def test_micro_en_direct_par_le_websocket():
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(b"abc")
        assert ws.receive_json()["type"] == "erreur"
        for bloc in blocs(dire("Corrige ce code."), silence(1.2)):
            ws.send_bytes(bloc)
        recu = ws.receive_json()
        if recu["type"] == "etape":
            recu = ws.receive_json()
        assert recu["type"] == "transcription" and "code" in recu["texte"]


def recevoir_transcription(ws) -> str:
    while (recu := ws.receive_json())["type"] != "transcription":
        pass
    return recu["texte"]


def test_raccrocher_oublie_la_phrase_commencee():
    with client.websocket_connect("/ws") as ws:
        for bloc in blocs(dire("Explique-moi les dictionnaires.")):
            ws.send_bytes(bloc)
        ws.send_text('{"type": "raccrocher"}')
        for bloc in blocs(dire("Corrige ce code."), silence(1.2)):
            ws.send_bytes(bloc)
        texte = recevoir_transcription(ws)
    assert "code" in texte and "dictionnaire" not in texte


def test_plusieurs_questions_dans_le_meme_appel(monkeypatch):
    """Le micro reste ouvert : chaque question reçoit sa réponse, sans rien rouvrir."""
    monkeypatch.setattr(agent, "repondre", _reponse)
    with client.websocket_connect("/ws") as ws:
        for question, mot in [
            ("Corrige ce code.", "code"),
            ("Comment trier une liste ?", "liste"),
            ("Quelle est la différence entre une liste et un tuple ?", "tuple"),
        ]:
            for bloc in blocs(silence(1), dire(question), silence(1.2)):
                ws.send_bytes(bloc)
            texte = recevoir_transcription(ws)
            assert mot in texte
            ws.send_json({"type": "question", "question": texte})
            assert recevoir_jusqua_fini(ws)[-2]["type"] == "audio"


def _reponse(demande, historique):
    passages = [
        PassageParle(dit=dit, geste="expliquer", emotion="neutre", lignes=[])
        for dit in ("Bonjour. Tout va bien.", "Regarde la ligne cinq.")
    ]
    yield MessageReponse(passages=passages)


def test_reponse_lue_phrase_par_phrase(monkeypatch):
    monkeypatch.setattr(agent, "repondre", _reponse)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        recus = recevoir_jusqua_fini(ws)
    assert [m["type"] for m in recus] == [
        "accuse", "reponse", "audio", "audio", "audio", "fini",
    ]
    assert [(m["passage"], m["suite"]) for m in recus[2:5]] == [
        (0, True), (0, False), (1, False),
    ]
    assert base64.b64decode(recus[2]["wav"]).startswith(b"RIFF")


def test_la_voix_commence_avant_la_fin_des_tests(monkeypatch):
    """Le premier passage est lu pendant les tests, et n'est pas lu deux fois."""
    evenements = []

    def simule(demande, historique):
        reponse = next(_reponse(demande, historique))
        yield reponse.model_copy(
            update={"passages": reponse.passages[:1], "definitive": False}
        )
        evenements.append("tests")
        yield reponse

    def voix(texte):
        evenements.append(texte)
        return b"", [], 22050

    monkeypatch.setattr(agent, "repondre", simule)
    monkeypatch.setattr(main, "synthetiser", voix)
    monkeypatch.setattr(main, "depuis_son", lambda son: [])
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        recus = recevoir_jusqua_fini(ws)
    assert evenements == ["Bonjour.", "Tout va bien.", "tests", "Regarde la ligne cinq."]
    assert [m["passage"] for m in recus if m["type"] == "audio"] == [0, 0, 1]


def test_voix_en_panne_reponse_ecrite(monkeypatch):
    def en_panne(texte):
        raise RuntimeError("panne")

    monkeypatch.setattr(agent, "repondre", _reponse)
    monkeypatch.setattr(main, "synthetiser", en_panne)
    with client.websocket_connect("/ws") as ws:
        ws.send_text('{"type": "question", "question": "bonjour"}')
        recus = recevoir_jusqua_fini(ws)
    assert [m["type"] for m in recus] == ["accuse", "reponse", "erreur", "fini"]
    assert "Regarde la ligne cinq." in recus[2]["message"]
