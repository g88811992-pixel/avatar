"""Installe le modèle CodeBERT déjà entraîné.

Le dépôt GitHub est privé : le modèle se télécharge dans le navigateur, connecté à
GitHub. Ensuite, une seule fois, depuis le dossier backend :
    python -m app.codebert.installer chemin/vers/codebert-erreurs-python.zip
"""

import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

from app.codebert import DOSSIER_MODELE

PAGE = "https://github.com/g88811992-pixel/avatar/releases/tag/codebert-1"
EMPREINTE = "1b41214a8f052ce4795541bc448ede20dc3e8a6e10cfc6cff30d7a9a26a59233"


def installer(archive: Path) -> None:
    # Un fichier incomplet ou modifié n'est jamais installé
    with archive.open("rb") as flux:
        empreinte = hashlib.file_digest(flux, "sha256").hexdigest()
    if empreinte != EMPREINTE:
        sys.exit("Ce fichier est incomplet ou modifié. Téléchargez-le de nouveau.")
    with ZipFile(archive) as contenu:
        contenu.extractall(DOSSIER_MODELE)
    print(f"Modèle installé dans {DOSSIER_MODELE}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(
            f"Téléchargez codebert-erreurs-python.zip sur {PAGE}, puis lancez :\n"
            "python -m app.codebert.installer chemin/vers/codebert-erreurs-python.zip"
        )
    fichier = Path(sys.argv[1])
    if not fichier.is_file():
        sys.exit(f"Fichier introuvable : {fichier}")
    installer(fichier)
