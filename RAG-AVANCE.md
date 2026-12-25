# Une recherche documentaire plus précise (RAG avancé)

## 1. L'idée

Le RAG, c'est l'avatar qui ouvre la documentation de Python avant de répondre. Avant, il cherchait d'une seule façon : par le sens de la phrase. Il ratait parfois la bonne page. Quatre techniques l'aident maintenant.

Pensez à une bibliothèque :

| Technique | Dans la bibliothèque |
|---|---|
| Query Expansion | Poser la même question avec d'autres mots |
| Self-Query | Aller d'abord dans le bon rayon |
| Hybrid Search | Demander à deux bibliothécaires : l'un comprend le sens, l'autre repère les mots exacts |
| Reranking | Ouvrir les 10 meilleurs livres et garder les 5 plus utiles |

## 2. Chaque technique, avec un exemple mesuré

Le « rang » est la place de la première bonne page. Chaque technique est ici ajoutée seule à l'ancienne recherche.

### Query Expansion : plusieurs formulations

- **Rôle :** un étudiant et la documentation n'emploient pas toujours les mêmes mots.
- **Exemple :** « Quelle est la différence entre append et extend ? ». Le LLM cherche aussi « list.extend iterable list.append item ». La bonne page passe du rang 8 au rang 1.

### Self-Query : un filtre choisi par le LLM

- **Rôle :** le LLM déduit de la question la partie (`tutorial`, `library`, `faq`…) et le module (`json`, `random`…) où chercher.
- **Exemple :** « Quelle différence entre == et is ? ». Le LLM choisit la partie `reference`, celle des règles du langage. La bonne page passe du rang 5 au rang 1.
- **Sécurité :** la recherche sans filtre est toujours faite aussi. Si le LLM se trompe de module, la bonne page peut encore être trouvée.

### Hybrid Search : le sens et les mots

- **Rôle :** la recherche vectorielle compare le sens, mais peut rater un nom exact. La recherche lexicale (BM25) trouve les passages qui contiennent les mots, surtout les mots rares.
- **Exemple :** « Que veut dire TypeError: can only concatenate str ? ». La recherche lexicale repère le mot exact `TypeError`. La bonne page passe du rang 7 au rang 2.
- **Fusion :** chaque recherche donne un classement. Un passage bien placé dans plusieurs classements passe devant. Cette méthode s'appelle Reciprocal Rank Fusion.

### Reranking : une relecture

- **Rôle :** un petit modèle lit la question et chaque passage ensemble, puis leur donne une note. Il juge mieux, mais il est trop lent pour 14 000 passages : il n'en relit que 10.
- **Exemple :** « Comment ajouter un élément à une liste ? ». Avec les trois autres techniques, la bonne page est au rang 2. La relecture la met au rang 1.

## 3. Le parcours complet

1. Le LLM décide seul si la documentation est utile, comme avant. Rien ne l'y force.
2. S'il cherche, il écrit dans **le même appel** : la requête, deux variantes, la partie et le module. Il n'y a donc **aucun appel de plus à Groq**.
3. Chaque formulation est cherchée par le sens et par les mots, sans puis avec le filtre.
4. Les classements sont fusionnés et les 10 premiers passages sont relus.
5. Les 5 meilleurs sont donnés au LLM, au lieu de 8.

## 4. Résultats mesurés

60 questions d'étudiant, sur la vraie base (13 981 passages), avec 4 cœurs sous Linux. Le tableau compte les questions dont une bonne page figure parmi les premiers résultats.

| Technique | 1er résultat | 5 premiers | 8 premiers | Durée |
|---|---|---|---|---|
| **Avant : vecteurs seuls** | 39 | 53 | **56** | 20 ms |
| + Query Expansion seule | 45 | 56 | 60 | 29 ms |
| + Self-Query seule | 42 | 56 | 57 | 34 ms |
| + Hybrid Search seule | 41 | 54 | 57 | 23 ms |
| + Reranking seul | 44 | 55 | 56 | 178 ms |
| Les quatre sauf Reranking | 46 | 58 | 59 | 71 ms |
| **Les quatre ensemble** | **52** | **58** | 59 | 235 ms |

En gras : ce que l'avatar utilisait (8 passages) et ce qu'il utilise maintenant (5 passages).

