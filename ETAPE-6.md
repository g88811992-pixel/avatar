# Étape 6 : CodeBERT devine le type d'erreur

## 1. Concept

CodeBERT est un modèle de Microsoft qui a « lu » des millions de fonctions. Nous l'avons entraîné à une seule tâche : **lire un programme, sans l'exécuter, et deviner l'erreur qu'il va provoquer**.

Exemple : dans `def somme(a, b): resultat = a + b; return resulat`, il répond `NameError` avec 99 % de confiance, à cause de la faute de frappe.

Il devient un outil de plus pour l'agent, `classer_defauts`. Son avis est un **indice**. La preuve reste l'exécution réelle des tests dans Docker.

**Les 10 réponses possibles :** aucune erreur, `AttributeError`, `IndexError`, `KeyError`, `NameError`, `RecursionError`, `TypeError`, `UnboundLocalError`, `ValueError`, `ZeroDivisionError`. Les erreurs de syntaxe sont déjà trouvées par `ast` à l'étape 2.

## 2. Choix et justifications

| Choix | Raison |
|---|---|
| Deux jeux de données mélangés | PyMETA contient de vrais programmes d'étudiants, CodeNet des programmes de concours. Un modèle entraîné sur un seul jeu échoue sur le style de l'autre. |
| Programmes CodeNet exécutés dans Docker | CodeNet dit qu'un programme a planté, mais pas avec quelle erreur. Il a donc fallu les exécuter. |
| Problèmes séparés entre entraînement et test | Le modèle est noté sur des exercices qu'il n'a jamais vus. |
| Commentaires retirés | Un commentaire ne peut pas influencer le modèle. |
| Avis transmis à partir de 80 % de confiance | En dessous, il se trompe trop souvent. |
| Consigne donnée au LLM | Si l'analyse, les tests ou la lecture du code ne confirment pas l'avis, il l'ignore. |

**Licence.** PyMETA est sous licence CC BY-NC 4.0 : pas d'usage commercial. Le modèle convient donc à un projet d'études. CodeNet est sous licence CDLA-Permissive-2.0.

## 3. Résultats mesurés

| Modèle | Exercices jamais vus de son propre jeu | 28 petits programmes d'étudiants |
|---|---|---|
| CodeNet seul, premier essai (version de Google) | 69 % | 9 justes |
| PyMETA seul | 55,5 % | 3 justes |
| **PyMETA et CodeNet mélangés (retenu)** | **70,7 %** | **12 justes** |

Les pourcentages ne se comparent pas directement, car chaque modèle est noté sur ses propres données. Les 28 petits programmes sont les mêmes pour tous, mais ils sont peu nombreux et n'ont pas été écrits par de vrais étudiants.

À partir de 80 % de confiance, sur les exercices de validation :

- quand il annonce une erreur, elle est la bonne dans 85 % des cas ;
- il alerte à tort sur 3 % des programmes sans erreur ;
- il ne trouve que 37 % des erreurs.

## 4. Limites à connaître

- **Il se trompe parfois avec assurance.** Sur `exemples\dernier.py`, il annonce `NameError` à 98 % alors que l'erreur est `IndexError`. C'est pour cela que son avis n'est jamais une preuve.
- **« Rien repéré » ne veut pas dire « code juste ».** L'avatar ne présente jamais ce résultat comme une garantie.
- **Il ne voit pas les résultats faux.** Un programme qui tourne mais calcule mal est repéré par les tests, pas par CodeBERT.
- **`RecursionError` n'est jamais bien reconnu** : le jeu n'en contient que 95 exemples.
- Seuls les 256 premiers jetons d'un programme sont lus.

## 5. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/codebert/__init__.py` | nouveau | Classes et dossiers |
| `backend/app/codebert/normalisation.py` | nouveau | Même mise en forme pour tous les programmes |
| `backend/app/codebert/classifieur.py` | nouveau | Donne le type d'erreur probable |
| `backend/app/codebert/installer.py` | nouveau | Vérifie et installe le modèle entraîné |
| `backend/app/codebert/preparer.py`, `codenet.py` | nouveaux | Préparent les données |
| `backend/app/codebert/entrainer.py` | nouveau | Entraîne et mesure le modèle |
| `backend/bac_a_sable/etiqueter.py` | nouveau | Trouve l'erreur réelle, dans le conteneur |
| `backend/requirements-entrainement.txt` | nouveau | Bibliothèque nécessaire seulement pour refaire les données |
| `backend/app/outils.py`, `agent.py` | modifiés | L'outil est proposé au LLM |
| `backend/prompt/2_choisir_outils.md`, `5_reponse_finale.md` | modifiés | Quand l'utiliser et comment lire son avis |
| `backend/exemples/age.py`, `dernier.py` | nouveaux | Deux programmes à essayer |
| `backend/tests/test_etape5.py`, `test_etape6.py` | modifié, nouveau | Tests de validation |

## 6. Lancer sous Windows (PowerShell)

Installez le modèle une seule fois. Le dépôt est privé, donc le téléchargement se fait dans le navigateur, connecté à votre compte GitHub :

1. Ouvrez [la page du modèle](https://github.com/g88811992-pixel/avatar/releases/tag/codebert-1) et téléchargez `codebert-erreurs-python.zip` (environ 230 Mo). Ne le décompressez pas.
2. Depuis le dossier du projet, lancez :

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.codebert.installer "$HOME\Downloads\codebert-erreurs-python.zip"
```

Essayez-le :

```powershell
.\.venv\Scripts\python.exe -m app.codebert.classifieur exemples\age.py
```

Puis lancez l'application comme à l'étape 5. Pendant une correction, l'étape « Je cherche le type d'erreur avec CodeBERT… » s'affiche. Si le modèle n'est pas installé, le reste fonctionne et l'avatar le signale.

**Refaire l'entraînement (facultatif, environ 3 h 30 ici, plus long sur un ordinateur portable)**, avec Docker démarré :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-entrainement.txt
.\.venv\Scripts\python.exe -m app.codebert.preparer
.\.venv\Scripts\python.exe -m app.codebert.entrainer
```

## 7. Test de validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `73 passed`. Sans le modèle installé : `71 passed, 2 skipped`.

## 8. Ce qui a été vérifié

- Les 73 tests passent sous Linux, avec le vrai modèle, Docker et un faux Groq.
- L'entraînement complet et les mesures ci-dessus.
- Le script `codenet.py` a été réécrit après la préparation des données. Relancé sur 3 500 programmes, il retrouve la même erreur pour 250 des 253 programmes communs. Refaire toutes les données donnera donc un jeu proche, mais pas identique.

**Non vérifié :**

- le modèle avec le vrai Groq ;
- l'ensemble sous Windows.
