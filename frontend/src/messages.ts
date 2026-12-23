// Format des messages du WebSocket, identique à backend/app/messages.py.

export interface MessageQuestion {
  type: "question";
  question: string;
  code: string;
}

export type MessageServeur =
  | { type: "accuse"; question: string; lignes_de_code: number }
  | { type: "erreur"; message: string };
