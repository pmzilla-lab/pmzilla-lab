// The closed lists of the sheet kinds on real data (mothra-slice-2 D5, masking-optional D4), alone in their file: a masking path
// (tools/finish_masking_paths.txt). A kind created later joins closed, by its own reviewed change; no setting opens a kind, and being
// listed lifts no other gate.
import type { SheetChart } from "./listes-fiche.ts";

export const REAL_DATA_SHEET_KINDS: readonly SheetChart[] = Object.freeze(["lead_cycle_h1"] as const);

// The kinds closed on real data whose published, frozen sheets stay readable there: nothing else of them is served, and no view is read for them
// (R-1117, decision of the author, 27/12). Provisional: R-1123 moves `backlog_h2` back to the list above and removes this one.
export const REAL_DATA_PUBLISHED_ONLY_KINDS: readonly SheetChart[] = Object.freeze(["backlog_h2"] as const);
