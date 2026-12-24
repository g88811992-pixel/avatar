"""Les oreilles : transforme un enregistrement du micro en texte.

Le modèle Whisper « small » tourne sur l'ordinateur, sans clé API ni Internet.

Usage en ligne de commande, depuis le dossier backend :
    python -m app.voix.ecouter mon_enregistrement.wav
"""

import sys
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from av import FFmpegError
from faster_whisper import WhisperModel, download_model
from faster_whisper.audio import decode_audio
from huggingface_hub.errors import LocalEntryNotFoundError

NOM_MODELE = "Systran/faster-whisper-small"
# Version exacte du modèle sur Hugging Face
REVISION = "536b0662742c02347bc0e980a01041f333bce120"

ECHANTILLONS_PAR_SECONDE = 16_000
DUREE_MAX_SECONDES = 60
# Le navigateur compresse le son : une minute pèse environ 250 Ko
TAILLE_MAX_AUDIO = 1_000_000

# Whisper reconnaît mieux les mots qu'il a déjà « lus » ici
VOCABULAIRE = (
    "Question d'un étudiant sur Python : liste, tuple, dictionnaire, décorateur, "
    "générateur, yield, IndexError, ZeroDivisionError, récursivité."
)


class AudioInvalide(Exception):
    """L'enregistrement est illisible ou trop long."""


@lru_cache(maxsize=1)
def charger_modele() -> WhisperModel:
    """Charge le modèle une seule fois. Il n'est téléchargé qu'au premier usage."""
    try:
        # Déjà sur le disque : aucune connexion à Internet
        dossier = download_model(NOM_MODELE, revision=REVISION, local_files_only=True)
    except LocalEntryNotFoundError:
        dossier = download_model(NOM_MODELE, revision=REVISION)
    # int8 : calculs plus légers, adaptés à un ordinateur sans carte graphique
    return WhisperModel(dossier, device="cpu", compute_type="int8")


def transcrire(audio: bytes) -> str:
    """Rend le texte prononcé en français, ou un texte vide si personne ne parle."""
    if len(audio) > TAILLE_MAX_AUDIO:
        raise AudioInvalide("L'enregistrement est trop long.")
    try:
        son = decode_audio(BytesIO(audio), sampling_rate=ECHANTILLONS_PAR_SECONDE)
    except (FFmpegError, IndexError) as erreur:
        # IndexError : le fichier est lisible, mais ne contient aucun son
        raise AudioInvalide("L'enregistrement est illisible.") from erreur
    # Une marge, car le navigateur s'arrête rarement à la seconde près
    if len(son) > (DUREE_MAX_SECONDES + 5) * ECHANTILLONS_PAR_SECONDE:
        raise AudioInvalide("L'enregistrement est trop long.")

    segments, _ = charger_modele().transcribe(
        son,
        language="fr",
        initial_prompt=VOCABULAIRE,
        # Ignore les silences : sans cela, Whisper peut inventer des phrases
        vad_filter=True,
    )
    return " ".join(segment.text.strip() for segment in segments)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m app.voix.ecouter mon_enregistrement.wav")
    print(transcrire(Path(sys.argv[1]).read_bytes()) or "Aucune parole entendue.")
