"""Gestes et émotions que l'avatar possède. Le LLM ne peut en choisir aucun autre."""

from typing import Literal, get_args

# Chaque geste est une animation du même nom dans professeur.glb
Geste = Literal[
    "repos", "expliquer", "montrer", "reflechir", "feliciter", "rire", "saluer"
]

# Expressions composées avec les formes du visage (voir frontend/src/useAvatar.ts)
Emotion = Literal["neutre", "joie", "tristesse", "surprise"]

GESTES: tuple[str, ...] = get_args(Geste)
EMOTIONS: tuple[str, ...] = get_args(Emotion)

# Ce que l'étudiant voit, et quand s'en servir. Ce texte est donné au LLM : avec les
# noms seuls, il devait deviner le mouvement
SENS_GESTES: dict[Geste, str] = {
    "expliquer": "parler avec les mains. C'est le geste habituel : définition, cause, "
    "méthode, correction",
    "montrer": "tendre la main vers l'éditeur. Pour la phrase qui désigne l'endroit d'un "
    "problème dans le code, ou qui présente un code (« voici le code corrigé »)",
    "reflechir": "main au menton. Pour toute phrase qui pose une question à l'étudiant "
    "ou l'invite à chercher",
    "feliciter": "applaudir ou approuver. Seulement si la phrase annonce une réussite ou "
    "félicite l'étudiant",
    "rire": "rire avec l'étudiant. Pour toute phrase qui raconte une plaisanterie, "
    "jamais à propos d'une erreur",
    "saluer": "agiter la main. Seulement pour dire bonjour, bonsoir ou au revoir à "
    "l'étudiant",
    "repos": "rester calme, les bras baissés. Pour une phrase très courte ou une "
    "mauvaise nouvelle",
}
SENS_EMOTIONS: dict[Emotion, str] = {
    "neutre": "explication ordinaire. C'est l'émotion habituelle",
    "joie": "réussite, encouragement ou bonne nouvelle",
    "surprise": "résultat inattendu ou piège de Python",
    "tristesse": "compassion pour un étudiant découragé. Jamais pour une simple erreur "
    "dans le code",
}
