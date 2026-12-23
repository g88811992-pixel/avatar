# Étape 2 : l'analyse statique (ast, pylint, flake8)

## 1. Concept et choix

L'analyse statique lit le code sans jamais l'exécuter. Trois outils se complètent :

| Outil | Rôle ici |
|---|---|
| `ast` | Vérifie la syntaxe et liste les fonctions avec leurs lignes. Si la syntaxe est invalide, l'analyse s'arrête là. |
| pylint | Cherche les erreurs probables et les mauvaises pratiques. |
| flake8 | Cherche les noms inconnus, les imports inutiles et les écarts de présentation (PEP 8). |

Leurs résultats sont réunis dans un seul format : outil, code du défaut, gravité, ligne, colonne et message. Le LLM recevra ce format à l'étape 5.

| Choix | Raison |
|---|---|
| Processus séparés, 30 secondes au maximum | Un outil bloqué n'arrête pas le serveur. |
| Outil en panne signalé dans `outils_en_echec` | L'avatar ne pourra pas prétendre que tout a été vérifié. |
| Commentaires de contrôle désactivés | `# pylint: disable=all` ou `# noqa` dans le code de l'étudiant ne cache aucun défaut. |
| Trois catégories de messages pylint retirées | Conventions de nommage et docstrings (trop de messages pour un débutant), petites classes, et bibliothèques absentes du serveur mais peut-être présentes chez l'étudiant. |
| Doublons conservés | pylint et flake8 signalent parfois le même défaut. Le LLM les regroupera dans son explication. |

**Limite à connaître :** ces outils ne trouvent pas toutes les erreurs. La fonction `moyenne` affichée au départ dans l'éditeur plante avec une liste vide, et l'analyse n'y signale rien. Ce sont les tests de l'étape 3 et le LLM de l'étape 5 qui pourront montrer ce défaut.

La page web ne change pas : l'analyse sera branchée au WebSocket à l'étape 5, quand le LLM appellera les outils.

## 2. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/analyse_statique.py` | nouveau | L'analyse complète |
| `backend/exemples/panier.py` | nouveau | Code avec des défauts volontaires |
| `backend/tests/test_etape2.py` | nouveau | Tests de validation |
| `backend/requirements.txt` | modifié | Ajout de pylint 4.2.1 et flake8 7.5.0 |

## 3. Lancer sous Windows (PowerShell)

Depuis le dossier du projet, après avoir récupéré la nouvelle version (`git pull`, ou la nouvelle archive) :

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.analyse_statique exemples\panier.py
```

La deuxième ligne est sans danger si `.venv` existe déjà.

Le résultat est en JSON. Il doit contenir 7 diagnostics, dont `undefined-variable` à la ligne 8 : `totl` est écrit à la place de `total`. Vous pouvez remplacer `exemples\panier.py` par un de vos fichiers.

## 4. Test de validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `24 passed` (8 tests de l'étape 1 et 16 de l'étape 2).

## 5. Ce qui a été vérifié

**Vérifié en l'exécutant (sous Linux, Python 3.12) :**

- les 24 tests passent, y compris ceux de l'étape 1 ;
- les défauts de `panier.py` sont trouvés aux bonnes lignes ;
- un code qui essaie de créer un fichier n'est pas exécuté ;
- cinq erreurs de syntaxe différentes sont signalées sans faire planter l'analyse ;
- les commentaires `pylint: disable`, `pylint: skip-file`, `noqa` et `coding` ne cachent rien ;
- un outil trop lent est bien signalé en échec.

**Non vérifié :** les commandes PowerShell, car aucun test n'a été fait sur votre ordinateur.
