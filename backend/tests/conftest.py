"""Réglages communs : aucun test n'appelle le vrai Groq ni n'utilise la clé."""

import pytest

from app import agent, llm, memoire


@pytest.fixture(autouse=True)
def sans_groq(monkeypatch):
    """Remplace l'agent du serveur par un agent muet et interdit le client Groq."""

    def interdit():
        raise AssertionError("Un test a essayé d'appeler Groq.")

    monkeypatch.setattr(agent, "repondre", lambda demande, historique: iter(()))
    monkeypatch.setattr(llm, "_client", interdit)


@pytest.fixture(autouse=True)
def memoire_vide(monkeypatch, tmp_path):
    """Chaque test a sa propre mémoire : celle de l'étudiant n'est jamais touchée."""
    monkeypatch.setattr(memoire, "FICHIER", tmp_path / "memoire.sqlite3")
