import { type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { EditeurCode } from "./EditeurCode";
import type { MessageReponse, MessageServeur, PassageParle } from "./messages";
import { Reponse } from "./Reponse";
import { useAvatar } from "./useAvatar";
import { useMicro } from "./useMicro";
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

  // Le son arrive après la réponse : il y retrouve son geste et son émotion
  const passages = useRef<PassageParle[]>([]);
  const { avatar, cadre, chargement } = useAvatar();

  const recevoir = (message: MessageServeur) => {
    if (message.type === "accuse") {
      // Le son qui arrive maintenant appartient à la nouvelle question
      avatar.autoriser();
      setEtape("Demande reçue…");
    } else if (message.type === "audio") {
      avatar.dire(message, passages.current[message.passage]);
    } else if (message.type === "transcription") {
      // L'étudiant relit le texte avant de l'envoyer
      setEtape("");
      setQuestion(message.texte);
    } else if (message.type === "etape") {
      setEtape(message.texte);
    } else {
      setEtape("");
      if (message.type === "erreur") setErreur(message.message);
      else {
        passages.current = message.passages;
        setReponse(message);
      }
    }
  };
  const { connecte, envoyer } = useServeur(recevoir);

  const micro = useMicro(
    (enregistrement) => {
      if (envoyer(enregistrement)) setEtape("Je transcris votre question…");
      else setErreur("Le serveur est injoignable.");
    },
    setErreur,
  );

  useEffect(() => {
    // Connexion coupée : la réponse attendue n'arrivera plus
    if (!connecte) setEtape("");
  }, [connecte]);

  const basculerMicro = () => {
    // L'avatar se tait, sinon le micro l'entendrait
    avatar.couper();
    setErreur("");
    micro.basculer();
  };

  const soumettre = (evenement: FormEvent) => {
    evenement.preventDefault();
    avatar.couper();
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
          <div className="avatar">
            <div ref={cadre} className="scene" />
            {chargement && <p>{chargement}</p>}
          </div>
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
        <button
          type="button"
          className={micro.actif ? "micro actif" : "micro"}
          aria-pressed={micro.actif}
          disabled={!connecte || etape !== ""}
          onClick={basculerMicro}
        >
          {micro.actif ? "Arrêter" : "Micro"}
        </button>
        <button
          type="submit"
          disabled={
            !connecte || micro.actif || etape !== "" || !question.trim()
          }
        >
          Envoyer
        </button>
      </form>
    </div>
  );
}
