"""Donne à Claudia 6 gestes enregistrés sur de vraies personnes.

Les mouvements viennent de Microsoft Rocketbox (licence MIT) :
https://github.com/microsoft/Microsoft-Rocketbox
Les deux squelettes sont différents. On ne copie donc pas les rotations : on lit
où pointent les bras, la main et la paume, puis on donne ces directions à Claudia.
"""

from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

IMAGES_PAR_SECONDE = 30

# Geste, puis fichier Rocketbox, première et dernière image gardées
GESTES = {
    "repos": ("f_idle_neutral_01", 1, 467),
    "expliquer": ("f_gestic_talk_relaxed_01", 16, 480),
    # La main droite montre le côté : dans la page, le code est à droite de Claudia
    "montrer": ("f_gestic_talk_right_01", 440, 690),
    "reflechir": ("f_gestic_thoughtful_01", 16, 250),
    # Quatre secondes d'applaudissements et six de rire suffisent
    "feliciter": ("f_claphands_01", 1, 120),
    "rire": ("f_gestic_laugh_low", 1, 180),
}

# Os de Claudia, puis os de Rocketbox, pour le buste et la tête
TRONC = {
    "Spine": "Spine",
    "Spine1": "Spine1",
    "Spine2": "Spine2",
    "Neck": "Neck",
    "Head": "Head",
}
# Distance entre le poignet et la tête, en mètres : en dessous de la première, la
# main garde sa place par rapport au visage ; au-delà de la seconde, elle est libre
PRES_DU_VISAGE = (0.25, 0.45)

# Menton de Claudia par rapport à la base de sa tête, en mètres
MENTON = Vector((0, -0.115, -0.035))

DOIGTS = {"Thumb": 0, "Index": 1, "Middle": 2, "Ring": 3, "Pinky": 4}


def _repere(y: Vector, z: Vector) -> Matrix:
    """Axes d'un os : Y vers son extrémité, Z au plus près de la direction donnée."""
    y = y.normalized()
    z = (z - y * z.dot(y)).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


class Mouvement:
    """Un fichier Rocketbox, lu image par image, dans le repère de son bassin."""

    def __init__(self, fichier: Path):
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fichier))
        self.objets = set(bpy.data.objects) - avant
        self.armature = next(o for o in self.objets if o.type == "ARMATURE")
        self.action = self.armature.animation_data.action
        self.derniere = int(self.action.frame_range[1])
        self.reference = self.lire(1)
        self.charnieres = {c: self._charniere(c) for c in "LR"}

    def lire(self, image: int) -> dict[str, Matrix]:
        """Position et axes de chaque os, face à la caméra."""
        bpy.context.scene.frame_set(image)
        monde = self.armature.matrix_world
        os = {
            o.name.removeprefix("Bip01 "): (monde @ o.matrix).normalized()
            for o in self.armature.pose.bones
        }
        gauche = os["L Thigh"].translation - os["R Thigh"].translation
        gauche.z = 0
        haut = Vector((0, 0, 1))
        gauche.normalize()
        face = Matrix((gauche, haut.cross(gauche), haut)).to_4x4()
        return {nom: face @ axes for nom, axes in os.items()}

    def _charniere(self, cote: str) -> Vector:
        """Axe du coude, fixe dans le bras.

        Bras tendu, cet axe ne se voit pas : on le mesure quand le coude est plié.
        """
        somme = Vector()
        for image in range(1, self.derniere + 1, 5):
            os = self.lire(image)
            haut, avant, _ = segments(os, cote)
            bras = os[f"{cote} UpperArm"].to_3x3()
            somme += bras.inverted() @ haut.cross(avant)
        return somme.normalized()

    def effacer(self) -> None:
        for objet in self.objets:
            bpy.data.objects.remove(objet)
        bpy.data.actions.remove(self.action)


def segments(os: dict[str, Matrix], cote: str) -> tuple[Vector, Vector, Vector]:
    """Directions du haut du bras, de l'avant-bras et de la main."""
    epaule, coude, poignet, doigt = (
        os[f"{cote} {nom}"].translation
        for nom in ("UpperArm", "Forearm", "Hand", "Finger2")
    )
    return (
        (coude - epaule).normalized(),
        (poignet - coude).normalized(),
        (doigt - poignet).normalized(),
    )


