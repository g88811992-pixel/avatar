# Étape 10 : la mémoire et la démonstration complète

## 1. Concept

**La mémoire.** Claudia se souvient des derniers échanges. Exemple : elle corrige votre code, puis vous demandez « Et pourquoi c'était un problème ? ». Sans mémoire, le LLM ne saurait pas de quel problème vous parlez.

Pour chaque question, le backend :

1. relit les trois derniers échanges de la conversation ;
2. les donne au LLM avec la nouvelle question ;
3. enregistre la nouvelle réponse.

**La démonstration.** Le programme `demonstration.py` pose une vraie question au serveur et affiche une preuve pour chaque point de votre scénario.

## 2. Pourquoi SQLite plutôt que PostgreSQL ?

| | SQLite (retenu) | PostgreSQL |
|---|---|---|
| Installation | Aucune : fourni avec Python | Un serveur à installer et à démarrer |
| Stockage | Un seul fichier | Un service avec un compte et un mot de passe |
| Point fort | Un ordinateur, peu d'écritures | Beaucoup d'utilisateurs qui écrivent en même temps |

Le projet tourne sur un seul ordinateur : SQLite suffit. PostgreSQL deviendrait utile pour une mise en ligne avec beaucoup d'étudiants.

## 3. Autres choix

| Choix | Raison |
|---|---|
| Trois échanges rappelés, textes raccourcis | Groq limite le nombre de mots par minute. |
| Le dernier code proposé est rappelé | On peut demander « pourquoi as-tu ajouté cette ligne ? ». |
| Une conversation par page ouverte | Recharger la page commence une nouvelle conversation. Une coupure du serveur ne la fait pas oublier. |
| Le code de l'éditeur n'est pas enregistré | La page l'envoie à chaque question. |
| L'historique est une donnée, pas une consigne | Le LLM n'obéit pas à un ordre glissé dans un ancien échange. |
| Si la mémoire est en panne, Claudia répond quand même | Elle oublie seulement les échanges précédents. |

**Vie privée.** Les questions et les réponses restent dans `backend\donnees\memoire.sqlite3`, sur votre ordinateur, jamais sur GitHub. Pour tout effacer, arrêtez le serveur et supprimez ce fichier.

## 4. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/memoire.py` | nouveau | Enregistre et relit les échanges |
| `backend/demonstration.py` | nouveau | Déroule la démonstration |
| `backend/app/agent.py`, `main.py`, `outils.py` | modifiés | Donnent la mémoire au LLM |
| `backend/prompt/` : `securite.md`, prompts 1, 2, 3 et 5 | modifiés | Disent comment utiliser l'historique |
| `backend/tests/test_etape10.py` | nouveau | Tests de validation |
| `backend/tests/conftest.py`, `test_etape5.py`, `test_etape7.py`, `test_etape8.py` | modifiés | Mémoire vide pour chaque test |
| `frontend/src/useServeur.ts` | modifié | Donne un numéro à la conversation |

## 5. Lancer sous Windows (PowerShell)

Démarrez Docker Desktop, puis, depuis le dossier du projet :

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Dans une seconde fenêtre, depuis le dossier du projet :

```powershell
cd frontend
npm.cmd run dev
```

**Démonstration avec preuves**, dans une troisième fenêtre :

```powershell
cd backend
.\.venv\Scripts\python.exe demonstration.py
```

**Démonstration avec Claudia**, dans http://localhost:5173 :

1. Collez dans l'éditeur le contenu de `backend\exemples\panier.py`.
2. Écrivez « Détecte et corrige les problèmes de ce code », puis cliquez sur « Envoyer ».
3. Regardez les lignes surlignées et le code corrigé, et écoutez Claudia.
4. Demandez ensuite « Et pourquoi c'était un problème ? ».

## 6. Test de validation

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `97 passed`. Sans le modèle CodeBERT : `95 passed, 2 skipped`.

## 7. Ce qui a été vérifié

**Sur votre PC Windows :**

- Les 97 tests passent. Après la dernière correction, seuls les 28 tests des étapes 5 et 10 ont été relancés, avec succès.
- La démonstration avec le vrai Groq, sur `panier.py`. La seconde exécution, en 91 secondes, réussit tous les points que le programme contrôle :

| Points | Résultat |
|---|---|
| 1 à 4 : demande, choix des outils, analyses | Réussi |
| 5 : documentation Python | Réussi : deux pages citées, dont « Default Argument Values » |
| 6 et 7 : tests écrits, puis exécutés dans Docker | Réussi : 2 tests sur 5 passent sur le code d'origine |
| 8 et 9 : explication et code corrigé | Réussi : 5 tests sur 5 passent sur le code corrigé |
| 10 à 13 : lignes, gestes, voix, lèvres | Réussi : 5 passages lus |
| 14 : Claudia dans la page | À regarder sur votre écran |

- La mémoire : à « Et pourquoi c'était un problème ? », Claudia a expliqué la liste par défaut partagée entre les appels.

À la première exécution, le point 5 avait échoué : aucune source n'était citée. Le prompt 5 demande maintenant plus clairement de citer les extraits. Les réponses du LLM varient : un autre essai peut donner un résultat différent.

**Non vérifié :** Claudia, sa voix et le micro sur votre écran et vos haut-parleurs.
