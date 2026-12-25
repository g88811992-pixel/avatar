# Étape 7 : la voix

> **Mise à jour.** Le micro fonctionne maintenant en direct et la question part toute seule : voir CORRECTIONS-4.md. Ce guide décrit la première version.

## 1. Concept

L'avatar reçoit des oreilles et une bouche. Les deux fonctionnent sur votre ordinateur, sans clé et sans Internet une fois les modèles téléchargés.

**Les oreilles (Faster-Whisper).** L'étudiant clique sur « Micro », parle, puis clique sur « Arrêter ». Le son part au backend, qui le transforme en texte. Exemple : on dit « Corrige ce code », et ces mots apparaissent dans le champ de question.

**La bouche (Piper).** Quand la réponse est prête, le backend lit chaque passage à voix haute et l'envoie aussitôt. La lecture commence donc sans attendre la fin.

## 2. Choix et justifications

| Choix | Raison |
|---|---|
| Piper, voix Siwis | Votre choix après comparaison : gratuit, sans limite et sans Internet. |
| Whisper « small » | Dans mes essais, il rate 35 mots sur 384, contre 60 pour « base », plus léger. Il comprend « Corrige ce code », que « base » entend « Courage seconde ». |
| Texte montré avant l'envoi | Une transcription peut contenir une erreur. L'étudiant la corrige, puis clique sur « Envoyer ». |
| Vocabulaire Python donné à Whisper | Des mots comme « tuple » ou « IndexError » sont mieux reconnus. |
| Silences ignorés | Sans cela, Whisper peut inventer des phrases. |
| Texte préparé pour la voix | `ZeroDivisionError` est lu « Zero Division Error » et `==` est lu « égal à ». L'écran garde le texte d'origine. |
| Tout passe par le WebSocket | C'est la même connexion pour le texte, le micro et la voix. |
| Son au format WAV | Rhubarb en a besoin pour les lèvres. |
| L'avatar se tait quand on parle | Une nouvelle question ou un clic sur « Micro » coupe la voix. |

**Limites d'un enregistrement :** 60 secondes et 1 Mo. Le son n'est jamais écrit sur le disque.

**Licences.** Le moteur Piper est sous GPL-3.0. La voix Siwis est sous CC BY 4.0 : citez [son auteur](https://datashare.is.ed.ac.uk/handle/10283/2353) dans votre rapport. Elle a été entraînée à partir d'une voix anglaise, Hi-Fi TTS, elle aussi sous CC BY 4.0.

## 3. Limites à connaître

- **Les mots anglais sont parfois mal compris.** « Le mot-clé yield » n'a été reconnu correctement par aucune des quatre voix d'essai.
- **Mes mesures utilisent des voix de synthèse**, pas de vrais étudiants. Un accent ou un bruit de fond peut changer le résultat.
- **La voix lit mal le code compliqué**, par exemple `f"{nom}"`.
- **Les lèvres** arrivent avec l'avatar : voir ETAPE-8.md.

## 4. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/voix/ecouter.py` | nouveau | Les oreilles |
| `backend/app/voix/parler.py` | nouveau | La bouche |
| `backend/app/voix/installer.py` | nouveau | Télécharge les deux modèles |
| `backend/app/main.py`, `messages.py` | modifiés | Le son passe par le WebSocket |
| `backend/requirements.txt` | modifié | Trois bibliothèques ajoutées |
| `backend/tests/test_etape7.py` | nouveau | Tests de validation |
| `frontend/src/useMicro.ts` | nouveau | Enregistre le micro |
| `frontend/src/useVoix.ts` | remplacé à l'étape 8 par `useAvatar.ts` | Joue les passages dans l'ordre |
| `frontend/src/App.tsx`, `messages.ts`, `useServeur.ts`, `style.css` | modifiés | Bouton « Micro » et lecture |

## 5. Lancer sous Windows (PowerShell)

**Une seule fois**, depuis le dossier du projet (environ 550 Mo à télécharger) :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.voix.installer
```

Essayez la voix seule :

```powershell
.\.venv\Scripts\python.exe -m app.voix.parler "Bonjour, je suis ton tuteur Python." bonjour.wav
start bonjour.wav
.\.venv\Scripts\python.exe -m app.voix.ecouter bonjour.wav
```

**L'application**, comme à l'étape 5, avec Docker Desktop démarré :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Dans une seconde fenêtre, depuis le dossier du projet :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Ouvrez http://localhost:5173, cliquez sur « Micro » et autorisez le micro. Dites « corrige ce code », cliquez sur « Arrêter », relisez le texte, puis cliquez sur « Envoyer ».

## 6. Test de validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `83 passed`.

## 7. Ce qui a été vérifié

- Les 83 tests passent sous Linux, avec les vrais modèles de voix, Docker et un faux Groq.
- La page dans Chrome sous Linux, avec un micro simulé qui joue une voix de synthèse et des réponses écrites à l'avance : la transcription est exacte, les trois passages se suivent sans trou, une nouvelle question ou le micro coupe la voix, et un micro refusé affiche un message clair.

**Non vérifié :**

- un vrai micro et une vraie personne ;
- le son sorti des haut-parleurs ;
- l'ensemble sous Windows, et la vitesse de Whisper sur votre ordinateur (ici, environ 1,7 seconde par phrase) ;
- la voix avec une réponse du vrai Groq.
