"""Import d'une image : lecture du code, sans appeler le vrai Groq."""

import base64
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from test_etape5 import faux_groq  # noqa: F401

from app.image import TAILLE_MAX_IMAGE, Ligne, lire_positions, reconstruire
from app.llm import MODELE_VISION
from app.main import app

client = TestClient(app)

EXEMPLES = Path(__file__).parent.parent / "exemples"
JPEG = (EXEMPLES / "image_manuscrite.jpg").read_bytes()
# Deux erreurs volontaires : deux-points oubliés et nom mal écrit
CODE = "def aire(largeur, hauteur)\n    return largeur * hauter\n"


def dit(texte: str) -> dict:
    return {"role": "assistant", "content": texte}


def lu(*lignes: tuple[tuple[int, int], str]) -> str:
    """Une réponse du modèle : un tableau JSON dans un bloc de code."""
    boites = [
        {"bbox_2d": [x, y, x + 200, y + 40], "text_content": texte}
        for (x, y), texte in lignes
    ]
    return f"```json\n{json.dumps(boites)}\n```"


def envoyer(image: bytes = JPEG, type_mime: str = "image/jpeg") -> httpx.Response:
    return client.post("/api/image", content=image, headers={"Content-Type": type_mime})


def test_code_rendu_avec_ses_erreurs(faux_groq):  # noqa: F811
    lignes = CODE.splitlines()
    requetes = faux_groq(dit(lu(((100, 100), lignes[0]), ((160, 160), lignes[1]))))
    reponse = envoyer()
    assert reponse.status_code == 200
    assert reponse.json() == {"code": CODE}

    (requete,) = requetes
    assert requete["model"] == MODELE_VISION
    adresse = requete["messages"][1]["content"][1]["image_url"]["url"]
    entete, donnees = adresse.split(",")
    assert entete == "data:image/jpeg;base64"
    assert base64.b64decode(donnees) == JPEG


# Pour chaque image : sa taille, le code à retrouver et le coin de chaque ligne, tel que
# le vrai modèle l'a mesuré le 25/12/2026. Les photos sont penchées et contiennent des
# lignes mal placées
LUES = {
    "retour_dans_la_boucle": (
        (1100, 900),
        """def compter_pairs(nombres):
    compteur = 0
    for n in nombres:
        if n % 2 = 0:
            compteur += 1
        return compteur

print(compter_pairs([1, 2, 4]))
""",
        [
            (168, 112),
            (228, 183),
            (228, 238),
            (288, 294),
            (362, 349),
            (300, 405),
            (178, 503),
        ],
    ),
    "corps_non_indente": (
        (1100, 900),
        """notes = [12, 8, 15]
total = 0
for note in notes:
total = total + note
    if note > 10:
        print("reussi")
moyenne = total / len(notes)
print(moyenne)
""",
        [
            (183, 107),
            (185, 163),
            (183, 217),
            (183, 269),
            (227, 328),
            (281, 378),
            (178, 438),
            (173, 493),
        ],
    ),
    "code_juste": (
        (1100, 900),
        """def maximum(liste):
    m = liste[0]
    for x in liste:
        if x > m:
            m = x
    return m

print(maximum([3, 9, 4]))
""",
        [
            (168, 118),
            (232, 181),
            (234, 234),
            (281, 287),
            (333, 344),
            (234, 408),
            (192, 503),
        ],
    ),
    "sinon_decale": (
        (1100, 900),
        """def signe(n):
    if n > 0:
        print("positif")
        else:
        print("negatif")
        return n

signe(5)
""",
        [
            (183, 107),
            (243, 170),
            (295, 227),
            (295, 285),
            (293, 336),
            (286, 393),
            (176, 505),
        ],
    ),
    "capture": (
        (760, 330),
        """def moyenne(notes)
    total = 0
    for note in notes:
        total += note
    return totl / len(notes)

print(moyenne([12, 15, 9]))
""",
        [
            (120, 73),
            (212, 102),
            (212, 130),
            (303, 159),
            (212, 187),
            (120, 244),
        ],
    ),
    "classe_longue": (
        (1100, 900),
        """class Compte:
    def __init__(self, titulaire):
        self.titulaire = titulaire
        self.solde = 0

    def deposer(self, montant):
        if montant <= 0:
            raise ValueError("montant")
            self.solde += montant

    def retirer(self, montant):
        if montant > self.solde:
            return False
    self.solde -= montant
        return True
""",
        [
            (163, 95),
            (212, 125),
            (258, 166),
            (258, 212),
            (217, 295),
            (265, 339),
            (305, 366),
            (307, 419),
            (229, 502),
            (270, 543),
            (314, 583),
            (231, 623),
            (281, 668),
        ],
    ),
}


@pytest.mark.parametrize(("taille", "code", "coins"), LUES.values(), ids=LUES)
def test_indentation_visible_gardee(taille, code, coins):
    textes = [ligne.strip() for ligne in code.splitlines() if ligne]
    reponse = lu(*zip(coins, textes, strict=True))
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
    faux_groq(dit("```json\n[]\n```"))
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
