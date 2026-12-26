# Bonjour, au revoir et questions du quotidien

## 1. Ce qui change

Avant, l'avatar répondait à « bonjour » : « Je suis un tuteur Python, je ne peux pas t'aider sur ce sujet. » Il répond maintenant comme une personne.

**À l'ouverture de la page**, il accueille l'étudiant en agitant la main : « Bonjour ! Je suis votre tuteur Python. Comment puis-je vous aider ? » La phrase est dite une fois par page ouverte, et de nouveau si vous rechargez la page.

**Le son au premier accès.** Chrome et Edge bloquent le son d'une page tant que l'utilisateur n'y a pas cliqué ou tapé une touche. Aucun site ne peut passer outre. Dans ce cas, la phrase s'affiche tout de suite sous l'avatar, avec « Cliquez dans la page pour m'entendre ». L'avatar la dit au premier clic, même sur « Micro » : il finit alors sa phrase, puis vous écoute. Si l'étudiant envoie une question avant, l'avatar passe directement à la réponse.

| Vous dites ou écrivez | L'avatar |
|---|---|
| « Bonjour », « salut, ça va ? » | rend le salut et agite la main |
| « Au revoir », « bonne nuit » | dit au revoir selon l'heure et agite la main |
| « Quel jour sommes-nous ? », « quelle heure est-il ? » | lit la date et l'heure du PC |
| « Qui es-tu ? », « merci », « je suis fatiguée », « raconte une blague » | répond en une ou deux phrases |
| « Quel temps fait-il ? » | dit qu'il ne peut pas le savoir, sans inventer |
| « Bonjour, corrige ce code » | corrige le code, avec un court bonjour avant |
| « Quelle est la capitale de la France ? » | rappelle gentiment qu'il est là pour accompagner l'apprentissage de Python |

## 2. Comment ça marche

1. **Comprendre.** Le LLM classait déjà chaque demande : `corriger`, `expliquer` ou `question`. Il a un quatrième choix : `conversation`.
2. **Répondre.** Un nouveau prompt, `7_converser.md`, donne les règles : des phrases courtes, « bonsoir » à partir de 18 heures, rien d'inventé. Il sert aussi aux questions hors sujet : l'avatar ne donne pas la réponse et ramène vers Python. L'agent n'utilise ni l'analyse, ni la documentation, ni les tests : deux appels à Groq suffisent, avec le petit modèle.
3. **Saluer.** L'avatar a un septième geste, `saluer`. Il vient de Microsoft Rocketbox (licence MIT), comme les autres. L'acteur saluait de loin, le bras au-dessus de la tête, et la main sortait de l'image : j'ai baissé le coude et ajouté le balancement de la main. Le backend refuse ce geste si la phrase n'est pas un salut.

## 3. Fichiers

| Fichier | Changement |
|---|---|
| `backend/prompt/7_converser.md` | nouveau : règles de la conversation |
| `backend/prompt/1_comprendre_demande.md` | choix `conversation` |
| `backend/prompt/3_repondre_question.md`, `5_reponse_finale.md` | bonjour avant une réponse sur Python |
| `backend/app/agent.py`, `avatar.py`, `reponse.py` | parcours court, date et heure, geste `saluer`, phrase d'accueil |
| `backend/app/main.py`, `messages.py` | message « accueil », envoyé par la page quand elle s'ouvre |
| `frontend/src/App.tsx`, `useAvatar.ts`, `useServeur.ts` | accueil à l'ouverture, attente du premier clic si le son est bloqué |
| `backend/tests/test_conversation.py`, `test_etape8.py` | tests |
| `frontend/public/avatar/professeur.glb` | geste `saluer` ajouté |
| `frontend/src/gestes.ts`, `messages.ts` | le salut va jusqu'au bout, même si « bonjour » est très court |
| `blender/gestes.py` | fabrication du geste (fichier Rocketbox `m_wave_01.max.fbx`) |

## 4. Mettre à jour et tester (PowerShell)

Rien de nouveau à installer. Dans le dossier du projet :

```powershell
git pull
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests\test_conversation.py tests\test_etape8.py
```

Relancez ensuite le backend et le frontend, puis faites **Ctrl+F5** dans la page. Dites ou écrivez « Bonjour, ça va ? », puis « Au revoir ».

Résultat attendu : `30 passed`.

## 5. Vérifié et non vérifié

**Vérifié en exécutant, sous Linux :**
- les tests du projet, sauf ceux qui demandent Docker, le modèle CodeBERT ou la base documentaire, absents de ma machine ;
- la compréhension et les réponses, avec le petit modèle de Groq (gpt-oss-20b) lancé sur ma machine : salutations, « merci », critiques, plaisanteries et demandes hors sujet ;
- l'accueil dans Chromium, avec la vraie voix : son autorisé, puis son bloqué avec un clic dans la page, un clic sur « Micro » ou une question comme premier geste.

**Pas vérifié :** Windows, votre vrai Groq, un vrai micro. Le court bonjour avant une réponse sur Python n'a pas été essayé avec un LLM.

**À savoir.** Un LLM ne répond pas deux fois pareil, et ses plaisanteries ne sont pas toujours drôles.
