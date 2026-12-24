"""Les lèvres : Rhubarb écoute la voix et dit quand la bouche change de forme.

Rhubarb Lip Sync 1.14.0, licence MIT :
https://github.com/DanielSWolf/rhubarb-lip-sync
"""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app.messages import FormeLevres

DOSSIER = Path(__file__).resolve().parents[2] / "donnees" / "rhubarb"
PROGRAMME = DOSSIER / ("rhubarb.exe" if sys.platform == "win32" else "rhubarb")
DELAI_MAX = 60

# Forme de Rhubarb, puis forme de la bouche (visème) de l'avatar
VISEMES = {
    "A": "PP",  # lèvres fermées : p, b, m
    "B": "I",  # dents presque serrées : i, s, t
    "C": "E",  # bouche entrouverte : è
    "D": "aa",  # bouche grande ouverte : a
    "E": "O",  # lèvres arrondies : o
    "F": "U",  # lèvres en avant : ou, u
    "G": "FF",  # dents sur la lèvre : f, v
    "H": "nn",  # langue levée : l
    "X": "sil",  # silence
}


def animer(wav: bytes) -> list[FormeLevres]:
    """Rend les formes de la bouche, dans l'ordre du son."""
    with TemporaryDirectory() as dossier:
        son = Path(dossier) / "voix.wav"
        son.write_bytes(wav)
        # « phonetic » ne dépend pas de la langue, le moteur par défaut est anglais
        resultat = subprocess.run(
            [PROGRAMME, "-r", "phonetic", "-f", "json", "--extendedShapes", "GHX", son],
            capture_output=True,
            check=True,
            timeout=DELAI_MAX,
        )
    return [
        FormeLevres(
            viseme=VISEMES[forme["value"]],
            debut=round(forme["start"] * 1000),
            fin=round(forme["end"] * 1000),
        )
        for forme in json.loads(resultat.stdout)["mouthCues"]
    ]