- **Pertinence :** la bonne page arrive en premier 52 fois sur 60, au lieu de 39. Elle figure 58 fois parmi les 5 passages envoyés, contre 56 fois parmi les 8 d'avant.
- **Quota Groq :** les extraits envoyés au LLM sont plus courts d'environ 30 %. En échange, son appel d'outil et ses consignes sont un peu plus longs.
- **Temps :** environ 0,2 seconde de plus par recherche. Le reranking en est la cause principale.
- **Démarrage :** les modèles se chargent avec le serveur. La première recherche n'attend plus ce chargement, 3 secondes sur ma machine.

**À lire avec prudence.** J'ai écrit moi-même les 60 requêtes, leurs variantes et leurs filtres, à la place du LLM. J'ai aussi réglé le reranking avec la moitié de ces questions ; sur l'autre moitié, la bonne page est première 26 fois sur 30 au lieu de 21. Avec 60 questions, un écart d'une ou deux n'a pas de sens.

## 5. Outils choisis

| Outil | Rôle | Pourquoi |
|---|---|---|
| SQLite FTS5 | Recherche par mots | Déjà fourni avec Python : rien à installer. 2 ms par recherche |
| `cross-encoder/ms-marco-MiniLM-L4-v2` | Reranking | 75 Mo, gratuit (licence Apache 2.0), fonctionne sans carte graphique |

J'ai comparé quatre modèles de reranking, chacun relisant 20 passages :

| Modèle | Taille | Bonne page en premier | Durée |
|---|---|---|---|
| **MiniLM-L4 (choisi)** | 75 Mo | **50 sur 60** | **307 ms** |
| MiniLM-L6 | 88 Mo | 48 | 480 ms |
| MiniLM-L12 | 129 Mo | 49 | 886 ms |
| mMiniLMv2 multilingue | 470 Mo | 50 | 896 ms |

Relire 10 passages au lieu de 20 donne d'aussi bons résultats, en deux fois moins de temps.

## 6. Limites

- **Les requêtes doivent être en anglais**, car le modèle de reranking ne lit que cette langue. Le LLM traduit déjà la question. Avec la commande ci-dessous, écrivez donc en anglais : en français, la bonne page n'est trouvée que 29 fois sur 60.
- Deux questions restent mal servies : « Que fait le mot-clé with quand on ouvre un fichier ? » et « Comment inverser une chaîne de caractères ? ».

## 7. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/rag/lexical.py` | nouveau | Recherche par mots et filtres |
| `backend/app/rag/reclassement.py` | nouveau | Reranking |
| `backend/app/rag/recherche.py` | modifié | Réunit les quatre techniques |
| `backend/app/rag/construire.py`, `modele.py` | modifiés | Index des mots, plusieurs questions à la fois |
| `backend/app/rag/evaluer.py`, `questions.json` | nouveaux | Refont le tableau de mesures |
| `backend/app/outils.py`, `prompt/2_choisir_outils.md` | modifiés | Variantes, partie et module |
| `backend/app/main.py` | modifié | Prépare la documentation au démarrage |
| `backend/tests/test_rag_avance.py` | nouveau | Tests de validation |
| `backend/tests/test_etape4.py`, `test_etape5.py` | modifiés | Adaptés |

## 8. Mettre à jour et tester (PowerShell)

Aucune bibliothèque à installer, et la base n'est pas à reconstruire : elle est complétée toute seule en quelques secondes. La première recherche télécharge le modèle de reranking (75 Mo), une seule fois.

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.rag.recherche "how to round a number"
.\.venv\Scripts\python.exe -m pytest -q
```

Le premier résultat attendu est `round(number, ndigits=None)`. Pour les tests : `132 passed`, avec Docker démarré et le modèle CodeBERT installé.

Pour refaire le tableau de mesures sur votre PC (une à deux minutes) :

```powershell
.\.venv\Scripts\python.exe -m app.rag.evaluer
```

## 9. Vérifié et non vérifié

**Vérifié en exécutant, sous Linux :** les 132 tests, les mesures des deux tableaux, le démarrage du serveur, et la mise à jour d'une copie de la base du PC « Hp ».

**Pas vérifié :** Windows, et votre vrai Groq. Il reste à voir quelles variantes et quels filtres il choisit lui-même.
