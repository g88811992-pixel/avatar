"""Recherche lexicale : trouve les passages qui contiennent les mots de la question.

La recherche vectorielle compare le sens, mais peut manquer un nom exact comme
« enumerate ». Celle-ci fait l'inverse. Elle utilise FTS5, le moteur de recherche
de SQLite, fourni avec Python : il n'y a rien à installer.
"""

import re
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel

from app.rag.decoupage import URL_BASE

NOM_FICHIER = "lexical.sqlite3"

# Un mot du titre compte plus qu'un mot du texte : la page de « round » le
# porte dans son titre, alors que beaucoup d'autres ne font que le citer
POIDS_TITRE = 5.0
POIDS_TEXTE = 1.0

# Mots anglais trop fréquents pour aider à choisir un passage
MOTS_VIDES = frozenset(
    "a an and are as at be by can do does for from how i if in into is it its my "
    "of on or that the this to what when which why with".split()
)

# « porter » rapproche les formes d'un mot : sorting, sorted et sort. Le
# soulignement reste dans les mots, pour garder __init__ entier
TABLE = """
CREATE VIRTUAL TABLE passages USING fts5(
    titre, texte, partie UNINDEXED, module UNINDEXED,
    tokenize = "porter unicode61 tokenchars '_'"
)
"""


class Filtre(BaseModel):
    """Limite une recherche à une partie de la documentation ou à un module."""

    partie: str = ""
    module: str = ""

    def __bool__(self) -> bool:
        return bool(self.partie or self.module)


def situer(url: str) -> tuple[str, str]:
    """Donne la partie et le module d'un passage, d'après son adresse.

    « …/library/json.html#json.load » donne ("library", "json").
    """
    page = url.removeprefix(URL_BASE).partition("#")[0].removesuffix(".html")
    partie, _, reste = page.partition("/")
    return partie, reste if partie == "library" else ""


def construire_index(
    passages: Iterable[tuple[str, str, str, str]], dossier: Path
) -> None:
    """Écrit l'index. Chaque passage est (identifiant, titre, texte, url).

    L'identifiant est celui de ChromaDB : il relie les deux recherches.
    """
    fichier = dossier / NOM_FICHIER
    # Nom provisoire : un index interrompu n'est jamais utilisé
    partiel = fichier.with_suffix(".partiel")
    partiel.unlink(missing_ok=True)
    with closing(sqlite3.connect(partiel)) as base, base:
        base.execute(TABLE)
        base.executemany(
            "INSERT INTO passages (rowid, titre, texte, partie, module)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                (int(identifiant), titre, texte, *situer(url))
                for identifiant, titre, texte, url in passages
            ),
        )
    partiel.replace(fichier)


def _requete_fts(texte: str) -> str:
    """Transforme une question en requête FTS5 : au moins un de ses mots.

    Chaque mot est entre guillemets : aucun n'est pris pour une commande FTS5.
    """
    mots = dict.fromkeys(re.findall(r"\w+", texte.lower()))
    utiles = [mot for mot in mots if mot not in MOTS_VIDES] or list(mots)
    return " OR ".join(f'"{mot}"' for mot in utiles)


def _condition(filtre: Filtre) -> tuple[str, list[str]]:
    champs = {"partie": filtre.partie, "module": filtre.module}
    actifs = {nom: valeur for nom, valeur in champs.items() if valeur}
    return "".join(f" AND {nom} = ?" for nom in actifs), list(actifs.values())


def chercher_mots(
    texte: str, nombre: int, dossier: Path, filtre: Filtre | None = None
) -> list[str]:
    """Identifiants des passages qui contiennent le mieux les mots de la question.

    Le score BM25 favorise les mots rares et les passages courts.
    """
    requete = _requete_fts(texte)
    if not requete:
        return []
    condition, valeurs = _condition(filtre or Filtre())
    with closing(sqlite3.connect(dossier / NOM_FICHIER)) as base:
        lignes = base.execute(
            f"SELECT rowid FROM passages WHERE passages MATCH ?{condition}"
            f" ORDER BY bm25(passages, {POIDS_TITRE}, {POIDS_TEXTE}) LIMIT ?",
            [requete, *valeurs, nombre],
        ).fetchall()
    return [str(identifiant) for (identifiant,) in lignes]
