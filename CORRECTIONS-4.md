# Corrections 4 : une conversation vocale plus rapide

## 1. Où passait le temps

Mesures sur le PC « Hp » (Core i7-1165G7, sans carte graphique dédiée, sur batterie), avant les corrections :

| Étape | Durée |
|---|---|
| Transcription d'une question de 1 à 3 secondes | 4 à 5 s |
| Tests du code proposé dans Docker, avant que l'avatar parle | environ 3 s |
| Voix du premier passage (deux phrases) | 1,1 s |
| Premier usage : chargement de Whisper et de la voix | 6 s de plus |

## 2. L'avatar parle plus vite

- **Il n'attend plus les tests.** Dès que la réponse du LLM est vérifiée, il commence à l'expliquer. Les tests du code proposé tournent pendant qu'il parle, et il annonce leur vrai résultat à la fin. Il ne dit jamais qu'un test a réussi avant que pytest l'ait montré.
- **La voix arrive phrase par phrase.** La première phrase est jouée pendant que les suivantes se préparent. Le geste continue d'une phrase à l'autre.
- **Les modèles se chargent au démarrage du serveur**, en arrière-plan. Attendez la ligne « La voix et le micro sont prêts. » dans la fenêtre du backend.

## 3. Le micro en temps réel

> **Mise à jour.** Le bouton « Couper le micro » est devenu « Raccrocher » : voir CORRECTIONS-5.md.

1. Cliquez une fois sur « Micro ». Il reste ouvert.
2. Parlez. Quand vous vous taisez 0,8 seconde, la question part toute seule, avec votre code.
3. Pendant que l'avatar réfléchit et parle, le micro n'écoute pas, sinon il entendrait l'avatar. Il écoute de nouveau après la réponse.
4. Cliquez sur « Couper le micro » pour arrêter. Si une pièce bruyante empêche de détecter le silence, ce clic envoie aussi la question.

Pour interrompre l'avatar, écrivez une question, ou coupez puis rouvrez le micro une fois sa réponse complète.

La page affiche « Vous avez dit : … », pour voir si un mot a été mal compris.

**Outil utilisé : Silero VAD.** Ce petit modèle dit, toutes les 32 millisecondes, si quelqu'un parle. Un simple seuil de volume confondrait un ventilateur avec une voix. Il est déjà fourni avec Faster-Whisper : **rien à installer**.

## 4. Une transcription plus rapide

- **Moins de calcul inutile.** Whisper complétait chaque question avec du silence jusqu'à 30 secondes, puis calculait sur ces 30 secondes. Il calcule maintenant sur 10 secondes, ou plus si la question est plus longue.
- **Un départ anticipé.** La transcription commence après 0,3 seconde de silence. Si vous reprenez la parole, elle est jetée. Sinon, elle est déjà avancée quand la fin est confirmée.
- **De meilleurs exemples donnés à Whisper**, comme « Corrige ce code » ou « le mot-clé yield ».

| Sur 36 questions lues par quatre voix de synthèse (4 cœurs, Linux) | Avant | Après |
|---|---|---|
| Durée médiane | 1,2 s | 0,4 s |
| Mots ratés, sur 384 | 35 | 32 |

Attention : j'ai choisi ces exemples d'après les mots ratés dans ces mêmes essais. Avec de vraies voix, le gain d'exactitude peut être plus faible.

## 5. La zone de réponse

Le texte prononcé ne s'affiche plus. Restent à l'écran : le code proposé, les tests et les sources. Si la voix tombe en panne, la réponse s'affiche par écrit, pour ne pas la perdre.

## 6. Le regard, encore

En remesurant, j'ai trouvé un défaut resté dans les corrections 3 : TalkingHead baissait les yeux au hasard, jusqu'à 12 degrés. L'écart changeait d'un essai à l'autre, de 2 à 7 degrés. C'est corrigé : moins de 1 degré, sur trois essais.

## 7. Fichiers

| Fichier | État |
|---|---|
| `backend/app/voix/ecouter.py`, `parler.py` | modifiés |
| `backend/app/main.py`, `messages.py`, `agent.py` | modifiés |
| `backend/demonstration.py` | modifié |
| `backend/tests/test_etape1.py`, `test_etape5.py`, `test_etape7.py` | modifiés |
| `frontend/public/micro.js` | nouveau |
| `frontend/src/useMicro.ts`, `useServeur.ts`, `useAvatar.ts`, `App.tsx`, `Reponse.tsx`, `messages.ts`, `gestes.ts`, `regard.ts`, `style.css` | modifiés |
| `ETAPE-7.md` | modifié |

## 8. Mettre à jour et tester (PowerShell)

Il n'y a rien de nouveau à installer après les corrections 3. Mettez les fichiers en place, relancez le backend et le frontend, puis faites **Ctrl+F5** dans la page. Utilisez Chrome ou Edge.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu, avec Docker démarré et le modèle CodeBERT installé : `115 passed`.

## 9. Vérifié et non vérifié

**Vérifié en exécutant, sous Linux :** les 115 tests, puis une conversation complète dans Chromium, avec un micro simulé et une réponse écrite à l'avance. La question est partie seule, la voix a été lancée 0,4 seconde après la réponse, et le micro a écouté de nouveau à la fin.

**Pas vérifié :** un vrai micro, une vraie voix, une pièce bruyante, Firefox et votre vrai Groq.

**Ce qui reste long :** le travail du LLM avant sa réponse. Il lit la demande, choisit les outils, écrit les tests, puis rédige. Ces corrections ne raccourcissent pas cette partie.
