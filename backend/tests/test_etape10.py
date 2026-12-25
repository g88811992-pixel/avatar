"""Validation de l'étape 10 : la mémoire de la conversation."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import agent, main, memoire
from app.agent import repondre
from app.main import app
from app.messages import MessageQuestion, MessageReponse
from app.reponse import PassageParle
from tests.test_etape5 import TERMINE, faux_groq, finale, reponse_json  # noqa: F401

client = TestClient(app)


def reponse(dit: str, code: str | None = None) -> MessageReponse:
    passage = PassageParle(dit=dit, geste="expliquer", emotion="neutre", lignes=[])
    return MessageReponse(passages=[passage], code=code)


def test_derniers_echanges_dans_l_ordre():
    conversation = uuid4()
    assert memoire.rappeler(conversation) == ""
    for i in range(5):
        memoire.retenir(conversation, f"question {i}", reponse(f"réponse {i}", f"code_{i}"))
    texte = memoire.rappeler(conversation)
    assert "question 1" not in texte  # seuls les trois derniers sont rappelés
    assert texte.index("question 2") < texte.index("question 4")
    assert "code_4" in texte and "code_3" not in texte


def test_dernier_code_garde_apres_une_question_sans_code():
    conversation = uuid4()
    memoire.retenir(conversation, "corrige", reponse("Voilà.", "x = 1"))
    memoire.retenir(conversation, "pourquoi ?", reponse("Parce que."))
    assert "x = 1" in memoire.rappeler(conversation)


def test_conversations_separees():
    memoire.retenir(uuid4(), "question privée", reponse("réponse privée"))
    assert memoire.rappeler(uuid4()) == ""


def test_texte_piege_enregistre_tel_quel():
    conversation = uuid4()
    piege = "'); DROP TABLE echanges; --"
    memoire.retenir(conversation, piege, reponse("Bien."))
    assert piege in memoire.rappeler(conversation)


def test_historique_donne_au_llm(faux_groq):  # noqa: F811
    requetes = faux_groq(
        reponse_json(intention="question", sujet_python=True), TERMINE, finale()
    )
    question = MessageQuestion(type="question", question="Et pourquoi ?")
    list(repondre(question, "Étudiant : que fait len ?"))
    assert len(requetes) == 3
    for requete in requetes:
        assert "que fait len ?" in requete["messages"][1]["content"]


@pytest.fixture
def historiques(monkeypatch):
    """Agent simulé, sans voix. Retourne les historiques qu'il reçoit."""
    recus = []

    def simule(demande, historique):
        recus.append(historique)
        yield reponse(f"Réponse à {demande.question}")

    monkeypatch.setattr(agent, "repondre", simule)
    monkeypatch.setattr(main, "synthetiser", lambda texte: (b"", [], 22050))
    monkeypatch.setattr(main, "depuis_son", lambda son: [])
    return recus


def demander(question: str, conversation) -> None:
    with client.websocket_connect(f"/ws?conversation={conversation}") as ws:
        ws.send_text(f'{{"type": "question", "question": "{question}"}}')
        assert [ws.receive_json()["type"] for _ in range(3)] == [
            "accuse", "reponse", "audio",
        ]


def test_souvenir_apres_une_coupure(historiques):
    conversation = uuid4()
    demander("un", conversation)
    demander("deux", conversation)  # nouvelle connexion, même conversation
    demander("trois", uuid4())
    assert historiques[0] == "" and historiques[2] == ""
    assert "Réponse à un" in historiques[1]


def test_memoire_en_panne_reponse_conservee(historiques, monkeypatch, tmp_path):
    monkeypatch.setattr(memoire, "FICHIER", tmp_path)  # un dossier, pas un fichier
    demander("un", uuid4())
    assert historiques == [""]


def test_conversation_invalide_refusee():
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws?conversation=abc") as ws:
            ws.receive_json()
