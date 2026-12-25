# Importer du code depuis une image

## 1. À quoi ça sert

Vous avez du code sur une feuille ou dans une capture d'écran. Au lieu de le recopier à la main, cliquez sur **Importer une image**, au-dessus de l'éditeur. Le code est lu puis placé dans l'éditeur. Vous pouvez ensuite demander « corrige ce code ».

- Formats : JPEG, PNG, WebP et les autres images que votre navigateur sait ouvrir.
- Le code importé remplace celui de l'éditeur. **Ctrl+Z** rend l'ancien.
- **Les erreurs de l'image sont gardées** : c'est le travail du tuteur de les expliquer ensuite.

**L'image est envoyée à Groq**, un service extérieur, comme vos questions et votre code. N'importez pas une photo où l'on voit des informations privées.

## 2. Comment ça marche

1. **La page prépare l'image** : elle redresse la photo d'un téléphone, la réduit à 2048 pixels au maximum et la convertit en JPEG.
2. **Groq la lit** avec `qwen/qwen3.8-27b`. Les deux modèles déjà utilisés par le tuteur ne lisent que du texte.
3. **Le modèle rend chaque ligne avec sa position**, par exemple : « `return total` commence ici ».
4. **Le programme calcule l'indentation** à partir de ces positions.

Pourquoi l'étape 4 ? Au premier essai, le modèle écrivait lui-même les espaces. Sur une feuille où `return` était placé par erreur dans la boucle, il le remettait au bon endroit : l'erreur de l'étudiant disparaissait. Une position mesurée évite cela.

## 3. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/app/image.py` | nouveau | Vérifie l'image et reconstruit le code |
| `backend/prompt/6_lire_image.md` | nouveau | Consigne donnée au modèle |
| `backend/tests/test_image.py` | nouveau | 20 tests |
| `backend/exemples/image_capture.png`, `image_manuscrite.jpg` | nouveau | Deux images pour essayer |
| `frontend/src/image.ts` | nouveau | Prépare et envoie l'image |
| `backend/app/llm.py`, `main.py`, `messages.py` | modifié | Appel à Groq et adresse `/api/image` |
| `frontend/src/App.tsx`, `EditeurCode.tsx`, `style.css` | modifié | Bouton et insertion dans l'éditeur |
| `backend/requirements.txt` | modifié | Ajoute Pillow 13.0.0, qui lit le format et la taille d'une image |

## 4. Mettre à jour et tester (PowerShell)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.image exemples\image_manuscrite.jpg
.\.venv\Scripts\python.exe -m pytest -q
```

La deuxième commande doit afficher un code où `return compteur` est aligné avec `if`, et où `=` remplace `==` : ce sont les deux erreurs de la feuille. Pour les tests : `152 passed`, avec Docker démarré et le modèle CodeBERT installé.

Relancez ensuite le backend et le frontend, puis faites **Ctrl+F5** dans la page.

## 5. Limites

- **Environ 75 images par jour** avec l'offre gratuite de Groq (200 000 jetons par jour pour ce modèle, environ 2 600 par image). Ce quota est séparé de celui des questions.
- **Une lettre peut être mal lue** sur une feuille : `depoter` au lieu de `deposer`, par exemple. Comparez toujours le code avec l'image.
- Chaque niveau devient 4 espaces, même si l'image en montre 2. Un décalage d'un seul espace n'est pas vu.
- Environ 90 lignes par image. Au-delà, la page demande de l'importer en deux fois.
- `qwen/qwen3.8-27b` serait encore en avant-première chez Groq (lu sur des sites tiers, pas vérifié sur le sien) : il peut être remplacé. Son nom est à un seul endroit, dans `backend/app/llm.py`.

## 6. Vérifié et non vérifié

**Vérifié en exécutant :**

- sur le PC « Hp » (Windows) : les 152 tests et la compilation TypeScript ;
- avec le vrai Groq : les positions de 8 images (3 captures et 5 feuilles, dont 4 avec des lignes mal placées). Le calcul retrouve l'indentation dans les 8 cas, à un espace près dans une capture ;
- sous Linux, dans Chromium et avec un faux Groq : le bouton, l'insertion dans l'éditeur, Ctrl+Z, une photo tournée, une image sans code et un faux fichier image.

**Pas vérifié :**

- la version finale de la consigne avec le vrai Groq : deux règles ont été ajoutées après les mesures, puis la limite du jour a été atteinte ;
- une vraie photo de votre écriture : les cinq feuilles d'essai sont fabriquées avec des polices manuscrites ;
- le bouton dans la page sous Windows.
