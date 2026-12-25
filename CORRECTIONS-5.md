# Corrections 5 : une conversation continue, comme au téléphone

## 1. Ce que fait le bouton « Micro »

1. **Cliquez sur « Micro »** : l'appel commence. Le bouton devient « Raccrocher ».
2. **Posez votre question.** Après 0,8 seconde de silence, elle part toute seule.
3. **L'avatar répond**, puis l'écoute reprend toute seule. Posez la question suivante, sans cliquer.
4. **Cliquez sur « Raccrocher »** pour terminer. L'avatar se tait et une phrase commencée est oubliée.

La page indique toujours à qui de parler : « Je vous écoute, parlez… » ou « L'avatar vous répond… ». Vous pouvez aussi écrire une question pendant l'appel.

## 2. Pourquoi le micro n'écoutait plus après une réponse

Le bouton restait rouge, mais le micro pouvait rester sourd. J'ai trouvé deux causes.

- **Page cachée ou réduite.** Le programme apprenait la fin de la voix grâce à l'animation de l'avatar. Or le navigateur arrête l'animation d'une page cachée. La fin de la voix est maintenant lue sur l'horloge du son, qui continue.
- **Horloge du son figée.** Sur ma machine très chargée, Chrome a parfois figé cette horloge : l'avatar restait muet et l'appel attendait sans fin. La page le remarque maintenant en 0,7 seconde et relance le son.

L'écoute reprend aussi plus tôt : 0,2 seconde après la voix, au lieu de 0,8. Le début d'une question rapide n'est plus perdu.

## 3. Fichiers

| Fichier | Changement |
|---|---|
| `frontend/src/App.tsx` | Appeler, raccrocher, indiquer à qui de parler |
| `frontend/src/useAvatar.ts` | Fin de la voix lue sur l'horloge du son, relance si elle se fige |
| `frontend/src/useMicro.ts`, `useServeur.ts`, `messages.ts` | Micro ouvert pendant tout l'appel |
| `backend/app/main.py`, `messages.py` | Message « raccrocher » |
| `backend/tests/test_etape7.py` | Trois questions dans le même appel ; raccrocher en pleine phrase |

## 4. Mettre à jour et tester (PowerShell)

Rien de nouveau à installer après les corrections 4. Relancez le backend et le frontend, puis faites **Ctrl+F5** dans la page, dans Chrome ou Edge.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu pour cette version, avec Docker démarré et le modèle CodeBERT installé : `116 passed`.

## 5. Vérifié et non vérifié

**Vérifié en exécutant, sous Linux :** les 116 tests, puis six appels de trois questions dans Chromium, avec un micro simulé et des réponses écrites à l'avance. Trois de ces appels simulaient une page cachée. Les 18 questions ont été comprises et ont reçu leur réponse, sans aucun clic entre elles.

**Pas vérifié :** un vrai micro avec des haut-parleurs, et votre vrai Groq.

**À savoir.** Pendant que l'avatar réfléchit et parle, il ne vous écoute pas : on ne peut pas encore lui couper la parole à la voix. Le micro écoute tout ce qui se dit près de lui : raccrochez avant de parler à quelqu'un d'autre.
