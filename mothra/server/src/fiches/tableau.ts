// The dashboard "lead time against cycle time" for real (mothra-slices D24, D30, task 19.6): the implementation of the port `calculerTableau`
// of the dashboard route. It reads the lead time view through the one masked path of the service (`lireVueMasquee`), the reliability sizes
// from the threshold history, and hands both to `tableauLeadCycle` of the contract, the function the sheet body reads too (one data layer).
// The window is then completed by `completerFenetre` of the contract. Nothing else is computed here. The reduction on real data is NOT done here: it is the service's `servirTableau`, called by the route.
import { completerFenetre, lireSeuils, tableauLeadCycle } from "@mothra/contract";
import type { ContexteRefus, Contrat, ReponseLeadCycle } from "@mothra/contract";

import type { AccesVues } from "../db/acces.ts";
import { lireVueMasquee } from "../service.ts";
import { VUES_DE_LA_FICHE } from "./corps.ts";
import type { DepotSeuils } from "./depot.ts";

export interface DependancesTableau {
  acces: AccesVues;
  contrat: Contrat;
  seuil: number; // the effective threshold of the views
  depot: DepotSeuils;
  identifiantEquipe: (nom: string) => string;
  // The data date of the answer: the day of the reading (an ISO date), given by the caller so that a test fixes it.
  aujourdhui: () => string;
  // The list of the closed views and the dataset, fixed at the start (design V2, task 15.4a); absent, every view is refused (fail closed).
  refus?: ContexteRefus;
}

export function creerCalculTableau(dep: DependancesTableau): { calculerTableau(): Promise<ReponseLeadCycle> } {
  return {
    async calculerTableau() {
      const vue = dep.contrat.views.find((v) => v.name === VUES_DE_LA_FICHE.leadCycle);
      if (vue === undefined) {
        throw new Error(`vue absente du contrat : ${VUES_DE_LA_FICHE.leadCycle}`);
      }
      // The reliability sizes of D22: a size missing from the history is THRESHOLDS_NOT_SET (409), as for the sheets.
      const historique = await dep.depot.seuils();
      const [mediane, p85] = lireSeuils(
        historique.map((h) => ({ code: h.code, value: h.value, setOn: h.setOn })),
        ["sample_median_min_items", "sample_p85_min_items"],
        null,
      );
      const reponse = await lireVueMasquee(dep.acces, vue, dep.seuil, dep.refus);
      const dataDate = dep.aujourdhui();
      // The window is completed here and only here (design D2): a quarter without a row of the team becomes the gap point. The sheet body, which
      // calls `tableauLeadCycle` itself, is not completed.
      return completerFenetre(tableauLeadCycle(reponse, { medianMinItems: mediane.value, p85MinItems: p85.value }, dataDate, dep.identifiantEquipe), dataDate);
    },
  };
}
