// The answer of the backlog panel (mothra-slice-2, design D4): the view through the one path of the service, handed to the contract's
// function. Nothing is computed here.
import { backlogAgeAnswer } from "@mothra/contract";
import type { BacklogAgeAnswer, Contrat, LireSeuil, Portee } from "@mothra/contract";

import type { AccesVues } from "../db/acces.ts";
import { lireVueMasquee } from "../service.ts";
import type { ModeDonnees } from "../service.ts";

export const BACKLOG_VIEW = "v_team_backlog_age";

export interface BacklogDependencies {
  acces: AccesVues;
  contrat: Contrat;
  lireSeuil: LireSeuil; // the threshold in force (`null`: masking off)
  identifiantEquipe: (name: string) => string;
  mode: ModeDonnees;
}

// `showNames` is decided by the caller of the reading, at each request (`mayServeTeamNames`); absent, no name.
export type ReadBacklog = (scope: Portee, quarters: readonly string[] | undefined, today: string, showNames?: boolean) => Promise<BacklogAgeAnswer>;

export function createBacklogReader(dep: BacklogDependencies): ReadBacklog {
  return async (scope, quarters, today, showNames = false) => {
    const view = dep.contrat.views.find((v) => v.name === BACKLOG_VIEW);
    if (view === undefined) throw new Error(`vue absente du contrat : ${BACKLOG_VIEW}`);
    const response = await lireVueMasquee(dep.acces, view, await dep.lireSeuil());
    return backlogAgeAnswer({
      view: response,
      dataset: dep.mode.jeu,
      dataDate: today,
      ...(scope.kind === "team" ? { team: scope.team } : {}),
      ...(quarters === undefined ? {} : { quarters }),
      showNames,
      identifiantEquipe: dep.identifiantEquipe,
    });
  };
}
