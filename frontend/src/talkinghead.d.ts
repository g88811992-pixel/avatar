// TalkingHead est écrit en JavaScript : voici les types des seules parties utilisées.
declare module "@met4citizen/talkinghead" {
  import type { AnimationClip, Quaternion, Vector3 } from "three";

  interface Humeur {
    baseline: Record<string, number>;
    speech: { deltaRate: number; deltaPitch: number; deltaVolume: number };
    anims: object[];
  }

  export class TalkingHead {
    constructor(cadre: HTMLElement, options: Record<string, unknown>);
    /** Animations du dernier fichier GLB chargé. */
    animations: AnimationClip[];
    animClips: {
      url: string;
      clip: AnimationClip;
      pose: { standing: boolean; props: Record<string, Quaternion | Vector3> };
    }[];
    animMoods: Record<string, Humeur>;
    showAvatar(avatar: {
      url: string;
      body: "F" | "M";
      avatarMood: string;
    }): Promise<void>;
    setMood(humeur: string): void;
    playAnimation(
      url: string,
      progression: null,
      duree: number,
      numero: number,
    ): Promise<void>;
    stopAnimation(): void;
    speakAudio(son: {
      audio: AudioBuffer;
      words: string[];
      wtimes: number[];
      wdurations: number[];
      visemes: string[];
      vtimes: number[];
      vdurations: number[];
      markers: (() => void)[];
      mtimes: number[];
    }): void;
    stopSpeaking(): void;
    dispose(): void;
  }
}
