"""Lit le code source visible dans une image : capture d'écran ou photo.

L'image est envoyée à Groq, comme les questions de l'étudiant. Le modèle rend le texte
de chaque ligne et sa position. L'indentation est calculée ici, à partir des positions :
quand le modèle l'écrivait lui-même, il « réparait » les lignes mal placées.

Usage en ligne de commande, depuis le dossier backend :
    python -m app.image mon_image.png
"""

import re
import sys
from io import BytesIO
from pathlib import Path
from statistics import median, median_low
from typing import NamedTuple

from PIL import Image

from app.llm import ErreurLLM, lire_image
from app.messages import TAILLE_MAX_CODE

# La page réduit l'image avant l'envoi : 3 Mo suffisent largement
TAILLE_MAX_IMAGE = 3_000_000
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png"}

SANS_CODE = "AUCUN_CODE"
LIGNE_LUE = re.compile(r"\s*(\d+)[ ,]+(\d+)\s*\|(.*)")

# Mesures en hauteurs de ligne. Deux débuts plus proches que cela sont alignés :
# personne n'écrit parfaitement droit
TOLERANCE = 0.4
# Quatre espaces dans un éditeur, si le code ne montre aucun autre décalage
DECALAGE_HABITUEL = 1.7
# Écart à partir duquel il manque une ligne : elle est vide
LIGNE_VIDE = 1.6


class ImageRefusee(Exception):
    """L'image ne peut pas être lue. Le message peut être affiché à l'étudiant."""


class Ligne(NamedTuple):
    x: float
    y: float
    texte: str


def _examiner(image: bytes) -> tuple[str, int, int]:
    """Rend le format, la largeur et la hauteur, lus dans l'en-tête de l'image."""
    try:
        with Image.open(BytesIO(image), formats=list(FORMATS)) as ouverte:
            return FORMATS[ouverte.format], *ouverte.size
    except (OSError, Image.DecompressionBombError) as erreur:
        raise ImageRefusee("Ce fichier n'est pas une image JPEG ou PNG.") from erreur


def lire_positions(reponse: str, largeur: int, hauteur: int) -> list[Ligne]:
    """Transforme la réponse du modèle en lignes placées, en pixels."""
    lignes = []
    for brute in reponse.splitlines():
        if not brute.strip(" |") or brute.startswith("```"):
            continue
        lue = LIGNE_LUE.fullmatch(brute)
        if not lue:
            raise ErreurLLM("L'image a été mal lue. Réessayez.")
        x, y, texte = lue.groups()
        if texte.strip():
            ligne = Ligne(int(x) * largeur / 1000, int(y) * hauteur / 1000, texte.strip())
            lignes.append(ligne)
    return lignes


def _colonnes(lignes: list[Ligne], hauteur_ligne: float) -> list[int]:
    """Nombre d'espaces devant chaque ligne, d'après l'endroit où elle commence."""
    tolerance = TOLERANCE * hauteur_ligne
    ecarts = [b.x - a.x for a, b in zip(lignes, lignes[1:]) if b.x - a.x > tolerance]
    decalage = median_low(ecarts) if ecarts else DECALAGE_HABITUEL * hauteur_ligne

    colonnes = []
    # Niveaux ouverts, de gauche à droite : position dans l'image, nombre d'espaces
    niveaux: list[tuple[float, int]] = []
    for ligne in lignes:
        if not niveaux:
            niveaux = [(ligne.x, 0)]
        proche, colonne = min(niveaux, key=lambda niveau: abs(niveau[0] - ligne.x))
        derive = ligne.x - proche
        if abs(derive) <= tolerance:
            # Sur une photo penchée, toutes les marges glissent ensemble
            niveaux = [(x + derive, c) for x, c in niveaux if c <= colonne]
        else:
            a_gauche = [niveau for niveau in niveaux if niveau[0] < ligne.x]
            x, colonne = a_gauche[-1] if a_gauche else niveaux[0]
            crans = max(1, round(abs(ligne.x - x) / decalage))
            colonne += 4 * crans if a_gauche else -4 * crans
            niveaux = [*a_gauche, (ligne.x, colonne)]
        colonnes.append(colonne)
    # La ligne la plus à gauche commence sans espace : sa marge vient du cadrage
    return [colonne - min(colonnes) for colonne in colonnes]


def reconstruire(lignes: list[Ligne]) -> str:
    """Remet chaque ligne à sa place, avec les lignes vides."""
    if not lignes:
        return ""
    ecarts = [b.y - a.y for a, b in zip(lignes, lignes[1:]) if b.y > a.y]
    # Une seule ligne : sa hauteur ne sert à rien
    hauteur_ligne = median(ecarts) if ecarts else 1.0
    code, precedente = [], lignes[0]
    for ligne, colonne in zip(lignes, _colonnes(lignes, hauteur_ligne)):
        if ligne.y - precedente.y > LIGNE_VIDE * hauteur_ligne:
            code.append("")
        code.append(" " * colonne + ligne.texte)
        precedente = ligne
    return "\n".join(code) + "\n"


def extraire_code(image: bytes) -> str:
    """Rend le code recopié, avec ses erreurs éventuelles."""
    if len(image) > TAILLE_MAX_IMAGE:
        raise ImageRefusee("Cette image est trop lourde.")
    type_mime, largeur, hauteur = _examiner(image)
    reponse = lire_image("6_lire_image", image, type_mime)
    sans_code = SANS_CODE in reponse and "|" not in reponse
    lignes = [] if sans_code else lire_positions(reponse, largeur, hauteur)
    if not lignes:
        raise ImageRefusee("Je ne vois pas de code dans cette image.")
    code = reconstruire(lignes)
    if len(code) > TAILLE_MAX_CODE:
        raise ImageRefusee("Cette image contient trop de code. Importez-la en deux fois.")
    return code


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m app.image mon_image.png")
    # La console Windows n'affiche pas toujours les accents sans ce réglage
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(extraire_code(Path(sys.argv[1]).read_bytes()), end="")
    except (ErreurLLM, ImageRefusee, OSError) as erreur:
        sys.exit(str(erreur))
