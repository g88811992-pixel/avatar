"""Import d'une image : lecture du code, sans appeler le vrai Groq."""

import base64

import httpx
import pytest
from fastapi.testclient import TestClient
from test_etape5 import faux_groq  # noqa: F401

from app.image import TAILLE_MAX_IMAGE, nettoyer
from app.llm import MODELE_VISION, charger_prompt
from app.main import app

client = TestClient(app)

JPEG = b"\xff\xd8\xff\xe0 fausse image"
# Deux erreurs volontaires : deux-points oubliés et nom mal écrit
CODE = "def aire(largeur, hauteur)\n    return largeur * hauter\n"


def dit(texte: str) -> dict:
    return {"role": "assistant", "content": texte}


def envoyer(image: bytes = JPEG, type_mime: str = "image/jpeg") -> httpx.Response:
    return client.post("/api/image", content=image, headers={"Content-Type": type_mime})


def test_code_rendu_avec_ses_erreurs(faux_groq):  # noqa: F811
    requetes = faux_groq(dit(f"```python\n{CODE}```"))
    reponse = envoyer()
    assert reponse.status_code == 200
    assert reponse.json() == {"code": CODE}

    (requete,) = requetes
    assert requete["model"] == MODELE_VISION
    adresse = requete["messages"][1]["content"][1]["image_url"]["url"]
    entete, donnees = adresse.split(",")
    assert entete == "data:image/jpeg;base64"
    assert base64.b64decode(donnees) == JPEG


@pytest.mark.parametrize(
    ("reponse", "code"),
    [
        ("x = 1", "x = 1"),
        ("```\nif a:\n    b()\n```", "if a:\n    b()"),
        # Un seul espace de trop sur une ligne est une erreur à garder
        ("```python\na = 1\n b = 2\n```", "a = 1\n b = 2"),
        # La marge commune vient du cadrage de l'image
        ("```\n    for i in t:\n        f(i)\n```", "for i in t:\n    f(i)"),
        ("```\nif a:\n\tb()\n```", "if a:\n    b()"),
        ("```\na = 1\n```\n\n```\nb = 2\n```", "a = 1\n\nb = 2"),
    ],
    ids=["sans_bloc", "bloc", "espace_en_trop", "marge", "tabulation", "deux_blocs"],
)
def test_emballage_retire_sans_toucher_au_code(reponse, code):
    assert nettoyer(reponse) == code


@pytest.mark.parametrize(
    ("image", "type_mime", "statut", "extrait"),
    [
        (JPEG, "text/plain", 415, "JPEG"),
        (b"GIF89a", "image/png", 422, "JPEG"),
        (b"", "image/jpeg", 422, "JPEG"),
        (JPEG + bytes(TAILLE_MAX_IMAGE), "image/jpeg", 413, "lourde"),
    ],
    ids=["type_refuse", "faux_png", "vide", "trop_lourde"],
)
def test_images_refusees_sans_appeler_groq(image, type_mime, statut, extrait):
    reponse = envoyer(image, type_mime)
    assert reponse.status_code == statut
    assert extrait in reponse.json()["detail"]


def test_image_sans_code(faux_groq):  # noqa: F811
    faux_groq(dit("AUCUN_CODE"))
    reponse = envoyer()
    assert reponse.status_code == 422
    assert "pas de code" in reponse.json()["detail"]


def test_code_coupe_refuse(faux_groq):  # noqa: F811
    choix = {"index": 0, "finish_reason": "length", "message": dit("```\nx = 1")}
    corps = {
        "id": "x", "object": "chat.completion", "created": 0,
        "model": "faux", "choices": [choix],
    }
    faux_groq(httpx.Response(200, json=corps))
    reponse = envoyer()
    assert reponse.status_code == 503
    assert "trop de code" in reponse.json()["detail"]


@pytest.mark.parametrize(("statut", "extrait"), [(400, "image"), (429, "limite")])
def test_erreurs_de_groq_expliquees(faux_groq, statut, extrait):  # noqa: F811
    faux_groq(httpx.Response(statut, json={"error": {"message": "x"}}))
    reponse = envoyer()
    assert reponse.status_code == 503
    assert extrait in reponse.json()["detail"]


def test_prompt_interdit_de_corriger():
    prompt = charger_prompt("6_lire_image")
    assert prompt.startswith("# Règle de sécurité")
    assert "Ne corrige rien" in prompt
