"""Analyse statique du code de l'étudiant avec ast, pylint et flake8.

Le code est lu, jamais exécuté. Usage en ligne de commande :
    python -m app.analyse_statique mon_fichier.py
"""

import ast
import io
import json
import re
import subprocess
import sys
import tempfile
import tokenize
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

DELAI_MAX_SECONDES = 30

# C : conventions (docstrings, noms), trop bavard pour un débutant
# import-error : une bibliothèque absente du serveur peut exister chez l'étudiant
# too-few-public-methods : signalerait presque toutes les petites classes
PYLINT_IGNORES = "C,import-error,too-few-public-methods"

Gravite = Literal["erreur", "avertissement", "suggestion"]


class Diagnostic(BaseModel):
    """Un problème signalé par un outil. Lignes et colonnes commencent à 1."""

    outil: Literal["ast", "pylint", "flake8"]
    code: str
    gravite: Gravite
    ligne: int
    colonne: int
    message: str


class Fonction(BaseModel):
    """Une fonction trouvée dans le code, avec ses lignes de début et de fin."""

    nom: str
    parametres: list[str]
    ligne_debut: int
    ligne_fin: int


class ResultatAnalyse(BaseModel):
    """Résultat complet, transmis plus tard au LLM."""

    syntaxe_valide: bool
    fonctions: list[Fonction] = []
    diagnostics: list[Diagnostic] = []
    # Un outil listé ici n'a rien vérifié : l'avatar devra le dire
    outils_en_echec: list[str] = []


def _verifier_syntaxe(code: str) -> ast.Module | Diagnostic:
    """Retourne l'arbre du code, ou le diagnostic de l'erreur de syntaxe."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arbre = ast.parse(code)
            # compile() repère aussi « return » hors d'une fonction.
            # Il traduit le code sans l'exécuter.
            compile(code, "<etudiant>", "exec", dont_inherit=True)
        return arbre
    except SyntaxError as erreur:
        ligne, colonne, message = erreur.lineno, erreur.offset, erreur.msg
    except (ValueError, RecursionError, MemoryError) as erreur:
        # Caractère nul, texte illisible ou code beaucoup trop imbriqué
        ligne, colonne = 1, 1
        message = f"code illisible ({type(erreur).__name__})"
    return Diagnostic(
        outil="ast",
        code="syntax-error",
        gravite="erreur",
        ligne=max(ligne or 1, 1),
        colonne=max(colonne or 1, 1),
        message=message,
    )


def _lister_fonctions(arbre: ast.Module) -> list[Fonction]:
    """Liste les fonctions et les méthodes, dans l'ordre du code."""
    fonctions = []
    for noeud in ast.walk(arbre):
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = noeud.args
            parametres = [a.arg for a in args.posonlyargs + args.args]
            if args.vararg:
                parametres.append(f"*{args.vararg.arg}")
            parametres += [a.arg for a in args.kwonlyargs]
            if args.kwarg:
                parametres.append(f"**{args.kwarg.arg}")
            fonctions.append(
                Fonction(
                    nom=noeud.name,
                    parametres=parametres,
                    ligne_debut=noeud.lineno,
                    ligne_fin=noeud.end_lineno or noeud.lineno,
                )
            )
    return sorted(fonctions, key=lambda f: f.ligne_debut)


def _neutraliser_commentaires(code: str) -> str:
    """Désactive les commentaires qui donnent des ordres aux outils.

    « # pylint: disable=all » cacherait les défauts, et « # coding: xxx »
    changerait la lecture du fichier. On remplace une lettre du mot-clé, ce qui
    conserve les numéros de ligne et de colonne.
    """
    lignes = code.split("\n")
    for jeton in tokenize.generate_tokens(io.StringIO(code).readline):
        if jeton.type != tokenize.COMMENT:
            continue
        ligne, debut = jeton.start
        texte = re.sub("pylint", "pyl_nt", jeton.string)
        if ligne <= 2:
            texte = re.sub("coding", "cod_ng", texte)
        lignes[ligne - 1] = lignes[ligne - 1][:debut] + texte
    return "\n".join(lignes)


def _lancer(module: str, *options: str, dossier: str) -> subprocess.CompletedProcess:
    """Lance un outil Python dans un processus séparé, avec un délai maximal."""
    return subprocess.run(
        # -I : ignore les variables d'environnement et le dossier courant
        [sys.executable, "-I", "-X", "utf8", "-m", module, *options],
        cwd=dossier,
        capture_output=True,
        encoding="utf-8",
        timeout=DELAI_MAX_SECONDES,
        check=False,
    )


