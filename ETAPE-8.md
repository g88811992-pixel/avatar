# Étapes 8 et 9 : l'avatar, ses gestes, ses émotions et ses lèvres

> **Depuis, Claudia a été remplacée** par votre avatar Avaturn. Ce guide raconte la première version. Pour le personnage actuel, sa licence et la façon de le refaire, lisez CORRECTIONS-2.md.

## 1. Concept

Claudia devient le professeur. Quand une réponse arrive, elle la dit à voix haute, bouge les lèvres, fait un geste et prend une expression.

**Exemple.** Le LLM répond : « Regarde la ligne cinq », geste `montrer`, émotion `surprise`.

1. **Le LLM** choisit le geste et l'émotion dans la liste écrite dans son prompt.
2. **Le backend** refuse tout nom hors de cette liste. Piper crée ensuite la voix et donne l'instant de chaque son, donc de chaque forme de la bouche.
3. **La page** reçoit le son et les formes de la bouche. Au moment où le son démarre, Claudia tend la main vers le code et lève les sourcils.

**Le son est l'horloge.** Les lèvres, le geste et l'expression partent avec le son de chaque passage. Un retard ne peut donc pas s'accumuler d'un passage à l'autre.

## 2. Ce que Claudia sait faire

| Gestes | Émotions |
|---|---|
| repos, expliquer, montrer, reflechir, feliciter, rire | neutre, joie, tristesse, surprise |

La liste se trouve dans `backend/app/avatar.py`. Un test vérifie que le personnage possède exactement ces gestes.

## 3. Choix et justifications

| Choix | Raison |
|---|---|
| Gestes de Microsoft Rocketbox | De vrais mouvements enregistrés, sous licence MIT, adaptés à Claudia dans Blender (voir CORRECTIONS-1.md). |
| Formes du visage créées à partir des os | Le fichier d'origine n'avait aucune forme (Shape Key). TalkingHead en a besoin : 15 pour la parole et 52 pour les expressions. |
| Os renommés et réorientés sur une copie | TalkingHead attend des noms et des axes précis. |
| Textures réduites de 8K à 2K | Le fichier pèse 9 Mo, donc la page le charge vite. |
| TalkingHead 1.8.2 | Il gère la parole, les clignements, le regard et les expressions. Licence MIT. |
| Phonèmes de Piper | Ils donnent l'instant exact de chaque son français. |
| Rhubarb 1.14.0, mode `phonetic`, en secours | Il ne dépend pas de la langue, alors que son mode par défaut est réservé à l'anglais. Licence MIT. |
| Expressions réglées pour Claudia | TalkingHead n'a pas de « surprise », et sa tristesse donnait un air fâché. |
| Pas de three-vrm | Claudia n'est pas un personnage VRM. |

**Si quelque chose manque :** sans phonèmes ni Rhubarb, la voix est jouée sans mouvement des lèvres. Sans le personnage, la page l'indique et la voix continue.

## 4. Limites à connaître

- **La licence de Claudia.** Seul `claudia.glb` est sur GitHub, et le dépôt doit rester privé et réservé à vous seul. Avant de le rendre public, il faudrait retirer Claudia, y compris de l'historique. Pour que des étudiants l'utilisent, ou pour une mise en ligne, il faut [l'accord écrit de Renderpeople](https://renderpeople.com/?p=3072).
- **Les lèvres sont approchées.** Claudia a 15 formes de bouche. Quelques sons français se ressemblent donc à l'image.
- **Un geste dure de 4 à 15 secondes au plus.** Il s'arrête en douceur avec le passage. Si le passage est plus long, Claudia revient au repos.
- **Une petite pause** de 0,15 seconde sépare deux passages, en plus du silence à la fin de la voix.

## 5. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `frontend/public/avatar/claudia.glb` | nouveau, dépôt privé seulement | Le personnage |
| `blender/preparer_avatar.py` | nouveau | Lit le FBX et crée le GLB |
| `blender/visage.py`, `squelette.py`, `gestes.py`, `materiau.py`, `reperes.json` | nouveaux | Le visage, les os, les gestes et les textures |
| `backend/app/voix/levres.py` | nouveau | Les lèvres |
| `backend/app/voix/installer.py` | modifié | Télécharge aussi Rhubarb |
| `backend/app/avatar.py`, `main.py`, `messages.py` | modifiés | Liste des gestes, envoi des lèvres |
| `backend/tests/test_etape8.py` | nouveau | Tests de validation |
| `frontend/src/useAvatar.ts` | nouveau, remplace `useVoix.ts` | Charge Claudia et la fait jouer |
| `frontend/src/talkinghead.d.ts` | nouveau | Types de TalkingHead |
| `frontend/src/App.tsx`, `messages.ts`, `style.css`, `package.json` | modifiés | Claudia dans la page |

## 6. Lancer sous Windows (PowerShell)

Le personnage arrive avec le reste du projet : il n'y a rien à copier.

**Une seule fois**, depuis le dossier du projet (environ 640 Mo à télécharger, dont 550 pour la voix) :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.voix.installer
```

**L'application**, avec Docker Desktop démarré :

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Dans une seconde fenêtre, depuis le dossier du projet :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Ouvrez http://localhost:5173, attendez Claudia, puis demandez « corrige ce code ».

**Refaire le personnage** n'est utile que pour changer un geste. Il faut alors Python 3.13 :

```powershell
py -3.13 -m venv blender\.venv
blender\.venv\Scripts\python.exe -m pip install bpy==5.3.1
blender\.venv\Scripts\python.exe blender\preparer_avatar.py dossier_du_fbx dossier_des_gestes frontend\public\avatar\claudia.glb
```

`dossier_du_fbx` est le dossier décompressé de Renderpeople. Il contient `rp_claudia_rigged_002_zup_a.fbx` et le dossier `tex`. `dossier_des_gestes` contient les six fichiers Rocketbox cités dans CORRECTIONS-1.md.

## 7. Test de validation

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu, projet complet avec le modèle CodeBERT (voir ETAPE-6.md) : `100 passed`.

## 8. Ce qui a été vérifié à cette étape

Les mesures faites depuis se trouvent dans CORRECTIONS-1.md.

- Les 89 tests passent sous Linux, en plusieurs groupes, avec les vrais modèles de voix, Rhubarb, Docker et un faux Groq.
- La page dans Chrome sous Linux, avec des réponses écrites à l'avance : Claudia se charge, les cinq gestes et les quatre expressions s'affichent, ses lèvres bougent et les passages se suivent dans l'ordre.
- Une nouvelle question coupe la voix, et l'ancienne réponse ne reprend pas.
- Sans le fichier du personnage, la page l'indique et la voix continue.

**Non vérifié :**

- l'ensemble sous Windows, et la fluidité sur votre carte graphique ;
- la synchronisation à l'oreille : je vérifie les instants de départ, mais je n'entends pas le son ;
- les gestes et émotions choisis par le vrai Groq avec cette liste ;
- la création du personnage avec Blender sous Windows.
