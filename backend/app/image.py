"""Lit le code source visible dans une image : capture d'écran ou photo.

L'image est envoyée à Groq, comme les questions de l'étudiant.

Usage en ligne de commande, depuis le dossier backend :
    python -m app.image mon_image.png
"""

import re
import sys
import textwrap
from pathlib import Path

from app.llm import ErreurLLM, lire_image
from app.messages import TAILLE_MAX_CODE

# La page réduit l'image avant l'envoi : 3 Mo suffisent largement
TAILLE_MAX_IMAGE = 3_000_000

# Premiers octets de chaque format : le nom du fichier ne prouve rien
SIGNATURES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}

SANS_CODE = "AUCUN_CODE"


class ImageRefusee(Exception):
    """L'image ne peut pas être lue. Le message peut être affiché à l'étudiant."""


def _format(image: bytes) -> str:
    for signature, type_mime in SIGNATURES.items():
        if image.startswith(signature):
            return type_mime
    raise ImageRefusee("Ce fichier n'est pas une image JPEG ou PNG.")


def nettoyer(reponse: str) -> str:
    """Retire l'emballage ajouté par le modèle, sans toucher au code lui-même."""
    blocs = re.findall(r"^```[^\n]*\n(.*?)^```\s*$", reponse, re.DOTALL | re.MULTILINE)
    code = "\n".join(blocs) if blocs else reponse
    # Une marge commune à toutes les lignes vient du cadrage de l'image, pas du code
    code = textwrap.dedent(code.expandtabs(4))
    lignes = [ligne.rstrip() for ligne in code.splitlines()]
    return "\n".join(lignes).strip("\n")


def extraire_code(image: bytes) -> str:
    """Rend le code recopié, avec ses erreurs éventuelles."""
    if len(image) > TAILLE_MAX_IMAGE:
        raise ImageRefusee("Cette image est trop lourde.")
    code = nettoyer(lire_image("6_lire_image", image, _format(image)))
    if not code or code.strip() == SANS_CODE:
        raise ImageRefusee("Je ne vois pas de code dans cette image.")
    if len(code) > TAILLE_MAX_CODE:
        raise ImageRefusee("Cette image contient trop de code. Importez-la en deux fois.")
    return code + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m app.image mon_image.png")
    # La console Windows n'affiche pas toujours les accents sans ce réglage
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(extraire_code(Path(sys.argv[1]).read_bytes()), end="")
    except (ErreurLLM, ImageRefusee, OSError) as erreur:
        sys.exit(str(erreur))
