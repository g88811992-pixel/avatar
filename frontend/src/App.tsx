import { type FormEvent, useEffect, useMemo, useState } from "react";
import { EditeurCode } from "./EditeurCode";
import type { MessageReponse, MessageServeur } from "./messages";
import { Reponse } from "./Reponse";
import { useServeur } from "./useServeur";

// Exemple de départ : la fonction échoue si la liste est vide
const CODE_INITIAL = `def moyenne(notes):
    total = 0
    for note in notes:
        total += note
    return total / len(notes)
`;

export function App() {
  const [code, setCode] = useState(CODE_INITIAL);
  const [question, setQuestion] = useState("");
  const [reponse, setReponse] = useState<MessageReponse | null>(null);
  const [erreur, setErreur] = useState("");
  // Travail en cours sur le serveur. Vide : aucune demande en attente
  const [etape, setEtape] = useState("");
  // Les numéros de ligne ne valent que pour le code envoyé
  const [codeModifie, setCodeModifie] = useState(false);

  const recevoir = (message: MessageServeur) => {
    if (message.type === "accuse") {
      setEtape("Demande reçue…");
    } else if (message.type === "etape") {
      setEtape(message.texte);
    } else {
      setEtape("");
      if (message.type === "erreur") setErreur(message.message);
      else setReponse(message);
    }
  };
  const { connecte, envoyer } = useServeur(recevoir);

  useEffect(() => {
    // Connexion coupée : la réponse attendue n'arrivera plus
    if (!connecte) setEtape("");
  }, [connecte]);

  const soumettre = (evenement: FormEvent) => {
    evenement.preventDefault();
    if (!envoyer({ type: "question", question, code })) return;
    setQuestion("");
    setReponse(null);
    setErreur("");
    setCodeModifie(false);
    setEtape("Envoi…");
  };

  const lignes = useMemo(
    () =>
      codeModifie
        ? []
        : [...new Set(reponse?.passages.flatMap((passage) => passage.lignes))],
    [reponse, codeModifie],
  );

  return (
    <div className="page">
      <header>
        <h1>Avatar tuteur Python</h1>
        <span className={connecte ? "etat connecte" : "etat"} role="status">
          {connecte ? "Connecté" : "Serveur injoignable"}
        </span>
      </header>

      <main>
        <div className="codes">
          <section className="editeur" aria-label="Code de l'étudiant">
            <EditeurCode
              code={code}
              titre="Éditeur de code Python"
              lignes={lignes}
              surChangement={(valeur) => {
                setCode(valeur);
                setCodeModifie(true);
              }}
            />
          </section>
          {reponse?.code && (
            <>
              <h2>Code proposé par le tuteur</h2>
              <section className="editeur" aria-label="Code proposé">
                <EditeurCode code={reponse.code} titre="Code proposé" />
              </section>
            </>
          )}
        </div>

        <section className="tuteur" aria-label="Tuteur">
          {/* L'avatar 3D prendra cette place à l'étape 8 */}
          <div className="avatar">Avatar 3D (étape 8)</div>
          <div
            className={erreur ? "reponse erreur" : "reponse"}
            aria-live="polite"
          >
            {etape && <p className="etape">{etape}</p>}
            {erreur && <p>{erreur}</p>}
            {reponse && <Reponse reponse={reponse} />}
            {!etape && !erreur && !reponse && (
              <p>Posez une question sur Python ou sur votre code.</p>
            )}
          </div>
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
        <button
          type="submit"
          disabled={!connecte || etape !== "" || !question.trim()}
        >
          Envoyer
        </button>
      </form>
    </div>
  );
}
