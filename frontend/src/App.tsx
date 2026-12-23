import { type FormEvent, useState } from "react";
import { EditeurCode } from "./EditeurCode";
import type { MessageServeur } from "./messages";
import { useServeur } from "./useServeur";

// Exemple de départ : la fonction échoue si la liste est vide
const CODE_INITIAL = `def moyenne(notes):
    total = 0
    for note in notes:
        total += note
    return total / len(notes)
`;

function texteDuMessage(message: MessageServeur): string {
  if (message.type === "erreur") return message.message;
  const code =
    message.lignes_de_code > 0
      ? `avec ${message.lignes_de_code} ligne(s) de code`
      : "sans code";
  return `Le serveur a bien reçu « ${message.question} », ${code}.`;
}

export function App() {
  const [code, setCode] = useState(CODE_INITIAL);
  const [question, setQuestion] = useState("");
  const [reponse, setReponse] = useState<MessageServeur | null>(null);
  const { connecte, envoyer } = useServeur(setReponse);

  const soumettre = (evenement: FormEvent) => {
    evenement.preventDefault();
    if (envoyer({ type: "question", question, code })) setQuestion("");
  };

  return (
    <div className="page">
      <header>
        <h1>Avatar tuteur Python</h1>
        <span className={connecte ? "etat connecte" : "etat"} role="status">
          {connecte ? "Connecté" : "Serveur injoignable"}
        </span>
      </header>

      <main>
        <section className="editeur" aria-label="Code de l'étudiant">
          <EditeurCode code={code} surChangement={setCode} />
        </section>

        <section className="tuteur" aria-label="Tuteur">
          {/* L'avatar 3D prendra cette place à l'étape 8 */}
          <div className="avatar">Avatar 3D (étape 8)</div>
          <p
            className={reponse?.type === "erreur" ? "reponse erreur" : "reponse"}
            aria-live="polite"
          >
            {reponse ? texteDuMessage(reponse) : "Posez une question sur Python."}
          </p>
        </section>
      </main>

      <form onSubmit={soumettre}>
        <input
          value={question}
          onChange={(evenement) => setQuestion(evenement.target.value)}
          placeholder="Ex. : corrige ce code"
          aria-label="Votre question"
          maxLength={2000}
        />
        {/* Le microphone sera activé avec Faster-Whisper à l'étape 7 */}
        <button type="button" disabled title="Disponible à l'étape 7">
          Micro
        </button>
        <button type="submit" disabled={!connecte || !question.trim()}>
          Envoyer
        </button>
      </form>
    </div>
  );
}
