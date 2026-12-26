import { TalkingHead } from "@met4citizen/talkinghead";
import { useEffect, useMemo, useRef, useState } from "react";
import { adoucir, Gestuelle, mesurerVoix } from "./gestes";
import type { FormeLevres, MessageAudio, PassageParle } from "./messages";
import { Regard } from "./regard";

export const CHARGEMENT = "Chargement de l'avatar…";
const PERSONNAGE = "/avatar/professeur.glb";

// Émotion du backend, puis humeur de TalkingHead
const HUMEURS: Record<PassageParle["emotion"], string> = {
  neutre: "neutral",
  joie: "joie",
  tristesse: "tristesse",
  surprise: "surprise",
};

// Expressions réglées pour ce personnage avec les formes de son visage (0 à 1)
const VISAGES: Record<string, Record<string, number>> = {
  // Un léger sourire : au repos, son visage paraît sévère
  neutral: { mouthSmileLeft: 0.2, mouthSmileRight: 0.2 },
  joie: {
    mouthSmileLeft: 0.75,
    mouthSmileRight: 0.75,
    cheekSquintLeft: 0.4,
    cheekSquintRight: 0.4,
    browInnerUp: 0.2,
  },
  tristesse: {
    browInnerUp: 0.9,
    mouthFrownLeft: 0.6,
    mouthFrownRight: 0.6,
  },
  surprise: {
    browInnerUp: 0.8,
    browOuterUpLeft: 0.8,
    browOuterUpRight: 0.8,
    eyeWideLeft: 0.7,
    eyeWideRight: 0.7,
    jawOpen: 0.12,
  },
};

// Formes du visage commandées par l'émotion
const FORMES_VISAGE = [
  ...new Set(Object.values(VISAGES).flatMap((v) => Object.keys(v))),
];

// Temps pour faire l'essentiel (63 %) du chemin vers une nouvelle expression, en
// secondes. Laissé à TalkingHead, un sourire n'était pas arrivé après 3 secondes.
const VITESSE_EMOTION = 0.25;

// Une seule posture, debout et droite : TalkingHead en changeait au hasard, avec
// la main sur la hanche ou un demi-tour. Le buste et les bras vivent par les gestes.
const POSTURE = {
  name: "pose",
  delay: [10000, 20000],
  vs: { pose: ["straight"] },
};

// Ouverture de la bouche pour chaque son. Fermée (« p », « f ») : forme complète
const FORCES: Record<string, number> = {
  PP: 1,
  FF: 1,
  aa: 0.75,
  E: 0.65,
  I: 0.65,
  O: 0.75,
  U: 0.8,
  CH: 0.7,
  SS: 0.55,
  DD: 0.45,
  nn: 0.45,
  kk: 0.35,
  RR: 0.35,
};

// Demi-durée du passage d'une forme de bouche à la suivante, en millisecondes
const TRANSITION_MS = 40;

// La bouche se place juste avant le son, comme chez une vraie personne. Cela
// compense aussi le temps d'affichage de l'image à l'écran.
const ANTICIPATION_MS = 40;

const PAUSE_ENTRE_PASSAGES = 0.15;
const PAUSE_ENTRE_PHRASES = 0.25;
// Temps laissé à l'écho de la voix dans la pièce, avant d'écouter l'étudiant
const ECHO = 0.2;
const HORLOGE_FIGEE_MS = 700;
// Une seconde de voix faible, ajoutée à une phrase qui a une suite
const ATTENTE = new Array<number>(10).fill(0);
// Temps pendant lequel l'émotion reste sur le visage après le dernier mot
const RETOUR_AU_CALME = 0.8;

/** Une phrase du son. Un passage en contient une ou plusieurs. */
interface Phrase {
  passage: number;
  // Instants sur l'horloge du son, en secondes
  debut: number;
  fin: number;
  levres: FormeLevres[];
  // Force de la voix, pour accorder les gestes aux mots forts
  voix: number[];
  geste: PassageParle["geste"];
  emotion: PassageParle["emotion"];
  source: AudioBufferSourceNode;
  commence: boolean;
}

/** Le professeur : le son entendu commande les lèvres, le geste et l'émotion. */
class Avatar {
  private contexte = new AudioContext();
  // Vides tant que le personnage n'est pas chargé
  private tete: TalkingHead | null = null;
  private gestuelle: Gestuelle | null = null;
  private regard: Regard | null = null;
  private file: Promise<void> = Promise.resolve();
  // Change à chaque coupure : un son demandé avant n'est plus joué
  private tour = 0;
  private muet = true;
  private phrases: Phrase[] = [];
  // Phrases reçues dont le son n'est pas encore prêt
  private enAttente = 0;
  // Passage dont le geste est en cours
  private passage = -1;
  // Dernier instant du son, et quand il a changé (en millisecondes de la page)
  private horloge = { temps: -1, vue: 0 };
  private humeur = HUMEURS.neutre;
  private visage: Record<string, number> = {};
  // Temps du corps, en secondes. Il avance aussi avant le premier son, que le
  // navigateur bloque jusqu'au premier clic
  private temps = 0;

