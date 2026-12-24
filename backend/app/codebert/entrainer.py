"""Entraîne CodeBERT à reconnaître le type d'erreur, puis le mesure.

À lancer depuis le dossier backend, après app.codebert.preparer :
    python -m app.codebert.entrainer

Sans carte graphique, comptez une à deux heures. Une commande interrompue reprend
au dernier point de sauvegarde.
"""

import json
import random
import time

import torch
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    PreTrainedTokenizerBase,
    get_linear_schedule_with_warmup,
)

from app.codebert import CLASSES, DOSSIER_JEU, DOSSIER_MODELE, LONGUEUR_MAX

NOM_MODELE = "microsoft/codebert-base"
# Version au format safetensors, plus sûr à charger que le fichier d'origine.
# Ses poids sont identiques à ceux publiés par Microsoft.
REVISION = "46c25bcc277a0ddc06c66439b04d5b61d3638ea3"

EPOQUES = 3
TAILLE_LOT = 16
VITESSE = 2e-5
PAS_ENTRE_SAUVEGARDES = 200

Exemple = tuple[list[int], int]  # jetons et numéro de la classe


def charger(
    partie: str, jetoniseur: PreTrainedTokenizerBase, fonctions_seulement: bool = False
) -> list[Exemple]:
    """Lit les programmes préparés et les transforme en numéros de jetons."""
    with (DOSSIER_JEU / f"{partie}.jsonl").open(encoding="utf-8") as flux:
        lignes = [json.loads(ligne) for ligne in flux]
    if fonctions_seulement:
        lignes = [ligne for ligne in lignes if ligne["fonctions"]]
    jetons = jetoniseur(
        [ligne["code"] for ligne in lignes], truncation=True, max_length=LONGUEUR_MAX
    )["input_ids"]
    return [(j, CLASSES.index(e["classe"])) for j, e in zip(jetons, lignes, strict=True)]


def faire_lots(exemples: list[Exemple], hasard: random.Random) -> list[list[Exemple]]:
    """Regroupe des programmes de longueurs proches : il y a moins de remplissage."""
    melange = exemples[:]
    hasard.shuffle(melange)
    lots = []
    for i in range(0, len(melange), TAILLE_LOT * 50):
        paquet = sorted(melange[i : i + TAILLE_LOT * 50], key=lambda e: len(e[0]))
        lots += [paquet[j : j + TAILLE_LOT] for j in range(0, len(paquet), TAILLE_LOT)]
    hasard.shuffle(lots)
    return lots


def calculer(modele, jetoniseur, lot: list[Exemple]) -> torch.Tensor:
    """Donne le score de chaque classe pour chaque programme du lot."""
    entrees = jetoniseur.pad({"input_ids": [e[0] for e in lot]}, return_tensors="pt")
    entrees = entrees.to(modele.device)
    # Calcul en demi-précision (bfloat16) : plus rapide, sans perte notable
    with torch.autocast(modele.device.type, dtype=torch.bfloat16):
        return modele(**entrees).logits.float()


def predire(modele, jetoniseur, exemples: list[Exemple]) -> torch.Tensor:
    """Probabilité de chaque classe pour chaque programme, dans l'ordre donné."""
    modele.eval()
    ordre = sorted(range(len(exemples)), key=lambda i: len(exemples[i][0]))
    probabilites = torch.empty(len(exemples), len(CLASSES))
    with torch.inference_mode():
        for i in range(0, len(ordre), 64):
            indices = ordre[i : i + 64]
            scores = calculer(modele, jetoniseur, [exemples[j] for j in indices])
            probabilites[indices] = scores.softmax(-1).cpu()
    return probabilites


def mesurer(probabilites: torch.Tensor, exemples: list[Exemple]) -> dict:
    """Compare les classes prédites aux vraies classes."""
    vraies = torch.tensor([classe for _, classe in exemples])
    predites = probabilites.argmax(-1)
    detail = {}
    for i, classe in enumerate(CLASSES):
        justes = int(((predites == i) & (vraies == i)).sum())
        annoncees, reelles = int((predites == i).sum()), int((vraies == i).sum())
        detail[classe] = {
            "precision": round(justes / annoncees, 3) if annoncees else 0.0,
            "rappel": round(justes / reelles, 3) if reelles else 0.0,
            "f1": round(2 * justes / max(annoncees + reelles, 1), 3),
            "exemples": reelles,
        }
    return {
        "exactitude": round(float((predites == vraies).float().mean()), 3),
        "f1_macro": round(sum(d["f1"] for d in detail.values()) / len(detail), 3),
        "classes": detail,
    }


