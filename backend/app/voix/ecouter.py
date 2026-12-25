"""Les oreilles : transforment la voix de l'étudiant en texte, pendant qu'il parle.

Tout tourne sur l'ordinateur, sans clé API ni Internet :
- Silero VAD, fourni avec Faster-Whisper, entend quand l'étudiant parle et se tait ;
- Whisper « small » écrit ce qu'il a dit.

Usage en ligne de commande, depuis le dossier backend :
    python -m app.voix.ecouter mon_enregistrement.wav
"""

import sys
from concurrent.futures import Future, ThreadPoolExecutor
from functools import lru_cache

import numpy as np
from faster_whisper import WhisperModel, download_model
from faster_whisper.audio import decode_audio
from faster_whisper.tokenizer import Tokenizer
from faster_whisper.transcribe import get_suppressed_tokens
from faster_whisper.vad import get_speech_timestamps, get_vad_model
from huggingface_hub.errors import LocalEntryNotFoundError

NOM_MODELE = "Systran/faster-whisper-small"
# Version exacte du modèle sur Hugging Face
REVISION = "536b0662742c02347bc0e980a01041f333bce120"

ECHANTILLONS_PAR_SECONDE = 16_000
DUREE_MAX_SECONDES = 60
# Un message du navigateur contient 64 ms de son, soit 2 048 octets
TAILLE_MAX_BLOC = 32_000

# Silero juge le son par trames de 32 ms
TRAME = 512
# Il écoute aussi la seconde précédente : une trame seule ne suffit pas
CONTEXTE = 32 * TRAME
# Probabilité de parole : il en faut plus pour commencer que pour continuer
SEUIL_DEBUT = 0.5
SEUIL_SUITE = 0.35
# Une toux ou un clic est plus court
PAROLE_MIN = 8 * TRAME  # 0,26 s
# Le premier son d'un mot est faible : on garde ce qui le précède
AVANT_PAROLE = 16 * TRAME  # 0,51 s
# Petit silence : la transcription commence, sans savoir si la phrase est finie
SILENCE_PROBABLE = 9 * TRAME  # 0,29 s
# Long silence : l'étudiant a terminé
SILENCE_FINAL = 25 * TRAME  # 0,8 s

# Whisper lit le son par images de 10 ms
IMAGES_MIN = 1_000  # 10 secondes
IMAGES_MAX = 3_000  # 30 secondes, sa limite
MARGE = 50

# Whisper reconnaît mieux les phrases et les mots qu'il a déjà « lus » ici
VOCABULAIRE = (
    "Un étudiant pose une question à son professeur de Python. Corrige ce code. "
    "Explique ce code. À quoi sert le mot-clé yield ? Liste, tuple, dictionnaire, "
    "décorateur, générateur, récursivité, IndexError, ZeroDivisionError."
)

# Une transcription à la fois : deux ensemble seraient toutes les deux plus lentes
_transcriptions = ThreadPoolExecutor(max_workers=1, thread_name_prefix="whisper")


class AudioInvalide(Exception):
    """Le navigateur n'a pas envoyé du son au format attendu."""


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


@lru_cache(maxsize=1)
def _consigne() -> tuple[Tokenizer, list[int], list[int]]:
    """Prépare ce que Whisper reçoit avec le son : langue, tâche et vocabulaire."""
    modele = charger_modele()
    decodeur = Tokenizer(modele.hf_tokenizer, True, task="transcribe", language="fr")
    vocabulaire = decodeur.encode(" " + VOCABULAIRE)
    consigne = modele.get_prompt(decodeur, vocabulaire, without_timestamps=True)
    return decodeur, consigne, get_suppressed_tokens(decodeur, [-1])


