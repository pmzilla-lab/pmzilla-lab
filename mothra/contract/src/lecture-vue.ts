// Reading of the rows of a masked view answer (task 18.4): one place where a cell is read, for the dashboard and for the sheet.
// The answers read here are the output of the masking of the server (`appliquerRegle`, masking-optional): every count, statistic and share is a
// cell, a value or a masked cell. A plain number where a cell is expected is a fault, never read: the masking would be bypassed.
import type { Cellule } from "./cellule.ts";
import type { Mesure } from "./lead-cycle.ts";
import type { LigneReponse } from "./reponse.ts";

export type CelluleLue = { state: "value"; value: number } | { state: "masked"; threshold: number } | { state: "no_data" };

// The cell of a column of a row; `null` when there is no row (the quarter has no row in the view).
export function celluleDe(ligne: LigneReponse | undefined, colonne: string): CelluleLue | null {
  if (ligne === undefined) {
    return null;
  }
  const valeur: Cellule | string | number | null | undefined = ligne[colonne];
  if (typeof valeur === "object" && valeur !== null) {
    if (valeur.state === "masked") {
      return { state: "masked", threshold: valeur.threshold };
    }
    if (valeur.state === "no_data") {
      return { state: "no_data" };
    }
    if (valeur.state === "value" && typeof valeur.value === "number") {
      return { state: "value", value: valeur.value };
    }
  }
  throw new TypeError(`cellule attendue dans la colonne ${colonne}`);
}

// A plain text column (the team, the period, the quarter start); anything else is `null`.
export function texteDe(ligne: LigneReponse, colonne: string): string | null {
  const valeur = ligne[colonne];
  return typeof valeur === "string" ? valeur : null;
}

// A share of 0 or 100 percent is read as the masked cell (mothra-slice-2, D3 to D6): a zero or full share and a masked one are never told apart.
// Only when masking is on (threshold not null): with masking off the figure is shown as it is (masking-optional).
export function maskZeroOrFull(cell: CelluleLue, threshold: number | null): CelluleLue {
  return threshold !== null && cell.state === "value" && (cell.value <= 0 || cell.value >= 100) ? { state: "masked", threshold } : cell;
}

// The count and the share over a year, masked together as soon as one says zero or all, when masking is on.
// `items`, given by a sheet: fewer items under a year than the number read as none (R-1131).
export function overYearCells(count: CelluleLue, share: CelluleLue, threshold: number | null, items?: CelluleLue): { count: CelluleLue; share: CelluleLue } {
  if (threshold === null) return { count, share };
  const masked: CelluleLue = { state: "masked", threshold };
  const hidden = maskZeroOrFull(share, threshold) !== share || (count.state === "value" && (count.value === 0 || (items?.state === "value" && Math.abs(items.value - count.value) < threshold)));
  return hidden ? { count: masked, share: masked } : { count, share };
}

// The cell of an absent row: masked when masking is on (nothing is estimated), `no_data` otherwise.
export function celluleAbsente(seuil: number | null): { state: "masked"; threshold: number } | { state: "no_data" } {
  return seuil === null ? { state: "no_data" } : { state: "masked", threshold: seuil };
}

export function celluleOuMasquee(cellule: CelluleLue | null, seuil: number | null): CelluleLue {
  return cellule ?? celluleAbsente(seuil);
}

// A statistic (median or P85) with its headcount: masked when the statistic is masked or absent, "insufficient sample" when it is shown
// on fewer items than the reliability size (D22), a value otherwise.
export function mesureDeStatistique(statistique: CelluleLue | null, effectif: CelluleLue | null, taille: number, seuil: number | null): Mesure {
  if (statistique === null) {
    return celluleAbsente(seuil);
  }
  if (statistique.state === "masked") {
    return { state: "masked", threshold: statistique.threshold };
  }
  if (statistique.state === "no_data") {
    return { state: "no_data" };
  }
  // The item count stays next to the statistic, in the answer and in a frozen sheet (masking-optional D3, D6).
  if (effectif === null || effectif.state !== "value") {
    return { state: "insufficient_sample" };
  }
  if (effectif.value < taille) {
    return { state: "insufficient_sample", items: effectif.value };
  }
  return { state: "value", value: statistique.value, items: effectif.value };
}
