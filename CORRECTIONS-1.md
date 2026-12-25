# Corrections 1 : lèvres et gestes de Claudia

## 1. Ce qui n'allait pas

| Problème | Cause trouvée |
|---|---|
| La bouche bouge avant le son | TalkingHead commence chaque forme de bouche en avance. Il ignore aussi le retard du casque ou des haut-parleurs. |
| La bouche ne suit pas bien les mots | Rhubarb devine les sons en écoutant. Il ne voyait que 5 des 14 fermetures de bouche (« p », « b », « m ») de quatre phrases d'essai. |
| Les bras sautent | TalkingHead coupe net un geste quand le suivant commence. |
| Mouvements étranges entre les gestes | TalkingHead choisissait au hasard une main sur la hanche ou un demi-tour. |
| Gestes mécaniques | Je les avais faits à la main, avec quelques poses seulement. |

## 2. Ce qui change

**Une seule horloge : le son que l'étudiant entend.** À chaque image, la page demande au navigateur où en est le son, retard des haut-parleurs compris. Elle place ensuite la bouche, le geste et l'expression à cet instant.

**Exemple.** Pour « Bravo », Piper annonce par exemple : « b » de 0,10 à 0,17 seconde. La page ferme donc la bouche à cet instant précis.

| Outil | Pourquoi | Utilité |
|---|---|---|
| Phonèmes de Piper (paquet `onnx` 1.24.0) | Piper connaît l'instant de chaque son, puisqu'il le prononce. | Lèvres exactes. Rhubarb reste en secours. |
| Microsoft Rocketbox (licence MIT) | Mouvements enregistrés sur de vraies personnes. | Gestes naturels, adaptés aux bras de Claudia. |

Les gestes s'enchaînent maintenant par un fondu de 0,6 seconde. Claudia garde une posture droite et regarde plus souvent l'étudiant.

## 3. Mesures, avant et après

| Mesure (Chromium, Linux) | Avant | Après |
|---|---|---|
| Écart bouche et son entendu, selon les passages | de 157 ms en avance à 138 ms en retard | de 17 à 2 ms en avance, ce qui ne se voit pas |
| Plus grand saut d'un bras ou d'une main en une image | 92 degrés | 17 degrés, pendant les applaudissements |
| Plus grand saut d'une jambe | 27 degrés | 0 degré |

## 4. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `frontend/src/gestes.ts` | nouveau | Enchaîne les gestes en douceur |
| `frontend/src/useAvatar.ts`, `talkinghead.d.ts` | modifiés | Horloge du son, lèvres, posture |
| `frontend/public/avatar/claudia.glb` | modifié | Les six nouveaux gestes |
| `backend/app/voix/levres.py`, `parler.py` | modifiés | Phonèmes de Piper, puis formes de la bouche |
| `backend/app/main.py`, `messages.py`, `requirements.txt` | modifiés | Envoi des lèvres, ajout de `onnx` |
| `backend/tests/test_etape7.py`, `test_etape8.py`, `test_etape10.py` | modifiés | Tests adaptés, trois ajoutés |
| `blender/gestes.py`, `preparer_avatar.py` | modifiés | Adaptent les mouvements à Claudia |
| `blender/LICENCE-ROCKETBOX.md` | nouveau | Licence des mouvements |
| `ETAPE-8.md` | modifié | Guide de l'avatar à jour |

## 5. Mettre à jour sous Windows (PowerShell)

Arrêtez l'application (Ctrl+C dans les deux fenêtres). Mettez les nouveaux fichiers en place, puis, depuis le dossier du projet :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Dans une seconde fenêtre, depuis le dossier du projet :

```powershell
cd frontend
npm.cmd run dev
```

Ouvrez http://localhost:5173 et appuyez sur **Ctrl+F5**, pour que le navigateur recharge Claudia.

## 6. Test de validation

Docker Desktop démarré :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu, avec le modèle CodeBERT installé : `100 passed`.

**À regarder dans la page :** la bouche se ferme sur « p », « b » et « m », et les bras passent d'un geste à l'autre sans saut.

## 7. Vérifié et non vérifié

**Vérifié sous Linux :** les 100 tests, la page compilée, les cinq gestes parlés mesurés image par image, et une nouvelle question posée pendant que Claudia parle (elle se tait et enchaîne sans saut).

**Non vérifié :** Windows, l'écoute réelle, un casque Bluetooth et le vrai Groq. Certains casques Bluetooth annoncent mal leur retard au navigateur : essayez d'abord avec les haut-parleurs du PC.

## 8. Refaire les gestes (facultatif)

Voir « Refaire le personnage » dans ETAPE-8.md. Les six mouvements se trouvent dans [ce dossier de Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox/tree/0943055db6ec570bcef9f2c8b41c9e5467c808f9/Assets/Animations/all_animations_max_motextr_static) :

- `f_claphands_01.max.fbx`
- `f_gestic_laugh_low.max.fbx`
- `f_gestic_talk_relaxed_01.max.fbx`
- `f_gestic_talk_right_01.max.fbx`
- `f_gestic_thoughtful_01.max.fbx`
- `f_idle_neutral_01.max.fbx`
