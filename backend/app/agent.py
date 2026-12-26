"""L'agent : il suit les deux parcours, de la question à la réponse vérifiée.

Usage en ligne de commande, avec ou sans fichier Python :
    python -m app.agent "corrige ce code" exemples/moyenne.py
"""

import re
import sys
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from app.execution_tests import ResultatTests, executer_tests
from app.llm import (
    MODELE_PRINCIPAL,
    MODELE_RAPIDE,
    ErreurLLM,
    charger_prompt,
    demander_json,
    demander_outil,
)
from app.messages import (
    MessageErreur,
    MessageEtape,
    MessageQuestion,
    MessageReponse,
    Source,
)
from app.outils import (
    ANNONCES,
    OUTIL_DOCUMENTATION,
    OUTILS_CODE,
    Enquete,
    bloc,
    ecrire_tests,
    numeroter,
)
from app.reponse import Conversation, Demande, PassageParle, ReponseLLM

# Empêche le LLM d'appeler des outils sans fin
NB_MAX_APPELS = 7
NB_MAX_RECHERCHES = 2

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
    "septembre", "octobre", "novembre", "décembre",
)

# Mots qui vont avec le salut de la main
SALUT = re.compile(
    r"\b(bonjour|bonsoir|salut|coucou|bienvenue|au revoir|adieu|à (très )?bientôt"
    r"|à demain|à plus|à la prochaine|bonne (journée|soirée|nuit|fin))\b",
    re.IGNORECASE,
)

# Dit à l'ouverture de la page. Le prompt 7_converser.md cite cette phrase
ACCUEIL = PassageParle(
    dit="Bonjour ! Je suis votre tuteur Python. Comment puis-je vous aider ?",
    geste="saluer",
    emotion="joie",
    lignes=[],
)


def repondre(
    demande: MessageQuestion, historique: str = ""
) -> Iterator[MessageEtape | MessageReponse | MessageErreur]:
    """Produit les messages à envoyer : les étapes en cours, puis la réponse.

    « historique » contient les échanges précédents de la conversation.

    Chaque étape est bloquante : le WebSocket la lance avec asyncio.to_thread.
    """
    try:
        yield from _parcours(demande, historique)
    except ErreurLLM as erreur:
        yield MessageErreur(message=str(erreur))


def _parcours(
    demande: MessageQuestion, historique: str
) -> Iterator[MessageEtape | MessageReponse]:
    code = demande.code if demande.code.strip() else ""
    yield MessageEtape(texte="Je lis ta demande…")
    comprise = demander_json(
        "1_comprendre_demande",
        # La question vient en dernier : c'est elle qu'il faut classer
        _bloc_historique(historique)
        + bloc("code", numeroter(code) or "(éditeur vide)")
        + "\n\n"
        + bloc("question", demande.question),
        Demande,
        modele=MODELE_RAPIDE,
        jetons_max=600,
    )
    conversation = comprise.intention == "conversation"
    if conversation or not comprise.sujet_python:
        yield MessageEtape(texte="Je te réponds…")
        situation = "conversation" if conversation else "hors sujet"
        yield _converser(demande.question, historique, situation)
        return

    # Sans code, il n'y a rien à corriger : le LLM demandera de le coller
    intention = comprise.intention if code else "question"
    enquete = Enquete(demande.question, code, historique)
    yield from _reunir_les_faits(enquete, intention)

    yield MessageEtape(texte="Je rédige ma réponse…")
    reponse = _rediger(enquete, intention)

    tests_apres = None
    if reponse.code and (intention == "question" or enquete.tests):
        # L'avatar parle pendant que les tests tournent : ils peuvent être longs
        yield _assembler(enquete, reponse)
        if intention == "question":
            yield MessageEtape(texte="Je vérifie mon exemple avec des tests…")
            tests_apres = _tester_exemple(enquete, reponse.code)
        else:
            yield MessageEtape(texte="Je teste le code corrigé…")
            tests_apres = executer_tests(reponse.code, enquete.tests)

    yield _conclure(enquete, _assembler(enquete, reponse), tests_apres)


def _moment(maintenant: datetime) -> str:
    """Date et heure en toutes lettres : le LLM ne les connaît pas."""
    jour, mois = JOURS[maintenant.weekday()], MOIS[maintenant.month - 1]
    date = f"{jour} {maintenant.day} {mois} {maintenant.year}"
    return f"{date}, {maintenant.hour} h {maintenant.minute:02}"


def _converser(question: str, historique: str, situation: str) -> MessageReponse:
    """Répond à « bonjour » ou « merci », ou ramène vers Python, sans outil ni code."""
    reponse = demander_json(
        "7_converser",
        _bloc_historique(historique)
        + f"Situation : {situation}\n\n"
        + bloc("moment", _moment(datetime.now()))
        + "\n\n"
        + bloc("question", question),
        Conversation,
        # Le petit modèle suffit et répond plus vite
        modele=MODELE_RAPIDE,
        jetons_max=800,
    )
    complete = ReponseLLM(passages=reponse.passages, code=None, sources=[])
    message = _assembler(Enquete(question, "", historique), complete)
    return message.model_copy(update={"definitive": True})


