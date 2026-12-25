// TalkingHead est écrit en JavaScript : voici les types des seules parties utilisées.
declare module "@met4citizen/talkinghead" {
  import type { AnimationClip, Camera, Object3D } from "three";

  interface Humeur {
    baseline: Record<string, number>;
    speech: { deltaRate: number; deltaPitch: number; deltaVolume: number };
    anims: { name: string }[];
  }

  export class TalkingHead {
    constructor(cadre: HTMLElement, options: Record<string, unknown>);
    /** Animations du dernier fichier GLB chargé. */
    animations: AnimationClip[];
    /** Squelette du personnage. */
    armature: Object3D;
    camera: Camera;
    animMoods: Record<string, Humeur>;
    /** Formes du visage. « realtime » impose une valeur, « null » la libère. */
    mtAvatar: Record<string, { realtime: number | null; needsUpdate: boolean }>;
    showAvatar(avatar: {
      url: string;
      body: "F" | "M";
      avatarMood: string;
      baseline: Record<string, number>;
    }): Promise<void>;
    setMood(humeur: string): void;
    dispose(): void;
  }
}
