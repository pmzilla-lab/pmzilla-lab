// The texts of the convictions that lot 3a shows, by catalogue key (mothra-demo-habillage D12, D13). The list of the convictions is the
// contract's closed list `SHEET_CHARTS`: no conviction, order or statement is written in a component. Each kind has its statement,
// its one short name, read by the navigation, the card, the sheet list and the form (audit #629, A-10 point 5, R-20261109-08 Q1 (a)). Every key is written in full here, so that the catalogue test finds it; a kind
// without a statement key in a catalogue fails the test `conviction sans énoncé : <kind>`. The keys of the sheet page (insets, captions,
// bars) come with lot 3b.
// Replaces: nothing. Removal: permanent; the texts are validated by the author (Q130) before the train.
import { SHEET_CHARTS, METHODES } from "@mothra/contract/listes-fiche";
import type { CodeMethode, SheetChart } from "@mothra/contract/listes-fiche";

import type { LienId } from "./api/fiche.ts";

export interface ClesConviction {
  enonce: string;
  nav: string;
}

// The hypothesis a sheet must be attached to for the page of each kind to show it (D6): a sheet whose `method.hypothesis` does not match the
// kind of the address is not shown. Closed on the contract's list. Replaces: nothing. Removal: permanent while a kind has one hypothesis.
// The WIP-age kind (conviction C, design D11, H-16) has no method face: its body carries no method and no hypothesis, so it has no entry in the two tables
// below and no code of another kind is lent to it. Replaces: nothing. Removal: permanent while its body has no method face.
// The WIP-cycle-time kind has no method face either.
type GenreAvecMethode = Exclude<SheetChart, "wip_age" | "wip_cycle_time">;

export const HYPOTHESE_DU_GENRE: Record<GenreAvecMethode, LienId> = {
  lead_cycle_h1: "h1_first_half",
  lead_cycle_h5: "h5",
  // The governance wait (the convictions Jira of Mothra, #695, slice 0, design D8): hypothesis 1, first half (the wait upstream of the
  // commitment; R-20261124-61 F1 (b)). It shares this hypothesis with the lead time sheets: the kind of a sheet is found by `genreDeFiche`.
  epic_governance_wait: "h1_first_half",
  backlog_h2: "h2",
};

// The method of the sheets of each kind: the lead time sheets share one, conviction 2 has its own.
const METHODE_DU_GENRE: Record<GenreAvecMethode, CodeMethode> = {
  lead_cycle_h1: METHODES[0],
  lead_cycle_h5: METHODES[0],
  epic_governance_wait: METHODES[1],
  backlog_h2: METHODES[2],
};

// The kind of a sheet, by its method and its hypothesis together (R-20261124-61 F1 (b)): never by the hypothesis alone, which two kinds share.
// Replaces: the search of the kind by the hypothesis only. Removal: permanent while two kinds share a hypothesis.
export function genreDeFiche(fiche: { method: { method: string; hypothesis: LienId } }): SheetChart | undefined {
  // A body with no method face (the WIP-age kind) is of no kind that a method and a hypothesis tell: the page of that kind reads its own body.
  const methode = (fiche as { method?: { method: string; hypothesis: LienId } }).method;
  if (methode === undefined) return undefined;
  const genres = Object.keys(METHODE_DU_GENRE) as GenreAvecMethode[];
  return genres.find((g) => METHODE_DU_GENRE[g] === methode.method && HYPOTHESE_DU_GENRE[g] === methode.hypothesis);
}

export const CLES_CONVICTION: Record<SheetChart, ClesConviction> = {
  lead_cycle_h1: {
    enonce: "conviction.statement.lead_cycle_h1",
    nav: "conviction.nav.lead_cycle_h1",
  },
  lead_cycle_h5: {
    enonce: "conviction.statement.lead_cycle_h5",
    nav: "conviction.nav.lead_cycle_h5",
  },
  epic_governance_wait: {
    enonce: "conviction.statement.epic_governance_wait",
    nav: "conviction.nav.epic_governance_wait",
  },
  wip_age: {
    enonce: "conviction.statement.wip_age",
    nav: "conviction.nav.wip_age",
  },
  backlog_h2: {
    enonce: "conviction.statement.backlog_h2",
    nav: "conviction.nav.backlog_h2",
  },
  wip_cycle_time: {
    enonce: "conviction.statement.wip_cycle_time",
    nav: "conviction.nav.wip_cycle_time",
  },
};
