"""Programme exécuté DANS le conteneur : lance pytest et décrit le résultat.

Il reçoit le code et les tests en JSON sur l'entrée standard, puis écrit une
seule ligne de JSON sur la sortie standard.
"""

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DOSSIER = Path("/travail")
JOURNAL = DOSSIER / "sortie.txt"
RAPPORT = DOSSIER / "rapport.xml"
TAILLE_MAX_SORTIE = 10_000
TAILLE_MAX_MESSAGE = 500
STATUTS = {"failure": "echec", "error": "erreur", "skipped": "ignore"}


def memoire_depassee() -> bool:
    """Demande au noyau Linux s'il a arrêté un processus trop gourmand."""
    for chemin in (
        "/sys/fs/cgroup/memory.events",  # cgroup v2 (Docker Desktop)
        "/sys/fs/cgroup/memory/memory.oom_control",  # cgroup v1
    ):
        try:
            compteur = re.search(r"^oom_kill (\d+)", Path(chemin).read_text(), re.M)
        except OSError:
            continue
        if compteur:
            return int(compteur[1]) > 0
    return False


def lire_rapport() -> list[dict]:
    """Lit le rapport JUnit écrit par pytest à la fin de son exécution."""
    tests = []
    for cas in ET.parse(RAPPORT).getroot().iter("testcase"):
        statut, message = "reussi", ""
        for enfant in cas:
            if enfant.tag in STATUTS:
                statut = STATUTS[enfant.tag]
                message = enfant.get("message", "")[:TAILLE_MAX_MESSAGE]
        tests.append({"nom": cas.get("name", ""), "statut": statut, "message": message})
    return tests


def main() -> None:
    demande = json.load(sys.stdin)
    (DOSSIER / "code_etudiant.py").write_text(demande["code"], encoding="utf-8")
    (DOSSIER / "test_code.py").write_text(demande["tests"], encoding="utf-8")

    resultat = {"code_retour": None, "delai_depasse": False, "tests": None}
    with JOURNAL.open("wb") as journal:
        try:
            resultat["code_retour"] = subprocess.run(
                [
                    sys.executable, "-I", "-m", "pytest", "test_code.py",
                    "--tb=short", "--color=no", "-p", "no:cacheprovider",
                    f"--junitxml={RAPPORT}",
                ],
                cwd=DOSSIER,
                stdin=subprocess.DEVNULL,
                stdout=journal,
                stderr=subprocess.STDOUT,
                timeout=demande["delai"],
                check=False,
            ).returncode
        except subprocess.TimeoutExpired:
            resultat["delai_depasse"] = True

    resultat["memoire_depassee"] = memoire_depassee()
    try:
        resultat["tests"] = lire_rapport()
    except (OSError, ET.ParseError):
        # Pas de rapport : pytest n'est pas allé au bout
        pass
    with JOURNAL.open("rb") as journal:
        debut = journal.read(TAILLE_MAX_SORTIE).decode("utf-8", errors="replace")
    resultat["sortie"] = debut
    print("\n" + json.dumps(resultat), flush=True)


main()
