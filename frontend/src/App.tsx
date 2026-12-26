import { type ChangeEvent, type FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { EditeurCode } from "./EditeurCode";
import { IconeImage, IconeMicro, IconeRaccrocher } from "./Icones";
import { lireCode } from "./image";
import type { MessageReponse, MessageServeur, PassageParle } from "./messages";
import { Reponse } from "./Reponse";
import { CHARGEMENT, useAvatar } from "./useAvatar";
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
  const { avatar, cadre, chargement, sonBloque } = useAvatar();
  // Vrai jusqu'à la première question : seul l'accueil peut être en cours
  const [debut, setDebut] = useState(true);
  const accueilDemande = useRef(false);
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

  useEffect(() => {
    // Une seule fois par page ouverte, même si la connexion se coupe
    if (!connecte || chargement === CHARGEMENT || accueilDemande.current) return;
    if (!debut || !envoyer({ type: "accueil" })) return;
    accueilDemande.current = true;
    avatar.autoriser();
  }, [connecte, chargement, debut, envoyer, avatar]);

  // Un appel : le micro reste ouvert de la première question jusqu'à « Raccrocher »
  const appeler = () => {
    setErreur("");
    // Une réponse terminée mais encore lue s'arrête : l'étudiant prend la parole
    // L'accueil, lui, va jusqu'au bout : le micro écoute juste après
    if (occupe.current || debut) avatar.reveiller();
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
    setDebut(false);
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

  // Ce qui se passe maintenant, en une phrase
  let situation = "Posez une question sur Python ou sur votre code.";
  if (etape) situation = etape;
  else if (micro.actif) {
    situation = ecoute ? "Je vous écoute, parlez…" : "L'avatar vous répond…";
  }
  // Le son peut être bloqué par le navigateur : l'accueil est donc aussi écrit
  else if (debut && reponse) situation = reponse.passages[0].dit;
  const tourEtudiant = micro.actif && ecoute && !etape;

  return (
    <div className="page">
      <header>
        <h1>Avatar tuteur Python</h1>
        <span className={connecte ? "etat connecte" : "etat"} role="status">
          {connecte ? "Connecté" : "Serveur injoignable"}
        </span>
      </header>

      <main className="fenetre">
        <div className="codes">
          <section className="feuille" aria-label="Code de l'étudiant">
            <div className="barre">
              <h2>Votre code</h2>
              <button
                type="button"
                className="discret"
                disabled={lecture}
                title="L'image est envoyée à Groq, qui y lit le code"
                onClick={() => choixImage.current?.click()}
              >
                <IconeImage />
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
            </div>
            <p className="avis" role="status">
              {avisImage}
            </p>
            <div className="editeur">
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
            </div>
          </section>

          {reponse?.code && (
            <section className="feuille proposee" aria-label="Code proposé">
              <div className="barre">
                <h2>Code proposé par le tuteur</h2>
              </div>
              <div className="editeur">
                <EditeurCode code={reponse.code} titre="Code proposé" />
              </div>
            </section>
          )}
        </div>

        <div className="details" aria-live="polite">
          {reponse && <Reponse reponse={reponse} />}
        </div>
      </main>

      <div className="cote">
        <div className="avatar">
          <div ref={cadre} className="scene" />
          {chargement && <p className="chargement">{chargement}</p>}
        </div>

        <section className="pupitre" aria-label="Tuteur">
          <div className="alerte" aria-live="polite">
            {erreur}
          </div>
          <div className="situation" aria-live="polite">
            <p className={tourEtudiant ? "ecoute" : etape ? "travaille" : undefined}>
              {situation}
            </p>
            {debut && reponse && sonBloque && (
              <p className="entendu">Cliquez dans la page pour m'entendre.</p>
            )}
            {entendu && <p className="entendu">Vous avez dit : « {entendu} »</p>}
          </div>
          <form onSubmit={soumettre}>
            <button
              type="button"
              className={micro.actif ? "micro actif" : "micro"}
              disabled={!connecte && !micro.actif}
              onClick={micro.actif ? raccrocher : appeler}
            >
              {micro.actif ? <IconeRaccrocher /> : <IconeMicro />}
              {micro.actif ? "Raccrocher" : "Micro"}
            </button>
            <input
              value={question}
              onChange={(evenement) => setQuestion(evenement.target.value)}
              placeholder="Ex. : corrige ce code"
              aria-label="Votre question"
              maxLength={2000}
            />
            <button
              type="submit"
              disabled={!connecte || etape !== "" || !question.trim()}
            >
              Envoyer
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
