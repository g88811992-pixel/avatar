"""Crée les 6 gestes du professeur, une animation Blender par geste.

Une pose décrit des directions, comme on les dirait à un acteur :
« bras vers le bas, avant-bras vers l'avant, paume vers le haut ».
Repère de Blender : +X = gauche du personnage, -Y = devant, +Z = haut.
Les poses sont écrites pour le côté gauche. À droite, X est inversé.
"""

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

IMAGES_PAR_SECONDE = 30

# Bras : (haut du bras, avant-bras, main, paume), puis pli des doigts en degrés.
# « pouce » dresse le pouce
BAISSE = ((0.24, 0.05, -1), (0.1, -0.22, -1), (0.0, -0.2, -1), (-1, 0.1, 0), 14)
OUVERT_BAS = ((0.3, -0.25, -1), (0.2, -1, 0.5), (0.3, -1, 0.35), (-0.35, 0.05, 1), 10)
OUVERT_HAUT = ((0.35, -0.35, -1), (0.35, -1, 0.9), (0.45, -1, 0.7), (-0.4, 0.3, 1), 8)
RESSERRE = ((0.2, -0.3, -1), (-0.15, -1, 0.6), (-0.2, -1, 0.4), (-0.9, 0.0, 0.5), 18)
VERS_ECRAN = ((0.35, -0.35, -1), (0.75, -0.7, 0.6), (1, -0.4, 0.35), (-0.2, -0.8, 0.6), 6)
VERS_ECRAN_2 = ((0.35, -0.42, -1), (0.75, -0.75, 0.7), (1, -0.5, 0.45), (-0.2, -0.8, 0.6), 6)
AU_MENTON = ((0.05, -0.75, -1), (-0.42, -0.12, 1), (-0.35, 0.1, 1), (-0.4, 0.9, 0), 50)
SOUTIEN = ((0.2, -0.25, -1), (-1, -0.75, 0.05), (-1, -0.3, 0.0), (0, 0.3, -1), 20)
POUCE = ((0.25, -0.35, -1), (0.0, -0.8, 0.6), (-0.35, -1, 0.15), (-1, 0.35, 0), 85, "pouce")
VENTRE = ((0.35, -0.2, -1), (-0.75, -0.75, 0.1), (-1, -0.1, 0.0), (0, 1, 0), 20)