def transcrire(son: np.ndarray) -> str:
    """Rend le texte prononcé en français, ou un texte vide si personne ne parle."""
    # Sur un silence, Whisper peut inventer des phrases
    if not get_speech_timestamps(son):
        return ""
    modele = charger_modele()
    images = modele.feature_extractor(son)
    if images.shape[-1] > IMAGES_MAX - MARGE:
        # Longue question : la méthode habituelle, qui découpe le son
        segments, _ = modele.transcribe(
            son, language="fr", initial_prompt=VOCABULAIRE, vad_filter=True
        )
        return " ".join(segment.text.strip() for segment in segments)
    # La méthode habituelle complète toujours le son jusqu'à 30 secondes, et calcule
    # sur 30 secondes. Une question est courte : 10 secondes suffisent souvent.
    duree = max(IMAGES_MIN, images.shape[-1] + MARGE)
    images = np.pad(images, ((0, 0), (0, duree - images.shape[-1])))
    decodeur, consigne, interdits = _consigne()
    resultat = modele.model.generate(
        modele.encode(images),
        [consigne],
        beam_size=1,
        suppress_tokens=interdits,
        max_length=modele.max_length,
    )[0]
    return decodeur.decode(resultat.sequences_ids[0]).strip()


def prechauffer() -> None:
    """Charge les modèles au démarrage : la première question n'attend pas."""
    get_vad_model()
    _transcriptions.submit(_consigne).result()


class Ecoute:
    """Suit le micro en direct et repère la fin de la phrase.

    La transcription démarre dès le premier petit silence. Si l'étudiant reprend, elle
    est jetée. S'il a vraiment terminé, elle est déjà presque prête.
    """

    def __init__(self) -> None:
        self._son = np.zeros(0, dtype=np.float32)
        self._juge = 0  # nombre d'échantillons déjà jugés par Silero
        self._parole = 0  # durée de parole entendue, en échantillons
        self._silence = 0  # durée du silence en cours, en échantillons
        self._texte: Future[str] | None = None

    def ajouter(self, bloc: bytes) -> bool:
        """Ajoute du son (entiers 16 bits, 16 kHz, mono). Vrai : la phrase est finie."""
        if not bloc or len(bloc) % 2 or len(bloc) > TAILLE_MAX_BLOC:
            raise AudioInvalide("Le son du micro est illisible.")
        nouveau = np.frombuffer(bloc, dtype="<i2").astype(np.float32) / 32768
        self._son = np.concatenate([self._son, nouveau])
        for probabilite in self._juger():
            self._suivre(probabilite)
        if self._parole < PAROLE_MIN:
            if self._silence >= SILENCE_FINAL:
                self._oublier_le_debut()
            return False
        if self._silence >= SILENCE_PROBABLE and self._texte is None:
            self._texte = _transcriptions.submit(transcrire, self._son)
        trop_long = len(self._son) >= DUREE_MAX_SECONDES * ECHANTILLONS_PAR_SECONDE
        return self._silence >= SILENCE_FINAL or trop_long

    def terminer(self) -> Future[str] | None:
        """Rend la transcription, en cours ou finie. None : personne n'a parlé."""
        if self._parole < PAROLE_MIN:
            return None
        return self._texte or _transcriptions.submit(transcrire, self._son)

    def _juger(self) -> list[float]:
        """Probabilité de parole de chaque nouvelle trame complète."""
        fin = len(self._son) // TRAME * TRAME
        nouvelles = (fin - self._juge) // TRAME
        if not nouvelles:
            return []
        # Copie : Silero modifie le tableau qu'il reçoit
        extrait = self._son[max(0, self._juge - CONTEXTE) : fin].copy()
        self._juge = fin
        return get_vad_model()(extrait).ravel()[-nouvelles:].tolist()

    def _suivre(self, probabilite: float) -> None:
        parlait = self._parole > 0 and self._silence == 0
        if probabilite >= (SEUIL_SUITE if parlait else SEUIL_DEBUT):
            self._parole += TRAME
            self._silence = 0
            # L'étudiant a repris : la transcription commencée est incomplète
            if self._texte:
                self._texte.cancel()
                self._texte = None
        else:
            self._silence += TRAME

    def _oublier_le_debut(self) -> None:
        """Personne ne parle : garde seulement le dernier instant."""
        self._parole = 0
        self._son = self._son[-(AVANT_PAROLE + len(self._son) % TRAME) :]
        self._juge = len(self._son) // TRAME * TRAME


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m app.voix.ecouter mon_enregistrement.wav")
    enregistrement = decode_audio(sys.argv[1], sampling_rate=ECHANTILLONS_PAR_SECONDE)
    print(transcrire(enregistrement) or "Aucune parole entendue.")
