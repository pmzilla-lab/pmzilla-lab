// The life cycle of the sheets in the interface (audit #629, A-04): the sheets in progress listed by state, and the review and the publication
// of one sheet. The source is injected by the entry of the bundle (the real one is `sourceCycleFicheHttp`), as the dashboard source and the
// reader of a sheet are; the pages read it and compute nothing. The list answers an opaque identifier, the kind, the scope code, the data date and
// the state of each sheet: no text, no count; the published sheets of one kind add the verdict and the team (R-1112).
import type { ReviewRequest } from "@mothra/contract";
import type { SheetChart } from "@mothra/contract/listes-fiche";

import type { EtatFiche, ReadState, ResultatAction } from "./fiche.ts";

// The states a sheet is "in progress" in: a draft waits for a review, a reviewed sheet waits for its publication. A published sheet is frozen.
export const ETATS_EN_COURS = ["draft", "reviewed"] as const satisfies readonly EtatFiche[];
export type EtatEnCours = (typeof ETATS_EN_COURS)[number];

export interface ResumeFiche {
  id: string;
  chart: SheetChart;
  // `team.<opaque identifier>`, as the sheet holds it.
  scope: string;
  dataDate: string;
  state: ReadState;
  // The published sheets of one kind only: the verdict code, and the team by name or by number (none at the product scope).
  verdict?: string;
  team?: string;
  teamNumber?: number;
}

// The answer of a list; `more` says that older sheets are left out (the published sheets of one kind).
export type SheetList = ResumeFiche[] & { more?: boolean };

// Any state, the published one included; with a kind, the sheets of that kind alone (the conviction page and its list of published sheets).
export type ListeurFiches = (etat: EtatFiche, genre?: SheetChart) => Promise<SheetList>;

// What the two pages read and write through. The actions give back the result of the route: success, or the code of the refusal.
export interface SourceCycleFiche {
  lister: ListeurFiches;
  // `read` is the written content the reviewer has on screen; the server refuses a review without it.
  relire: (id: string, read?: ReviewRequest) => Promise<ResultatAction>;
  publier: (id: string) => Promise<ResultatAction>;
  // The contest of a published version, its withdrawal and its correction (mothra-slice-2, D7), and the sheets to review (D8). A source
  // without them offers none.
  contest?: (id: string, version: number, reason: string, text: string) => Promise<ResultatAction>;
  withdraw?: (id: string, contestId: string) => Promise<ResultatAction>;
  // A success of the correction carries the identifier of the draft it created.
  correct?: (id: string) => Promise<ResultatAction & { id?: string }>;
  toReview?: () => Promise<Array<{ id: string }>>;
}

// The label of the link from a conviction page to the screen of its sheet: a contested sheet offers there its contest and its correction, never
// a review nor a publication.
export function cycleLinkKey(state: ReadState): string {
  return state === "contested" ? "fiche.cycle.contested" : "fiche.cycle.open";
}

// The cache key of the lists: `["sheets"]` is the prefix an action invalidates, so that a list is read again after a review or a publication.
export const CLE_LISTES_FICHES = ["sheets"] as const;

// One key per state and kind, no retry: an error code is an answer, not a fault to hide (as the dashboard and the sheet).
export function optionsListeFiches(lister: ListeurFiches, etat: EtatFiche, genre?: SheetChart) {
  return {
    queryKey: genre === undefined ? [...CLE_LISTES_FICHES, etat] : [...CLE_LISTES_FICHES, etat, genre],
    queryFn: () => (genre === undefined ? lister(etat) : lister(etat, genre)),
    retry: false,
    // A refusal stays the answer for this list: the page does not ask again by itself on mount (as the sheet).
    retryOnMount: false,
    refetchOnWindowFocus: false,
  };
}
