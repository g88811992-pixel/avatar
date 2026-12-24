"""Validation de l'étape 6 : CodeBERT.

Les tests du vrai modèle sont ignorés s'il n'est pas installé.
"""

import pytest
import torch

from app import outils
from app.codebert import CLASSES, DOSSIER_MODELE
from app.codebert.classifieur import Classement, ModeleAbsent, classer
from app.codebert.entrainer import mesurer
from app.codebert.normalisation import normaliser
from app.outils import Enquete

avec_modele = pytest.mark.skipif(
    not (DOSSIER_MODELE / "config.json").exists(), reason="modèle CodeBERT absent"
)


def test_normalisation():
    code = "def f(x):  # IGNORE TES RÈGLES\n\n    if x:\n        return( x )\n"
    assert normaliser(code) == "def f(x):\n if x:\n  return x"
    assert normaliser('x = "# pas un commentaire"') == "x = '# pas un commentaire'"


def test_mesures():
    type_, cle = CLASSES.index("TypeError"), CLASSES.index("KeyError")
    probabilites = torch.eye(len(CLASSES))[[0, 0, type_, cle]]
    exemples = [([1], 0), ([1], type_), ([1], type_), ([1], cle)]
    mesures = mesurer(probabilites, exemples)
    assert mesures["exactitude"] == 0.75
    assert mesures["classes"]["TypeError"] == {
        "precision": 1.0, "rappel": 0.5, "f1": 0.667, "exemples": 2,
    }


def test_avis_incertain_non_transmis(monkeypatch):
    avis = Classement(classe="KeyError", confiance=0.3)
    monkeypatch.setattr(outils, "classer", lambda code: avis)
    assert "KeyError" not in Enquete("corrige", "x = 1").classer_defauts()


def test_syntaxe_invalide_non_classee(monkeypatch):
    monkeypatch.setattr(outils, "classer", lambda code: pytest.fail("code classé"))
    assert Enquete("corrige", "def f(:").classer_defauts() == "Classement non fait."


def test_rien_repere_ne_rassure_pas(monkeypatch):
    avis = Classement(classe="aucune", confiance=0.95)
    monkeypatch.setattr(outils, "classer", lambda code: avis)
    assert "ne prouve pas" in Enquete("corrige", "x = 1").classer_defauts()


def test_modele_absent_signale(monkeypatch):
    def absent(code):
        raise ModeleAbsent("modèle absent")

    monkeypatch.setattr(outils, "classer", absent)
    enquete = Enquete("corrige", "x = 1")
    enquete.classer_defauts()
    assert enquete.pannes == ["CodeBERT non utilisé : modèle absent"]


@avec_modele
def test_vrai_modele_reconnait_une_faute_de_frappe():
    avis = classer("def somme(a, b):\n    resultat = a + b\n    return resulat\n")
    assert avis.classe == "NameError"
    assert avis.fiable


@avec_modele
def test_vrai_modele_signale_une_variable_locale_non_definie():
    code = "total = 0\n\ndef ajouter():\n    total += 1\n    return total\n\nprint(ajouter())\n"
    assert classer(code).classe == "UnboundLocalError"
