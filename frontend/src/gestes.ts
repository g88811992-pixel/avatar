import {
  type AnimationClip,
  type Interpolant,
  type Object3D,
  Quaternion,
  Vector3,
} from "three";

// Temps de passage en douceur d'un mouvement au suivant, en secondes
const FONDU = 0.8;

// Pour la tête, le geste s'ajoute au regard de TalkingHead vers l'étudiant.
// Le reste du corps, lui, suit entièrement le geste.
const OS_AJOUTES = new Set(["Neck", "Head"]);

/** Passe de 0 à 1 sans départ ni arrêt brusque. */
export function adoucir(x: number): number {
  const borne = Math.min(1, Math.max(0, x));
  return borne * borne * (3 - 2 * borne);
}

/** Le geste « repos » commence debout et droit : c'est la pose neutre. */
function poseNeutre(repos: AnimationClip, nom: string): Quaternion {
  const piste = repos.tracks.find((p) => p.name === nom)!;
  return new Quaternion().fromArray(piste.values).invert();
}

interface Piste {
  os: Object3D;
  valeurs: Interpolant;
  // Inverse de la pose neutre, pour les os dont le geste s'ajoute
  neutre: Quaternion | null;
}

/** Un geste du fichier GLB, prêt à être lu à n'importe quel instant. */
class Geste {
  readonly duree: number;
  private pistes: Piste[] = [];
  // Le bassin se déplace aussi : le poids passe d'une jambe à l'autre
  private bassin: { os: Object3D; valeurs: Interpolant } | null = null;

  constructor(clip: AnimationClip, squelette: Object3D, repos: AnimationClip) {
    this.duree = clip.duration;
    for (const piste of clip.tracks) {
      const [nom, propriete] = piste.name.split(".");
      const os = squelette.getObjectByName(nom);
      if (os && nom === "Hips" && propriete === "position") {
        const valeurs = piste.InterpolantFactoryMethodLinear(new Float32Array(3));
        this.bassin = { os, valeurs };
      }
      if (!os || propriete !== "quaternion") continue;
      this.pistes.push({
        os,
        valeurs: piste.InterpolantFactoryMethodLinear(new Float32Array(4)),
        neutre: OS_AJOUTES.has(nom) ? poseNeutre(repos, piste.name) : null,
      });
    }
  }

  /** Mélange le geste à la pose actuelle. Poids 0 : aucun effet, 1 : le geste seul. */
  appliquer(temps: number, poids: number) {
    const cible = new Quaternion();
    for (const { os, valeurs, neutre } of this.pistes) {
      cible.fromArray(valeurs.evaluate(temps));
      if (neutre) cible.premultiply(neutre).premultiply(os.quaternion);
      os.quaternion.slerp(cible, poids);
    }
    if (this.bassin) {
      const { os, valeurs } = this.bassin;
      os.position.lerp(new Vector3().fromArray(valeurs.evaluate(temps)), poids);
    }
  }
}

interface EnCours {
  geste: Geste;
  debut: number;
  // Seconde de l'enregistrement par laquelle il commence
  depart: number;
  // Instant où le geste commence à s'effacer
  arret: number;
}

/**
 * Enchaîne les gestes par-dessus la pose de TalkingHead.
 *
 * Son propre lecteur (playAnimation) coupe net le geste précédent : le bras
 * sautait d'une pose à l'autre. Ici, chaque geste recouvre le précédent peu à peu.
 */
export class Gestuelle {
  private gestes: Map<string, Geste>;
  private repos: Geste;
  // Où reprendre « expliquer » : le professeur ne refait pas toujours le même geste
  private reprise = 0;
  private enCours: EnCours[] = [];

  constructor(clips: AnimationClip[], squelette: Object3D) {
    const repos = clips.find((clip) => clip.name === "repos");
    if (!repos) throw new Error("Le personnage n'a pas de geste « repos »");
    this.gestes = new Map(
      clips.map((clip) => [clip.name, new Geste(clip, squelette, repos)]),
    );
    this.repos = this.gestes.get("repos")!;
  }

  /** Commence un geste. « secondes » est la durée du passage parlé. */
  commencer(nom: string, maintenant: number, secondes: number) {
    this.arreter(maintenant);
    const geste = this.gestes.get(nom);
    if (!geste || geste === this.repos) return;
    let depart = 0;
    if (nom === "expliquer") {
      if (this.reprise + secondes + FONDU > geste.duree) this.reprise = 0;
      depart = this.reprise;
      this.reprise += secondes;
    }
    this.enCours.push({
      geste,
      debut: maintenant,
      depart,
      arret: maintenant + Math.min(secondes, geste.duree - depart - FONDU),
    });
  }

  /** Efface en douceur les gestes en cours. */
  arreter(maintenant: number) {
    for (const element of this.enCours) {
      element.arret = Math.min(element.arret, maintenant);
    }
  }

  /** À appeler à chaque image, après la pose de TalkingHead. */
  animer(maintenant: number) {
    // L'enregistrement finit comme il commence : la boucle ne se voit pas
    this.repos.appliquer(maintenant % this.repos.duree, 1);
    this.enCours = this.enCours.filter(
      ({ arret }) => maintenant < arret + FONDU,
    );
    for (const { geste, debut, depart, arret } of this.enCours) {
      const entree = adoucir((maintenant - debut) / FONDU);
      const sortie = 1 - adoucir((maintenant - arret) / FONDU);
      const temps = Math.min(depart + maintenant - debut, geste.duree);
      geste.appliquer(temps, entree * sortie);
    }
  }
}
