"""Outils que le LLM peut appeler (tool calling), et faits qu'ils réunissent.

Le LLM qui choisit les outils ne reçoit qu'un court résumé de chaque résultat.
Les résultats complets sont gardés ici pour la rédaction de la réponse.
"""

import ast
import json
import secrets

from app.analyse_statique import ResultatAnalyse, analyser
from app.codebert.classifieur import Classement, ModeleAbsent, classer
from app.execution_tests import ResultatTests, executer_tests
from app.llm import MODELE_PRINCIPAL, ErreurLLM, demander_json
from app.rag.decoupage import PARTIES
from app.rag.lexical import Filtre
from app.rag.recherche import BaseAbsente, PassageTrouve, rechercher
from app.reponse import TestsGeneres

# Limite la taille des requêtes : Groq compte les jetons à la minute
TAILLE_MAX_EXTRAIT = 700
NB_MAX_EXTRAITS = 8
NB_MAX_DIAGNOSTICS = 20
# Au-delà, une formulation de plus allonge la recherche sans l'améliorer
NB_MAX_VARIANTES = 2

# Un programme correct ne lève jamais ces erreurs : aucun test ne doit les attendre
ERREURS_ACCIDENTELLES = {"NameError", "UnboundLocalError", "SyntaxError"}

ANNONCES = {
    "analyser_code": "J'analyse le code avec ast, pylint et flake8…",
    "classer_defauts": "Je cherche le type d'erreur avec CodeBERT…",
    "rechercher_documentation": "Je cherche dans la documentation Python…",
    "generate_tests": "J'écris des tests pour ce programme…",
    "run_tests": "J'exécute les tests dans Docker…",
}


def _texte(description: str) -> dict:
    """Décrit un paramètre d'outil qui contient du texte."""
    return {"type": "string", "description": description}


def _decrire(
    nom: str,
    description: str,
    parametres: dict[str, dict],
    obligatoires: tuple[str, ...] = (),
) -> dict:
    """Décrit un outil au format attendu par l'API Groq."""
    return {
        "type": "function",
        "function": {
            "name": nom,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": parametres,
                "required": list(obligatoires),
                "additionalProperties": False,
            },
        },
    }


OUTIL_DOCUMENTATION = _decrire(
    "rechercher_documentation",
    "Cherche des extraits de la documentation officielle de Python. "
    "À appeler dès qu'ils peuvent rendre la réponse plus précise ou plus sûre.",
    {
        "requete": _texte("Requête en anglais, avec les noms Python utiles."),
        "variantes": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Deux autres formulations en anglais, avec d'autres mots.",
        },
        "partie": _texte(
            "tutorial, library, reference, faq, howto ou glossary. Vide dans le doute."
        ),
        "module": _texte(
            "Module de la bibliothèque standard, par exemple json. Vide sinon."
        ),
    },
    # Groq refuse un appel incomplet : un oubli ne doit pas empêcher la recherche
    obligatoires=("requete",),
)
OUTILS_CODE = [
    _decrire(
        "analyser_code",
        "Analyse le code de l'étudiant avec ast, pylint et flake8, sans l'exécuter.",
        {},
    ),
    _decrire(
        "classer_defauts",
        "Donne le type d'erreur probable du code avec le modèle CodeBERT.",
        {},
    ),
    OUTIL_DOCUMENTATION,
    _decrire(
        "generate_tests",
        "Écrit des tests pytest pour le code de l'étudiant, sans les exécuter.",
        {},
    ),
    _decrire(
        "run_tests",
        "Exécute dans Docker les tests écrits par generate_tests.",
        {},
    ),
]


def _syntaxe_valide(code: str) -> bool:
    """Dit si le code a une syntaxe valide, sans l'exécuter."""
    try:
        ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    return True


def _lire_variantes(valeur: object) -> list[str]:
    """Garde les formulations utilisables. Sans elles, la recherche a quand même lieu."""
    if not isinstance(valeur, list):
        return []
    textes = [v.strip() for v in valeur if isinstance(v, str)]
    return [texte for texte in textes if texte][:NB_MAX_VARIANTES]


def _lire_filtre(partie: object, module: object) -> Filtre:
    """Garde un filtre valable. Une partie inconnue est ignorée."""
    return Filtre(
        partie=partie if partie in (*PARTIES, "glossary") else "",
        module=module.strip() if isinstance(module, str) else "",
    )


def bloc(nom: str, contenu: str) -> str:
    """Entoure une donnée de balises qu'elle ne peut pas refermer elle-même.

    L'identifiant est aléatoire : un code contenant « </code> » reste une donnée.
    """
    identifiant = secrets.token_hex(4)
    return f'<{nom} id="{identifiant}">\n{contenu}\n</{nom} id="{identifiant}">'


def numeroter(code: str) -> str:
    """Ajoute les numéros de ligne, pour que le LLM les cite sans compter."""
    return "\n".join(f"{i} | {l}" for i, l in enumerate(code.splitlines(), start=1))


