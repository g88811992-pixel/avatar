"""Prépare les exemples tirés de CodeNet (IBM), des programmes de concours.

CodeNet dit qu'un programme a planté, mais pas avec quelle erreur. Chaque programme
est donc exécuté dans Docker, avec l'entrée d'exemple de son exercice.
Licence CDLA-Permissive-2.0. Copie utilisée :
https://huggingface.co/datasets/windchimeran/codenet_python
"""

import hashlib
import json
import random
import subprocess
import warnings
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

from app.codebert import CLASSES
from app.codebert.normalisation import normaliser
from app.execution_tests import IMAGE

DEPOT = "windchimeran/codenet_python"
REVISION = "e7d774a359ec01d678f960073eeed741b09643d9"
SCRIPT = Path(__file__).resolve().parents[2] / "bac_a_sable" / "etiqueter.py"

TAILLE_MAX_CODE = 2_000
TAILLE_MAX_ENTREE = 20_000
PROGRAMMES_PAR_CONTENEUR = 1_000
# Nombre de programmes à exécuter : tous ceux qui ont planté ne sont pas utiles
NB_PLANTES = 100_000
NB_ACCEPTES = 15_000

# Exemples gardés par classe : (sans fonction, avec fonction)
QUOTAS = {"train": (1500, 2000), "valid": (150, 150), "test": (150, 150)}
QUOTAS_AUCUNE = {"train": (3000, 7000), "valid": (300, 600), "test": (300, 600)}

Exemple = dict[str, str | bool]


def _partie(probleme: str) -> str:
    """Tous les programmes d'un même exercice vont dans la même partie."""
    numero = hashlib.sha256(probleme.encode()).digest()[0]
    return "test" if numero < 26 else "valid" if numero < 52 else "train"


def choisir() -> list[dict[str, str]]:
    """Tire au hasard les programmes à exécuter, à la syntaxe valide."""
    chemin = hf_hub_download(
        DEPOT, "big/big.parquet", repo_type="dataset", revision=REVISION
    )
    colonnes = ["problem_id", "status", "code", "input"]
    lots = {"Runtime Error": [], "Accepted": []}
    with pq.ParquetFile(chemin) as table:
        for lot in table.iter_batches(columns=colonnes):
            for ligne in lot.to_pylist():
                if ligne["status"] in lots and len(ligne["code"]) <= TAILLE_MAX_CODE:
                    # Les programmes acceptés sont très nombreux : 1 sur 20 suffit
                    if ligne["status"] == "Runtime Error" or random.random() < 0.05:
                        lots[ligne["status"]].append(ligne)

    choisis = []
    for statut, nombre in (("Runtime Error", NB_PLANTES), ("Accepted", NB_ACCEPTES)):
        random.shuffle(lots[statut])
        gardes = 0
        for ligne in lots[statut]:
            try:
                with warnings.catch_warnings(action="ignore"):
                    normal = normaliser(ligne["code"])
            except (SyntaxError, ValueError, RecursionError):
                continue
            choisis.append(
                {
                    "code": ligne["code"],
                    "normal": normal,
                    "entree": (ligne["input"] or "")[:TAILLE_MAX_ENTREE],
                    "probleme": ligne["problem_id"],
                    "statut": statut,
                }
            )
            gardes += 1
            if gardes == nombre:
                break
    return choisis


def executer(programmes: list[dict[str, str]]) -> list[str]:
    """Exécute des programmes dans un conteneur isolé et rend leurs erreurs."""
    demande = "".join(
        json.dumps({"code": p["code"], "entree": p["entree"]}) + "\n" for p in programmes
    )
    resultat = subprocess.run(
        [
            "docker", "run", "--rm", "--interactive", "--init", "--pull=never",
            "--network=none", "--memory=4g", "--memory-swap=4g", "--cpus=4",
            "--pids-limit=1024", "--user=10001:10001", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--read-only",
            "--tmpfs=/travail:rw,size=512m,mode=1777", "--tmpfs=/tmp:rw,size=64m,mode=1777",
            f"--volume={SCRIPT}:/opt/etiqueter.py:ro",
            IMAGE, "python", "-I", "/opt/etiqueter.py",
        ],
        input=demande,
        capture_output=True,
        encoding="ascii",
        check=True,
    )
    erreurs = resultat.stdout.split()
    if len(erreurs) != len(programmes):
        raise RuntimeError("Le conteneur s'est arrêté avant la fin.")
    return erreurs


def lire_exemples() -> dict[str, list[Exemple]]:
    """Rend les exemples de CodeNet, rangés par partie."""
    random.seed(0)
    programmes = choisir()
    random.shuffle(programmes)
    parties = {"train": [], "valid": [], "test": []}
    comptes, vus = Counter(), set()
    for debut in range(0, len(programmes), PROGRAMMES_PAR_CONTENEUR):
        lot = programmes[debut : debut + PROGRAMMES_PAR_CONTENEUR]
        for programme, erreur in zip(lot, executer(lot), strict=True):
            # Un programme refusé qui ne plante pas ici n'est ni juste ni utile
            if erreur == "aucune" and programme["statut"] != "Accepted":
                continue
            if erreur not in CLASSES or programme["normal"] in vus:
                continue
            partie = _partie(programme["probleme"])
            fonctions = "def " in programme["normal"]
            quotas = QUOTAS_AUCUNE if erreur == "aucune" else QUOTAS
            if comptes[partie, erreur, fonctions] == quotas[partie][fonctions]:
                continue
            comptes[partie, erreur, fonctions] += 1
            vus.add(programme["normal"])
            parties[partie].append(
                {"code": programme["normal"], "classe": erreur, "fonctions": fonctions}
            )
        print(f"{debut + len(lot)}/{len(programmes)} programmes exécutés", flush=True)
    return parties
