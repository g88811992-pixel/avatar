# Image du bac à sable : Python, pytest et un petit lanceur, rien d'autre.
# L'empreinte sha256 fixe exactement l'image de base (Python 3.12.16).
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14

ENV PYTHONDONTWRITEBYTECODE=1

RUN pip install --no-cache-dir --disable-pip-version-check pytest==9.2.0

COPY lanceur.py /opt/lanceur.py

# Utilisateur sans aucun droit particulier
USER 10001:10001
WORKDIR /travail

CMD ["python", "-I", "/opt/lanceur.py"]
