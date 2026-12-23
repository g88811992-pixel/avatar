"""Réglages lus dans le fichier backend/.env, qui reste côté serveur."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DOSSIER_BACKEND = Path(__file__).parent.parent


class Reglages(BaseSettings):
    """La clé est un SecretStr : elle s'affiche « ********** » si on l'imprime."""

    model_config = SettingsConfigDict(
        env_file=DOSSIER_BACKEND / ".env",
        # utf-8-sig accepte aussi les fichiers enregistrés avec une marque BOM
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    groq_api_key: SecretStr = SecretStr("")
