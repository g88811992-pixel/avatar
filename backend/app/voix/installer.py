"""Télécharge les modèles de la voix, pour que la première question soit rapide.

À lancer une fois, depuis le dossier backend :
    python -m app.voix.installer
"""

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from app.voix.ecouter import charger_modele
from app.voix.levres import DOSSIER, PROGRAMME
from app.voix.parler import charger_voix

VERSION = "1.14.0"
ADRESSE = (
    "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/"
    f"v{VERSION}/Rhubarb-Lip-Sync-{VERSION}-"
)
# Système, puis empreinte SHA-256 de son archive
ARCHIVES = {
    "win32": (
        "Windows",
        "62fa416a8d5e382a3828ee4bef358ce520d0b4cabdeaea75a7ac266d098d1fe3",
    ),
    "linux": (
        "Linux",
        "a9a9074862cff47b2d59b8bf399a678a3b0b74f9452ad6ad94cb292913dd8667",
    ),
    "darwin": (
        "macOS",
        "f991deacac6c973a14a4431a16a58b842f436531e120cfaea142c87c0d3ab4c5",
    ),
}


def installer_rhubarb() -> None:
    if PROGRAMME.exists():
        return
    systeme, empreinte = ARCHIVES[sys.platform]
    DOSSIER.parent.mkdir(parents=True, exist_ok=True)
    # Dossier temporaire voisin : une installation interrompue ne laisse rien
    with TemporaryDirectory(dir=DOSSIER.parent) as temporaire:
        archive = Path(temporaire) / "rhubarb.zip"
        with urllib.request.urlopen(f"{ADRESSE}{systeme}.zip", timeout=60) as source:
            with archive.open("wb") as cible:
                shutil.copyfileobj(source, cible)
        with archive.open("rb") as flux:
            if hashlib.file_digest(flux, "sha256").hexdigest() != empreinte:
                sys.exit("Rhubarb est incomplet ou modifié. Relancez la commande.")
        with ZipFile(archive) as contenu:
            contenu.extractall(temporaire)
        extrait = Path(temporaire) / f"Rhubarb-Lip-Sync-{VERSION}-{systeme}"
        shutil.copytree(extrait, DOSSIER, dirs_exist_ok=True)
    PROGRAMME.chmod(0o755)


if __name__ == "__main__":
    print("Téléchargement des oreilles, Whisper (environ 485 Mo)…", flush=True)
    charger_modele()
    print("Téléchargement de la bouche, Piper (environ 65 Mo)…", flush=True)
    charger_voix()
    print("Téléchargement des lèvres, Rhubarb (environ 90 Mo)…", flush=True)
    installer_rhubarb()
    print("La voix est prête.")
