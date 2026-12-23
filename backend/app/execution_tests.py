"""Exécution des tests dans un conteneur Docker isolé et jetable.

Le code de l'étudiant et les tests ne s'exécutent jamais sur le serveur.
Construire l'image une fois, depuis le dossier backend :
    docker build -t avatar-tuteur-tests:1 bac_a_sable
Usage en ligne de commande :
    python -m app.execution_tests mon_code.py mes_tests.py
"""

import json
import subprocess
import sys
import threading
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

IMAGE = "avatar-tuteur-tests:1"
DELAI_TESTS_SECONDES = 10
# Marge pour démarrer et détruire le conteneur
DELAI_TOTAL_SECONDES = DELAI_TESTS_SECONDES + 20
# Au-delà, le conteneur est arrêté : il inonde sa sortie
TAILLE_MAX_REPONSE = 1_000_000

OPTIONS_ISOLATION = [
    "--rm",  # conteneur détruit après usage
    "--interactive",  # le code arrive par l'entrée standard
    "--pull=never",  # aucune image téléchargée à l'insu de l'utilisateur
    "--network=none",
    "--memory=256m",
    "--memory-swap=256m",  # même valeur : pas de mémoire d'échange
    "--cpus=1",
    "--pids-limit=64",  # bloque la création de processus en boucle
    "--user=10001:10001",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--read-only",
    "--tmpfs=/travail:rw,size=16m,mode=1777",
    "--tmpfs=/tmp:rw,size=16m,mode=1777",
    "--log-driver=none",
]

Statut = Literal[
    "reussi",
    "echec",
    "aucun_test",
    "delai_depasse",
    "memoire_depassee",
    "interrompu",
    "non_execute",
]


class TestExecute(BaseModel):
    """Résultat d'un test, lu dans le rapport de pytest."""

    __test__ = False  # ce n'est pas une classe de tests pour pytest

    nom: str
    statut: Literal["reussi", "echec", "erreur", "ignore"]
    message: str


class ResultatTests(BaseModel):
    """Résultat réel de l'exécution. Le LLM ne le remplit et ne le modifie jamais."""

    statut: Statut
    tests: list[TestExecute] = []
    # Texte écrit par pytest : c'est la preuve de l'exécution
    sortie_pytest: str = ""
    # Explication quand rien n'a pu être exécuté
    raison: str = ""


def _non_execute(raison: str) -> ResultatTests:
    return ResultatTests(statut="non_execute", raison=raison)


def _determiner_statut(reponse: dict) -> Statut:
    """Déduit le statut. Au moindre doute, les tests ne sont pas « réussis »."""
    if reponse["delai_depasse"]:
        return "delai_depasse"
    if reponse["memoire_depassee"]:
        return "memoire_depassee"
    tests = reponse["tests"]
    if tests is None:
        # Pas de rapport : par exemple, le code a appelé os._exit()
        return "interrompu"
    if any(t["statut"] in ("echec", "erreur") for t in tests):
        return "echec"
    if reponse["code_retour"] == 0 and any(t["statut"] == "reussi" for t in tests):
        return "reussi"
    # 0 = tous les tests ignorés, 5 = pytest n'a trouvé aucun test
    return "aucun_test" if reponse["code_retour"] in (0, 5) else "interrompu"


def executer_tests(code: str, tests: str) -> ResultatTests:
    """Lance pytest sur le code, importable par « from code_etudiant import ... ».

    Fonction bloquante : depuis le WebSocket, elle devra être appelée avec
    asyncio.to_thread.
    """
    nom = f"avatar-tests-{uuid.uuid4().hex}"
    # json.dumps n'écrit que de l'ASCII : aucun problème d'encodage sous Windows
    demande = json.dumps({"code": code, "tests": tests, "delai": DELAI_TESTS_SECONDES})

    try:
        processus = subprocess.Popen(
            ["docker", "run", f"--name={nom}", *OPTIONS_ISOLATION, IMAGE],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except OSError:
        return _non_execute("Docker est introuvable. Installez Docker Desktop.")

    def detruire() -> None:
        """Arrête et supprime le conteneur, même s'il ne répond plus."""
        # Le client d'abord : si sa sortie est pleine et que personne ne la lit,
        # « docker rm » attendrait indéfiniment.
        processus.kill()
        subprocess.run(["docker", "rm", "--force", nom], capture_output=True, check=False)

    minuterie = threading.Timer(DELAI_TOTAL_SECONDES, detruire)
    minuterie.start()
    try:
        try:
            processus.stdin.write(demande.encode("ascii"))
            processus.stdin.close()
        except OSError:
            pass  # docker s'est arrêté avant de lire : l'erreur est dans sa sortie
        reponse = processus.stdout.read(TAILLE_MAX_REPONSE + 1)
        if len(reponse) > TAILLE_MAX_REPONSE:
            detruire()
        code_retour = processus.wait()
    finally:
        minuterie.cancel()
        processus.stdout.close()

    texte = reponse.decode("utf-8", errors="replace").strip()
    # 125 : docker n'a pas pu créer le conteneur, donc rien n'a été exécuté
    if code_retour == 125:
        if "No such image" in texte:
            return _non_execute(
                f"L'image {IMAGE} n'existe pas. Construisez-la avec : "
                f"docker build -t {IMAGE} bac_a_sable"
            )
        return _non_execute(f"Docker n'a pas pu démarrer le conteneur : {texte[:500]}")

    try:
        # Le lanceur écrit son JSON en dernier, sur une seule ligne
        donnees = json.loads(texte.splitlines()[-1])
        return ResultatTests(
            statut=_determiner_statut(donnees),
            tests=donnees["tests"] or [],
            sortie_pytest=donnees["sortie"],
        )
    except (IndexError, KeyError, TypeError, ValueError):
        return ResultatTests(
            statut="interrompu",
            raison="Le conteneur s'est arrêté avant de donner un résultat.",
        )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage : python -m app.execution_tests mon_code.py mes_tests.py")
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    fichiers = [Path(chemin).read_text(encoding="utf-8-sig") for chemin in sys.argv[1:]]
    resultat_final = executer_tests(*fichiers)
    print(resultat_final.sortie_pytest)
    for test in resultat_final.tests:
        print(f"- {test.nom} : {test.statut}")
    print(f"Statut : {resultat_final.statut} {resultat_final.raison}".rstrip())
