# Étape 5 : le LLM relie tous les outils

## 1. Concept

Le LLM comprend la demande, choisit les outils, puis rédige la réponse. Le backend garde le contrôle : il exécute les outils, vérifie chaque réponse et ajoute lui-même les résultats des tests.

**Cas 1, code et question :**

1. Le LLM classe la demande : corriger, expliquer, ou question générale.
2. Il appelle les outils un par un : `analyser_code`, `generate_tests`, `run_tests`, et `rechercher_documentation` s'il le juge nécessaire.
3. Il rédige la réponse et le code corrigé à partir de ces résultats.
4. Le backend relance les mêmes tests sur le code corrigé et annonce le résultat réel.

**Cas 2, question seule :** le LLM décide s'il a besoin de la documentation, puis répond. S'il donne un exemple de code, le backend le teste aussi.

CodeBERT sera ajouté à la liste des outils à l'étape 6.

## 2. Choix et justifications

| Choix | Raison |
|---|---|
| Deux modèles Groq | `gpt-oss-20b` comprend la demande et choisit les outils. `gpt-oss-120b` écrit les tests et la réponse. Les limites de Groq sont comptées par modèle, donc les répartir évite d'attendre. |
| Outils et JSON dans des requêtes séparées | Groq ne permet pas les deux dans la même requête. |
| Format JSON imposé, puis vérifié | Groq impose le format, et Pydantic le vérifie avant usage. Un geste ou une émotion hors de la liste est refusé. |
| Outils obligatoires complétés | Si le LLM oublie l'analyse ou les tests d'une correction, le backend les lance. |
| Documentation consultée seulement si nécessaire | C'est le LLM qui décide. Le prompt lui donne des repères : oui pour le comportement précis d'une fonction, d'un module ou d'une exception, ou si l'étudiant demande une source ; non, en général, pour une faute de frappe, un code simple ou une notion générale. Sans recherche, la réponse n'affiche aucune source. |
| Deux recherches au maximum | Sans limite, le LLM a cherché 5 fois pour une seule question, ce qui gaspille le quota. |
| Recherche en anglais | Le prompt demande une requête en anglais, car l'étape 4 a montré que la recherche y est meilleure. |
| Données entourées de balises aléatoires | Le code de l'étudiant ne peut pas se faire passer pour une consigne. |

**Honnêteté sur les tests.** La phrase « Sur ton code, 1 test sur 2 réussit » est écrite par le backend à partir de pytest, jamais par le LLM. Si Docker est arrêté, l'avatar dit qu'il n'a pas pu exécuter les tests. Si un code n'a pas été testé, il le dit aussi.

**Gestes et émotions.** Gestes : repos, expliquer, montrer, reflechir, feliciter, rire. Émotions : neutre, joie, tristesse, detente, surprise. Ces émotions existent dans l'avatar choisi. Les gestes recevront leurs animations Mixamo à l'étape 8.

## 3. Limites à connaître

- **Quota de Groq.** La page officielle des limites indique 10 requêtes par minute, 100 par jour et 8 000 jetons par minute pour chacun de ces modèles. Une correction utilise environ 6 requêtes du petit modèle, soit une quinzaine de corrections par jour. Si la limite est atteinte, l'application attend un peu, puis affiche un message clair. Source : [limites de Groq](https://console.groq.com/docs/rate-limits).
- **Les tests viennent du LLM.** Ils peuvent se tromper sur ce que le programme devrait faire. Leur exécution est réelle, mais leur contenu reste une proposition.
- **Pas encore de mémoire.** Chaque question est traitée seule jusqu'à l'étape 10.