def main() -> None:
    torch.manual_seed(0)
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    jetoniseur = AutoTokenizer.from_pretrained(NOM_MODELE, revision=REVISION)
    modele = AutoModelForSequenceClassification.from_pretrained(
        NOM_MODELE,
        revision=REVISION,
        id2label=dict(enumerate(CLASSES)),
        label2id={classe: i for i, classe in enumerate(CLASSES)},
    ).to(appareil)
    entrainement = charger("train", jetoniseur)
    validation = charger("valid", jetoniseur)

    lots = []
    for epoque in range(EPOQUES):
        lots += faire_lots(entrainement, random.Random(epoque))
    optimiseur = torch.optim.AdamW(modele.parameters(), lr=VITESSE, weight_decay=0.01)
    rythme = get_linear_schedule_with_warmup(optimiseur, len(lots) // 10, len(lots))

    # Les classes rares comptent davantage, sans dominer les autres
    effectifs = torch.bincount(torch.tensor([c for _, c in entrainement]))
    poids = (effectifs.max() / effectifs).sqrt().to(appareil)
    perte = torch.nn.CrossEntropyLoss(weight=poids)

    point = DOSSIER_JEU / "reprise.pt"
    debut, meilleur = 0, 0.0
    if point.exists():
        etat = torch.load(point, weights_only=True)
        modele.load_state_dict(etat["modele"])
        optimiseur.load_state_dict(etat["optimiseur"])
        rythme.load_state_dict(etat["rythme"])
        debut, meilleur = etat["pas"], etat["meilleur"]
        print(f"Reprise au lot {debut}", flush=True)

    depart, cumul = time.monotonic(), 0.0
    for pas in range(debut, len(lots)):
        modele.train()
        classes = torch.tensor([c for _, c in lots[pas]], device=appareil)
        erreur = perte(calculer(modele, jetoniseur, lots[pas]), classes)
        erreur.backward()
        torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
        optimiseur.step()
        rythme.step()
        optimiseur.zero_grad()
        cumul += erreur.item()

        faits = pas + 1
        if faits % (len(lots) // EPOQUES) == 0:
            mesures = mesurer(predire(modele, jetoniseur, validation), validation)
            print("validation", mesures["exactitude"], mesures["f1_macro"], flush=True)
            # Le passage gardé est celui qui réussit le mieux sur la validation
            if mesures["f1_macro"] > meilleur:
                meilleur = mesures["f1_macro"]
                modele.save_pretrained(DOSSIER_MODELE)
                jetoniseur.save_pretrained(DOSSIER_MODELE)
        if faits % PAS_ENTRE_SAUVEGARDES == 0:
            vitesse = (time.monotonic() - depart) / (faits - debut)
            print(
                f"lot {faits}/{len(lots)}, perte {cumul / PAS_ENTRE_SAUVEGARDES:.3f}, "
                f"encore {vitesse * (len(lots) - faits) / 60:.0f} min",
                flush=True,
            )
            cumul = 0.0
            etat = {
                "modele": modele.state_dict(),
                "optimiseur": optimiseur.state_dict(),
                "rythme": rythme.state_dict(),
                "pas": faits,
                "meilleur": meilleur,
            }
            provisoire = point.with_suffix(".partiel")
            torch.save(etat, provisoire)
            provisoire.replace(point)

    # Le test n'est lu qu'ici, une seule fois : il n'influence aucun réglage
    modele = AutoModelForSequenceClassification.from_pretrained(DOSSIER_MODELE)
    modele = modele.to(appareil)
    mesures = {}
    for nom, fonctions_seulement in (("tous", False), ("avec_fonctions", True)):
        test = charger("test", jetoniseur, fonctions_seulement)
        mesures[nom] = mesurer(predire(modele, jetoniseur, test), test)
    print(json.dumps(mesures, indent=2, ensure_ascii=False))

    # La demi-précision divise la taille du fichier par deux
    modele.half().save_pretrained(DOSSIER_MODELE)
    (DOSSIER_MODELE / "mesures.json").write_text(
        json.dumps(mesures, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
