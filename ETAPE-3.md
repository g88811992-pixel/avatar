# Étape 3 : les tests dans Docker (pytest isolé)

## 1. Concept et choix

Le code de l'étudiant peut contenir une boucle infinie ou une action dangereuse. Il s'exécute donc dans un conteneur Docker : une petite machine isolée, créée pour ce seul lancement puis détruite. Le serveur y envoie le code et les tests, pytest les lance, et le serveur récupère le résultat réel.

| Protection | Réglage |
|---|---|
| Réseau | Aucun |
| Durée | 10 secondes pour les tests, 30 secondes au total |
| Mémoire | 256 Mo, sans mémoire d'échange |
| Processeur | 1 cœur, 64 processus au maximum |
| Utilisateur | Non root, sans aucun droit particulier |
| Disque | Système en lecture seule, deux petits espaces temporaires de 16 Mo |
| Après usage | Conteneur détruit |

| Choix | Raison |
|---|---|
| Code envoyé par l'entrée standard | Aucun dossier de votre ordinateur n'est partagé avec le conteneur. |
| Statut calculé par le backend | Il vient du rapport et du code de retour de pytest. Le LLM ne pourra pas l'inventer. |
| Statut `non_execute` | Si Docker est arrêté ou l'image absente, l'avatar devra dire que rien n'a été exécuté. |

Les statuts possibles sont `reussi`, `echec`, `aucun_test`, `delai_depasse`, `memoire_depassee`, `interrompu` et `non_execute`.

**Limite à connaître :** le code et les tests partagent le même conteneur. Un étudiant qui le voudrait vraiment pourrait falsifier le résultat de son propre code, mais pas atteindre l'ordinateur par les moyens testés ici.

Pour l'instant, les tests sont écrits à la main. Le LLM les générera à l'étape 5.

## 2. Fichiers

| Fichier | État | Rôle |
|---|---|---|
| `backend/bac_a_sable/Dockerfile` | nouveau | Image du conteneur |
| `backend/bac_a_sable/lanceur.py` | nouveau | Lance pytest dans le conteneur |
| `backend/app/execution_tests.py` | nouveau | Crée le conteneur et lit le résultat |
| `backend/exemples/moyenne.py`, `tests_moyenne.py` | nouveaux | Exemple à lancer |
| `backend/tests/test_etape3.py` | nouveau | Tests de validation |

Aucune nouvelle bibliothèque Python n'est nécessaire.

## 3. Lancer sous Windows (PowerShell)

Il faut Docker Desktop, installé et démarré. S'il manque :

```powershell
winget install Docker.DockerDesktop
```

Depuis le dossier du projet :

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker build -t avatar-tuteur-tests:1 bac_a_sable
.\.venv\Scripts\python.exe -m app.execution_tests exemples\moyenne.py exemples\tests_moyenne.py
```

La construction de l'image se fait une seule fois et demande Internet.

Résultat attendu à la fin :

```
- test_moyenne_simple : reussi
- test_liste_vide : echec
Statut : echec
```

L'échec est voulu : `moyenne` divise par zéro quand la liste est vide. L'analyse de l'étape 2 ne voyait pas ce défaut, l'exécution le montre.

## 4. Test de validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Résultat attendu : `36 passed`. Si vous lisez `11 skipped`, Docker n'est pas démarré ou l'image n'est pas construite.

## 5. Ce qui a été vérifié

**Vérifié en l'exécutant (sous Linux, Python 3.12, Docker 29) :**

- les 36 tests passent ;
- depuis le conteneur, le réseau, l'écriture sur le système, le passage en root, l'excès de processus et l'excès de disque sont refusés ;
- une boucle infinie et un excès de mémoire sont arrêtés et signalés ;
- un code qui quitte de force n'est jamais compté comme réussi ;
- un code qui inonde sa sortie est arrêté (ce test a révélé un blocage, corrigé depuis) ;
- aucun conteneur ne reste après usage.

**Différence avec votre ordinateur :** ici, l'image a été construite avec un certificat réseau en plus, propre à mon environnement. Le reste du Dockerfile est identique.
