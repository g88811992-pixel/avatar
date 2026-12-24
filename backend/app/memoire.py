"""La mémoire : garde les derniers échanges, pour comprendre « et pourquoi ? ».

SQLite est fourni avec Python et tient dans un seul fichier, sans serveur à installer.
"""

import sqlite3
from contextlib import closing
from uuid import UUID

from app.config import DOSSIER_BACKEND
from app.messages import MessageReponse

FICHIER = DOSSIER_BACKEND / "donnees" / "memoire.sqlite3"

# Groq compte les jetons à la minute : seule la partie utile est rappelée
NB_ECHANGES = 3
TAILLE_MAX_QUESTION = 300
TAILLE_MAX_REPONSE = 600
TAILLE_MAX_CODE = 2000

TABLE = """
CREATE TABLE IF NOT EXISTS echanges (
    id INTEGER PRIMARY KEY,
    conversation TEXT NOT NULL,
    date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    question TEXT NOT NULL,
    reponse TEXT NOT NULL,
    code TEXT
)
"""
INDEX = "CREATE INDEX IF NOT EXISTS par_conversation ON echanges (conversation, id)"


def _ouvrir() -> sqlite3.Connection:
    FICHIER.parent.mkdir(parents=True, exist_ok=True)
    base = sqlite3.connect(FICHIER)
    base.execute(TABLE)
    base.execute(INDEX)
    return base


def retenir(conversation: UUID, question: str, reponse: MessageReponse) -> None:
    """Enregistre un échange terminé. Le code de l'étudiant n'est pas gardé."""
    texte = " ".join(passage.dit for passage in reponse.passages)
    # « with base » valide l'écriture, ou l'annule en cas d'erreur
    with closing(_ouvrir()) as base, base:
        base.execute(
            "INSERT INTO echanges (conversation, question, reponse, code)"
            " VALUES (?, ?, ?, ?)",
            (str(conversation), question, texte, reponse.code),
        )


def rappeler(conversation: UUID) -> str:
    """Rend les derniers échanges, du plus ancien au plus récent. Vide au début."""
    with closing(_ouvrir()) as base:
        echanges = base.execute(
            "SELECT question, reponse, code FROM echanges"
            " WHERE conversation = ? ORDER BY id DESC LIMIT ?",
            (str(conversation), NB_ECHANGES),
        ).fetchall()
    textes = [
        f"Étudiant : {question[:TAILLE_MAX_QUESTION]}\n"
        f"Tuteur : {reponse[:TAILLE_MAX_REPONSE]}"
        for question, reponse, _ in reversed(echanges)
    ]
    # Seul le dernier code proposé compte : les précédents sont dépassés
    if code := next((code for *_, code in echanges if code), None):
        textes.append(f"Dernier code proposé par le tuteur :\n{code[:TAILLE_MAX_CODE]}")
    return "\n\n".join(textes)
