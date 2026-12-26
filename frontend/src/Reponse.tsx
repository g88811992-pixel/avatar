import type { MessageReponse, ResultatTests } from "./messages";

const SYMBOLES = { reussi: "✓", echec: "✗", erreur: "✗", ignore: "–" };

const SANS_TEST: Record<ResultatTests["statut"], string> = {
  reussi: "Réussi",
  echec: "Échec",
  aucun_test: "Aucun test",
  delai_depasse: "Trop long",
  memoire_depassee: "Mémoire dépassée",
  interrompu: "Interrompu",
  non_execute: "Non exécuté",
};

/** Le résultat en deux ou trois mots, lisible sans ouvrir le détail. */
function bilan({ statut, tests }: ResultatTests): string {
  if (tests.length === 0 || (statut !== "reussi" && statut !== "echec")) {
    return SANS_TEST[statut];
  }
  const reussis = tests.filter((test) => test.statut === "reussi").length;
  return `${reussis} sur ${tests.length} réussi${reussis > 1 ? "s" : ""}`;
}

/** Détail d'une exécution réelle de pytest. */
function Tests({ titre, resultat }: { titre: string; resultat: ResultatTests }) {
  return (
    <details>
      <summary>
        {titre}
        <span className={`bilan ${resultat.statut}`}>{bilan(resultat)}</span>
      </summary>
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

/** Ce que la voix ne peut pas montrer : tests exécutés et sources consultées. */
export function Reponse({ reponse }: { reponse: MessageReponse }) {
  return (
    <>
      {reponse.tests_avant && (
        <Tests titre="Tests sur votre code" resultat={reponse.tests_avant} />
      )}
      {reponse.tests_apres && (
        <Tests titre="Tests sur le code proposé" resultat={reponse.tests_apres} />
      )}
      {reponse.sources.length > 0 && (
        <section>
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
        </section>
      )}
    </>
  );
}
