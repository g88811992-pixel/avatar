"""Validation de l'étape 2 : l'analyse trouve les défauts sans exécuter le code."""

import subprocess
from pathlib import Path

import pytest

from app import analyse_statique
from app.analyse_statique import analyser

EXEMPLE = Path(__file__).parent.parent / "exemples" / "panier.py"


def signales(code: str) -> set[tuple[str, int]]:
    """Retourne les couples (code du défaut, ligne), sans panne d'outil."""
    resultat = analyser(code)
    assert resultat.outils_en_echec == []
    return {(d.code, d.ligne) for d in resultat.diagnostics}


def test_defauts_de_l_exemple():
    trouves = signales(EXEMPLE.read_text(encoding="utf-8"))
    assert {
        ("unused-import", 1),
        ("F401", 1),
        ("dangerous-default-value", 4),
        ("undefined-variable", 8),
        ("F821", 8),
        ("E711", 12),
    } <= trouves


def test_code_correct():
    assert signales("def double(x):\n    return 2 * x\n") == set()


@pytest.mark.parametrize(
    ("code", "ligne"),
    [
        ("def f(:\n    pass\n", 1),
        ("x = 1\nreturn x\n", 2),
        ("def f():\nreturn 1\n", 2),
        ("x = '\0'", 1),
        ("(" * 5000, 1),
    ],
    ids=["parenthese", "return_hors_fonction", "indentation", "nul", "imbrication"],
)
def test_syntaxe_invalide(code, ligne):
    resultat = analyser(code)
    assert not resultat.syntaxe_valide
    assert [(d.outil, d.ligne) for d in resultat.diagnostics] == [("ast", ligne)]


def test_fonctions_listees():
    code = "class A:\n    def m(self, *a, cle=1, **k):\n        return a, cle, k\n"
    fonction = analyser(code).fonctions[0]
    assert fonction.nom == "m"
    assert fonction.parametres == ["self", "*a", "cle", "**k"]
    assert (fonction.ligne_debut, fonction.ligne_fin) == (2, 3)


def test_code_jamais_execute(tmp_path):
    temoin = tmp_path / "temoin.txt"
    analyser(f"open({str(temoin)!r}, 'w').close()\n")
    assert not temoin.exists()


@pytest.mark.parametrize(
    "commentaire",
    ["# pylint: disable=all", "# pylint: skip-file", "# flake8: noqa", "# coding: xx"],
)
def test_commentaires_sans_effet(commentaire):
    trouves = signales(f"{commentaire}\nprint(inconnu)  # noqa\n")
    assert {("undefined-variable", 2), ("F821", 2)} <= trouves


def test_chaine_contenant_un_faux_commentaire():
    # Le texte entre guillemets n'est pas un commentaire
    assert signales('A = "é # pylint: disable=all"\nprint(A)\n') == set()


def test_fins_de_ligne_windows():
    assert signales("def f():\r\n    return inconnu") == {
        ("undefined-variable", 2),
        ("F821", 2),
    }


def test_outil_trop_lent_signale(monkeypatch):
    def trop_lent(*args, **kwargs):
        raise subprocess.TimeoutExpired("outil", 1)

    monkeypatch.setattr(analyse_statique.subprocess, "run", trop_lent)
    resultat = analyser("x = 1\n")
    assert resultat.outils_en_echec == ["pylint", "flake8"]
