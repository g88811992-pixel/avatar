"""Crée les Shape Keys de Claudia à partir des os de son visage.

TalkingHead attend 52 formes « ARKit » et 15 visèmes, les formes de la bouche.
Le FBX n'en a aucune, mais ses os peuvent les fabriquer : on pose les os, puis on
enregistre la position des sommets.
Repère de Blender : +X = gauche du personnage, -Y = devant, +Z = haut.
"""

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

# Déplacements en millimètres : (vers l'extérieur, vers l'avant, vers le haut)
COINS = {
    "sourire": (7, -2, 8),
    "triste": (0, 0, -8),
    "etire": (8, -3, 0),
    "etire_bas": (6, -2, -4),
    "rond": (-11, 5, 0),
}

# Angles en degrés pour la mâchoire (m), dosages entre 0 et 1 pour le reste.
# Clés : m, coins (nom, dosage), avance, roule_haut, roule_bas, leve_haut, baisse_bas
VISEMES = {
    "sil": {},
    "PP": {"roule_haut": 0.8, "roule_bas": 0.8},
    "FF": {"m": 3, "monte_bas": 1.0, "leve_haut": 0.5},
    "TH": {"m": 6, "leve_haut": 0.2},
    "DD": {"m": 5, "leve_haut": 0.3, "baisse_bas": 0.3},
    "kk": {"m": 7},
    "CH": {"m": 5, "coins": ("rond", 0.6), "avance": 0.8},
    "SS": {"m": 3, "coins": ("etire", 0.4), "leve_haut": 0.4, "baisse_bas": 0.5},
    "nn": {"m": 5, "leve_haut": 0.2},
    "RR": {"m": 5, "coins": ("rond", 0.4), "avance": 0.5},
    "aa": {"m": 16},
    "E": {"m": 9, "coins": ("etire", 0.5)},
    "I": {"m": 5, "coins": ("etire", 0.8), "baisse_bas": 0.3},
    "O": {"m": 11, "coins": ("rond", 0.8), "avance": 0.7},
    "U": {"m": 5, "coins": ("rond", 1.0), "avance": 1.0},
}


