"""Validation de la recherche avancée : hybride, filtres, variantes et reranking.

Les deux modèles sont remplacés par des faux : ces tests n'ont besoin ni
d'Internet ni de la vraie base.
"""

import json

import numpy as np
import pytest

from app import outils
from app.outils import Enquete
from app.rag import construire, recherche
from app.rag.construire import completer, indexer, ouvrir_base
from app.rag.decoupage import URL_BASE, Passage
from app.rag.lexical import NOM_FICHIER, Filtre, chercher_mots, situer
from app.rag.recherche import fusionner, rechercher

PASSAGES = [
    Passage(titre=titre, url=URL_BASE + url, texte=texte)
    for titre, url, texte in [
        ("enumerate(iterable, start=0)", "library/functions.html#enumerate",
         "Return pairs with a count and a value."),
        ("json.load(fp)", "library/json.html#json.load", "Deserialize a file."),
        ("csv.reader(csvfile)", "library/csv.html#csv.reader", "Read a file row by row."),
        ("Sorting Techniques", "howto/sorting.html#sorting", "Sorted lists with a key."),
        ("Objects", "reference/datamodel.html#object.__init__", "Called by __init__ here."),
    ]
]


def faux_vecteurs(textes: list[str]) -> np.ndarray:
    """Vecteurs tous presque égaux : seuls les mots départagent les passages."""
    vecteurs = np.ones((len(textes), 4), dtype=np.float32)
    vecteurs[:, 0] += np.arange(len(textes)) * 0.01
    return vecteurs


@pytest.fixture
def base(tmp_path, monkeypatch):
    """Petite base complète, avec de faux modèles."""
    monkeypatch.setattr(construire, "encoder_passages", faux_vecteurs)
    monkeypatch.setattr(recherche, "encoder_questions", faux_vecteurs)
    monkeypatch.setattr(recherche, "noter", lambda question, textes: None)
    recherche._collection.cache_clear()
    client = ouvrir_base(tmp_path)
    indexer(PASSAGES, client)
    completer(client.get_collection(construire.NOM_COLLECTION), tmp_path)
    yield tmp_path
    recherche._collection.cache_clear()


def test_situer_un_passage():
    assert situer(URL_BASE + "library/os.path.html#os.path.exists") == ("library", "os.path")
    assert situer(URL_BASE + "tutorial/errors.html#x") == ("tutorial", "")
    assert situer(URL_BASE + "glossary.html#term-list") == ("glossary", "")


def test_recherche_par_mots(base):
    assert chercher_mots("enumerate", 5, base) == ["0"]
    assert chercher_mots("sort", 5, base) == ["3"]  # sorting et sorted aussi
    assert chercher_mots("__init__", 5, base) == ["4"]
    assert chercher_mots("read file", 5, base, Filtre(module="json")) == ["1"]


@pytest.mark.parametrize("texte", ['"', "a OR (", "NEAR( * ^", "titre:x -y", "", "?!"])
def test_question_jamais_prise_pour_une_commande(base, texte):
    assert isinstance(chercher_mots(texte, 5, base), list)


def test_fusion_par_rangs():
    # « b » est bien classé partout : il passe devant « a », premier une seule fois
    assert list(fusionner([["a", "b"], ["b", "c"]])) == ["b", "a", "c"]


def test_les_mots_corrigent_les_vecteurs(base):
    assert rechercher("sorted key", dossier=base)[0].titre == "Sorting Techniques"


def test_variante_et_filtre_ajoutent_des_voix(base):
    avec_variante = rechercher("counter", ["enumerate"], dossier=base)
    assert avec_variante[0].titre.startswith("enumerate")
    avec_filtre = rechercher("read file", [], Filtre(module="csv"), dossier=base)
    assert avec_filtre[0].titre.startswith("csv.reader")
    # Un module inventé par le LLM ne vide pas les résultats
    assert rechercher("enumerate", [], Filtre(module="inexistant"), dossier=base)


def test_reranking_decide_de_l_ordre(base, monkeypatch):
    def noter(question, textes):
        return [float("Deserialize" in texte) for texte in textes]

    monkeypatch.setattr(recherche, "noter", noter)
    trouves = rechercher("enumerate", nombre=2, dossier=base)
    assert trouves[0].titre == "json.load(fp)"
    assert len(trouves) == 2


def test_ancienne_base_completee_sans_recalcul(base, monkeypatch):
    """Une base d'avant n'a ni index des mots ni filtres : ils sont ajoutés seuls."""
    (base / NOM_FICHIER).unlink()
    collection = ouvrir_base(base).get_collection(construire.NOM_COLLECTION)
    collection.update(ids=["1"], metadatas=[{"partie": None, "module": None}])
    recherche._collection.cache_clear()

    def interdit(textes):
        raise AssertionError("Les vecteurs ne doivent pas être recalculés.")

    monkeypatch.setattr(construire, "encoder_passages", interdit)
    trouves = rechercher("read file", [], Filtre(module="json"), dossier=base)
    assert (base / NOM_FICHIER).exists()
    assert trouves[0].titre == "json.load(fp)"


@pytest.mark.parametrize(
    ("arguments", "attendu"),
    [
        (
            {"requete": "a", "variantes": ["b", " c ", "d"], "partie": "faq", "module": "json"},
            ("a", ["b", "c"], Filtre(partie="faq", module="json")),
        ),
        # Le LLM peut oublier un paramètre ou se tromper : la recherche a lieu
        ({"requete": "a"}, ("a", [], Filtre())),
        (
            {"requete": "a", "variantes": "b", "partie": "livre", "module": None},
            ("a", [], Filtre()),
        ),
    ],
)
def test_arguments_du_llm(monkeypatch, arguments, attendu):
    appels = []
    monkeypatch.setattr(outils, "rechercher", lambda *a: appels.append(a) or [])
    Enquete("q", "").appeler("rechercher_documentation", json.dumps(arguments))
    assert appels == [attendu]
