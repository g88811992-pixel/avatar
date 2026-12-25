# Corrections 2 : votre avatar, un corps plus naturel et de vraies émotions

## 1. Ce qui change

**Votre avatar Avaturn (type T2) remplace Claudia.** Il a de vraies dents, une langue et des yeux détaillés.

| Problème | Cause | Correction |
|---|---|---|
| Le corps semblait figé sous les bras | Seuls le buste, les bras et les doigts suivaient l'enregistrement. | Le bassin, les jambes, les épaules et les pouces bougent aussi. |
| Il regardait longtemps ailleurs | L'actrice des enregistrements tourne souvent la tête. | Ses mouvements de tête sont réduits selon le geste, jusqu'à un quart pour « montrer ». |
| Passages un peu rapides entre les gestes | Le fondu durait 0,6 seconde. | Il dure 0,8 seconde. |
| Le sourire n'apparaissait presque pas | TalkingHead changeait l'expression si lentement qu'elle n'arrivait pas avant la suivante. | La page commande elle-même le visage. |
| Visage sévère au repos | Sa bouche au repos est droite. | Un léger sourire, et le menton un peu baissé. |

**Exemple.** Pour « Regarde la ligne cinq », le poids du corps passe d'une jambe à l'autre, l'épaule accompagne le bras, la main s'ouvre vers le code et le visage reste en partie tourné vers vous.

## 2. Mesures (Chromium, Linux)

| Mesure | Résultat |
|---|---|
| Écart entre la bouche et le son entendu | de 22 à 2 ms en avance selon les passages, ce qui ne se voit pas |
| Plus grand saut d'un bras ou d'une main en une image | 18 degrés, pendant les applaudissements |
| Sourire une seconde après le début de la joie | presque complet. Avant, un cinquième après 3 secondes |

## 3. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `frontend/public/avatar/professeur.glb` | nouveau | Votre avatar, avec les six gestes |
| `frontend/public/avatar/claudia.glb` | supprimé | Ancien personnage |
| `frontend/src/useAvatar.ts`, `gestes.ts`, `talkinghead.d.ts` | modifiés | Émotions, mouvements du corps |
| `blender/ajouter_gestes.py` | nouveau | Ajoute les gestes à un avatar Avaturn T2 |
| `blender/gestes.py` | modifié | Adapte les mouvements de tout le corps |
| `blender/preparer_avatar.py`, `visage.py`, `squelette.py`, `materiau.py`, `reperes.json` | supprimés | Ils ne servaient qu'à Claudia |
| `backend/app/avatar.py`, `backend/demonstration.py`, `backend/tests/test_etape8.py`, `.gitignore`, `ETAPE-8.md` | modifiés | Nouveau nom du personnage |

Claudia a été effacée du dépôt et de son historique, car le dépôt est public. Une copie privée reste dans les fichiers du projet Claude, dossier `claudia-sauvegarde`.

## 4. Mettre à jour sous Windows (PowerShell)

Arrêtez l'application (Ctrl+C dans les deux fenêtres) et mettez les nouveaux fichiers en place. Depuis le dossier du projet :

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

Ouvrez http://localhost:5173 et appuyez sur **Ctrl+F5**.

## 5. Test de validation

Docker Desktop démarré :

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu, avec le modèle CodeBERT installé : `100 passed`.

## 6. Refaire le personnage (facultatif)

Utile pour changer de coiffure ou de vêtements dans Avaturn. Exportez l'avatar en **T2**, puis, avec Python 3.13 :

```powershell
py -3.13 -m venv blender\.venv
blender\.venv\Scripts\python.exe -m pip install bpy==5.3.1
blender\.venv\Scripts\python.exe blender\ajouter_gestes.py avatar.glb dossier_des_gestes frontend\public\avatar\professeur.glb
```

`dossier_des_gestes` contient les six fichiers Rocketbox cités à la fin de CORRECTIONS-1.md.

## 7. Licences

- **Avaturn :** gratuit pour un usage non commercial, d'après [TalkingHead](https://github.com/met4citizen/TalkingHead). Pour un usage commercial, il faut prévenir Avaturn.
- **Claudia ne doit jamais revenir dans ce dépôt public.** Sa licence Renderpeople interdit de laisser son fichier en téléchargement libre.

## 8. Vérifié et non vérifié

**Vérifié sous Linux :** les 100 tests, la page compilée, les cinq gestes parlés mesurés image par image, avec les vraies lèvres et la vraie voix.

**Non vérifié :** Windows, la fluidité sur votre carte graphique, l'écoute réelle et le vrai Groq.
