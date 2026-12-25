# Corrections 3 : regard, choix des gestes et mouvements accordés à la voix

## 1. Le regard

**Cause.** TalkingHead calculait la direction des yeux sans tenir compte du buste ni de nos gestes. Dès que le corps tournait, les yeux visaient à côté de vous.

**Correction.** À chaque image, la page mesure l'angle entre le visage et la caméra. La tête corrige une partie de l'écart, les yeux corrigent le reste. Le professeur quitte la caméra des yeux seulement un court instant, pour regarder le code quand il le montre, ou pour réfléchir.

**Aussi corrigé.** Avant votre premier clic, le corps restait figé, car il suivait l'horloge du son que le navigateur bloque. Il bouge maintenant dès l'ouverture de la page.

| Mesure pendant la parole (Chromium, Linux) | Avant | Après |
|---|---|---|
| Écart médian entre le regard et la caméra | 18 degrés | 2,5 degrés |
| Temps passé à moins de 5 degrés de la caméra | 4 % | 84 % |

## 2. Les gestes choisis par le LLM

**Ce que j'ai vérifié.** J'ai posé 8 demandes à un vrai LLM, gpt-oss-20b, lancé dans mon environnement sans votre clé Groq (c'est la version ouverte de votre modèle rapide). J'ai comparé les anciennes et les nouvelles consignes.

- Avec les anciennes consignes, aucun geste n'était absurde, mais presque tout était `expliquer`, même quand le professeur posait une question à l'étudiant ou parlait d'un code juste.
- **Cause :** le LLM recevait seulement les noms des gestes (« montrer », « rire »…), sans explication.

**Correction, en deux étages :**
1. Le prompt décrit chaque geste et chaque émotion, et dit quand s'en servir.
2. Le backend corrige les contradictions : montrer alors qu'aucun code n'est affiché, rire en parlant d'une ligne de l'étudiant, féliciter avec tristesse. Une question posée à l'étudiant reçoit toujours le geste de réflexion.

**Exemples obtenus.** « Voici le code corrigé… » : `montrer`, joie. « Félicitations pour avoir réussi ton examen… » : `feliciter`, joie. Une blague : `rire`, joie. « Peux-tu me dire comment tu écrirais une boucle… ? » : `reflechir`.

`expliquer` reste le geste le plus fréquent. C'est voulu : c'est le bon geste pour une explication, et sa réserve de mouvements est maintenant bien plus grande.

## 3. Des gestes qui suivent la voix

Avant, « expliquer » rejouait toujours le même enregistrement de 15 secondes. Le professeur a maintenant une réserve de plus de deux minutes de gestes de personnes réelles (Microsoft Rocketbox, licence MIT). Pour chaque phrase, la page choisit l'extrait qui convient le mieux :

- les bras s'animent quand la voix est forte ;
- le geste commence près de la position actuelle des bras ;
- un extrait vu récemment est évité.

Cette technique s'appelle le *motion matching*. « Montrer » et « féliciter » ont aussi deux versions chacun. Si une phrase dure plus longtemps que son geste, le professeur continue d'expliquer avec les mains au lieu de se figer.

**Pourquoi pas une IA qui invente les gestes ?** Il existe des modèles de recherche, comme [EMAGE](https://arxiv.org/abs/2401.00374). Il faudrait un modèle de plus à faire tourner et à adapter à votre avatar, sur le même PC que le reste du projet. Le motion matching ne demande aucune installation et n'ajoute presque pas d'attente.

## 4. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `frontend/src/regard.ts` | nouveau | Dirige la tête et les yeux |
| `frontend/src/gestes.ts` | modifié | Accorde les gestes à la voix |
| `frontend/src/useAvatar.ts`, `talkinghead.d.ts` | modifiés | Utilisent les deux fichiers ci-dessus |
| `frontend/public/avatar/professeur.glb` | modifié | Réserve de gestes |
| `blender/gestes.py` | modifié | Plusieurs versions d'un geste |
| `backend/app/avatar.py`, `llm.py`, `agent.py` | modifiés | Sens des gestes, contradictions corrigées |
| `backend/prompt/3_repondre_question.md`, `5_reponse_finale.md` | modifiés | Consignes de choix |
| `backend/demonstration.py` | modifié | Affiche le geste et l'émotion de chaque phrase |
| `backend/tests/test_etape8.py` | modifié | 9 tests ajoutés |

## 5. Mettre à jour sous Windows (PowerShell)

Il n'y a rien de nouveau à installer après les corrections 2. Arrêtez l'application, mettez les fichiers en place, puis relancez le backend et le frontend comme d'habitude. Dans la page, appuyez sur **Ctrl+F5**.

## 6. Vérifier vous-même les gestes, avec le vrai Groq

Backend et Docker lancés, dans une autre fenêtre, depuis le dossier du projet :

```powershell
cd backend
.\.venv\Scripts\python.exe demonstration.py
```

À la fin, chaque phrase est précédée de son geste et de son émotion. Cette commande utilise votre quota Groq.

## 7. Test de validation

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu, avec Docker démarré et le modèle CodeBERT installé : `109 passed`.

## 8. Refaire le personnage (facultatif)

Même commande que dans CORRECTIONS-2.md. `dossier_des_gestes` doit contenir les fichiers cités dans `GESTES`, au début de `blender/gestes.py`, avec la fin `.max.fbx`.

## 9. Vérifié et non vérifié

**Vérifié en exécutant, sous Linux :**
- les 109 tests, avec Docker et CodeBERT, puis la construction de la page ;
- le regard, mesuré image par image sur cinq phrases, avec l'ancien et le nouveau code ;
- les lèvres : toujours synchronisées, environ 12 ms d'écart avec le son entendu ;
- la vidéo du professeur, dont j'ai regardé des images de chaque geste.

**Pas vérifié :** Windows, votre vrai Groq (le grand modèle 120b n'a pas été essayé), et le naturel des gestes en mouvement, qui se juge à l'œil. Un LLM ne répond pas deux fois pareil : un geste discutable reste possible.
