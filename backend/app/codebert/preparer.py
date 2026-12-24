"""Prépare les exemples d'entraînement : PyMETA et CodeNet mélangés.

PyMETA contient de vrais programmes d'étudiants, avec l'erreur constatée par le juge
en ligne du cours. Licence CC BY-NC 4.0 : pas d'usage commercial.
https://huggingface.co/datasets/CircleCat/pymeta
CodeNet est décrit dans codenet.py. Chaque jeu apprend au modèle un style de code.

À lancer depuis le dossier backend, avec Docker démarré (télécharge 710 Mo) :
    python -m app.codebert.preparer
"""

import csv
import json
import random
import warnings
from collections import Counter, defaultdict

from huggingface_hub import hf_hub_download

from app.codebert import CLASSES, DOSSIER_JEU, codenet
from app.codebert.normalisation import normaliser

DEPOT = "CircleCat/pymeta"
REVISION = "db66bd04916cdbefee9ad66774b4598e5f2a3ba0"

# LogicError : le programme se termine sans erreur, mais son résultat est faux.
# On ne peut pas le deviner sans connaître l'exercice : c'est le rôle des tests.
RENOMMAGE = {"No error": "aucune", "LogicError": "aucune"}

# Part visée pour la validation, puis pour le test
PART = 0.12
NB_TIRAGES = 500

Exemple = dict[str, str | bool]


def _lire(nom: str) -> list[dict[str, str]]:
    chemin = hf_hub_download(DEPOT, nom, repo_type="dataset", revision=REVISION)
    with open(chemin, encoding="utf-8-sig", newline="") as flux:
        return list(csv.DictReader(flux))


def lire_programmes() -> dict[str, list[Exemple]]:
    """Rend les programmes utiles, rangés par problème.

    Les erreurs de syntaxe sont laissées à ast. EOFError dépend de l'entrée donnée
    au programme, et les autres types sont trop rares.
    """
    groupe_de = {
        ligne["questionId"]: ligne["problem_group"]
        for ligne in _lire("metadata/question_groups.csv")
    }
    classes_de: dict[str, set[str]] = defaultdict(set)
    trouves: dict[str, tuple[str, Exemple]] = {}
    for fichier in ("train.csv", "dev.csv", "test.csv"):
        for ligne in _lire(fichier):
            if ligne["status"] == "4":  # programme jamais exécuté par le juge
                continue
            try:
                with warnings.catch_warnings(action="ignore"):
                    code = normaliser(ligne["studentAnswer"])
            except (SyntaxError, ValueError):
                continue
            classe = ligne["all_errortype2"]
            classe = RENOMMAGE.get(classe, classe)
            classes_de[code].add(classe)
            if code and classe in CLASSES:
                exemple = {"code": code, "classe": classe, "fonctions": "def " in code}
                trouves.setdefault(code, (groupe_de[ligne["questionId"]], exemple))

    par_probleme = defaultdict(list)
    for code, (groupe, exemple) in trouves.items():
        # Même code, erreurs différentes : l'erreur dépend de l'exercice
        if len(classes_de[code]) == 1:
            par_probleme[groupe].append(exemple)
    return dict(par_probleme)


def repartir(par_probleme: dict[str, list[Exemple]]) -> dict[str, list[Exemple]]:
    """Répartit les problèmes : aucun n'est dans deux parties.

    Certaines erreurs n'apparaissent que dans quelques problèmes. Parmi des tirages
    au hasard, on garde celui dont chaque partie contient le mieux toutes les classes.
    """
    comptes = {g: Counter(e["classe"] for e in ex) for g, ex in par_probleme.items()}
    total = sum(comptes.values(), Counter())
    groupes = sorted(par_probleme)
    taille = round(len(groupes) * PART)

    def ecart(parties: list[list[str]]) -> float:
        ecarts = []
        for partie in parties:
            somme = sum((comptes[g] for g in partie), Counter())
            ecarts += [abs(somme[c] / total[c] - PART) for c in CLASSES]
        return sum(ecarts) + 3 * max(ecarts)

    hasard = random.Random(0)
    tirages = []
    for _ in range(NB_TIRAGES):
        choix = hasard.sample(groupes, 2 * taille)
        tirages.append([choix[:taille], choix[taille:]])
    validation, test = min(tirages, key=ecart)

    parties = {"train": [], "valid": [], "test": []}
    for groupe in groupes:
        nom = "valid" if groupe in validation else "test" if groupe in test else "train"
        parties[nom] += par_probleme[groupe]
    return parties


def main() -> None:
    DOSSIER_JEU.mkdir(parents=True, exist_ok=True)
    parties = repartir(lire_programmes())
    for partie, ajouts in codenet.lire_exemples().items():
        connus = {exemple["code"] for exemple in parties[partie]}
        parties[partie] += [e for e in ajouts if e["code"] not in connus]
    for partie, exemples in parties.items():
        with (DOSSIER_JEU / f"{partie}.jsonl").open("w", encoding="utf-8") as sortie:
            for exemple in exemples:
                sortie.write(json.dumps(exemple, ensure_ascii=False) + "\n")
        comptes = Counter(e["classe"] for e in exemples)
        print(partie, len(exemples), {c: comptes[c] for c in CLASSES})


if __name__ == "__main__":
    main()
