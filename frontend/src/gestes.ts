import {
  type AnimationClip,
  type Interpolant,
  type Object3D,
  Quaternion,
  Vector3,
} from "three";

// Temps de passage en douceur d'un mouvement au suivant, en secondes
const FONDU = 0.8;

// Mesures par seconde de la force de la voix et des mouvements, pour les comparer
export const MESURES = 10;

// Pour la tête, le geste s'ajoute au regard de TalkingHead vers l'étudiant.
// Le reste du corps, lui, suit entièrement le geste.
const OS_AJOUTES = new Set(["Neck", "Head"]);

const BRAS = ["LeftArm", "LeftForeArm", "RightArm", "RightForeArm"];

/** Passe de 0 à 1 sans départ ni arrêt brusque. */
export function adoucir(x: number): number {
  const borne = Math.min(1, Math.max(0, x));
  return borne * borne * (3 - 2 * borne);
}

/** Force de la voix, mesurée dix fois par seconde. */
export function mesurerVoix(son: AudioBuffer): number[] {
  const signal = son.getChannelData(0);
  const pas = Math.floor(son.sampleRate / MESURES);
  const forces: number[] = [];
  for (let i = 0; i < signal.length; i += pas) {
    const bloc = signal.subarray(i, i + pas);
    forces.push(Math.sqrt(bloc.reduce((s, x) => s + x * x, 0) / bloc.length));
  }
  return forces;
}

