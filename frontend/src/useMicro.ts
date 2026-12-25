import { useEffect, useRef, useState } from "react";

// Fréquence attendue par backend/app/voix/ecouter.py. Le navigateur convertit
const ECHANTILLONS_PAR_SECONDE = 16_000;

interface Appareil {
  flux: MediaStream;
  contexte: AudioContext;
}

function eteindre({ flux, contexte }: Appareil) {
  flux.getTracks().forEach((piste) => piste.stop());
  void contexte.close();
}

/**
 * Micro d'un appel : il reste ouvert d'une question à l'autre, jusqu'à « fermer ».
 * Le son part par blocs de 64 ms et le serveur repère la fin de chaque phrase.
 */
export function useMicro(
  surSon: (bloc: ArrayBuffer) => void,
  surErreur: (message: string) => void,
) {
  const [actif, setActif] = useState(false);
  const appareil = useRef<Appareil | null>(null);
  // Vrai pendant que le navigateur demande l'autorisation
  const demande = useRef(false);

  // Garde la dernière version de la fonction sans rouvrir le micro
  const rappel = useRef(surSon);
  useEffect(() => {
    rappel.current = surSon;
  }, [surSon]);

  const fermer = () => {
    if (appareil.current) eteindre(appareil.current);
    appareil.current = null;
    setActif(false);
  };

  // La page se ferme : le micro ne doit pas rester ouvert
  useEffect(
    () => () => {
      if (appareil.current) eteindre(appareil.current);
      appareil.current = null;
    },
    [],
  );

  const ouvrir = async () => {
    if (demande.current || appareil.current) return;
    demande.current = true;
    let flux: MediaStream | undefined;
    let contexte: AudioContext | undefined;
    try {
      flux = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
      });
      contexte = new AudioContext({ sampleRate: ECHANTILLONS_PAR_SECONDE });
      await contexte.audioWorklet.addModule("/micro.js");
      const lecteur = new AudioWorkletNode(contexte, "micro", {
        numberOfOutputs: 0,
      });
      lecteur.port.onmessage = ({ data }) => rappel.current(data);
      contexte.createMediaStreamSource(flux).connect(lecteur);
      // Micro débranché ou autorisation retirée
      flux.getTracks()[0].onended = () => {
        fermer();
        surErreur("Le micro s'est arrêté : l'appel est terminé.");
      };
      appareil.current = { flux, contexte };
      setActif(true);
    } catch (erreur) {
      console.error("Micro inaccessible", erreur);
      flux?.getTracks().forEach((piste) => piste.stop());
      void contexte?.close();
      surErreur(
        "Le micro est inaccessible. Vérifiez qu'il est branché et autorisé, dans Chrome ou Edge.",
      );
    } finally {
      demande.current = false;
    }
  };

  return { actif, ouvrir, fermer };
}
