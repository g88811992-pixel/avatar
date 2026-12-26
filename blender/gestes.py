"""Donne au professeur 7 gestes enregistrés sur de vraies personnes.

Les mouvements viennent de Microsoft Rocketbox (licence MIT) :
https://github.com/microsoft/Microsoft-Rocketbox
Les deux squelettes sont différents. On ne copie donc pas les rotations : on lit
où pointent les bras, la main et la paume, puis on donne ces directions au professeur.
Le bassin, les jambes, le buste et les épaules bougent eux aussi : sans eux, les
bras semblent accrochés à une statue.
"""

from math import pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

IMAGES_PAR_SECONDE = 30

# Geste, puis ses versions : fichier Rocketbox, première et dernière image gardées
GESTES = {
    "repos": [("f_idle_neutral_01", 1, 467)],
    # Une réserve de deux minutes : la page y cherche l'extrait accordé à la voix
    "expliquer": [
        ("f_gestic_talk_relaxed_01", 16, 480),
        ("f_gestic_talk_neutral_01", 140, 720),
        ("f_gestic_talk_neutral_03", 1, 940),
        ("f_gestic_talk_self-assured_01", 1, 900),
        ("f_gestic_talk_self-assured_02", 1, 900),
    ],
    # La main droite montre le côté : dans la page, le code est à droite du professeur
    "montrer": [
        ("f_gestic_talk_right_01", 440, 690),
        ("f_gestic_presentation_right_01", 270, 400),
    ],
    "reflechir": [("f_gestic_thoughtful_01", 16, 250)],
    # Quatre secondes d'applaudissements et six de rire suffisent
    "feliciter": [
        ("f_gestic_listen_accept_04", 1, 159),
        ("f_claphands_01", 1, 120),
    ],
    "rire": [("f_gestic_laugh_low", 1, 180)],
    # Le bras se lève, la main s'agite, puis le bras redescend
    "saluer": [("m_wave_01", 5, 80)],
}

# Part gardée des mouvements de la tête. L'actrice regarde longtemps ailleurs :
# le professeur, lui, doit surtout regarder l'étudiant
TETE = {
    "expliquer": 0.6,
    "montrer": 0.25,
    "reflechir": 0.8,
    "feliciter": 0.6,
    "saluer": 0.6,
}

# L'acteur salue de loin, le bras au-dessus de la tête : la main sortait de l'image. Le professeur salue de près, le coude bas. Direction du haut de son bras
# droit, et part du chemin parcourue vers elle quand l'acteur lève le bras
COUDE_BAS = Vector((-0.55, -0.25, -0.86)).normalized()
PART_COUDE = 0.85
# L'acteur garde la main immobile : on ajoute deux allers-retours par seconde
BALANCEMENT = radians(14)
BALANCEMENTS_PAR_SECONDE = 2

# Os du professeur, puis os de Rocketbox. Ils reproduisent le même écart que
# l'actrice par rapport à sa pose neutre
CORPS = {
    "Hips": "Pelvis",
    "Spine": "Spine",
    "Spine1": "Spine1",
    "Spine2": "Spine2",
    "Neck": "Neck",
    "Head": "Head",
}
for _cote, _c in (("Left", "L"), ("Right", "R")):
    CORPS |= {
        f"{_cote}Shoulder": f"{_c} Clavicle",
        f"{_cote}UpLeg": f"{_c} Thigh",
        f"{_cote}Leg": f"{_c} Calf",
        f"{_cote}Foot": f"{_c} Foot",
        f"{_cote}ToeBase": f"{_c} Toe0",
    }
# Distance entre le poignet et la tête, en mètres : en dessous de la première, la
# main garde sa place par rapport au visage ; au-delà de la seconde, elle est libre
PRES_DU_VISAGE = (0.25, 0.45)

# Menton du professeur par rapport à la base de sa tête, en mètres
MENTON = Vector((0, -0.108, -0.06))

DOIGTS = {"Thumb": 0, "Index": 1, "Middle": 2, "Ring": 3, "Pinky": 4}


def _repere(y: Vector, z: Vector) -> Matrix:
    """Axes d'un os : Y vers son extrémité, Z au plus près de la direction donnée."""
    y = y.normalized()
    z = (z - y * z.dot(y)).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


