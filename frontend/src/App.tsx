import { type ChangeEvent, type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { EditeurCode } from "./EditeurCode";
import { lireCode } from "./image";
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

  // Import d'une image : ce qui se passe, puis ce que l'étudiant doit vérifier
  const [lecture, setLecture] = useState(false);
  const [avisImage, setAvisImage] = useState("");
  const choixImage = useRef<HTMLInputElement>(null);

  // Le son arrive après la réponse : il y retrouve son geste et son émotion
  const passages = useRef<PassageParle[]>([]);
  const { avatar, cadre, chargement } = useAvatar();
  // Vrai de l'envoi d'une question jusqu'au dernier message du serveur
  const occupe = useRef(false);
  // Question comprise au micro : l'étudiant voit si un mot a été mal entendu
  const [entendu, setEntendu] = useState("");
  // Pendant un appel, vrai quand c'est à l'étudiant de parler
  const [ecoute, setEcoute] = useState(false);

  const recevoir = (message: MessageServeur) => {
    if (message.type === "accuse") {
      // Le son qui arrive maintenant appartient à la nouvelle question
      avatar.autoriser();
      setEtape("Demande reçue…");
    } else if (message.type === "audio") {
      avatar.dire(message, passages.current[message.passage]);
    } else if (message.type === "transcription") {
      // La question part aussitôt, sans passer par le champ de saisie
      if (!occupe.current && poser(message.texte)) setEntendu(message.texte);
    } else if (message.type === "fini") {
      occupe.current = false;
      setEtape("");
    } else if (message.type === "etape") {
      setEtape(message.texte);
    } else {
      if (message.type === "erreur") setErreur(message.message);
      else {
        passages.current = message.passages;
        setReponse(message);
      }
    }
  };
  const { connecte, envoyer } = useServeur(recevoir);

  const micro = useMicro(
    (bloc) => {
      // Pendant la réponse, le micro n'écoute pas : il entendrait l'avatar
      const libre = !occupe.current && !avatar.parle();
      setEcoute(libre);
      if (libre) envoyer(bloc);
    },
    setErreur,
  );

  useEffect(() => {
    // Connexion coupée : la réponse attendue n'arrivera plus
    if (connecte) return;
    occupe.current = false;
    setEtape("");
  }, [connecte]);

  // Un appel : le micro reste ouvert de la première question jusqu'à « Raccrocher »
  const appeler = () => {
    setErreur("");
    // Une réponse terminée mais encore lue s'arrête : l'étudiant prend la parole
    if (occupe.current) avatar.reveiller();
    else avatar.couper();
    void micro.ouvrir();
  };

  const raccrocher = () => {
    micro.fermer();
    avatar.couper();
    envoyer({ type: "raccrocher" });
    setEcoute(false);
  };

  /** Envoie une question avec le code. Faux : le serveur est injoignable. */
  const poser = (texte: string): boolean => {
    avatar.couper();
    if (!envoyer({ type: "question", question: texte, code })) return false;
    occupe.current = true;
    setReponse(null);
    setErreur("");
    setCodeModifie(false);
    setEtape("Envoi…");
    return true;
  };

  const soumettre = (evenement: FormEvent) => {
    evenement.preventDefault();
    if (!poser(question)) return;
    setQuestion("");
    setEntendu("");
  };

  const importer = async (evenement: ChangeEvent<HTMLInputElement>) => {
    const fichier = evenement.target.files?.[0];
    // Sans cela, choisir deux fois la même image ne ferait rien
    evenement.target.value = "";
    if (!fichier) return;
    setErreur("");
    setAvisImage("");
    setLecture(true);
    try {
      setCode(await lireCode(fichier));
      setCodeModifie(true);
      setAvisImage("Code importé : comparez-le avec l'image. Ctrl+Z rend l'ancien code.");
    } catch (probleme) {
      setErreur((probleme as Error).message);
    } finally {
      setLecture(false);
    }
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
          <div className="barre">
            <button
              type="button"
              disabled={lecture}
              title="L'image est envoyée à Groq, qui y lit le code"
              onClick={() => choixImage.current?.click()}
            >
              {lecture ? "Lecture de l'image…" : "Importer une image"}
            </button>
            <input
              ref={choixImage}
              type="file"
              accept="image/*"
              aria-label="Image contenant du code"
              hidden
              onChange={importer}
            />
            <span role="status">{avisImage}</span>
          </div>
          <section className="editeur" aria-label="Code de l'étudiant">
            <EditeurCode
              code={code}
              titre="Éditeur de code Python"
              lignes={lignes}
              surChangement={(valeur) => {
                setCode(valeur);
                setCodeModifie(true);
                setAvisImage("");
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
            {entendu && <p className="etape">Vous avez dit : « {entendu} »</p>}
            {etape && <p className="etape">{etape}</p>}
            {micro.actif && !etape && (
              <p className="etape">
                {ecoute ? "Je vous écoute, parlez…" : "L'avatar vous répond…"}
              </p>
            )}
            {erreur && <p>{erreur}</p>}
            {reponse && <Reponse reponse={reponse} />}
            {!etape && !erreur && !reponse && !micro.actif && (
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
          disabled={!connecte && !micro.actif}
          onClick={micro.actif ? raccrocher : appeler}
        >
          {micro.actif ? "Raccrocher" : "Micro"}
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
