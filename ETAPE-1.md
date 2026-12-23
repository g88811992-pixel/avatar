# Étape 1 : le socle (éditeur, serveur, WebSocket)

## 1. Concept et choix

Le navigateur envoie la question et le code au serveur par un WebSocket. Le serveur vérifie le format, puis répond. À cette étape il accuse seulement réception : il n'y a pas encore d'IA, d'analyse ni d'avatar.

| Choix | Raison |
|---|---|
| WebSocket dès le départ | La connexion reste ouverte dans les deux sens. Les étapes suivantes y feront passer le texte, l'audio et les gestes. |
| Vérification par Pydantic | Une demande vide, trop longue ou mal formée est refusée avec un message clair, avant d'atteindre le LLM. |
| Relais (proxy) de Vite | Le navigateur ne connaît qu'une adresse, `localhost:5173`. Aucun réglage CORS n'est nécessaire. |
| Monaco installé par npm | Sa version est fixée. Par défaut, le composant React le télécharge depuis un CDN. |
| Python 3.12 | FastAPI, PyTorch et pylint demandent Python 3.11 au minimum. |
| DOMPurify forcé en 3.5.2 | Monaco 0.58.0 installe une version qui a une faille connue. Avec ce réglage, `npm audit` n'en signale plus. |

## 2. Fichiers

Tous les fichiers sont complets dans ce dossier.

| Fichier | Rôle |
|---|---|
| `backend/app/main.py` | Serveur FastAPI, route de santé et WebSocket |
| `backend/app/messages.py` | Format et limites des messages |
| `backend/tests/test_etape1.py` | Tests de validation |
| `backend/requirements.txt`, `backend/pytest.ini` | Versions Python fixées, réglage de pytest |
| `frontend/src/App.tsx` | Page principale |
| `frontend/src/EditeurCode.tsx` | Éditeur Monaco |
| `frontend/src/useServeur.ts` | Connexion WebSocket et reconnexion |
| `frontend/src/messages.ts` | Format des messages côté React |
| `frontend/src/main.tsx`, `style.css`, `index.html` | Démarrage et mise en forme de la page |
| `frontend/package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts` | Versions et réglages |

## 3. Lancer sous Windows (PowerShell)

Il faut Python 3.12 et Node.js 22.12 ou plus récent. S'ils manquent :

```powershell
winget install Python.Python.3.12
winget install OpenJS.NodeJS.LTS
```

Rouvrez ensuite PowerShell et placez-vous dans le dossier du projet (l'archive décompressée ou le dépôt cloné).

**Fenêtre 1, le backend :**

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

**Fenêtre 2, le frontend** (depuis le dossier du projet) :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Ouvrez ensuite http://localhost:5173. `Ctrl+C` arrête chaque serveur.

## 4. Test de validation

**Test automatique**, dans une troisième fenêtre, depuis le dossier du projet :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `8 passed`.

**Test à la main**, dans la page :

1. « Connecté » s'affiche en haut à droite.
2. Écrivez `corrige ce code` et cliquez sur Envoyer. La page répond : « Le serveur a bien reçu « corrige ce code », avec 5 ligne(s) de code. »
3. Videz l'éditeur et posez une question. La réponse se termine par « sans code ».
4. Arrêtez le backend : « Serveur injoignable » s'affiche. Relancez-le : « Connecté » revient seul.

## 5. Ce qui a été vérifié

**Vérifié en l'exécutant (sous Linux, Python 3.12, Node 22) :**

- les 8 tests du backend passent ;
- la vérification TypeScript et la construction du frontend réussissent ;
- les quatre points du test à la main fonctionnent dans Chrome ;
- la page ne charge rien depuis Internet ;
- `npm audit` ne signale aucune faille.

**Vérifié sans l'exécuter :** les versions de `requirements.txt` ont toutes un paquet précompilé pour Windows. C'est aussi le cas des bibliothèques Python prévues pour la suite (PyTorch, ChromaDB, Faster-Whisper, Piper, Groq), qui s'installent ensemble sans conflit de versions.

**Non vérifié :** les commandes PowerShell elles-mêmes, car aucun test n'a été fait sur votre ordinateur.

En mode développement, la console du navigateur peut afficher « WebSocket is closed before the connection is established ». C'est sans conséquence : React ouvre la connexion deux fois exprès dans ce mode.

## 6. Plan complet

| Étape | Contenu | Ce qu'il vous faudra |
|---|---|---|
| 1 | Socle : éditeur, serveur, WebSocket | Python, Node.js |
| 2 | Analyse statique : ast, pylint, flake8 | |
| 3 | Exécution isolée : pytest dans Docker | Docker Desktop |
| 4 | RAG : documentation Python et ChromaDB | |
| 5 | LLM Groq, dossier `prompt/`, outils, JSON vérifié, lignes surlignées et code corrigé | Une clé API Groq |
| 6 | CodeBERT entraîné à classifier les défauts | Votre choix du jeu de données |
| 7 | Voix : synthèse vocale et microphone (Faster-Whisper) | Votre choix entre Piper et ElevenLabs |
| 8 | Avatar 3D et gestes Mixamo | Votre choix d'avatar, un compte Adobe gratuit |
| 9 | Lèvres (Rhubarb), émotions et horloge unique | |
| 10 | Mémoire de conversation et démonstration complète | |

## 7. Points techniques à connaître

**Modèle Groq.** Je prévois `openai/gpt-oss-120b`, un modèle de production qui sait appeler des outils. Les modèles Llama 3.x, souvent cités dans les tutoriels, sont arrêtés depuis le 16 août 2026 pour les comptes gratuits et développeurs. Groq ne permet pas d'imposer un format JSON et d'appeler des outils dans la même requête : le choix des outils et la réponse finale seront donc deux appels séparés, ce qui correspond à vos prompts distincts.
Sources : [modèles](https://console.groq.com/docs/models), [arrêts](https://console.groq.com/docs/deprecations), [outils](https://console.groq.com/docs/tool-use/overview), [JSON](https://console.groq.com/docs/structured-outputs)

**Rhubarb en français.** Son moteur par défaut ne reconnaît que l'anglais. Il faudra le mode `phonetic`, indépendant de la langue mais en général moins précis selon sa documentation. Je le testerai avec une vraie voix française à l'étape 9.
Source : [documentation de Rhubarb](https://github.com/DanielSWolf/rhubarb-lip-sync)

**Animations Mixamo.** Elles sont gratuites, mais il faut se connecter avec un compte Adobe. Je ne peux donc pas les télécharger à votre place, et leurs fichiers bruts ne doivent pas être redistribués. À l'étape 8, je vous donnerai la liste exacte à télécharger.
Sources : [FAQ Mixamo](https://helpx.adobe.com/en/creative-cloud/faq/mixamo-faq.html), [note de TalkingHead sur la redistribution](https://github.com/met4citizen/TalkingHead)

**Avatar.** Deux modèles libres ont été téléchargés et affichés avec Three.js :

| | Réaliste (`mpfb.glb`) | Style animé (`VRM1_Constraint_Twist_Sample.vrm`) |
|---|---|---|
| Origine | Projet TalkingHead | pixiv, auteur de three-vrm |
| Licence | CC0 | VRM 1.0, modification et redistribution permises |
| Format | GLB, à convertir en VRM | VRM 1.0, prêt |
| Bouche | 14 visèmes et 52 formes du visage | 5 voyelles |
| Émotions | À composer à partir des formes du visage | Prêtes : joie, colère, tristesse, détente, surprise |
| Squelette | Noms d'os de type Mixamo | Humanoïde VRM |
| Taille | 37 Mo | 11 Mo |