# Chaque étape : seconde, bras gauche, bras droit, buste et tête en degrés.
# Buste et tête : (penché vers l'avant, tourné vers la gauche, incliné à gauche)
GESTES = {
    "repos": [
        (0.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
        (2.0, BAISSE, BAISSE, (1.5, 0, 0.5), (-1, 1, 0)),
        (4.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
    ],
    "expliquer": [
        (0.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
        (0.7, OUVERT_BAS, OUVERT_BAS, (2, 0, 0), (2, 0, 0)),
        (1.4, OUVERT_BAS, OUVERT_HAUT, (2, -3, 0), (0, -3, -3)),
        (2.1, RESSERRE, RESSERRE, (3, 0, 0), (4, 0, 0)),
        (2.8, OUVERT_HAUT, OUVERT_BAS, (2, 3, 0), (0, 3, 3)),
        (3.6, OUVERT_BAS, OUVERT_BAS, (1, 0, 0), (2, 0, 0)),
        (4.5, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
    ],
    # Dans la page, le code est à la droite du personnage
    "montrer": [
        (0.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
        (0.7, BAISSE, VERS_ECRAN, (0, -8, 0), (2, -22, 0)),
        (1.3, BAISSE, VERS_ECRAN_2, (0, -9, 0), (2, -22, 0)),
        (1.9, BAISSE, VERS_ECRAN, (0, -8, 0), (2, -8, 0)),
        (2.6, BAISSE, VERS_ECRAN_2, (0, -7, 0), (1, 0, 0)),
        (3.5, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
    ],
    "reflechir": [
        (0.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
        (0.9, SOUTIEN, AU_MENTON, (2, 0, 0), (-4, 8, 6)),
        (2.0, SOUTIEN, AU_MENTON, (2, 2, 0), (-7, 12, 7)),
        (3.0, SOUTIEN, AU_MENTON, (2, 0, 0), (-3, 5, 5)),
        (4.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
    ],
    "feliciter": [
        (0.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
        (0.5, BAISSE, POUCE, (3, 0, 0), (6, 0, -4)),
        (0.9, BAISSE, POUCE, (1, 0, 0), (-2, 0, -5)),
        (1.3, BAISSE, POUCE, (3, 0, 0), (6, 0, -4)),
        (2.0, BAISSE, POUCE, (1, 0, 0), (0, 0, -4)),
        (2.8, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
    ],
    "rire": [
        (0.0, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
        (0.5, BAISSE, VENTRE, (-3, 0, 0), (-9, 0, 3)),
        (0.75, BAISSE, VENTRE, (5, 0, 0), (-3, 0, 4)),
        (1.0, BAISSE, VENTRE, (1, 0, 0), (-7, 0, 3)),
        (1.25, BAISSE, VENTRE, (7, 0, 0), (0, 0, 4)),
        (1.5, BAISSE, VENTRE, (3, 0, 0), (-5, 0, 3)),
        (1.75, BAISSE, VENTRE, (6, 0, 0), (0, 0, 2)),
        (2.6, BAISSE, BAISSE, (0, 0, 0), (0, 0, 0)),
    ],
}


def _repere(y: Vector, z: Vector) -> Matrix:
    """Axes d'un os : Y vers son extrémité, Z au plus près de la direction donnée."""
    y = y.normalized()
    z = (z - y * z.dot(y)).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


class Acteur:
    def __init__(self, armature):
        self.armature = armature
        self.repos = {
            os.name: os.matrix_local.to_3x3() for os in armature.data.bones
        }
        self.parents = {
            os.name: os.parent.name if os.parent else None
            for os in armature.data.bones
        }

    def _bras(self, cote: str, bras: tuple, axes: dict[str, Matrix]) -> None:
        sens = 1 if cote == "Left" else -1
        haut, avant, main, paume = (
            Vector((v[0] * sens, v[1], v[2])).normalized() for v in bras[:4]
        )
        # Le coude plie autour de Z, dans un sens opposé à gauche et à droite
        charniere = haut.cross(avant) * sens
        axes[f"{cote}Arm"] = _repere(haut, charniere)
        axes[f"{cote}Hand"] = _repere(main, paume)
        # L'avant-bras prend la moitié de la rotation du poignet
        coude = _repere(avant, charniere)
        poignet = _repere(avant, paume)
        moitie = coude.to_quaternion().slerp(poignet.to_quaternion(), 0.5)
        axes[f"{cote}ForeArm"] = moitie.to_matrix()

    def _dresser_pouce(self, cote: str, axes: dict[str, Matrix]) -> None:
        main = f"{cote}Hand"
        ecart = axes[main] @ self.repos[main].inverted()
        for n in (1, 2, 3):
            pouce = ecart @ self.repos[f"{main}Thumb{n}"]
            vers_le_haut = pouce.col[1].rotation_difference(Vector((0, 0, 1)))
            axes[f"{main}Thumb{n}"] = vers_le_haut.to_matrix() @ pouce

    def rotations(self, gauche, droit, buste, tete) -> dict[str, Quaternion]:
        """Calcule la rotation locale de chaque os pour une pose."""
        axes: dict[str, Matrix] = {}
        plis: dict[str, float] = {}

        def penche(angles, part):
            avant, tourne, incline = (math.radians(a) * part for a in angles)
            return (
                Matrix.Rotation(tourne, 3, "Z")
                @ Matrix.Rotation(avant, 3, "X")
                @ Matrix.Rotation(incline, 3, "Y")
            )

        # Le buste se répartit sur trois vertèbres, la tête sur le cou et le crâne
        for i, nom in enumerate(("Spine", "Spine1", "Spine2"), start=1):
            axes[nom] = penche(buste, i / 3) @ self.repos[nom]
        tronc = penche(buste, 1)
        axes["Neck"] = tronc @ penche(tete, 0.4) @ self.repos["Neck"]
        axes["Head"] = tronc @ penche(tete, 1) @ self.repos["Head"]
        for cote, bras in (("Left", gauche), ("Right", droit)):
            axes[f"{cote}Shoulder"] = tronc @ self.repos[f"{cote}Shoulder"]
            self._bras(cote, bras, axes)
            for nom in ("Arm", "ForeArm", "Hand"):
                axes[f"{cote}{nom}"] = tronc @ axes[f"{cote}{nom}"]
            if "pouce" in bras:
                self._dresser_pouce(cote, axes)
            else:
                for n in (1, 2, 3):
                    plis[f"{cote}HandThumb{n}"] = 0
            for doigt in ("Index", "Middle", "Ring", "Pinky"):
                for n in (1, 2, 3):
                    plis[f"{cote}Hand{doigt}{n}"] = bras[4]

        resultat = {}
        for nom, axe in axes.items():
            parent = self.parents[nom]
            axe_parent = axes.get(parent, self.repos[parent])
            repos_local = self.repos[parent].inverted() @ self.repos[nom]
            local = repos_local.inverted() @ axe_parent.inverted() @ axe
            resultat[nom] = local.to_quaternion()
        for nom, degres in plis.items():
            resultat[nom] = Quaternion((1, 0, 0), math.radians(degres))
        return resultat


def creer_tout(armature) -> None:
    acteur = Acteur(armature)
    bpy.context.scene.render.fps = IMAGES_PAR_SECONDE
    for os in armature.pose.bones:
        os.rotation_mode = "QUATERNION"
    armature.animation_data_create()
    for nom, etapes in GESTES.items():
        armature.animation_data.action = bpy.data.actions.new(nom)
        precedent: dict[str, Quaternion] = {}
        for seconde, *pose in etapes:
            for os, rotation in acteur.rotations(*pose).items():
                # q et -q sont la même rotation : on garde le chemin le plus court
                if os in precedent and precedent[os].dot(rotation) < 0:
                    rotation.negate()
                precedent[os] = rotation
                armature.pose.bones[os].rotation_quaternion = rotation
                armature.pose.bones[os].keyframe_insert(
                    "rotation_quaternion", frame=seconde * IMAGES_PAR_SECONDE
                )
