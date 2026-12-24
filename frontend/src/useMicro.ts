import { useEffect, useRef, useState } from "react";

// Mêmes limites que backend/app/voix/ecouter.py
const DUREE_MAX_MS = 60_000;
const DEBIT_AUDIO = 32_000;

/** Enregistre le micro : un clic pour commencer, un clic pour finir. */
export function useMicro(
  surEnregistrement: (son: Blob) => void,
  surErreur: (message: string) => void,
) {
  const [actif, setActif] = useState(false);
  const enregistreur = useRef<MediaRecorder | null>(null);
  // Vrai pendant que le navigateur demande l'autorisation
  const demande = useRef(false);

  // La page se ferme : le micro ne doit pas rester ouvert
  useEffect(
    () => () => {
      enregistreur.current?.stream.getTracks().forEach((piste) => piste.stop());
    },
    [],
  );

  const commencer = async () => {
    if (demande.current) return;
    demande.current = true;
    try {
      const flux = await navigator.mediaDevices.getUserMedia({ audio: true });
      const appareil = new MediaRecorder(flux, {
        audioBitsPerSecond: DEBIT_AUDIO,
      });
      const morceaux: Blob[] = [];
      const minuterie = window.setTimeout(() => appareil.stop(), DUREE_MAX_MS);
      appareil.ondataavailable = (evenement) => morceaux.push(evenement.data);
      appareil.onstop = () => {
        window.clearTimeout(minuterie);
        flux.getTracks().forEach((piste) => piste.stop());
        setActif(false);
        surEnregistrement(new Blob(morceaux, { type: appareil.mimeType }));
      };
      enregistreur.current = appareil;
      appareil.start();
      setActif(true);
    } catch {
      surErreur(
        "Le micro est inaccessible. Vérifiez qu'il est branché et autorisé dans le navigateur.",
      );
    } finally {
      demande.current = false;
    }
  };

  const basculer = () => {
    if (enregistreur.current?.state === "recording") enregistreur.current.stop();
    else void commencer();
  };

  return { actif, basculer };
}
