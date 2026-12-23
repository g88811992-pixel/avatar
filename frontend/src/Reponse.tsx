import type { MessageReponse, ResultatTests } from "./messages";

const SYMBOLES = { reussi: "✓", echec: "✗", erreur: "✗", ignore: "–" };

/** Détail d'une exécution réelle de pytest. */
function Tests({ titre, resultat }: { titre: string; resultat: ResultatTests }) {
  return (
    <details>
      <summary>{titre}</summary>
      {resultat.raison && <p>{resultat.raison}</p>}
      <ul className="tests">
        {resultat.tests.map((test, i) => (
          <li key={i} className={test.statut}>
            {SYMBOLES[test.statut]} {test.nom}
          </li>
        ))}
      </ul>
      {resultat.sortie_pytest && <pre>{resultat.sortie_pytest}</pre>}
    </details>
  );
}

/** Texte de l'avatar, puis preuves : tests exécutés et sources consultées. */
export function Reponse({ reponse }: { reponse: MessageReponse }) {
  return (
    <>
      {reponse.passages.map((passage, i) => (
        <p key={i}>{passage.dit}</p>
      ))}
      {reponse.tests_avant && (
        <Tests titre="Tests sur votre code" resultat={reponse.tests_avant} />
      )}
      {reponse.tests_apres && (
        <Tests titre="Tests sur le code proposé" resultat={reponse.tests_apres} />
      )}
      {reponse.sources.length > 0 && (
        <>
          <h2>Sources</h2>
          <ul>
            {reponse.sources.map((source) => (
              <li key={source.url}>
                <a href={source.url} target="_blank" rel="noreferrer">
                  {source.titre}
                </a>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
