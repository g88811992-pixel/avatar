"""Les lèvres : quand la bouche change-t-elle de forme ?

Piper connaît l'instant exact de chaque son qu'il prononce (phonème) : c'est la
source principale. Sans ces instants, Rhubarb Lip Sync 1.14.0 (licence MIT) les
devine en écoutant la voix : https://github.com/DanielSWolf/rhubarb-lip-sync
"""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from piper_tts.voice import PhonemeAlignment

from app.messages import FormeLevres

DOSSIER = Path(__file__).resolve().parents[2] / "donnees" / "rhubarb"
PROGRAMME = DOSSIER / ("rhubarb.exe" if sys.platform == "win32" else "rhubarb")
DELAI_MAX = 60

# Forme de la bouche (visème) de l'avatar, puis sons français qui la demandent
SONS = {
    "PP": "pbm",  # lèvres fermées
    "FF": "fv",  # dents sur la lèvre
    "DD": "td",
    "nn": "nlɲŋ",  # langue levée
    "kk": "kɡgxh",
    "RR": "ʁʀrɹ",
    "SS": "szθð",
    "CH": "ʃʒ",
    "aa": "aɑæʌɐ",
    "E": "eɛɜ",
    "I": "iɪj",
    "O": "oɔøœəɵ",
    "U": "uyʊwɥ",  # lèvres en avant
    "sil": "^$_.,;:!?",  # silence
}
VISEME_DU_SON = {son: viseme for viseme, sons in SONS.items() for son in sons}

# Une bouche qui se ferme pour « p » ou « f » doit se voir, même si le son est bref
FERMETURES = {"PP", "FF"}
FERMETURE_MIN_MS = 70

# Forme de Rhubarb, puis visème de l'avatar
VISEMES_RHUBARB = {
    "A": "PP",
    "B": "I",
    "C": "E",
    "D": "aa",
    "E": "O",
    "F": "U",
    "G": "FF",
    "H": "nn",
    "X": "sil",
}


def depuis_phonemes(sons: list[PhonemeAlignment], frequence: int) -> list[FormeLevres]:
    """Traduit les phonèmes de Piper en formes de la bouche, sans trou entre elles."""
    formes: list[FormeLevres] = []
    echantillons = 0
    for son in sons:
        echantillons += son.num_samples
        fin = round(echantillons * 1000 / frequence)
        viseme = VISEME_DU_SON.get(son.phoneme)
        # Un accent, une nasale ou un espace prolonge le son précédent
        if formes and viseme in (None, formes[-1].viseme):
            formes[-1].fin = fin
        else:
            debut = formes[-1].fin if formes else 0
            formes.append(FormeLevres(viseme=viseme or "sil", debut=debut, fin=fin))
    _marquer_les_fermetures(formes)
    return formes


def _marquer_les_fermetures(formes: list[FormeLevres]) -> None:
    """Allonge les fermetures trop brèves, en prenant du temps à leurs voisines."""
    for avant, forme, apres in zip(formes, formes[1:], formes[2:]):
        manque = FERMETURE_MIN_MS - (forme.fin - forme.debut)
        if forme.viseme not in FERMETURES or manque <= 0:
            continue
        # Une voisine garde toujours au moins la moitié de sa durée
        forme.debut -= min(manque // 2, (avant.fin - avant.debut) // 2)
        forme.fin += min(manque // 2, (apres.fin - apres.debut) // 2)
        avant.fin, apres.debut = forme.debut, forme.fin


def depuis_son(wav: bytes) -> list[FormeLevres]:
    """Méthode de secours : Rhubarb devine les formes en écoutant le son."""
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
            viseme=VISEMES_RHUBARB[forme["value"]],
            debut=round(forme["start"] * 1000),
            fin=round(forme["end"] * 1000),
        )
        for forme in json.loads(resultat.stdout)["mouthCues"]
    ]