class Visage:
    """Pose les os du visage et enregistre chaque forme obtenue."""

    def __init__(self, squelette, maillage):
        self.squelette, self.maillage = squelette, maillage
        maillage.shape_key_add(name="Basis")
        self.repos = np.array([v.co for v in maillage.data.vertices])
        coin = squelette.data.bones["mouth_l"].head_local
        self._mesurer_levres(coin)

    def _mesurer_levres(self, coin: Vector) -> None:
        """Calcule, pour chaque sommet, son appartenance à chaque lèvre."""
        x, y, z = self.repos.T
        machoire = np.zeros(len(x))
        groupe = self.maillage.vertex_groups["jaw"].index
        for sommet in self.maillage.data.vertices:
            for g in sommet.groups:
                if g.group == groupe:
                    machoire[sommet.index] = g.weight
        # Fermées, les deux lèvres se touchent à la hauteur des coins de la bouche
        proche = np.exp(-((x / 0.022) ** 4)) * np.exp(-(((z - coin.z) / 0.011) ** 2))
        devant = 1 / (1 + np.exp((y - (coin.y + 0.004)) / 0.002))
        self.levres = proche * devant
        self.haut = self.levres * np.clip(1 - 2 * machoire, 0, 1)
        self.bas = self.levres * np.clip(2 * machoire - 0, 0, 1)
        self.machoire = machoire

    def _os(self, nom: str):
        return self.squelette.pose.bones[nom]

    def tourner(self, nom: str, axe: str, degres: float) -> None:
        os = self._os(nom)
        repere = os.bone.matrix_local.to_3x3()
        rotation = Matrix.Rotation(math.radians(degres), 3, axe)
        os.rotation_mode = "QUATERNION"
        os.rotation_quaternion = (
            repere.inverted() @ rotation @ repere
        ).to_quaternion() @ os.rotation_quaternion

    def deplacer(self, nom: str, dx: float, dy: float, dz: float) -> None:
        """Déplacement en millimètres, dans le repère du personnage."""
        os = self._os(nom)
        repere = os.bone.matrix_local.to_3x3()
        os.location += repere.inverted() @ (Vector((dx, dy, dz)) / 1000)

    def coin(self, cote: str, geste: str, dosage: float) -> None:
        dehors, devant, haut = COINS[geste]
        sens = 1 if cote == "l" else -1
        self.deplacer(
            f"mouth_{cote}", sens * dehors * dosage, -devant * dosage, haut * dosage
        )

    def enregistrer(self, nom: str, ajout: np.ndarray | None = None) -> None:
        """Garde la forme actuelle, plus un déplacement facultatif des sommets."""
        bpy.context.view_layer.update()
        graphe = bpy.context.evaluated_depsgraph_get()
        evalue = self.maillage.evaluated_get(graphe)
        points = np.array([v.co for v in evalue.data.vertices])
        if ajout is not None:
            points = points + ajout
        cle = self.maillage.shape_key_add(name=nom, from_mix=False)
        cle.data.foreach_set("co", points.astype(np.float32).ravel())
        cle.value = 0.0
        for os in self.squelette.pose.bones:
            os.matrix_basis = Matrix()

    def champ(self, **dosages: float) -> np.ndarray:
        """Déplacements des lèvres que les os ne savent pas faire."""
        d = lambda nom: dosages.get(nom, 0.0)  # noqa: E731
        ajout = np.zeros_like(self.repos)
        mm = 0.001
        ajout[:, 1] -= self.levres * 6 * mm * d("avance")
        ajout[:, 1] += self.haut * 3 * mm * d("roule_haut")
        ajout[:, 2] -= self.haut * 1.5 * mm * d("roule_haut")
        ajout[:, 1] += self.bas * 3 * mm * d("roule_bas")
        ajout[:, 2] += self.bas * 1.5 * mm * d("roule_bas")
        ajout[:, 2] += self.haut * 4 * mm * d("leve_haut")
        ajout[:, 2] -= self.bas * 5 * mm * d("baisse_bas")
        ajout[:, 2] += self.bas * 5 * mm * d("monte_bas")
        ajout[:, 1] += self.bas * 4 * mm * d("monte_bas")
        return ajout

    def bouche(self, nom: str, **reglages) -> None:
        self.tourner("jaw", "X", reglages.pop("m", 0))
        geste, dosage = reglages.pop("coins", ("rond", 0))
        for cote in "lr":
            self.coin(cote, geste, dosage)
        self.enregistrer(nom, self.champ(**reglages))

    def un_cote(self, cote: str) -> np.ndarray:
        """1 du côté demandé, 0 de l'autre, avec un passage doux au milieu."""
        sens = 1 if cote == "l" else -1
        return 1 / (1 + np.exp(-sens * self.repos[:, 0:1] / 0.004))

    def creer_tout(self) -> None:
        for nom, reglages in VISEMES.items():
            self.bouche(f"viseme_{nom}", **reglages)

        self.bouche("jawOpen", m=20)
        self.deplacer("jaw", 0, -4, 0)
        self.enregistrer("jawForward")
        for nom, sens in (("Left", 1), ("Right", -1)):
            self.deplacer("jaw", 4 * sens, 0, 0)
            self.enregistrer(f"jaw{nom}")
        # La forme se combine avec jawOpen : elle remonte la lèvre du bas
        self.bouche("mouthClose", monte_bas=0.8, roule_haut=0.3)
        self.bouche("mouthFunnel", m=4, coins=("rond", 0.6), avance=0.8)
        self.bouche("mouthPucker", coins=("rond", 1.0), avance=1.0)
        self.bouche("mouthRollLower", roule_bas=1.0)
        self.bouche("mouthRollUpper", roule_haut=1.0)
        self.bouche("mouthShrugLower", monte_bas=0.4, avance=0.2)
        self.bouche("mouthShrugUpper", leve_haut=0.4, avance=0.2)
        for nom, sens in (("Left", 1), ("Right", -1)):
            for cote in "lr":
                self.deplacer(f"mouth_{cote}", 5 * sens, 0, 0)
            ajout = np.zeros_like(self.repos)
            ajout[:, 0] = self.levres * 0.005 * sens
            self.enregistrer(f"mouth{nom}", ajout)

        for nom, cote in (("Left", "l"), ("Right", "r")):
            for forme, geste, dosage in (
                ("Smile", "sourire", 1.0),
                ("Frown", "triste", 1.0),
                ("Dimple", "etire", 0.5),
                ("Stretch", "etire_bas", 1.0),
            ):
                self.coin(cote, geste, dosage)
                self.enregistrer(f"mouth{forme}{nom}")
            moitie = self.un_cote(cote)
            self.enregistrer(
                f"mouthPress{nom}", self.champ(roule_haut=0.6, roule_bas=0.6) * moitie
            )
            self.enregistrer(f"mouthLowerDown{nom}", self.champ(baisse_bas=1.0) * moitie)
            self.enregistrer(f"mouthUpperUp{nom}", self.champ(leve_haut=1.0) * moitie)

            # Yeux et sourcils
            for forme, degres in (("Blink", 52), ("Squint", 14), ("Wide", -9)):
                self.tourner(f"eyelid_{cote}", "X", degres)
                self.enregistrer(f"eye{forme}{nom}")
            dehors = 1 if cote == "l" else -1
            for forme, axe, degres in (
                ("LookDown", "X", 22),
                ("LookUp", "X", -18),
                ("LookOut", "Z", 26 * dehors),
                ("LookIn", "Z", -26 * dehors),
            ):
                self.tourner(f"eye_{cote}", axe, degres)
                if forme == "LookDown":
                    self.tourner(f"eyelid_{cote}", "X", 14)
                self.enregistrer(f"{'eye' + forme}{nom}")
            self.deplacer(f"eyebrow_{cote}", -1.5 * dehors, 0, -5)
            self.enregistrer(f"browDown{nom}")
            self.deplacer(f"eyebrow_{cote}", 0, 0, 6)
            self.enregistrer(f"browOuterUp{nom}")

            # Claudia n'a pas d'os pour ces formes : elles restent sans effet
            self.enregistrer(f"cheekSquint{nom}")
            self.enregistrer(f"noseSneer{nom}")

        # L'intérieur des sourcils monte plus que l'extérieur : air triste ou surpris
        for cote in "lr":
            self.deplacer(f"eyebrow_{cote}", 0, 0, 7)
        bpy.context.view_layer.update()
        graphe = bpy.context.evaluated_depsgraph_get()
        leve = np.array([v.co for v in self.maillage.evaluated_get(graphe).data.vertices])
        for os in self.squelette.pose.bones:
            os.matrix_basis = Matrix()
        poids = np.exp(-((self.repos[:, 0:1] / 0.03) ** 2))
        self.enregistrer("browInnerUp", (leve - self.repos) * poids)
        self.enregistrer("cheekPuff")
        self.enregistrer("tongueOut")