def _lancer_pylint(dossier: str) -> list[Diagnostic]:
    """Cherche les erreurs probables et les mauvaises pratiques."""
    resultat = _lancer(
        "pylint",
        "--rcfile=vide.ini",  # aucune configuration locale n'est lue
        "--persistent=n",
        "--score=n",
        "--output-format=json2",
        f"--disable={PYLINT_IGNORES}",
        "code_etudiant.py",
        dossier=dossier,
    )
    # Le code de retour est une somme : 1 = échec interne, 32 = mauvaise option
    if resultat.returncode & (1 | 32):
        raise RuntimeError(resultat.stderr)

    gravites: dict[str, Gravite] = {
        "error": "erreur",
        "warning": "avertissement",
        "refactor": "suggestion",
    }
    return [
        Diagnostic(
            outil="pylint",
            code=m["symbol"],
            gravite=gravites[m["type"]],
            ligne=m["line"],
            colonne=m["column"] + 1,  # pylint compte les colonnes depuis 0
            message=m["message"],
        )
        for m in json.loads(resultat.stdout)["messages"]
        if m["type"] in gravites
    ]


def _gravite_flake8(code: str) -> Gravite:
    """Classe un code flake8 : F = erreur probable, E et W = présentation."""
    if code.startswith(("E9", "F7", "F82")):
        return "erreur"
    return "avertissement" if code.startswith("F") else "suggestion"


def _lancer_flake8(dossier: str) -> list[Diagnostic]:
    """Cherche les noms inconnus, les imports inutiles et les écarts à la PEP 8."""
    resultat = _lancer(
        "flake8",
        "--isolated",  # aucune configuration locale n'est lue
        "--disable-noqa",  # « # noqa » ne peut pas cacher un défaut
        "--jobs=1",
        "--format=%(row)d|%(col)d|%(code)s|%(text)s",
        "code_etudiant.py",
        dossier=dossier,
    )
    # 0 = aucun défaut, 1 = des défauts ; une panne remplit aussi stderr
    if resultat.returncode not in (0, 1) or resultat.stderr.strip():
        raise RuntimeError(resultat.stderr)

    diagnostics = []
    for sortie in resultat.stdout.splitlines():
        ligne, colonne, code, message = sortie.split("|", 3)
        diagnostics.append(
            Diagnostic(
                outil="flake8",
                code=code,
                gravite=_gravite_flake8(code),
                ligne=int(ligne),
                colonne=max(int(colonne), 1),
                message=message,
            )
        )
    return diagnostics


def analyser(code: str) -> ResultatAnalyse:
    """Analyse un programme Python sans l'exécuter.

    Fonction bloquante (quelques secondes) : depuis le WebSocket, elle devra
    être appelée avec asyncio.to_thread.
    """
    # Mêmes fins de ligne sous Windows et Linux, et dernière ligne terminée
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    if not code.endswith("\n"):
        code += "\n"

    arbre = _verifier_syntaxe(code)
    if isinstance(arbre, Diagnostic):
        # Sans syntaxe valide, pylint et flake8 répéteraient la même erreur
        return ResultatAnalyse(syntaxe_valide=False, diagnostics=[arbre])

    resultat = ResultatAnalyse(syntaxe_valide=True, fonctions=_lister_fonctions(arbre))
    with tempfile.TemporaryDirectory() as dossier:
        Path(dossier, "vide.ini").touch()
        Path(dossier, "code_etudiant.py").write_text(
            _neutraliser_commentaires(code), encoding="utf-8", newline="\n"
        )
        with ThreadPoolExecutor() as executeur:
            taches = {
                "pylint": executeur.submit(_lancer_pylint, dossier),
                "flake8": executeur.submit(_lancer_flake8, dossier),
            }
            for outil, tache in taches.items():
                try:
                    resultat.diagnostics += tache.result()
                except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
                    resultat.outils_en_echec.append(outil)

    resultat.diagnostics.sort(key=lambda d: (d.ligne, d.colonne))
    return resultat


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m app.analyse_statique mon_fichier.py")
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    source = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
    print(analyser(source).model_dump_json(indent=2))