  /** Charge le personnage une fois. Rend la fonction qui le retire. */
  charger(cadre: HTMLElement, surEtat: (texte: string) => void): () => void {
    let retire = false;
    let tete: TalkingHead | undefined;
    const ouvrir = async () => {
      tete = new TalkingHead(cadre, {
        audioCtx: this.contexte,
        // Les lèvres et la voix viennent du backend
        lipsyncModules: [],
        ttsEndpoint: "N/A",
        // Appelé à chaque image, après la pose et avant le visage
        update: (ms: number) => this.animer(ms / 1000),
        // Fluidité des gestes : autant d'images que l'écran, jusqu'à 60
        modelFPS: 60,
        // Le regard est à nous (voir regard.ts) : pas de mouvement au hasard
        avatarIdleEyeContact: 0,
        avatarIdleHeadMove: 0,
        cameraView: "upper",
        cameraRotateEnable: false,
        // Recul suffisant pour voir les mains
        cameraDistance: 1.2,
        cameraY: 0.72,
        // Lumière douce : la chemise blanche garde ses plis
        lightAmbientIntensity: 0.4,
        lightDirectIntensity: 14,
      });
      const calme = tete.animMoods.neutral;
      const anims = calme.anims.map((anim) =>
        anim.name === "pose" ? POSTURE : anim,
      );
      for (const [nom, baseline] of Object.entries(VISAGES)) {
        tete.animMoods[nom] = { ...calme, anims, baseline };
      }
      await tete.showAvatar({
        url: PERSONNAGE,
        body: "F",
        avatarMood: "neutral",
        // Baisse un peu le menton, trop haut dans la pose de TalkingHead
        baseline: { headRotateX: 0.12 },
      });
      if (retire) return;
      this.gestuelle = new Gestuelle(tete.animations, tete.armature);
      this.regard = new Regard(tete.armature, tete.camera, tete.mtAvatar);
      this.tete = tete;
      surEtat("");
    };
    surEtat(CHARGEMENT);
    ouvrir().catch((erreur) => {
      if (retire) return;
      console.error("Avatar illisible", erreur);
      surEtat("Avatar introuvable (voir ETAPE-8.md). La voix reste disponible.");
    });
    return () => {
      retire = true;
      this.tete = null;
      this.gestuelle = null;
      this.regard = null;
      tete?.dispose();
      cadre.replaceChildren();
    };
  }

  /** Prévient quand le navigateur bloque ou autorise le son. */
  suivreSon(surBlocage: (bloque: boolean) => void): () => void {
    const prevenir = () => surBlocage(this.contexte.state !== "running");
    prevenir();
    this.contexte.addEventListener("statechange", prevenir);
    return () => this.contexte.removeEventListener("statechange", prevenir);
  }

  /** À appeler pendant un clic : le navigateur en exige un pour autoriser le son. */
  reveiller() {
    void this.contexte.resume();
  }

  /**
   * Vrai tant que la voix joue : le micro ne doit pas l'entendre. Se lit sur
   * l'horloge du son, car l'image s'arrête quand la page est cachée ou réduite.
   */
  parle(): boolean {
    this.surveillerHorloge();
    const fin = this.phrases.at(-1)?.fin;
    return (
      this.enAttente > 0 || (fin !== undefined && this.heure() < fin + ECHO)
    );
  }

  /** Arrête la voix et refuse la suite de l'ancienne réponse. */
  couper() {
    this.reveiller();
    this.tour += 1;
    this.muet = true;
    this.phrases.forEach(({ source }) => source.stop());
    this.phrases = [];
    this.gestuelle?.arreter(this.temps);
    this.ressentir(HUMEURS.neutre);
  }

  /** Accepte le son d'une nouvelle réponse. */
  autoriser() {
    this.muet = false;
    this.passage = -1;
  }

  /** Ajoute une phrase à la suite des précédentes. */
  dire(
    { passage, suite, wav, levres }: MessageAudio,
    { geste, emotion }: PassageParle,
  ) {
    if (this.muet) return;
    const tour = this.tour;
    this.enAttente += 1;
    this.file = this.file
      .then(async () => {
        const octets = Uint8Array.from(atob(wav), (c) => c.charCodeAt(0));
        const son = await this.contexte.decodeAudioData(octets.buffer);
        if (tour !== this.tour) return;
        const source = this.contexte.createBufferSource();
        source.buffer = son;
        source.connect(this.contexte.destination);
        const precedente = this.phrases.at(-1);
        const pause =
          precedente?.passage === passage
            ? PAUSE_ENTRE_PHRASES
            : PAUSE_ENTRE_PASSAGES;
        const debut = Math.max(
          this.contexte.currentTime + 0.05,
          (precedente?.fin ?? 0) + pause,
        );
        source.start(debut);
        const fin = debut + son.duration;
        const voix = mesurerVoix(son);
        // Le geste tient pendant la pause qui sépare deux phrases
        if (suite) voix.push(...ATTENTE);
        this.phrases.push({
          passage, debut, fin, levres, geste, emotion, source, voix,
          commence: false,
        });
      })
      .catch((erreur) => console.error("Phrase illisible", erreur))
      .finally(() => {
        this.enAttente -= 1;
      });
  }