class Mouvement:
    """Un fichier Rocketbox, lu image par image, l'actrice de face au départ."""

    def __init__(self, fichier: Path):
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fichier))
        self.objets = set(bpy.data.objects) - avant
        self.armature = next(o for o in self.objets if o.type == "ARMATURE")
        self.action = self.armature.animation_data.action
        self.derniere = int(self.action.frame_range[1])
        self.face = Matrix.Identity(4)
        self.face = self._de_face(self.lire(1))
        self.reference = self.lire(1)
        self.charnieres = {c: self._charniere(c) for c in "LR"}

    def lire(self, image: int) -> dict[str, Matrix]:
        """Position et axes de chaque os."""
        bpy.context.scene.frame_set(image)
        monde = self.armature.matrix_world
        return {
            o.name.removeprefix("Bip01 "): self.face @ (monde @ o.matrix).normalized()
            for o in self.armature.pose.bones
        }

    @staticmethod
    def _de_face(os: dict[str, Matrix]) -> Matrix:
        """Rotation qui place l'actrice face à la caméra."""
        gauche = os["L Thigh"].translation - os["R Thigh"].translation
        gauche.z = 0
        haut = Vector((0, 0, 1))
        gauche.normalize()
        return Matrix((gauche, haut.cross(gauche), haut)).to_4x4()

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


def repere_main(os: dict[str, Matrix], cote: str) -> Matrix:
    """Axes de la main : Y vers les doigts, Z vers la paume."""
    main = segments(os, cote)[2]
    largeur = os[f"{cote} Finger1"].translation - os[f"{cote} Finger4"].translation
    return _repere(main, main.cross(largeur) * (1 if cote == "L" else -1))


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


def hauteur_bras(haut: Vector) -> float:
    """0 : bras le long du corps, 1 : bras à l'horizontale ou plus haut."""
    leve = min(max(haut.z + 0.9, 0) / 0.9, 1)
    return leve * leve * (3 - 2 * leve)


def balancement(image: int) -> float:
    """Angle de la main qui salue, à cette image."""
    secondes = image / IMAGES_PAR_SECONDE
    return BALANCEMENT * sin(2 * pi * BALANCEMENTS_PAR_SECONDE * secondes)