def plis(points: list[Vector], largeur: Vector) -> list[float]:
    """Angle de chaque articulation d'un doigt, sans l'écart entre les doigts."""
    axe = largeur.normalized()
    os = [b - a for a, b in zip(points, points[1:])]
    os = [o - axe * o.dot(axe) for o in os]
    return [a.angle(b) for a, b in zip(os, os[1:])]


def plier(
    epaule: Vector, cible: Vector, coude: Vector, haut: float, avant: float
) -> tuple[Vector, Vector]:
    """Directions des deux parties du bras pour que le poignet atteigne la cible."""
    vers = cible - epaule
    distance = min(vers.length, (haut + avant) * 0.999)
    vers.normalize()
    # Le coude reste du même côté que dans le mouvement d'origine
    cote = (coude - epaule) - vers * (coude - epaule).dot(vers)
    le_long = (haut**2 + distance**2 - avant**2) / (2 * distance)
    ecart = max(haut**2 - le_long**2, 0) ** 0.5
    pli = vers * le_long + cote.normalized() * ecart
    return pli.normalized(), (vers * distance - pli).normalized()


class Acteur:
    """Claudia : traduit une image de Rocketbox en rotations de ses propres os."""

    def __init__(self, armature):
        self.repos = {
            os.name: os.matrix_local.to_3x3() for os in armature.data.bones
        }
        self.places = places = {
            os.name: os.head_local.copy() for os in armature.data.bones
        }
        # Pli naturel de ses doigts, déjà présent dans sa pose de repos
        self.plis = {}
        for cote in ("Left", "Right"):
            main = f"{cote}Hand"
            largeur = places[f"{main}Index1"] - places[f"{main}Pinky1"]
            for doigt in DOIGTS:
                points = [places[main]]
                points += [places[f"{main}{doigt}{n}"] for n in (1, 2, 3, 4)]
                for i, angle in enumerate(plis(points, largeur), start=1):
                    self.plis[f"{main}{doigt}{i}"] = angle
        self.parents = {
            os.name: os.parent.name if os.parent else None
            for os in armature.data.bones
        }

    def _place(self, nom: str, axes: dict[str, Matrix]) -> Vector:
        """Position d'une articulation, une fois ses parents tournés."""
        parent = self.parents[nom]
        if parent not in axes:
            return self.places[nom]
        ecart = axes[parent] @ self.repos[parent].inverted()
        return self._place(parent, axes) + ecart @ (
            self.places[nom] - self.places[parent]
        )

    def _pres_du_visage(self, os, cote: str, haut, avant, axes):
        """Claudia a le cou plus long et la main plus courte que l'actrice.

        Sans correction, ses doigts n'atteindraient pas son menton.
        """
        nom = "Left" if cote == "L" else "Right"
        main = os[f"{cote} Hand"].translation
        distance = (main - os["Head"].translation).length
        pres, loin = PRES_DU_VISAGE
        part = min(max((loin - distance) / (loin - pres), 0), 1)
        part = part * part * (3 - 2 * part)
        epaule, coude, poignet = (
            self.places[f"{nom}{partie}"] for partie in ("Arm", "ForeArm", "Hand")
        )
        l_haut, l_avant = (coude - epaule).length, (poignet - coude).length
        epaule = self._place(f"{nom}Arm", axes)
        libre = epaule + haut * l_haut + avant * l_avant
        paume = (self.places[f"{nom}HandMiddle1"] - poignet).length
        paume_actrice = (os[f"{cote} Finger2"].translation - main).length
        bout = os[f"{cote} Finger2Nub"].translation
        menton = self._place("Head", axes) + (
            axes["Head"] @ self.repos["Head"].inverted() @ MENTON
        )
        # Même place par rapport au menton, resserrée car son visage est plus fin
        doigts = menton + (bout - os["MJawNub"].translation) * 0.3
        cible = libre.lerp(doigts - (bout - main) * (paume / paume_actrice), part)
        return plier(epaule, cible, epaule + haut * l_haut, l_haut, l_avant)

    def _bras(self, mouvement, os, cote: str, axes: dict[str, Matrix]) -> None:
        nom = "Left" if cote == "L" else "Right"
        sens = 1 if cote == "L" else -1
        haut, avant, main = segments(os, cote)
        haut, avant = self._pres_du_visage(os, cote, haut, avant, axes)
        # Le coude plie autour de Z, dans un sens opposé à gauche et à droite
        bras = os[f"{cote} UpperArm"].to_3x3()
        charniere = bras @ mouvement.charnieres[cote] * sens
        largeur = (
            os[f"{cote} Finger1"].translation - os[f"{cote} Finger4"].translation
        )
        paume = main.cross(largeur) * sens
        axes[f"{nom}Arm"] = _repere(haut, charniere)
        axes[f"{nom}Hand"] = _repere(main, paume)
        # L'avant-bras prend la moitié de la rotation du poignet
        coude = _repere(avant, charniere)
        poignet = _repere(avant, paume)
        moitie = coude.to_quaternion().slerp(poignet.to_quaternion(), 0.5)
        axes[f"{nom}ForeArm"] = moitie.to_matrix()

    def _doigts(self, os, cote: str) -> dict[str, Quaternion]:
        nom = "Left" if cote == "L" else "Right"
        largeur = (
            os[f"{cote} Finger1"].translation - os[f"{cote} Finger4"].translation
        )
        resultat = {}
        for doigt, n in DOIGTS.items():
            points = [
                os[f"{cote} {suite}"].translation
                for suite in ("Hand", f"Finger{n}", f"Finger{n}1", f"Finger{n}2",
                              f"Finger{n}Nub")
            ]
            for i, angle in enumerate(plis(points, largeur), start=1):
                articulation = f"{nom}Hand{doigt}{i}"
                # Le pouce garde sa place naturelle : son axe est différent
                ecart = 0 if doigt == "Thumb" else angle - self.plis[articulation]
                resultat[articulation] = Quaternion((1, 0, 0), ecart)
        return resultat

    def rotations(self, mouvement: Mouvement, image: int) -> dict[str, Quaternion]:
        """Rotation locale de chaque os de Claudia pour cette image."""
        os = mouvement.lire(image)
        axes: dict[str, Matrix] = {}
        # Buste et tête : même écart que Rocketbox par rapport à sa pose neutre
        for nom, source in TRONC.items():
            neutre = mouvement.reference[source].to_3x3()
            ecart = os[source].to_3x3() @ neutre.inverted()
            axes[nom] = ecart @ self.repos[nom]
        tronc = axes["Spine2"] @ self.repos["Spine2"].inverted()
        doigts: dict[str, Quaternion] = {}
        for cote, nom in (("L", "LeftShoulder"), ("R", "RightShoulder")):
            axes[nom] = tronc @ self.repos[nom]
            self._bras(mouvement, os, cote, axes)
            doigts |= self._doigts(os, cote)

        resultat = {}
        for nom, axe in axes.items():
            parent = self.parents[nom]
            axe_parent = axes.get(parent, self.repos[parent])
            repos_local = self.repos[parent].inverted() @ self.repos[nom]
            local = repos_local.inverted() @ axe_parent.inverted() @ axe
            resultat[nom] = local.to_quaternion()
        return resultat | doigts


def creer_tout(armature, dossier: Path) -> None:
    """Ajoute un geste par entrée de GESTES. « dossier » contient les FBX Rocketbox."""
    acteur = Acteur(armature)
    for os in armature.pose.bones:
        os.rotation_mode = "QUATERNION"
    armature.animation_data_create()
    for nom, (fichier, premiere, derniere) in GESTES.items():
        mouvement = Mouvement(dossier / f"{fichier}.max.fbx")
        bpy.context.scene.render.fps = IMAGES_PAR_SECONDE
        poses = [
            acteur.rotations(mouvement, image)
            for image in range(premiere, derniere + 1)
        ]
        mouvement.effacer()
        armature.animation_data.action = bpy.data.actions.new(nom)
        precedent: dict[str, Quaternion] = {}
        for image, pose in enumerate(poses):
            for os, rotation in pose.items():
                # q et -q sont la même rotation : on garde le chemin le plus court
                if os in precedent and precedent[os].dot(rotation) < 0:
                    rotation.negate()
                precedent[os] = rotation
                armature.pose.bones[os].rotation_quaternion = rotation
                armature.pose.bones[os].keyframe_insert(
                    "rotation_quaternion", frame=image
                )