def _bloc_historique(historique: str) -> str:
    """Bloc à placer en tête du message, ou rien au début de la conversation."""
    return bloc("historique", historique) + "\n\n" if historique else ""


def _reunir_les_faits(enquete: Enquete, intention: str) -> Iterator[MessageEtape]:
    """Laisse le LLM appeler les outils, puis complète ce qu'il a oublié."""
    outils = [OUTIL_DOCUMENTATION] if intention == "question" else OUTILS_CODE
    contenu = [f"Intention : {intention}", bloc("question", enquete.question)]
    if intention != "question":
        contenu.append(bloc("code", numeroter(enquete.code)))
    messages: list = [
        {"role": "system", "content": charger_prompt("2_choisir_outils")},
        {
            "role": "user",
            "content": _bloc_historique(enquete.historique) + "\n\n".join(contenu),
        },
    ]

    for _ in range(NB_MAX_APPELS):
        if enquete.nb_recherches >= NB_MAX_RECHERCHES:
            outils = [outil for outil in outils if outil is not OUTIL_DOCUMENTATION]
        if not outils:
            break
        permis = {outil["function"]["name"] for outil in outils}
        message = demander_outil(messages, outils)
        if message is None or not message.tool_calls:
            break
        # Un seul appel par tour : ce modèle ne gère pas les appels parallèles
        appel = message.tool_calls[0]
        nom = appel.function.name
        if nom in permis:
            yield MessageEtape(texte=ANNONCES[nom])
            resultat = enquete.appeler(nom, appel.function.arguments)
        else:
            resultat = f"Erreur : l'outil {nom} n'est pas proposé."
        messages += [
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": appel.id,
                        "type": "function",
                        "function": {"name": nom, "arguments": appel.function.arguments},
                    }
                ],
            },
            {
                "role": "tool",
                "tool_call_id": appel.id,
                "name": nom,
                "content": bloc("resultat", resultat),
            },
        ]

    # L'analyse, CodeBERT et les tests d'une correction sont obligatoires. La documentation
    # ne l'est pas : c'est le LLM qui décide de la consulter.
    if intention != "question" and enquete.analyse is None:
        yield MessageEtape(texte=ANNONCES["analyser_code"])
        enquete.analyser_code()
    if intention != "question" and not enquete.classement_demande:
        yield MessageEtape(texte=ANNONCES["classer_defauts"])
        enquete.classer_defauts()
    if intention == "corriger" and not enquete.tests_demandes:
        yield MessageEtape(texte=ANNONCES["generate_tests"])
        enquete.generate_tests()
    if enquete.tests is not None and enquete.resultats is None:
        yield MessageEtape(texte=ANNONCES["run_tests"])
        enquete.run_tests()


def _rediger(enquete: Enquete, intention: str) -> ReponseLLM:
    """Demande la réponse au LLM, à partir des faits réunis."""
    contenu = [bloc("question", enquete.question)]
    if intention != "question":
        contenu = [
            f"Intention : {intention}",
            *contenu,
            bloc("code", numeroter(enquete.code)),
            bloc("analyse", enquete.texte_analyse()),
            bloc("codebert", enquete.texte_classement()),
        ]
        if enquete.tests:
            contenu += [
                bloc("tests", enquete.tests),
                bloc("resultats", enquete.texte_resultats()),
            ]
    if enquete.nb_recherches:
        contenu.append(bloc("documentation", enquete.texte_documentation()))
    if enquete.pannes:
        contenu.append(bloc("pannes", "\n".join(enquete.pannes)))

    return demander_json(
        "3_repondre_question" if intention == "question" else "5_reponse_finale",
        _bloc_historique(enquete.historique) + "\n\n".join(contenu),
        ReponseLLM,
        modele=MODELE_PRINCIPAL,
        jetons_max=3000,
    )


def _tester_exemple(enquete: Enquete, code: str) -> ResultatTests | None:
    """Teste l'exemple du LLM. None : les tests n'ont pas pu être écrits."""
    try:
        tests = ecrire_tests(enquete.question, code, "Analyse non faite.")
    except ErreurLLM:
        return None
    return executer_tests(code, tests)


