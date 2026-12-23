"""Validation de l'étape 3 : les tests s'exécutent dans un conteneur isolé."""

import subprocess
from pathlib import Path

import pytest

from app import execution_tests
from app.execution_tests import IMAGE, executer_tests

EXEMPLES = Path(__file__).parent.parent / "exemples"


def docker_pret() -> bool:
    """Vérifie que Docker répond et que l'image du bac à sable existe."""
    try:
        commande = ["docker", "image", "inspect", IMAGE]
        return subprocess.run(commande, capture_output=True, check=False).returncode == 0
    except OSError:
        return False


besoin_docker = pytest.mark.skipif(
    not docker_pret(), reason="Docker n'est pas lancé ou l'image n'est pas construite"
)


@besoin_docker
def test_exemple_moyenne():
    resultat = executer_tests(
        (EXEMPLES / "moyenne.py").read_text(encoding="utf-8"),
        (EXEMPLES / "tests_moyenne.py").read_text(encoding="utf-8"),
    )
    assert resultat.statut == "echec"
    assert [(t.nom, t.statut) for t in resultat.tests] == [
        ("test_moyenne_simple", "reussi"),
        ("test_liste_vide", "echec"),
    ]
    assert "ZeroDivisionError" in resultat.tests[1].message
    assert "1 failed, 1 passed" in resultat.sortie_pytest


@besoin_docker
@pytest.mark.parametrize(
    ("code", "tests", "statut"),
    [
        ("x = 'é'", "from code_etudiant import x\ndef test_x(): assert x == 'é'", "reussi"),
        ("x = 1", "y = 2", "aucun_test"),
        ("def f(:", "import code_etudiant\ndef test_x(): pass", "echec"),
        ("import os; os._exit(0)", "import code_etudiant\ndef test_x(): pass", "interrompu"),
        ("while True: pass", "import code_etudiant\ndef test_x(): pass", "delai_depasse"),
        ("x = 'a' * 10**9", "import code_etudiant\ndef test_x(): pass", "memoire_depassee"),
    ],
    ids=["reussi", "aucun", "syntaxe", "sortie_forcee", "boucle", "memoire"],
)
def test_statuts(code, tests, statut):
    assert executer_tests(code, tests).statut == statut


# Chaque test réussit seulement si l'action interdite échoue dans le conteneur
TESTS_ISOLATION = '''
import os, socket, subprocess, sys
import pytest

def test_pas_de_reseau():
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 443), timeout=2)

def test_utilisateur_sans_droits():
    assert os.getuid() == 10001
    with pytest.raises(PermissionError):
        os.setuid(0)

def test_systeme_en_lecture_seule():
    for chemin in ("/opt/x", "/usr/x", "/etc/x"):
        with pytest.raises(OSError):
            open(chemin, "w")

def test_nombre_de_processus_limite():
    enfants = []
    try:
        with pytest.raises(OSError):
            for _ in range(100):
                enfants.append(subprocess.Popen(["sleep", "5"]))
    finally:
        for enfant in enfants:
            enfant.kill()

def test_disque_limite():
    with pytest.raises(OSError):
        with open("/tmp/gros", "wb") as f:
            for _ in range(20):
                f.write(bytes(10**6))
'''


@besoin_docker
def test_isolation():
    resultat = executer_tests("", TESTS_ISOLATION)
    assert resultat.statut == "reussi", resultat.sortie_pytest
    assert len(resultat.tests) == 5


@besoin_docker
def test_sortie_geante_arretee():
    # Écrit directement dans la sortie du conteneur, sans passer par pytest
    code = "f = open('/proc/1/fd/1', 'w')\nwhile True: f.write('x' * 10**6)"
    resultat = executer_tests(code, "import code_etudiant")
    assert resultat.statut == "interrompu"


@besoin_docker
def test_conteneurs_detruits():
    executer_tests("", "def test_x(): pass")
    liste = subprocess.run(
        ["docker", "ps", "--all", "--quiet", "--filter", "name=avatar-tests-"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert liste.stdout == ""


def test_docker_introuvable(monkeypatch):
    def introuvable(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(execution_tests.subprocess, "Popen", introuvable)
    resultat = executer_tests("", "")
    assert resultat.statut == "non_execute"
    assert resultat.tests == []


@besoin_docker
def test_image_absente(monkeypatch):
    monkeypatch.setattr(execution_tests, "IMAGE", "image-inexistante:0")
    resultat = executer_tests("", "")
    assert resultat.statut == "non_execute"
    assert "docker build" in resultat.raison
