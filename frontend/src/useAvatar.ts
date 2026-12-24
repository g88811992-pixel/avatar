import { TalkingHead } from "@met4citizen/talkinghead";
import { useEffect, useMemo, useRef, useState } from "react";
import { type AnimationClip, Quaternion, Vector3 } from "three";
import type { FormeLevres, PassageParle } from "./messages";

const PERSONNAGE = "/avatar/claudia.glb";

// Émotion du backend, puis humeur de TalkingHead
const HUMEURS: Record<PassageParle["emotion"], string> = {
  neutre: "neutral",
  joie: "joie",
  tristesse: "tristesse",
  surprise: "surprise",
};

// Expressions réglées pour ce personnage avec les formes de son visage (0 à 1)
const VISAGES: Record<string, Record<string, number>> = {
  joie: {
    mouthSmileLeft: 0.55,
    mouthSmileRight: 0.55,
    cheekSquintLeft: 0.4,
    cheekSquintRight: 0.4,
    browInnerUp: 0.2,
  },
  tristesse: {
    browInnerUp: 0.9,
    mouthFrownLeft: 0.6,
    mouthFrownRight: 0.6,
    eyesLookDown: 0.2,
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

// Temps pendant lequel l'émotion reste sur le visage après le dernier mot
const RETOUR_AU_CALME_MS = 800;

/** Rend les gestes du GLB utilisables par playAnimation. */
function preparerGeste(clip: AnimationClip) {
  // Seules les rotations et la place du bassin changent
  clip.tracks = clip.tracks.filter(
    ({ name }) => name.endsWith(".quaternion") || name === "Hips.position",
  );
  const props: Record<string, Quaternion | Vector3> = {};
  for (const { name, values } of clip.tracks) {
    props[name] = name.endsWith(".quaternion")
      ? new Quaternion().fromArray(values)
      : new Vector3().fromArray(values);
  }
  return { url: `${clip.name}-0`, clip, pose: { standing: true, props } };
}

/** Le professeur : la lecture du son commande les lèvres, le geste et l'émotion. */
class Avatar {
  private contexte = new AudioContext();
  // Vide tant que le personnage n'est pas chargé
  private tete: TalkingHead | null = null;
  private file: Promise<void> = Promise.resolve();
  // Change à chaque coupure : un son demandé avant n'est plus joué
  private tour = 0;
  private muet = true;
  private dernier = 0;
  // Lecture simple, si le personnage manque
  private sources = new Set<AudioBufferSourceNode>();
  private fin = 0;

  /** Charge le personnage une fois. Rend la fonction qui le retire. */
  charger(cadre: HTMLElement, surEtat: (texte: string) => void): () => void {
    let retire = false;
    let tete: TalkingHead | undefined;
    const ouvrir = async () => {
      tete = new TalkingHead(cadre, {
        audioCtx: this.contexte,
        // Les lèvres viennent de Rhubarb et la voix de Piper
        lipsyncModules: [],
        ttsEndpoint: "N/A",
        cameraView: "upper",
        cameraRotateEnable: false,
        // Recul suffisant pour voir les mains
        cameraDistance: 1.2,
        cameraY: 0.72,
        // Lumière douce : le chemisier blanc garde ses plis
        lightAmbientIntensity: 0.4,
        lightDirectIntensity: 14,
      });
      for (const [nom, baseline] of Object.entries(VISAGES)) {
        tete.animMoods[nom] = { ...tete.animMoods.neutral, baseline };
      }
      await tete.showAvatar({ url: PERSONNAGE, body: "F", avatarMood: "neutral" });
      if (retire) return;
      tete.animClips.push(...tete.animations.map(preparerGeste));
      this.tete = tete;
      surEtat("");
    };
    surEtat("Chargement de l'avatar…");
    ouvrir().catch((erreur) => {
      if (retire) return;
      console.error("Avatar illisible", erreur);
      surEtat("Avatar introuvable (voir ETAPE-8.md). La voix reste disponible.");
    });
    return () => {
      retire = true;
      this.tete = null;
      tete?.dispose();
      cadre.replaceChildren();
    };
  }

  /** Arrête la voix et refuse la suite de l'ancienne réponse. */
  couper() {
    // Appelé pendant un clic : le navigateur exige un clic pour autoriser le son
    void this.contexte.resume();
    this.tour += 1;
    this.muet = true;
    this.sources.forEach((source) => source.stop());
    this.sources.clear();
    this.fin = 0;
    this.tete?.stopSpeaking();
    this.tete?.stopAnimation();
    this.tete?.setMood(HUMEURS.neutre);
  }

  /** Accepte le son d'une nouvelle réponse. */
  autoriser() {
    this.muet = false;
  }

  /** Ajoute un passage à la suite des précédents. */
  dire(
    { wav, levres }: { wav: string; levres: FormeLevres[] },
    { geste, emotion }: PassageParle,
  ) {
    if (this.muet) return;
    const tour = this.tour;
    this.file = this.file
      .then(async () => {
        const octets = Uint8Array.from(atob(wav), (c) => c.charCodeAt(0));
        const son = await this.contexte.decodeAudioData(octets.buffer);
        if (tour !== this.tour) return;
        if (this.tete) this.jouer(this.tete, son, levres, geste, emotion);
        else this.jouerSansAvatar(son);
      })
      .catch((erreur) => console.error("Passage illisible", erreur));
  }

  private jouer(
    tete: TalkingHead,
    son: AudioBuffer,
    levres: FormeLevres[],
    geste: PassageParle["geste"],
    emotion: PassageParle["emotion"],
  ) {
    const tour = this.tour;
    const numero = ++this.dernier;
    const commencer = () => {
      if (tour !== this.tour) return;
      tete.setMood(HUMEURS[emotion]);
      // Durée minimale : le geste est joué une seule fois
      void tete.playAnimation(geste, null, 0.1, 0);
    };
    const finir = () => {
      if (tour === this.tour && numero === this.dernier) {
        tete.setMood(HUMEURS.neutre);
      }
    };
    tete.speakAudio({
      audio: son,
      // Sans ces listes vides, TalkingHead ignore les visèmes
      words: [],
      wtimes: [],
      wdurations: [],
      visemes: levres.map(({ viseme }) => viseme),
      vtimes: levres.map(({ debut }) => debut),
      vdurations: levres.map(({ debut, fin }) => fin - debut),
      // TalkingHead lance ces fonctions à l'instant voulu de la lecture
      markers: [commencer, finir],
      mtimes: [0, son.duration * 1000 + RETOUR_AU_CALME_MS],
    });
  }

  private jouerSansAvatar(son: AudioBuffer) {
    const source = this.contexte.createBufferSource();
    source.buffer = son;
    source.connect(this.contexte.destination);
    source.onended = () => this.sources.delete(source);
    const debut = Math.max(this.contexte.currentTime, this.fin);
    source.start(debut);
    this.fin = debut + son.duration;
    this.sources.add(source);
  }
}

export function useAvatar() {
  const avatar = useMemo(() => new Avatar(), []);
  const cadre = useRef<HTMLDivElement>(null);
  const [chargement, setChargement] = useState("");

  useEffect(() => avatar.charger(cadre.current!, setChargement), [avatar]);

  return { avatar, cadre, chargement };
}
