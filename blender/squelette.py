"""Donne au squelette de Claudia les noms et les axes attendus par TalkingHead.

Le maillage ne bouge pas : seuls le nom, l'orientation et la hiérarchie des os
changent. « reperes.json » contient les axes d'un avatar compatible.
"""

import json
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

REPERES = Path(__file__).with_name("reperes.json")

NOMS = {
    "hip": "Hips",
    "spine_01": "Spine",
    "spine_02": "Spine1",
    "spine_03": "Spine2",
    "neck": "Neck",
    "head": "Head",
    "head_end": "HeadTop_End",
}
NOMS_COTE = {
    "eye": "Eye",
    "shoulder": "Shoulder",
    "upperarm": "Arm",
    "lowerarm": "ForeArm",
    "hand": "Hand",
    "upperleg": "UpLeg",
    "lowerleg": "Leg",
    "foot": "Foot",
    "ball": "ToeBase",
    "foot_end": "Toe_End",
}
DOIGTS = ("Thumb", "Index", "Middle", "Ring", "Pinky")

# Ces os gardent exactement l'axe de référence : tête droite, pieds dans les talons
AXES_FIXES = ("Hips", "Head", "HeadTop_End", "Eye", "Foot", "ToeBase", "Toe_End")

# Os supprimés. Leurs sommets suivent l'os indiqué
FUSIONS = {
    "jaw": "head",
    "eyelid_l": "head",
    "eyelid_r": "head",
    "eyebrow_l": "head",
    "eyebrow_r": "head",
    "mouth_l": "head",
    "mouth_r": "head",
    # Le regard utilise les Shape Keys, pas les os des yeux
    "eye_l": "head",
    "eye_r": "head",
}
FUSIONS |= {
    f"{os}_twist_{c}": f"{os}_{c}"
    for os in ("upperarm", "lowerarm", "upperleg", "lowerleg")
    for c in "lr"
}


def _table_des_noms() -> dict[str, str]:
    table = dict(NOMS)
    for lettre, cote in (("l", "Left"), ("r", "Right")):
        for ancien, nouveau in NOMS_COTE.items():
            if ancien == "foot_end":
                table[f"foot_end_{lettre}"] = f"{cote}{nouveau}"
            else:
                table[f"{ancien}_{lettre}"] = f"{cote}{nouveau}"
        for doigt in DOIGTS:
            for numero, fin in enumerate(("01", "02", "03", "end"), start=1):
                table[f"{doigt.lower()}_{fin}_{lettre}"] = f"{cote}Hand{doigt}{numero}"
    return table


def _fusionner_groupes(maillage) -> None:
    """Ajoute le poids des os supprimés à celui de leur os d'accueil."""
    groupes = maillage.vertex_groups
    for source, cible in FUSIONS.items():
        if source not in groupes:
            continue
        numero = groupes[source].index
        for sommet in maillage.data.vertices:
            for g in sommet.groups:
                if g.group == numero and g.weight > 0:
                    groupes[cible].add([sommet.index], g.weight, "ADD")
        groupes.remove(groupes[source])


def _direction(tetes: dict[str, Vector], nom: str) -> Vector | None:
    """Direction de l'os vers l'articulation suivante."""
    suivants = {
        "Spine": "Spine1", "Spine1": "Spine2", "Spine2": "Neck", "Neck": "Head",
    }
    for cote in ("Left", "Right"):
        suivants |= {
            f"{cote}Shoulder": f"{cote}Arm",
            f"{cote}Arm": f"{cote}ForeArm",
            f"{cote}ForeArm": f"{cote}Hand",
            f"{cote}Hand": f"{cote}HandMiddle1",
            f"{cote}UpLeg": f"{cote}Leg",
            f"{cote}Leg": f"{cote}Foot",
        }
        for doigt in DOIGTS:
            for n in (1, 2, 3):
                suivants[f"{cote}Hand{doigt}{n}"] = f"{cote}Hand{doigt}{n + 1}"
    suite = suivants.get(nom)
    return (tetes[suite] - tetes[nom]).normalized() if suite else None


def _repere_main(positions: dict[str, Vector], cote: str) -> Matrix:
    """Repère de la main : vers les doigts, puis de l'index vers l'auriculaire."""
    y = (positions[f"{cote}HandMiddle1"] - positions[f"{cote}Hand"]).normalized()
    largeur = positions[f"{cote}HandPinky1"] - positions[f"{cote}HandIndex1"]
    x = (largeur - y * largeur.dot(y)).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


def convertir(squelette, maillage) -> None:
    _fusionner_groupes(maillage)
    table = _table_des_noms()
    reference = json.loads(REPERES.read_text())
    axes = {n: Quaternion(r["q"]).to_matrix() for n, r in reference.items()}
    places = {n: Vector(r["p"]) for n, r in reference.items()}

    bpy.context.view_layer.objects.active = squelette
    bpy.ops.object.mode_set(mode="EDIT")
    os_edition = squelette.data.edit_bones
    for os in list(os_edition):
        os.use_connect = False
        if os.name not in table:
            os_edition.remove(os)
    # Le renommage s'applique aussi aux groupes de sommets du maillage
    bpy.ops.object.mode_set(mode="OBJECT")
    for os in squelette.data.bones:
        os.name = table[os.name]
    bpy.ops.object.mode_set(mode="EDIT")
    os_edition = squelette.data.edit_bones

    tetes = {os.name: os.head.copy() for os in os_edition}
    mains = {
        cote: _repere_main(tetes, cote) @ _repere_main(places, cote).inverted()
        for cote in ("Left", "Right")
    }
    for os in os_edition:
        nom = os.name
        axe = axes[nom]
        if "Hand" in nom:
            axe = mains["Left" if nom.startswith("Left") else "Right"] @ axe
        direction = _direction(tetes, nom)
        if direction and not nom.endswith(AXES_FIXES):
            axe = axe.col[1].rotation_difference(direction).to_matrix() @ axe
        longueur = max(os.length, 0.01)
        os.tail = os.head + Vector((0, 0, longueur))
        os.matrix = Matrix.Translation(tetes[nom]) @ axe.to_4x4()
    bpy.ops.object.mode_set(mode="OBJECT")
    squelette.name = squelette.data.name = "Armature"
