import { useCallback, useEffect, useRef, useState } from "react";
import type {
  MessageAccueil,
  MessageQuestion,
  MessageRaccrocher,
  MessageServeur,
} from "./messages";

const DELAI_RECONNEXION_MS = 2000;

// Une conversation par page ouverte. Recharger la page en commence une nouvelle
const CONVERSATION = crypto.randomUUID();

/** Ouvre le WebSocket, le rouvre s'il tombe, et transmet les messages. */
export function useServeur(surMessage: (message: MessageServeur) => void) {
  const [connecte, setConnecte] = useState(false);
  const socket = useRef<WebSocket | null>(null);

  // Garde la dernière version de la fonction sans rouvrir la connexion
  const rappel = useRef(surMessage);
  useEffect(() => {
    rappel.current = surMessage;
  }, [surMessage]);

  useEffect(() => {
    let arrete = false;
    let minuterie: number | undefined;

    const connecter = () => {
      const protocole = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(
        `${protocole}://${location.host}/ws?conversation=${CONVERSATION}`,
      );
      socket.current = ws;
      ws.onopen = () => {
        if (!arrete) setConnecte(true);
      };
      ws.onmessage = (evenement) => {
        if (!arrete) rappel.current(JSON.parse(evenement.data));
      };
      ws.onclose = () => {
        if (arrete) return;
        setConnecte(false);
        minuterie = window.setTimeout(connecter, DELAI_RECONNEXION_MS);
      };
    };

    connecter();
    return () => {
      arrete = true;
      window.clearTimeout(minuterie);
      socket.current?.close();
    };
  }, []);

  /** Retourne false si la connexion est fermée : rien n'a été envoyé. */
  const envoyer = useCallback(
    (
      message: MessageQuestion | MessageRaccrocher | MessageAccueil | ArrayBuffer,
    ): boolean => {
      if (socket.current?.readyState !== WebSocket.OPEN) return false;
      // Le son du micro part tel quel, en binaire
      socket.current.send(
        message instanceof ArrayBuffer ? message : JSON.stringify(message),
      );
      return true;
    },
    [],
  );

  return { connecte, envoyer };
}