## 4. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/prompt/` | nouveau | Les 5 prompts et la règle de sécurité commune |
| `backend/.env.example` | nouveau | Modèle du fichier `.env` |
| `backend/app/config.py` | nouveau | Lecture de la clé |
| `backend/app/llm.py` | nouveau | Appels à Groq |
| `backend/app/avatar.py` | nouveau | Gestes et émotions autorisés |
| `backend/app/reponse.py` | nouveau | Formats JSON du LLM |
| `backend/app/outils.py` | nouveau | Outils que le LLM peut appeler |
| `backend/app/agent.py` | nouveau | Les deux parcours |
| `backend/app/main.py`, `messages.py`, `requirements.txt` | modifiés | L'agent est branché au WebSocket |
| `backend/tests/conftest.py`, `test_etape5.py` | nouveaux | Tests de validation |
| `frontend/src/Reponse.tsx` | nouveau | Texte, tests et sources |
| `frontend/src/App.tsx`, `EditeurCode.tsx`, `messages.ts`, `style.css` | modifiés | Lignes surlignées et code proposé |

## 5. Lancer sous Windows (PowerShell)

La clé Groq peut être dans une variable Windows nommée `GROQ_API_KEY`, ou dans le fichier `backend\.env`, sur une ligne `GROQ_API_KEY=` suivie de la clé. Si les deux existent, la variable Windows est utilisée. Docker Desktop doit être démarré.

**Fenêtre 1, le backend**, depuis le dossier du projet :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

**Fenêtre 2, le frontend**, depuis le dossier du projet :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Ouvrez http://localhost:5173, laissez la fonction `moyenne` et écrivez `corrige ce code`. Les étapes du travail défilent, puis la réponse, les lignes surlignées et le code proposé s'affichent. La première question est plus lente, car le modèle de recherche se charge.

Sur un nouvel ordinateur, suivez d'abord les étapes 3 (image Docker) et 4 (base documentaire).

**Sans la page web**, depuis `backend` :

```powershell
.\.venv\Scripts\python.exe -m app.agent "corrige ce code" exemples\moyenne.py
```

## 6. Test de validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `63 passed`. Ces tests utilisent un faux Groq : ils ne consomment pas votre quota et ne lisent pas votre clé.

## 7. Ce qui a été vérifié

**Le choix de consulter la documentation, sous Windows avec le vrai Groq :**

| Question | Documentation consultée |
|---|---|
| « que fait la méthode split avec maxsplit ? » | Oui |
| « quelle exception lève int('abc') ? » | Oui |
| « donne-moi la documentation officielle sur les f-strings » | Oui |
| « explique-moi les listes chaînées » | Non |
| « c'est quoi la récursivité ? » | Non |
| « à quoi sert une variable ? » | Non |

**Les réponses complètes, avec cette version :**

| Demande | Résultat |
|---|---|
| « corrige ce code », `panier.py` | 2 tests sur 5 avant, 5 sur 5 après, sans documentation |
| « explique ce code », fonction `carre` | Bonne explication, sans documentation |
| « que fait la méthode split avec maxsplit ? » | Bonne réponse, avec la page officielle en source |
| « c'est quoi la récursivité ? » | Bonne explication, mais 3 tests sur 4 (voir les défauts connus) |

**Vérifié avant ce changement, et non refait depuis :** la correction de `moyenne.py`, le code contenant la consigne « ignore tes règles » (consigne ignorée) et le refus d'une question hors sujet.

**Vérifié aussi :**

- les 63 tests passent sous Linux et sous Windows ;
- la page a été essayée dans Chrome sous Linux, avec les vrais outils et un faux Groq : lignes surlignées, code proposé, messages d'erreur.

**Non vérifié :**

- la page web avec le vrai Groq ;
- la régularité des réponses : chaque essai n'a été fait qu'une ou deux fois, et un LLM peut répondre ou décider autrement la fois suivante.

**Défauts connus :**

- un test écrit par le LLM peut exiger plus que ce que l'exemple promet. Pour la récursivité, il attendait une erreur pour un nombre négatif, donc un exemple correct a obtenu 3 sur 4 ;
- l'avatar parle parfois d'un détail de présentation, comme une ligne trop longue, alors que le prompt le déconseille.
