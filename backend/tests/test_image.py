"""Import d'une image : lecture du code, sans appeler le vrai Groq."""

import base64
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from test_etape5 import faux_groq  # noqa: F401

from app.image import TAILLE_MAX_IMAGE, Ligne, lire_positions, reconstruire
from app.llm import MODELE_VISION, charger_prompt
from app.main import app

client = TestClient(app)

EXEMPLES = Path(__file__).parent.parent / "exemples"
JPEG = (EXEMPLES / "image_manuscrite.jpg").read_bytes()
# Deux erreurs volontaires : deux-points oubliés et nom mal écrit
CODE = "def aire(largeur, hauteur)\n    return largeur * hauter\n"
LU = "100 100|def aire(largeur, hauteur)\n160 160|return largeur * hauter"


def dit(texte: str) -> dict:
    return {"role": "assistant", "content": texte}


def envoyer(image: bytes = JPEG, type_mime: str = "image/jpeg") -> httpx.Response:
    return client.post("/api/image", content=image, headers={"Content-Type": type_mime})


def test_code_rendu_avec_ses_erreurs(faux_groq):  # noqa: F811
    requetes = faux_groq(dit(f"```\n{LU}\n```"))
    reponse = envoyer()
    assert reponse.status_code == 200
    assert reponse.json() == {"code": CODE}

    (requete,) = requetes
    assert requete["model"] == MODELE_VISION
    adresse = requete["messages"][1]["content"][1]["image_url"]["url"]
    entete, donnees = adresse.split(",")
    assert entete == "data:image/jpeg;base64"
    assert base64.b64decode(donnees) == JPEG


# Réponses réelles du modèle (25/12/2026) pour quatre photos de 1100 x 900 pixels et la
# capture d'écran. Les photos sont penchées et contiennent des lignes mal placées
LUES = {
    "retour_dans_la_boucle": (
        (1100, 900),
        """188 138|def compter_pairs(nombres):
245 198|compteur = 0
245 248|for n in nombres:
305 308|if n % 2 = 0:
375 358|compteur += 1
315 418|return compteur
195 528|print(compter_pairs([1, 2, 4]))""",
        """def compter_pairs(nombres):
    compteur = 0
    for n in nombres:
        if n % 2 = 0:
            compteur += 1
        return compteur

print(compter_pairs([1, 2, 4]))
""",
    ),
    "corps_non_indente": (
        (1100, 900),
        """188 128|notes = [12, 8, 15]
188 178|total = 0
188 238|for note in notes:
188 295|total = total + note
245 355|if note > 10:
300 410|print("reussi")
188 465|moyenne = total / len(notes)
188 520|print(moyenne)""",
        """notes = [12, 8, 15]
total = 0
for note in notes:
total = total + note
    if note > 10:
        print("reussi")
moyenne = total / len(notes)
print(moyenne)
""",
    ),
    "code_juste": (
        (1100, 900),
        """162 138|def maximum(liste):
222 203|m = liste[0]
228 252|for x in liste:
272 305|if x > m:
338 362|m = x
228 425|return m
185 538|print(maximum([3, 9, 4]))""",
        """def maximum(liste):
    m = liste[0]
    for x in liste:
        if x > m:
            m = x
    return m

print(maximum([3, 9, 4]))
""",
    ),
    "sinon_decale": (
        (1100, 900),
        """190 130|def signe(n):
250 185|if n > 0:
310 245|print("positif")
310 305|else:
310 360|print("negatif")
300 415|return n
185 525|signe(5)""",
        """def signe(n):
    if n > 0:
        print("positif")
        else:
        print("negatif")
        return n

signe(5)
""",
    ),
    "capture": (
        (760, 330),
        """125 88|def moyenne(notes)
181 118|total = 0
181 148|for note in notes:
237 178|total += note
181 208|return totl / len(notes)
|
125 268|print(moyenne([12, 15, 9]))""",
        """def moyenne(notes)
    total = 0
    for note in notes:
        total += note
    return totl / len(notes)

print(moyenne([12, 15, 9]))
""",
    ),
}


@pytest.mark.parametrize(("taille", "reponse", "code"), LUES.values(), ids=LUES)
def test_indentation_visible_gardee(taille, reponse, code):
    assert reconstruire(lire_positions(reponse, *taille)) == code


def test_longue_photo_penchee():
    """La marge glisse de plus d'un niveau entre la première et la dernière ligne."""
    lignes = [Ligne(100, 0, "def f():")]
    lignes += [Ligne(160 + 3 * n, 50 * n, f"a{n} = {n}") for n in range(1, 31)]
    lignes += [Ligne(100 + 3 * 31, 50 * 31, "f()")]
    code = reconstruire(lignes).splitlines()
    assert code[0] == "def f():" and code[-1] == "f()"
    assert all(ligne.startswith("    a") for ligne in code[1:-1])


@pytest.mark.parametrize(
    ("positions", "colonnes"),
    [
        # Extrait dont la première ligne est plus à droite que la suite
        ([100, 50, 50], [4, 0, 0]),
        # Deux niveaux sautés d'un coup, puis retour à un niveau jamais vu
        ([0, 50, 100, 0, 100, 50], [0, 4, 8, 0, 8, 4]),
        ([30], [0]),
    ],
    ids=["debut_a_droite", "niveau_saute", "une_ligne"],
)
def test_positions_inhabituelles(positions, colonnes):
    lignes = [Ligne(x, 30 * n, "x") for n, x in enumerate(positions)]
    code = reconstruire(lignes).splitlines()
    assert [len(ligne) - 1 for ligne in code] == colonnes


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


def test_reponse_sans_positions_refusee(faux_groq):  # noqa: F811
    faux_groq(dit("Voici le code : x = 1"))
    reponse = envoyer()
    assert reponse.status_code == 503
    assert "mal lue" in reponse.json()["detail"]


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