class Enquete:
    """Réunit les faits sur une demande. Chaque outil garde ici son résultat."""

    def __init__(self, question: str, code: str, historique: str = "") -> None:
        self.question = question
        self.code = code
        self.historique = historique
        self.analyse: ResultatAnalyse | None = None
        self.classement: Classement | None = None
        self.classement_demande = False
        self.extraits: list[PassageTrouve] = []
        self.nb_recherches = 0
        self.tests: str | None = None
        self.tests_demandes = False
        self.resultats: ResultatTests | None = None
        self.pannes: list[str] = []

    def appeler(self, nom: str, arguments: str) -> str:
        """Exécute l'outil demandé par le LLM et retourne un résumé pour lui."""
        try:
            valeurs = json.loads(arguments or "{}")
            if nom == "analyser_code":
                return self.analyser_code()
            if nom == "classer_defauts":
                return self.classer_defauts()
            if nom == "rechercher_documentation":
                return self.rechercher_documentation(
                    str(valeurs["requete"]),
                    _lire_variantes(valeurs.get("variantes")),
                    _lire_filtre(valeurs.get("partie"), valeurs.get("module")),
                )
            if nom == "generate_tests":
                return self.generate_tests()
            if nom == "run_tests":
                return self.run_tests()
        except (ValueError, KeyError, TypeError):
            return "Erreur : arguments invalides."
        return f"Erreur : l'outil {nom} n'existe pas."

    def analyser_code(self) -> str:
        if self.analyse is None:
            self.analyse = analyser(self.code)
            if self.analyse.outils_en_echec:
                outils = ", ".join(self.analyse.outils_en_echec)
                self.pannes.append(f"Outils d'analyse en panne : {outils}.")
        return self.texte_analyse()

    def classer_defauts(self) -> str:
        self.classement_demande = True
        # CodeBERT ne connaît que des programmes à la syntaxe valide
        if self.classement is None and _syntaxe_valide(self.code):
            try:
                self.classement = classer(self.code)
            except ModeleAbsent as erreur:
                self._noter_panne(f"CodeBERT non utilisé : {erreur}")
        return self.texte_classement()

    def rechercher_documentation(
        self, requete: str, variantes: list[str], filtre: Filtre
    ) -> str:
        self.nb_recherches += 1
        try:
            trouves = rechercher(requete, variantes, filtre)
        except BaseAbsente as erreur:
            self._noter_panne(f"Documentation non consultée : {erreur}")
            return "Erreur : la documentation n'est pas disponible."
        connus = {extrait.texte for extrait in self.extraits}
        nouveaux = [extrait for extrait in trouves if extrait.texte not in connus]
        # Une seconde recherche corrige la première : elle passe donc devant
        self.extraits = (nouveaux + self.extraits)[:NB_MAX_EXTRAITS]
        return "Extraits trouvés :\n" + "\n".join(f"- {e.titre}" for e in trouves)

    def generate_tests(self) -> str:
        if self.tests is not None:
            return "Les tests sont déjà écrits. Appelle run_tests."
        self.tests_demandes = True
        try:
            self.tests = ecrire_tests(self.question, self.code, self.texte_analyse())
        except ErreurLLM as erreur:
            self._noter_panne(f"Tests non écrits : {erreur}")
            return "Erreur : les tests n'ont pas pu être écrits."
        return "Tests écrits, pas encore exécutés."

    def run_tests(self) -> str:
        if self.tests is None:
            return "Erreur : appelle d'abord generate_tests."
        if self.resultats is None:
            self.resultats = executer_tests(self.code, self.tests)
        return self.texte_resultats()

    def _noter_panne(self, texte: str) -> None:
        if texte not in self.pannes:
            self.pannes.append(texte)

    def texte_analyse(self) -> str:
        if self.analyse is None:
            return "Analyse non faite."
        diagnostics = self.analyse.diagnostics[:NB_MAX_DIAGNOSTICS]
        if not diagnostics:
            return "Aucun défaut signalé."
        return "\n".join(
            f"ligne {d.ligne} [{d.gravite}, {d.outil} {d.code}] {d.message}"
            for d in diagnostics
        )

    def texte_classement(self) -> str:
        if self.classement is None:
            return "Classement non fait."
        if not self.classement.fiable:
            return "CodeBERT n'est pas assez sûr de lui pour donner un avis."
        confiance = f"confiance {self.classement.confiance:.0%}"
        if self.classement.classe == "aucune":
            return "CodeBERT ne repère rien. Cela ne prouve pas que le code est juste."
        return f"CodeBERT pense à l'erreur {self.classement.classe} ({confiance})."

    def texte_resultats(self) -> str:
        if self.resultats is None:
            return "Tests non exécutés."
        lignes = [f"Statut : {self.resultats.statut} {self.resultats.raison}".rstrip()]
        lignes += [f"- {t.nom} : {t.statut} {t.message}" for t in self.resultats.tests]
        return "\n".join(lignes)

    def texte_documentation(self) -> str:
        if not self.extraits:
            return "Aucun extrait."
        return "\n\n".join(
            f"[{i}] {e.titre}\n{e.texte[:TAILLE_MAX_EXTRAIT]}"
            for i, e in enumerate(self.extraits, start=1)
        )


def ecrire_tests(question: str, code: str, analyse: str) -> str:
    """Demande des tests au LLM et les vérifie, sans les exécuter ici."""
    contenu = "\n\n".join(
        [
            bloc("question", question),
            bloc("code", numeroter(code)),
            bloc("analyse", analyse),
        ]
    )
    for _ in range(2):
        tests = demander_json(
            "4_generer_tests",
            contenu,
            TestsGeneres,
            modele=MODELE_PRINCIPAL,
            jetons_max=2000,
        ).tests
        if _tests_acceptables(tests):
            return tests
    raise ErreurLLM("les tests proposés contiennent une erreur.")


def _tests_acceptables(tests: str) -> bool:
    """Refuse un fichier invalide, ou un test qui exige que le défaut soit présent."""
    try:
        arbre = ast.parse(tests)
    except (SyntaxError, ValueError):
        return False
    return not any(
        isinstance(noeud, ast.Name) and noeud.id in ERREURS_ACCIDENTELLES
        for noeud in ast.walk(arbre)
    )
