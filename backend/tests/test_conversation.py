"""Validation des salutations et des petites questions du quotidien, avec un faux Groq."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import agent, main
from app.llm import charger_prompt
from app.messages import MessageReponse
from app.reponse import PassageParle
from tests.test_etape5 import (  # noqa: F401
    CODE,
    TERMINE,
    faux_groq,
    faux_outils,
    finale,
    jouer,
    reponse_json,
)


def parole(dit: str, geste: str = "saluer") -> dict:
    return reponse_json(
        passages=[{"dit": dit, "geste": geste, "emotion": "joie", "lignes": [1]}]
    )


# L'éditeur contient un exemple dès l'ouverture de la page : il ne doit rien changer
@pytest.mark.parametrize("code", ["", CODE])
@pytest.mark.parametrize("sujet_python", [True, False])
def test_bonjour_sans_outil_ni_code(faux_groq, faux_outils, code, sujet_python):  # noqa: F811
    requetes = faux_groq(
        reponse_json(intention="conversation", sujet_python=sujet_python),
        parole("Bonjour ! Comment vas-tu ?"),
    )
    reponse = jouer("Bonjour", code)[-1]
    assert isinstance(reponse, MessageReponse) and reponse.definitive
    assert reponse.passages[0].geste == "saluer"
    assert reponse.passages[0].lignes == []
    assert reponse.code is None and reponse.sources == []
    assert reponse.tests_avant is None and reponse.tests_apres is None
    assert len(requetes) == 2 and faux_outils == []
    assert "def moyenne" not in requetes[1]["messages"][1]["content"]


def test_date_et_heure_donnees_au_llm(faux_groq):  # noqa: F811
    requetes = faux_groq(
        reponse_json(intention="conversation", sujet_python=False),
        parole("Nous sommes vendredi.", "expliquer"),
    )
    jouer("Quel jour sommes-nous ?")
    assert str(datetime.now().year) in requetes[1]["messages"][1]["content"]
    assert agent._moment(datetime(2026, 12, 6, 8, 5)) == "dimanche 6 décembre 2026, 8 h 05"


def test_vraie_question_python_inchangee(faux_groq):  # noqa: F811
    faux_groq(reponse_json(intention="question", sujet_python=True), TERMINE, finale())
    assert jouer("Bonjour, que fait len ?")[-1].passages[0].dit == "Voici mon explication."


@pytest.mark.parametrize(
    "dit, attendu",
    [
        ("Bonsoir !", "saluer"),
        ("À bientôt, bonne soirée.", "saluer"),
        ("Une liste garde ses éléments dans l'ordre.", "expliquer"),
    ],
)
def test_la_main_ne_s_agite_que_pour_un_salut(dit, attendu):
    passage = PassageParle(dit=dit, geste="saluer", emotion="joie", lignes=[])
    assert agent._accorder_geste(passage, False).geste == attendu


def test_accueil_a_l_ouverture_de_la_page(monkeypatch):
    monkeypatch.setattr(main, "synthetiser", lambda texte: (b"son", [], 22050))
    monkeypatch.setattr(main, "depuis_son", lambda son: [])
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_text('{"type": "accueil"}')
        reponse, *sons = [ws.receive_json() for _ in range(4)]
    phrase = "Bonjour ! Je suis votre tuteur Python. Comment puis-je vous aider ?"
    assert reponse["passages"][0]["dit"] == phrase
    assert reponse["passages"][0]["geste"] == "saluer"
    assert [son["type"] for son in sons] == ["audio"] * 3
    # Le prompt cite la même phrase : sinon, l'avatar se présenterait deux fois
    assert phrase in charger_prompt("7_converser")