/** Ressemblance de deux courbes : 1 si elles montent et descendent ensemble. */
function ressemblance(a: number[], b: number[]): number {
  const n = Math.min(a.length, b.length);
  const moyenne = (v: number[]) => v.slice(0, n).reduce((s, x) => s + x, 0) / n;
  const [ma, mb] = [moyenne(a), moyenne(b)];
  let [ab, aa, bb] = [0, 0, 0];
  for (let i = 0; i < n; i++) {
    ab += (a[i] - ma) * (b[i] - mb);
    aa += (a[i] - ma) ** 2;
    bb += (b[i] - mb) ** 2;
  }
  return ab / Math.sqrt(aa * bb || 1);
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

/** Un enregistrement du fichier GLB, prêt à être lu à n'importe quel instant. */
class Enregistrement {
  readonly duree: number;
  /** Vitesse des bras, mesurée dix fois par seconde. */
  readonly elan: number[];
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
    this.elan = this.mesurerElan();
  }

  private poseBras(temps: number): Quaternion[] {
    return this.pistes
      .filter(({ os }) => BRAS.includes(os.name))
      .map(({ valeurs }) => new Quaternion().fromArray(valeurs.evaluate(temps)));
  }

  private mesurerElan(): number[] {
    const elan: number[] = [];
    let avant = this.poseBras(0);
    for (let i = 1; i <= this.duree * MESURES; i++) {
      const pose = this.poseBras(i / MESURES);
      elan.push(pose.reduce((s, q, k) => s + q.angleTo(avant[k]), 0));
      avant = pose;
    }
    return elan;
  }

  /** Écart moyen, en radians, entre les bras actuels et ceux de l'instant donné. */
  ecartBras(temps: number): number {
    const bras = this.pistes.filter(({ os }) => BRAS.includes(os.name));
    const pose = this.poseBras(temps);
    const total = pose.reduce(
      (s, q, k) => s + q.angleTo(bras[k].os.quaternion),
      0,
    );
    return total / bras.length;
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

interface Extrait {
  source: Enregistrement;
  // Seconde de l'enregistrement par laquelle il commence
  depart: number;
}

interface EnCours extends Extrait {
  debut: number;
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
  // Un geste a une ou plusieurs versions : « expliquer », « expliquer_2 »…
  private versions = new Map<string, Enregistrement[]>();
  private repos: Enregistrement;
  private recents: (Extrait & { secondes: number })[] = [];
  private enCours: EnCours[] = [];
  // Fin d'un passage plus long que son geste
  private suite: { debut: number; voix: number[] } | null = null;

  constructor(clips: AnimationClip[], squelette: Object3D) {
    const repos = clips.find((clip) => clip.name === "repos");
    if (!repos) throw new Error("Le personnage n'a pas de geste « repos »");
    for (const clip of clips) {
      const nom = clip.name.split("_")[0];
      const source = new Enregistrement(clip, squelette, repos);
      this.versions.set(nom, [...(this.versions.get(nom) ?? []), source]);
    }
    this.repos = this.versions.get("repos")![0];
  }

  /** Commence un geste. « voix » est la force de la voix pendant le passage. */
  commencer(nom: string, maintenant: number, voix: number[]) {
    this.arreter(maintenant);
    const versions = this.versions.get(nom);
    if (!versions || nom === "repos") return;
    const secondes = voix.length / MESURES;
    const extrait =
      nom === "expliquer"
        ? this.accorder(versions, voix)
        : { source: this.varier(versions), depart: 0 };
    const reste = extrait.source.duree - extrait.depart - FONDU;
    // « Bonjour » dure moins d'une seconde : le bras n'aurait pas le temps de se lever
    const duree = nom === "saluer" ? reste : Math.min(secondes, reste);
    this.enCours.push({
      ...extrait,
      debut: maintenant,
      arret: maintenant + duree,
    });
    this.recents = [{ ...extrait, secondes: duree }, ...this.recents].slice(0, 6);
    // Le professeur parle encore après son geste : il continue d'expliquer
    if (secondes - duree > 1.5) {
      const debut = maintenant + duree;
      this.suite = { debut, voix: voix.slice(Math.floor(duree * MESURES)) };
    }
  }

  /** Le passage continue avec une nouvelle phrase : le geste aussi. */
  prolonger(maintenant: number, voix: number[]) {
    const secondes = voix.length / MESURES;
    const geste = this.enCours.at(-1);
    this.suite = null;
    if (!geste || maintenant >= geste.arret) {
      this.commencer("expliquer", maintenant, voix);
      return;
    }
    const reste =
      geste.debut + geste.source.duree - geste.depart - FONDU - maintenant;
    const duree = Math.min(secondes, Math.max(reste, 0));
    geste.arret = Math.max(geste.arret, maintenant + duree);
    if (secondes - duree > 1.5) {
      this.suite = {
        debut: maintenant + duree,
        voix: voix.slice(Math.floor(duree * MESURES)),
      };
    }
  }

  /** Prend la version la moins récemment jouée. */
  private varier(versions: Enregistrement[]): Enregistrement {
    const age = (v: Enregistrement) => {
      const rang = this.recents.findIndex(({ source }) => source === v);
      return rang < 0 ? Infinity : rang;
    };
    return versions.reduce((a, b) => (age(b) > age(a) ? b : a));
  }

  /**
   * Cherche, dans les enregistrements, l'extrait qui va le mieux avec la voix :
   * des bras qui s'animent sur les mots forts, un départ proche de la pose
   * actuelle, et pas un extrait déjà vu.
   */
  private accorder(versions: Enregistrement[], voix: number[]): Extrait {
    let meilleur: Extrait = { source: versions[0], depart: 0 };
    let record = -Infinity;
    for (const source of versions) {
      const { elan } = source;
      const moyenne = elan.reduce((s, x) => s + x, 0) / elan.length;
      const n = Math.min(voix.length, elan.length - FONDU * MESURES);
      for (let i = 0; i + n + FONDU * MESURES <= elan.length; i += 2) {
        const extrait = elan.slice(i, i + n);
        const vivacite = extrait.reduce((s, x) => s + x, 0) / n / moyenne;
        const depart = i / MESURES;
        const fin = depart + n / MESURES;
        const dejaVu = this.recents.some(
          (r) =>
            r.source === source &&
            r.depart < fin &&
            depart < r.depart + r.secondes,
        );
        const note =
          ressemblance(extrait, voix) +
          0.4 * Math.min(1, vivacite) -
          0.5 * source.ecartBras(depart) -
          (dejaVu ? 0.8 : 0);
        if (note > record) {
          record = note;
          meilleur = { source, depart };
        }
      }
    }
    return meilleur;
  }

  /** Efface en douceur les gestes en cours. */
  arreter(maintenant: number) {
    this.suite = null;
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
    for (const { source, debut, depart, arret } of this.enCours) {
      const entree = adoucir((maintenant - debut) / FONDU);
      const sortie = 1 - adoucir((maintenant - arret) / FONDU);
      const temps = Math.min(depart + maintenant - debut, source.duree);
      source.appliquer(temps, entree * sortie);
    }
    // Après la pose de cette image, pour comparer avec les bras tels qu'on les voit
    if (this.suite && maintenant >= this.suite.debut) {
      this.commencer("expliquer", maintenant, this.suite.voix);
    }
  }
}
