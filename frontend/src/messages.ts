// Format des messages du WebSocket, identique à backend/app/messages.py.

export interface MessageQuestion {
  type: "question";
  question: string;
  code: string;
}

/** La page vient de s'ouvrir : l'avatar souhaite la bienvenue. */
export interface MessageAccueil {
  type: "accueil";
}

/** Fin de l'appel : une phrase commencée au micro est oubliée. */
export interface MessageRaccrocher {
  type: "raccrocher";
}

export interface PassageParle {
  dit: string;
  geste:
    | "repos"
    | "expliquer"
    | "montrer"
    | "reflechir"
    | "feliciter"
    | "rire"
    | "saluer";
  emotion: "neutre" | "joie" | "tristesse" | "surprise";
  lignes: number[];
}

/** Une position des lèvres, en millisecondes depuis le début du son. */
export interface FormeLevres {
  viseme: string;
  debut: number;
  fin: number;
}

export interface ResultatTests {
  statut:
    | "reussi"
    | "echec"
    | "aucun_test"
    | "delai_depasse"
    | "memoire_depassee"
    | "interrompu"
    | "non_execute";
  tests: {
    nom: string;
    statut: "reussi" | "echec" | "erreur" | "ignore";
    message: string;
  }[];
  sortie_pytest: string;
  raison: string;
}

export interface MessageReponse {
  type: "reponse";
  passages: PassageParle[];
  code: string | null;
  /** Faux : les tests du code proposé tournent encore, une suite arrivera. */
  definitive: boolean;
  sources: { titre: string; url: string }[];
  tests_avant: ResultatTests | null;
  tests_apres: ResultatTests | null;
}

/** Une phrase lue à voix haute. */
export interface MessageAudio {
  type: "audio";
  /** Numéro du passage dans MessageReponse.passages, à partir de 0. */
  passage: number;
  /** Vrai : d'autres phrases du même passage suivent. */
  suite: boolean;
  wav: string;
  levres: FormeLevres[];
}

export type MessageServeur =
  | { type: "accuse"; question: string; lignes_de_code: number }
  | { type: "etape"; texte: string }
  | { type: "transcription"; texte: string }
  | MessageAudio
  | { type: "erreur"; message: string }
  | { type: "fini" }
  | MessageReponse;