  /**
   * Horloge unique : l'instant du son que l'étudiant entend maintenant.
   * Le casque ou les haut-parleurs ajoutent un retard, que le navigateur mesure.
   */
  private heure(): number {
    return this.contexte.currentTime - (this.contexte.outputLatency || 0);
  }

  /**
   * Chrome laisse parfois l'horloge du son figée, en la disant en marche : l'avatar
   * reste muet et l'appel attend une réponse qui ne finit jamais. On la relance.
   */
  private surveillerHorloge() {
    const { currentTime, state } = this.contexte;
    const maintenant = performance.now();
    if (currentTime !== this.horloge.temps || state !== "running") {
      this.horloge = { temps: currentTime, vue: maintenant };
    } else if (maintenant - this.horloge.vue > HORLOGE_FIGEE_MS) {
      this.horloge.vue = maintenant;
      console.warn("Horloge du son figée : relance");
      void this.contexte.suspend().then(() => this.contexte.resume());
    }
  }

  private ressentir(humeur: string) {
    if (!this.tete || humeur === this.humeur) return;
    this.humeur = humeur;
    this.tete.setMood(humeur);
  }

  /** Accorde le geste, l'émotion et les lèvres au son, à chaque image. */
  private animer(ecoule: number) {
    if (!this.tete || !this.gestuelle || !this.regard) return;
    this.temps += ecoule;
    this.surveillerHorloge();
    const heure = this.heure();
    const phrase = this.phrases.find(
      ({ debut, fin }) => heure >= debut && heure < fin,
    );
    const fin = this.phrases.at(-1)?.fin;
    if (fin && heure > fin + RETOUR_AU_CALME) {
      this.phrases = [];
      this.ressentir(HUMEURS.neutre);
    }
    this.gestuelle.animer(this.temps);
    if (phrase && !phrase.commence) {
      phrase.commence = true;
      if (phrase.passage !== this.passage) {
        this.passage = phrase.passage;
        this.gestuelle.commencer(phrase.geste, this.temps, phrase.voix);
        this.regard.commencer(phrase.geste, this.temps);
        this.ressentir(HUMEURS[phrase.emotion]);
      } else if (phrase.geste !== "repos") {
        this.gestuelle.prolonger(this.temps, phrase.voix);
      }
    }
    this.regard.animer(this.temps, ecoule);
    this.bougerVisage(this.tete, ecoule);
    this.bougerLevres(
      this.tete,
      phrase?.levres ?? [],
      phrase ? (heure - phrase.debut) * 1000 + ANTICIPATION_MS : 0,
    );
  }

  /** Rapproche le visage de l'émotion en cours, un peu à chaque image. */
  private bougerVisage(tete: TalkingHead, ecoule: number) {
    const pas = 1 - Math.exp(-ecoule / VITESSE_EMOTION);
    for (const nom of FORMES_VISAGE) {
      const but = VISAGES[this.humeur][nom] ?? 0;
      const avant = this.visage[nom] ?? 0;
      this.visage[nom] = avant + (but - avant) * pas;
      const forme = tete.mtAvatar[nom];
      forme.realtime = this.visage[nom];
      forme.needsUpdate = true;
    }
  }

  private bougerLevres(tete: TalkingHead, levres: FormeLevres[], ms: number) {
    const poids: Record<string, number> = {};
    // Part de la forme dont le début (ou la fin) est à l'instant « limite »
    const part = (limite: number) =>
      adoucir((ms - limite + TRANSITION_MS) / (2 * TRANSITION_MS));
    for (const { viseme, debut, fin } of levres) {
      if (ms < debut - TRANSITION_MS || ms > fin + TRANSITION_MS) continue;
      poids[viseme] = (poids[viseme] ?? 0) + part(debut) - part(fin);
    }
    for (const [viseme, force] of Object.entries(FORCES)) {
      const forme = tete.mtAvatar[`viseme_${viseme}`];
      // Sans valeur imposée, TalkingHead ramène la bouche au repos
      forme.realtime = levres.length ? force * (poids[viseme] ?? 0) : null;
      forme.needsUpdate = true;
    }
  }
}

export function useAvatar() {
  const avatar = useMemo(() => new Avatar(), []);
  const cadre = useRef<HTMLDivElement>(null);
  const [chargement, setChargement] = useState(CHARGEMENT);
  const [sonBloque, setSonBloque] = useState(true);

  useEffect(() => avatar.charger(cadre.current!, setChargement), [avatar]);

  useEffect(() => avatar.suivreSon(setSonBloque), [avatar]);

  // Le navigateur n'autorise le son qu'après un premier geste dans la page. Une
  // phrase déjà reçue attend sur l'horloge du son, puis part à cet instant
  useEffect(() => {
    const gestes = ["pointerdown", "click", "keydown"];
    const reveiller = () => avatar.reveiller();
    gestes.forEach((g) => window.addEventListener(g, reveiller, { once: true }));
    return () => gestes.forEach((g) => window.removeEventListener(g, reveiller));
  }, [avatar]);

  return { avatar, cadre, chargement, sonBloque };
}
