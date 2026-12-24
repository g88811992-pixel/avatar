"""Programme exécuté DANS le conteneur : trouve l'erreur réelle de chaque programme.

Il reçoit une ligne de JSON par programme (code et entrée) et répond, dans le même
ordre, par une ligne : le nom de l'erreur, « aucune », ou « ? » si l'arrêt a une
autre cause (délai, mémoire, erreur illisible).
"""

import json
import os
import re
import resource
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

DELAI_SECONDES = 1
MEMOIRE_OCTETS = 1024**3
NB_SIMULTANES = 4
NOM_ERREUR = re.compile(r"^([A-Za-z_][\w.]*)(?::|$)")


def limiter_memoire() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (MEMOIRE_OCTETS, MEMOIRE_OCTETS))


def etiqueter(ligne: str) -> str:
    programme = json.loads(ligne)
    with tempfile.TemporaryDirectory(dir="/travail") as dossier:
        chemin = os.path.join(dossier, "programme.py")
        with open(chemin, "w", encoding="utf-8") as fichier:
            fichier.write(programme["code"])
        with tempfile.TemporaryFile(dir="/travail") as erreurs:
            processus = subprocess.Popen(
                [sys.executable, "-I", chemin],
                cwd=dossier,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=erreurs,
                start_new_session=True,
                preexec_fn=limiter_memoire,
            )
            try:
                processus.communicate(programme["entree"].encode(), DELAI_SECONDES)
            except subprocess.TimeoutExpired:
                return "?"
            finally:
                # Arrête aussi les processus que le programme aurait créés
                try:
                    os.killpg(processus.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                processus.wait()
            if processus.returncode == 0:
                return "aucune"
            erreurs.seek(max(0, erreurs.seek(0, os.SEEK_END) - 5_000))
            lignes = erreurs.read().decode("utf-8", errors="replace").splitlines()
    # L'erreur est la dernière ligne sans décalage : un message peut en avoir plusieurs
    for texte in reversed(lignes):
        trouve = NOM_ERREUR.match(texte)
        if trouve:
            return trouve[1]
    return "?"


with ThreadPoolExecutor(NB_SIMULTANES) as fils:
    for reponse in fils.map(etiqueter, sys.stdin.readlines()):
        print(reponse, flush=True)
