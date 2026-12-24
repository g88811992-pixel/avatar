"""CodeBERT entraîné à reconnaître le type d'erreur d'un programme Python."""

from pathlib import Path

DOSSIER_BACKEND = Path(__file__).resolve().parents[2]
# Dossiers ignorés par git : fichiers trop gros
DOSSIER_JEU = DOSSIER_BACKEND / "donnees" / "codebert" / "jeu"
DOSSIER_MODELE = DOSSIER_BACKEND / "donnees" / "codebert" / "modele"

# La préparation, l'entraînement et l'application partagent cet ordre.
CLASSES = (
    "aucune",
    "AttributeError",
    "IndexError",
    "KeyError",
    "NameError",
    "RecursionError",
    "TypeError",
    "UnboundLocalError",
    "ValueError",
    "ZeroDivisionError",
)
LONGUEUR_MAX = 256