class Acteur:
    """Le professeur : traduit une image de Rocketbox en poses de ses propres os."""

    def __init__(self, armature):
        self.repos = {
            os.name: os.matrix_local.to_3x3() for os in armature.data.bones
        }
        self.places = places = {
            os.name: os.head_local.copy() for os in armature.data.bones
        }
        self.recul = Vector()
        # Le bout des doigts n'a pas d'os : on prolonge la dernière phalange
        for cote in ("Left", "Right"):
            for doigt in DOIGTS:
                a, b = (places[f"{cote}Hand{doigt}{n}"] for n in (2, 3))
                places[f"{cote}Hand{doigt}4"] = b + (b - a) * 0.9
        # Repère de chaque main, pour comparer ses pouces à ceux de l'actrice
        self.repere_repos = {}
        for cote, sens in (("Left", 1), ("Right", -1)):
            main = f"{cote}Hand"
            vers = places[f"{main}Middle1"] - places[main]
            largeur = places[f"{main}Index1"] - places[f"{main}Pinky1"]
            self.repere_repos[cote] = _repere(vers, vers.cross(largeur) * sens)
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
        if parent is None:
            return self.places[nom] + self.recul
        ecart = axes[parent] @ self.repos[parent].inverted()
        return self._place(parent, axes) + ecart @ (
            self.places[nom] - self.places[parent]
        )

    def _pres_du_visage(self, os, cote: str, haut, avant, axes):
        """Recale la main sur le menton : les deux corps n'ont pas la même taille."""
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

    def _bras(
        self, mouvement, os, cote: str, axes: dict[str, Matrix], salut: float | None
    ) -> None:
        nom = "Left" if cote == "L" else "Right"
        sens = 1 if cote == "L" else -1
        haut, avant, _ = segments(os, cote)
        main = repere_main(os, cote)
        if salut is None:
            haut, avant = self._pres_du_visage(os, cote, haut, avant, axes)
        # Le coude plie autour de Z, dans un sens opposé à gauche et à droite
        bras = os[f"{cote} UpperArm"].to_3x3()
        charniere = bras @ mouvement.charnieres[cote]
        if salut is not None and cote == "R":
            # Le coude descend, puis l'avant-bras et la main se balancent ensemble
            leve = hauteur_bras(haut)
            balance = Matrix.Rotation(salut * leve, 3, "Y")
            avant, main = balance @ avant, balance @ main
            haut = haut.lerp(COUDE_BAS, PART_COUDE * leve).normalized()
            charniere = charniere.lerp(haut.cross(avant).normalized(), leve)
        charniere *= sens
        axes[f"{nom}Arm"] = _repere(haut, charniere)
        axes[f"{nom}Hand"] = main
        # L'avant-bras prend la moitié de la rotation du poignet
        coude = _repere(avant, charniere)
        poignet = _repere(avant, axes[f"{nom}Hand"].col[2])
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
            if doigt == "Thumb":  # Voir _pouce : son axe est différent
                continue
            for i, angle in enumerate(plis(points, largeur), start=1):
                articulation = f"{nom}Hand{doigt}{i}"
                ecart = angle - self.plis[articulation]
                resultat[articulation] = Quaternion((1, 0, 0), ecart)
        return resultat

    def _pouce(self, mouvement, os, cote: str, axes: dict[str, Matrix]) -> None:
        """Même écart que le pouce de l'actrice, vu depuis la main."""
        nom = "Left" if cote == "L" else "Right"
        main, neutre = os[f"{cote} Hand"], mouvement.reference[f"{cote} Hand"]
        repos_main = self.repos[f"{nom}Hand"]
        # Repères des deux mains : ils décrivent la même main, avec d'autres axes
        passage = repere_main(mouvement.reference, cote).inverted() @ neutre.to_3x3()
        for i, suite in enumerate(("", "1", "2"), start=1):
            os_pouce = f"{cote} Finger0{suite}"
            avant = neutre.to_3x3().inverted() @ mouvement.reference[os_pouce].to_3x3()
            apres = main.to_3x3().inverted() @ os[os_pouce].to_3x3()
            ecart = passage @ apres @ avant.inverted() @ passage.inverted()
            pouce = f"{nom}HandThumb{i}"
            local = self.repere_repos[nom].inverted() @ self.repos[pouce]
            place = axes[f"{nom}Hand"] @ repos_main.inverted() @ self.repere_repos[nom]
            axes[pouce] = place @ ecart @ local

    def pose(
        self, mouvement: Mouvement, image: int, tete: float, salut: float | None
    ) -> tuple[Vector, dict[str, Quaternion]]:
        """Déplacement du bassin et rotation locale de chaque os pour cette image.

        « salut » est l'angle de la main qui s'agite, ou None pour un autre geste.
        """
        os = mouvement.lire(image)
        neutre = mouvement.reference
        self.recul = os["Pelvis"].translation - neutre["Pelvis"].translation
        axes: dict[str, Matrix] = {}
        for nom, source in CORPS.items():
            ecart = os[source].to_3x3() @ neutre[source].to_3x3().inverted()
            if nom in ("Neck", "Head"):
                buste = axes["Spine2"] @ self.repos["Spine2"].inverted()
                ecart = (
                    buste.to_quaternion().slerp(ecart.to_quaternion(), tete).to_matrix()
                )
            axes[nom] = ecart @ self.repos[nom]
        doigts: dict[str, Quaternion] = {}
        for cote in "LR":
            self._bras(mouvement, os, cote, axes, salut)
            self._pouce(mouvement, os, cote, axes)
            doigts |= self._doigts(os, cote)

        resultat = {}
        for nom, axe in axes.items():
            parent = self.parents[nom]
            if parent is None:
                resultat[nom] = (self.repos[nom].inverted() @ axe).to_quaternion()
                continue
            axe_parent = axes[parent]
            repos_local = self.repos[parent].inverted() @ self.repos[nom]
            local = repos_local.inverted() @ axe_parent.inverted() @ axe
            resultat[nom] = local.to_quaternion()
        recul = self.repos["Hips"].inverted() @ self.recul
        return recul, resultat | doigts


def creer_tout(armature, dossier: Path) -> None:
    """Ajoute un geste par entrée de GESTES. « dossier » contient les FBX Rocketbox."""
    acteur = Acteur(armature)
    for os in armature.pose.bones:
        os.rotation_mode = "QUATERNION"
    armature.animation_data_create()
    versions = [
        (geste, f"{geste}_{n}" if n > 1 else geste, *version)
        for geste, liste in GESTES.items()
        for n, version in enumerate(liste, start=1)
    ]
    for geste, nom, fichier, premiere, derniere in versions:
        mouvement = Mouvement(dossier / f"{fichier}.max.fbx")
        bpy.context.scene.render.fps = IMAGES_PAR_SECONDE
        poses = [
            acteur.pose(
                mouvement,
                image,
                TETE.get(geste, 1),
                balancement(image) if geste == "saluer" else None,
            )
            for image in range(premiere, derniere + 1)
        ]
        mouvement.effacer()
        armature.animation_data.action = bpy.data.actions.new(nom)
        precedent: dict[str, Quaternion] = {}
        for image, (recul, pose) in enumerate(poses):
            armature.pose.bones["Hips"].location = recul
            armature.pose.bones["Hips"].keyframe_insert("location", frame=image)
            for os, rotation in pose.items():
                # q et -q sont la même rotation : on garde le chemin le plus court
                if os in precedent and precedent[os].dot(rotation) < 0:
                    rotation.negate()
                precedent[os] = rotation
                armature.pose.bones[os].rotation_quaternion = rotation
                armature.pose.bones[os].keyframe_insert(
                    "rotation_quaternion", frame=image
                )