def _assembler(enquete: Enquete, reponse: ReponseLLM) -> MessageReponse:
    """Vérifie ce que dit le LLM. Les tests du code proposé manquent encore."""
    nb_lignes = len(enquete.code.splitlines())
    passages = [
        passage.model_copy(
            # Un numéro de ligne inexistant et les accents graves du Markdown,
            # que la voix lirait, sont retirés
            update={
                "dit": _sans_bilan_de_tests(passage.dit.replace("`", "")),
                "lignes": [n for n in passage.lignes if 1 <= n <= nb_lignes],
            }
        )
        for passage in reponse.passages
    ]
    code_affiche = bool(reponse.code or enquete.code)
    passages = [
        _accorder_geste(passage, code_affiche) for passage in passages if passage.dit
    ]
    if not passages:
        raise ErreurLLM("Le modèle a donné une réponse vide. Reposez votre question.")

    # Plusieurs extraits peuvent venir de la même page : une seule source suffit
    sources = {
        e.url: Source(titre=e.titre, url=e.url)
        for i, e in enumerate(enquete.extraits, start=1)
        if i in reponse.sources
    }
    return MessageReponse(
        passages=passages,
        code=reponse.code or None,
        sources=list(sources.values()),
        definitive=False,
        tests_avant=enquete.resultats,
    )


def _conclure(
    enquete: Enquete, reponse: MessageReponse, tests_apres: ResultatTests | None
) -> MessageReponse:
    """Ajoute les résultats réels des tests, et la phrase qui les annonce."""
    annonce = annoncer_tests(enquete.resultats, tests_apres, bool(reponse.code))
    return reponse.model_copy(
        update={
            "passages": reponse.passages + ([annonce] if annonce else []),
            "tests_apres": tests_apres,
            "definitive": True,
        }
    )


def _accorder_geste(passage: PassageParle, code_affiche: bool) -> PassageParle:
    """Corrige un geste ou une émotion qui contredirait la phrase, malgré le prompt."""
    geste, emotion = passage.geste, passage.emotion
    if geste == "montrer" and not passage.lignes and not code_affiche:
        geste = "expliquer"  # rien à montrer dans l'éditeur
    if geste == "rire" and passage.lignes:
        geste = "expliquer"  # on ne rit pas du code de l'étudiant
    if geste == "saluer" and not SALUT.search(passage.dit):
        geste = "expliquer"  # la main ne s'agite que pour un vrai salut
    if geste == "expliquer" and passage.dit.rstrip(" »\"").endswith("?"):
        geste = "reflechir"  # une question posée à l'étudiant l'invite à chercher
    if geste in ("feliciter", "rire") and emotion == "tristesse":
        emotion = "joie"
    return passage.model_copy(update={"geste": geste, "emotion": emotion})


def _sans_bilan_de_tests(texte: str) -> str:
    """Retire les phrases du LLM qui annoncent un bilan : seul pytest en donne un."""
    phrases = re.split(r"(?<=[.!?])\s+", texte.strip())
    return " ".join(
        phrase
        for phrase in phrases
        if not (
            re.search(r"\btests\b", phrase, re.IGNORECASE)
            and re.search(r"\b(pass|réuss|échou|valid)", phrase, re.IGNORECASE)
        )
    )


def _raconter(resultat: ResultatTests, sujet: str) -> str:
    """Décrit un résultat réel en une phrase."""
    if resultat.statut == "non_execute":
        return f"Je n'ai pas pu exécuter les tests sur {sujet}. {resultat.raison}"
    if resultat.statut == "delai_depasse":
        return f"J'ai arrêté les tests sur {sujet}, car ils duraient trop longtemps."
    if resultat.statut == "memoire_depassee":
        return f"J'ai arrêté les tests sur {sujet}, car ils utilisaient trop de mémoire."
    if resultat.statut in ("aucun_test", "interrompu"):
        return f"Les tests sur {sujet} n'ont pas donné de résultat."
    total = len(resultat.tests)
    reussis = sum(test.statut == "reussi" for test in resultat.tests)
    return f"Sur {sujet}, {reussis} test{'s' if reussis > 1 else ''} sur {total} " + (
        "réussissent." if reussis > 1 else "réussit."
    )


def annoncer_tests(
    avant: ResultatTests | None, apres: ResultatTests | None, code_propose: bool
) -> PassageParle | None:
    """Écrit la phrase sur les tests à partir de l'exécution réelle, sans le LLM."""
    phrases = []
    if avant:
        phrases.append(_raconter(avant, "ton code"))
    if apres:
        phrases.append(_raconter(apres, "le code que je propose"))
    elif code_propose:
        phrases.append("Attention, je n'ai pas testé le code que je propose.")
    if not phrases:
        return None
    succes = apres is not None and apres.statut == "reussi"
    return PassageParle(
        dit=" ".join(phrases),
        geste="feliciter" if succes else "expliquer",
        emotion="joie" if succes else "neutre",
        lignes=[],
    )


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit('Usage : python -m app.agent "Votre question" [mon_code.py]')
    if hasattr(sys.stdout, "reconfigure"):
        # Évite les accents illisibles dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")
    source = Path(sys.argv[2]).read_text(encoding="utf-8-sig") if sys.argv[2:] else ""
    for etape in repondre(MessageQuestion(type="question", question=sys.argv[1], code=source)):
        print(etape.model_dump_json(indent=2))
