# Étape 4 : la recherche dans la documentation Python (RAG)

> La recherche décrite ici a été améliorée depuis : voir [RAG-AVANCE.md](RAG-AVANCE.md). Le découpage et le modèle d'embedding n'ont pas changé.

## 1. Concept

Un LLM peut se tromper ou inventer. Le RAG lui fournit donc de vrais extraits de la documentation officielle avant qu'il réponde. Cette étape construit la recherche d'extraits. Le LLM s'en servira à l'étape 5, en citant ses sources.

1. **Collecte :** l'archive officielle de la documentation de Python 3.12 est téléchargée depuis docs.python.org.
2. **Découpage :** les pages deviennent environ 14 000 passages.
3. **Embeddings :** un modèle transforme chaque passage en vecteur, une liste de 384 nombres qui représente son sens.
4. **Stockage :** les vecteurs, les textes et les liens sont enregistrés dans ChromaDB, sur votre disque.
5. **Recherche :** la question devient aussi un vecteur, et ChromaDB retourne les passages les plus proches.

## 2. Choix et justifications

### Découpage

Un passage correspond à **une définition** (`list.sort`, `len`, un terme du glossaire) ou à **une section**, et non à un nombre fixe de caractères.

- Chaque passage traite un seul sujet et garde un lien exact, par exemple `functions.html#len`.
- Son titre complet est ajouté avant le calcul du vecteur : « Built-in Types > Lists > class list > sort() ». Cela remplace le chevauchement habituel entre passages.
- La taille maximale est de 1200 caractères, car le modèle lit 512 jetons au plus. Sur les 3950 passages mesurés, 12 dépassent légèrement cette limite, et leur fin est ignorée dans le calcul du vecteur.
- Les parties gardées sont le tutoriel, la bibliothèque standard, la référence du langage, la FAQ, les guides et le glossaire. L'API C, les nouveautés et l'installation sont exclues.

### Modèle d'embedding

J'ai comparé trois modèles multilingues sur 24 questions d'étudiant en français. Le tableau compte les questions pour lesquelles une bonne page apparaît dans les résultats :

| Modèle | Taille | Dans les 5 premiers résultats | Temps de calcul |
|---|---|---|---|
| **multilingual-e5-small (choisi)** | environ 0,5 Go | **19 sur 24** | 231 s, 2 cœurs |
| paraphrase-multilingual-MiniLM-L12-v2 | environ 0,5 Go | 17 sur 24 | 82 s, 2 cœurs |
| multilingual-e5-base | environ 1,1 Go | 16 sur 24 | 640 s, 3 cœurs |

Cette comparaison porte sur 3950 passages. `multilingual-e5-small` obtient le meilleur résultat en français. MiniLM place plus souvent la bonne page en premier (13 fois contre 10), mais il la manque plus souvent. Avec 24 questions, les écarts restent indicatifs. Le modèle choisi est gratuit, sous licence MIT, et tourne sur votre ordinateur sans clé API.

### Nombre de passages : 8

Mesure sur la base complète, avec les mêmes 24 questions :

| Passages récupérés | Question en français | Même question en anglais |
|---|---|---|
| 3 | 14 | 18 |
| 5 | 15 | 20 |
| **8 (choisi)** | **18** | **22** |
| 10 | 19 | 23 |

Huit passages représentent environ 1400 jetons en moyenne, 2100 au maximum sur ces questions. En ajouter deux n'apporte qu'une bonne page de plus.

**Conséquence pour l'étape 5 :** la recherche est nettement meilleure en anglais. Le LLM pourra donc traduire la question avant de chercher, puis répondre en français.

### ChromaDB

La base tient dans un dossier, sans serveur à installer. Les distances sont mesurées par cosinus et l'envoi de statistiques d'usage est désactivé.

## 3. Limites à connaître

- **La recherche ne trouve pas toujours la bonne page.** Exemple connu : « Comment arrondir un nombre à deux décimales ? » ne ramène pas `round`, et « À quoi sert enumerate ? » ne ramène pas `enumerate`.
- **La similarité classe les passages, mais ne prouve pas leur pertinence.** Une question hors sujet obtient aussi 8 passages. À l'étape 5, le LLM devra dire quand ils ne répondent pas à la question.
- **La documentation ne couvre pas tout.** Les listes chaînées, par exemple, n'ont pas de page dédiée. Le LLM devra alors distinguer ses connaissances de ce qui vient de la documentation.

## 4. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/rag/__init__.py` | nouveau | Emplacement des données |
| `backend/app/rag/decoupage.py` | nouveau | Découpage des pages |
| `backend/app/rag/modele.py` | nouveau | Modèle d'embedding |
| `backend/app/rag/construire.py` | nouveau | Collecte et construction de la base |
| `backend/app/rag/recherche.py` | nouveau | Recherche de passages |
| `backend/tests/test_etape4.py` | nouveau | Tests de validation |
| `backend/requirements.txt` | modifié | Ajout des bibliothèques du RAG |
| `.gitignore` | modifié | Le dossier `backend/donnees/` n'est pas envoyé sur GitHub |

## 5. Lancer sous Windows (PowerShell)

Depuis le dossier du projet :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.rag.construire
.\.venv\Scripts\python.exe -m app.rag.recherche "sort list descending order"
```

La construction se fait une seule fois. Elle télécharge la documentation (52 Mo) et le modèle (environ 500 Mo), puis calcule les vecteurs : environ 7 minutes sur ma machine à 4 cœurs, peut-être davantage sur la vôtre. Ensuite, la recherche fonctionne sans Internet.

## 6. Test de validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `45 passed`. Si vous lisez `4 skipped`, la base n'est pas encore construite. Si vous lisez `11 skipped`, c'est Docker qui n'est pas démarré.

## 7. Ce qui a été vérifié

**Vérifié en l'exécutant (sous Linux, Python 3.12) :**

- les 45 tests passent, y compris ceux des étapes 1 à 3 ;
- la documentation officielle a été téléchargée, découpée et indexée en entier ;
- les mesures des deux tableaux viennent d'exécutions réelles ;
- le code reste correctement indenté dans les passages, et les liens mènent à la bonne définition sur les exemples testés ;
- une base absente est signalée par un message clair.

**Non vérifié :** l'installation et la construction de la base sous Windows. Les bibliothèques ont toutes un paquet précompilé pour Windows.
