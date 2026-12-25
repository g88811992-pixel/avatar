"""Appels à l'API Groq.

Groq n'accepte pas les outils et le format JSON imposé dans la même requête :
il y a donc une fonction pour chaque usage.
"""

from functools import lru_cache
from pathlib import Path
from typing import TypeVar

import groq
from groq.types.chat import ChatCompletion, ChatCompletionMessage
from pydantic import BaseModel, ValidationError

from app.avatar import SENS_EMOTIONS, SENS_GESTES
from app.config import DOSSIER_BACKEND, Reglages

DOSSIER_PROMPTS = DOSSIER_BACKEND / "prompt"

# Les limites gratuites de Groq sont comptées par modèle. Le petit modèle fait
# les tâches simples, le grand garde son quota pour les tests et la réponse.
MODELE_RAPIDE = "openai/gpt-oss-20b"
MODELE_PRINCIPAL = "openai/gpt-oss-120b"

T = TypeVar("T", bound=BaseModel)


class ErreurLLM(Exception):
    """Erreur dont le message peut être affiché à l'étudiant."""


@lru_cache
def charger_prompt(nom: str) -> str:
    """Lit un prompt et place la règle de sécurité avant lui."""

    def lire(fichier: str) -> str:
        return Path(DOSSIER_PROMPTS, fichier).read_text(encoding="utf-8")

    def liste(sens: dict) -> str:
        return "\n".join(f"   - `{nom}` : {quand}." for nom, quand in sens.items())

    return (
        (lire("securite.md") + "\n" + lire(f"{nom}.md"))
        .replace("{{GESTES}}", liste(SENS_GESTES))
        .replace("{{EMOTIONS}}", liste(SENS_EMOTIONS))
    )


@lru_cache(maxsize=1)
def _client() -> groq.Groq:
    cle = Reglages().groq_api_key.get_secret_value().strip()
    if not cle:
        raise ErreurLLM("Clé Groq absente : ajoutez GROQ_API_KEY dans backend/.env.")
    # En cas de limite atteinte, la bibliothèque attend le délai donné par Groq
    return groq.Groq(api_key=cle, timeout=60, max_retries=3)


def _appeler(**options) -> ChatCompletion:
    """Appelle Groq et traduit les erreurs en messages compréhensibles."""
    try:
        return _client().chat.completions.create(
            reasoning_effort="low", temperature=0.2, **options
        )
    except groq.AuthenticationError as erreur:
        raise ErreurLLM("Groq refuse la clé : vérifiez GROQ_API_KEY.") from erreur
    except groq.RateLimitError as erreur:
        raise ErreurLLM(
            "La limite d'utilisation de Groq est atteinte. Réessayez plus tard."
        ) from erreur
    except groq.APIConnectionError as erreur:
        raise ErreurLLM("Groq est injoignable : vérifiez la connexion.") from erreur
    except groq.BadRequestError:
        raise  # réponse mal formée par le modèle : l'appelant peut réessayer
    except groq.APIStatusError as erreur:
        if erreur.status_code == 413:
            raise ErreurLLM("Ce code est trop long pour être analysé.") from erreur
        raise ErreurLLM(f"Groq a répondu par une erreur {erreur.status_code}.") from erreur


def demander_json(
    prompt: str, contenu: str, format_attendu: type[T], modele: str, jetons_max: int
) -> T:
    """Demande une réponse JSON et la vérifie. Un second essai est permis."""
    for _ in range(2):
        try:
            choix = _appeler(
                model=modele,
                messages=[
                    {"role": "system", "content": charger_prompt(prompt)},
                    {"role": "user", "content": contenu},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": format_attendu.__name__,
                        "strict": True,
                        "schema": format_attendu.model_json_schema(),
                    },
                },
                max_completion_tokens=jetons_max,
            ).choices[0]
            return format_attendu.model_validate_json(choix.message.content or "")
        except (groq.BadRequestError, ValidationError) as erreur:
            derniere_erreur = erreur
    raise ErreurLLM(
        "Le modèle n'a pas donné une réponse au bon format. Reposez votre question."
    ) from derniere_erreur


def demander_outil(messages: list, outils: list[dict]) -> ChatCompletionMessage | None:
    """Laisse le LLM choisir un outil. None : il n'a pas su former d'appel valide."""
    for _ in range(2):
        try:
            reponse = _appeler(
                model=MODELE_RAPIDE,
                messages=messages,
                tools=outils,
                tool_choice="auto",
                max_completion_tokens=800,
            )
            return reponse.choices[0].message
        except groq.BadRequestError:
            continue
    return None
