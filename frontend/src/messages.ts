// Format des messages du WebSocket, identique à backend/app/messages.py.

export interface MessageQuestion {
  type: "question";
  question: string;
  code: string;
}

export interface PassageParle {
  dit: string;
  geste: "repos" | "expliquer" | "montrer" | "reflechir" | "feliciter" | "rire";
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
  sources: { titre: string; url: string }[];
  tests_avant: ResultatTests | null;
  tests_apres: ResultatTests | null;
}

export type MessageServeur =
  | { type: "accuse"; question: string; lignes_de_code: number }
  | { type: "etape"; texte: string }
  | { type: "transcription"; texte: string }
  | { type: "audio"; passage: number; wav: string; levres: FormeLevres[] }
  | { type: "erreur"; message: string }
  | MessageReponse;
