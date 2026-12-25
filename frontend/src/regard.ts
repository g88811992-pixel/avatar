import { type Camera, MathUtils, type Object3D, Vector3 } from "three";

// Rotation de l'œil, en degrés, quand la forme du visage est à 1 (mesurée sur l'avatar)
const DEGRES = { In: 32, Out: 42.5, Up: 21.4, Down: 23.5 };

// Part de l'écart corrigée par la tête, limite en degrés, et lenteur en secondes.
// Assez lent pour garder les petits hochements des gestes
const PART_TETE = 0.8;
const LIMITE_TETE = 40;
const LENTEUR_TETE = 0.3;
const LENTEUR_YEUX = 0.04;

// Un regard parfaitement fixe paraît mort : il bouge d'un degré, comme le nôtre
const TREMBLEMENT = 1;

// Coups d'œil liés à un geste : le professeur regarde ce qu'il montre, puis
// revient à l'étudiant. Direction en degrés (lacet, tangage), début et fin en secondes
export const COUPS_D_OEIL: Record<string, CoupDOeil> = {
  montrer: { lacet: -35, tangage: -5, debut: 0.2, fin: 1.3 },
  reflechir: { lacet: 15, tangage: 14, debut: 0.4, fin: 1.6 },
};

interface CoupDOeil {
  lacet: number;
  tangage: number;
  debut: number;
  fin: number;
}

type Formes = Record<string, { realtime: number | null; needsUpdate: boolean }>;

/** Angles, en degrés, entre l'avant d'un os et une cible. */
function angles(os: Object3D, cible: Vector3): [number, number] {
  const vers = os.worldToLocal(cible.clone());
  return [
    MathUtils.radToDeg(Math.atan2(vers.x, vers.z)),
    MathUtils.radToDeg(Math.atan2(vers.y, Math.hypot(vers.x, vers.z))),
  ];
}

function tourner(os: Object3D, lacet: number, tangage: number) {
  os.rotateY(MathUtils.degToRad(lacet));
  os.rotateX(-MathUtils.degToRad(tangage));
}

/**
 * Dirige la tête et les yeux vers la caméra, donc vers l'étudiant.
 *
 * TalkingHead le fait aussi, mais sans tenir compte du buste ni de nos gestes :
 * dès que le corps tournait, les yeux visaient à côté.
 */
export class Regard {
  private cou: Object3D;
  private tete: Object3D;
  private yeux: { os: Object3D; cote: "Left" | "Right" }[];
  private correction = [0, 0];
  private ecart = [0, 0];
  private tremblement = [0, 0];
  private prochainTremblement = 0;
  private coup: (CoupDOeil & { depuis: number }) | null = null;

  constructor(
    squelette: Object3D,
    private camera: Camera,
    private formes: Formes,
  ) {
    const os = (nom: string) => squelette.getObjectByName(nom)!;
    this.cou = os("Neck");
    this.tete = os("Head");
    this.yeux = [
      { os: os("LeftEye"), cote: "Left" },
      { os: os("RightEye"), cote: "Right" },
    ];
  }

  /** Prépare le coup d'œil du geste qui commence, s'il en a un. */
  commencer(geste: string, maintenant: number) {
    const coup = COUPS_D_OEIL[geste];
    this.coup = coup ? { ...coup, depuis: maintenant } : null;
  }

  /** À appeler à chaque image, après les gestes. */
  animer(maintenant: number, ecoule: number) {
    const cible = this.camera.getWorldPosition(new Vector3());
    const [lacet, tangage] = this.detour(maintenant);
    const pasTete = 1 - Math.exp(-ecoule / LENTEUR_TETE);
    const pasYeux = 1 - Math.exp(-ecoule / LENTEUR_YEUX);

    this.tete.updateWorldMatrix(true, false);
    angles(this.tete, cible).forEach((angle, i) => {
      // La tête accompagne le coup d'œil à moitié : les yeux font le reste
      const voulu = (angle + [lacet, tangage][i] / 2) * PART_TETE;
      const borne = MathUtils.clamp(voulu, -LIMITE_TETE, LIMITE_TETE);
      this.correction[i] += (borne - this.correction[i]) * pasTete;
    });
    // Le cou prend une partie du mouvement, comme chez une vraie personne
    tourner(this.cou, this.correction[0] * 0.4, this.correction[1] * 0.4);
    tourner(this.tete, this.correction[0] * 0.6, this.correction[1] * 0.6);

    if (maintenant >= this.prochainTremblement) {
      this.tremblement = [0, 1].map(() => (Math.random() * 2 - 1) * TREMBLEMENT);
      this.prochainTremblement = maintenant + 0.6 + Math.random() * 1.6;
    }
    const but = [lacet + this.tremblement[0], tangage + this.tremblement[1]];
    this.ecart = this.ecart.map((e, i) => e + (but[i] - e) * pasYeux);

    // TalkingHead baisse les yeux au hasard, jusqu'à 12° : c'est nous qui décidons
    this.regler("eyesLookDown", 0);
    this.regler("eyesLookUp", 0);
    for (const { os, cote } of this.yeux) {
      os.updateWorldMatrix(true, false);
      const [x, y] = angles(os, cible);
      const horizontal = x + this.ecart[0];
      const vertical = y + this.ecart[1];
      // Un angle positif va vers la gauche du professeur
      const dehors = cote === "Left" ? horizontal : -horizontal;
      this.regler(`eyeLookOut${cote}`, dehors / DEGRES.Out);
      this.regler(`eyeLookIn${cote}`, -dehors / DEGRES.In);
      this.regler(`eyeLookUp${cote}`, vertical / DEGRES.Up);
      this.regler(`eyeLookDown${cote}`, -vertical / DEGRES.Down);
    }
  }

  private detour(maintenant: number): [number, number] {
    if (!this.coup) return [0, 0];
    const t = maintenant - this.coup.depuis;
    if (t > this.coup.fin) this.coup = null;
    else if (t >= this.coup.debut) return [this.coup.lacet, this.coup.tangage];
    return [0, 0];
  }

  private regler(nom: string, valeur: number) {
    this.formes[nom].realtime = MathUtils.clamp(valeur, 0, 1);
    this.formes[nom].needsUpdate = true;
  }
}
