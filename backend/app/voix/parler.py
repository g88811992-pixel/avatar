"""La bouche : lit un texte à voix haute avec Piper, sans Internet.

Voix « Siwis », licence CC BY 4.0 :
https://datashare.is.ed.ac.uk/handle/10283/2353

Usage en ligne de commande, depuis le dossier backend :
    python -m app.voix.parler "Bonjour !" bonjour.wav
"""

import re
import sys
import wave
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock

from huggingface_hub import hf_hub_download
from huggingface_hub.errors import LocalEntryNotFoundError
from piper_tts import PiperVoice, SynthesisConfig
from piper_tts.voice import PhonemeAlignment

DEPOT = "rhasspy/piper-voices"
# Version exacte des voix sur Hugging Face
REVISION = "97f2183611472245675bc257b5849a85ad0e853e"
VOIX = "fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx"

REGLAGES = SynthesisConfig(sentence_silence=0.25)

# Symboles du code, remplacés par les mots qu'un professeur dirait
SYMBOLES = {
    "==": " égal à ",
    "!=": " différent de ",
    "<=": " inférieur ou égal à ",
    ">=": " supérieur ou égal à ",
    "[]": " liste vide ",
    "{}": " dictionnaire vide ",
    "()": " ",
    "_": " ",
}

# Une seule phrase à la fois : deux étudiants peuvent parler en même temps
_verrou = Lock()


def _telecharger(fichier: str) -> str:
    """Rend le chemin du fichier. Il n'est téléchargé qu'au premier usage."""
    try:
        return hf_hub_download(DEPOT, fichier, revision=REVISION, local_files_only=True)
    except LocalEntryNotFoundError:
        return hf_hub_download(DEPOT, fichier, revision=REVISION)


@lru_cache(maxsize=1)
def charger_voix() -> PiperVoice:
    """Charge la voix une seule fois."""
    return PiperVoice.load(
        _telecharger(VOIX),
        config_path=_telecharger(f"{VOIX}.json"),
        # Demande à Piper l'instant de chaque son, pour les lèvres
        include_alignments=True,
    )


def preparer(texte: str) -> str:
    """Rend le texte prononçable. L'écran garde le texte d'origine."""
    for symbole, mots in SYMBOLES.items():
        texte = texte.replace(symbole, mots)
    # ZeroDivisionError devient « Zero Division Error »
    texte = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", texte)
    return " ".join(texte.split())


def phrases(texte: str) -> list[str]:
    """Découpe un passage : la voix commence sans attendre la dernière phrase."""
    return [p for p in re.split(r"(?<=[.!?…])\s+", texte.strip()) if p]


def synthetiser(texte: str) -> tuple[bytes, list[PhonemeAlignment], int]:
    """Rend le son au format WAV, ses phonèmes et sa fréquence.

    La liste des phonèmes est vide si Piper n'a pas pu les situer dans le son.
    """
    sortie = BytesIO()
    with _verrou, wave.open(sortie, "wb") as fichier:
        voix = charger_voix()
        phonemes = voix.synthesize_wav(
            preparer(texte), fichier, syn_config=REGLAGES, include_alignments=True
        )
        frequence, duree = fichier.getframerate(), fichier.getnframes()
    # Une phrase sans phonèmes décalerait toutes les suivantes : on les refuse tous
    if phonemes is None or sum(p.num_samples for p in phonemes) != duree:
        phonemes = []
    return sortie.getvalue(), phonemes, frequence


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('Usage : python -m app.voix.parler "Bonjour !" bonjour.wav')
    Path(sys.argv[2]).write_bytes(synthetiser(sys.argv[1])[0])
    print(f"Son enregistré dans {sys.argv[2]}")
