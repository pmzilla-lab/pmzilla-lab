// The bounds of the thresholds of the dated history (audit #629, A-63 / L3-04, decision R-20261107-20 order 4): the closed list of the codes,
// the bounds of each code, the pair that must stay ordered. Pure: no I/O, no clock. The server refuses a write outside them (400), and the
// reading of a history that is already inconsistent gives a declared error (SeuilsIncoherents), never a raw RangeError.
// Replaces: the free code and the free value of POST /api/thresholds (a code matching a pattern, any finite number). Removal: permanent
// while the history is written by the author through the route; the bounds change only on a decision of the author.
// The values are bounds of validity, not adopted values: the adopted values come from the history (D21), never from this package.
interface Borne {
  min: number;
  max: number;
  entier: boolean;
}

// Ratios and bands: from 0 to 10 (a relative gap above ten times the reference is not a threshold); counts: whole numbers.
const RATIO: Borne = { min: 0, max: 10, entier: false };
// The sample size of a median or a P85: a whole number, never under five: a sample under it is never reliable, and a size of 0 would remove
// the guard (A-63). A matter of statistics, not of masking. A size above 10000 is not a sample.
const TAILLE_MINIMALE_FIABILITE = 5;
const TAILLE: Borne = { min: TAILLE_MINIMALE_FIABILITE, max: 10_000, entier: true };

export const BORNES_SEUILS: Readonly<Record<string, Borne>> = {
  h5_band: RATIO,
  h5_double_band: RATIO,
  h5_run_rises: { min: 1, max: 100, entier: true },
  h5_run_min_cumulative_rise: RATIO,
  h5_floor: RATIO,
  h5_low_floor: RATIO,
  h1_lower: { min: 0, max: 100, entier: false },
  h1_upper: { min: 0, max: 100, entier: false },
  attachment_threshold_points: { min: 0, max: 100, entier: false },
  sample_median_min_items: TAILLE,
  sample_p85_min_items: TAILLE,
  // Conviction 2 (design D10): a wait in days (a wait above ten years is not a threshold) and a share in percent.
  c2_governance_days_max: { min: 0, max: 3650, entier: false },
  c2_governance_share_max: { min: 0, max: 100, entier: false },
  // mothra-slice-2 (design D3): validity bounds of the codes of hypothesis 2, the coverage (0 would remove the guard) and the freshness.
  h2_size: { min: TAILLE_MINIMALE_FIABILITE, max: 10_000, entier: true },
  h2_size_lower: { min: TAILLE_MINIMALE_FIABILITE, max: 10_000, entier: true },
  h2_age: { min: 0, max: 100, entier: false },
  h2_age_lower: { min: 0, max: 100, entier: false },
  defects_team_coverage_min: { min: 1, max: 100, entier: false },
  freshness_days: { min: 1, max: 365, entier: true },
  // R-1109: the thresholds of the competing explanations.
  capacity_ready_weeks_max: { min: 0, max: 52, entier: false },
  dependencies_blocked_share_max: { min: 0, max: 100, entier: false },
  unplanned_share_max: { min: 0, max: 100, entier: false },
  // WIP-cycle-time conviction (design D5), served since task 5.2; wip_start_coverage_min is shared with conviction C.
  wip_cycle_rank_min: { min: 0, max: 1, entier: false },
  wip_cycle_rank_null_max: { min: 0, max: 1, entier: false },
  wip_level_spread_min: { min: 0, max: 100, entier: false },
  wip_cycle_pairs_min: { min: 6, max: 120, entier: true },
  wip_start_coverage_min: { min: 0, max: 100, entier: false },
};

// Conviction C, WIP age (design D6): ratios, a rise in percent, a whole number of month ends, a rank coefficient and a coverage in percent. Held apart
// from the table above until task 7.2 (design D11, exposure of the kind): the codes are not in `TOUS_LES_CODES_SEUILS` yet, so no exposed table lists
// them, but the history still accepts and bounds them. Replaces: the entries of the table above. Removal: falls at task 7.2.
const BORNES_SEUILS_WIP: Readonly<Record<string, Borne>> = {
  wip_inflow_ratio_min: RATIO,
  wip_inflow_ratio_balance_max: RATIO,
  wip_age_rise_min: { min: 0, max: 1000, entier: false },
  wip_age_month_ends_min: { min: 6, max: 120, entier: true },
  wip_age_trend_rank_min: { min: 0, max: 1, entier: false },
};

const borneDe = (code: string): Borne | undefined =>
  Object.hasOwn(BORNES_SEUILS, code) ? BORNES_SEUILS[code] : Object.hasOwn(BORNES_SEUILS_WIP, code) ? BORNES_SEUILS_WIP[code] : undefined;

// The keys above are the codes of the closed list CODES_SEUILS (listes-fiche.ts), which is the source; a gap between the two is detected by
// contract/test/bornes-seuils.test.ts (same keys as TOUS_LES_CODES_SEUILS).
export function codeDeSeuilConnu(code: string): boolean {
  return borneDe(code) !== undefined;
}

// Whether a value is inside the bounds of its code (an unknown code has no bound: false).
export function seuilDansLesBornes(code: string, value: number): boolean {
  const borne = borneDe(code);
  if (borne === undefined || !Number.isFinite(value)) {
    return false;
  }
  return value >= borne.min && value <= borne.max && (!borne.entier || Number.isInteger(value));
}

// The pairs (lower, upper) that must stay ordered (R-20261107-29 decision 7): the two thresholds of hypothesis 1 (twoThresholds), strictly;
// the pairs of hypothesis 5, band under double band and low floor under floor, equal values allowed (third item: strictly ordered or not).
export const COUPLES_SEUILS: ReadonlyArray<readonly [string, string, boolean]> = [
  ["h1_lower", "h1_upper", true],
  ["h2_size_lower", "h2_size", true],
  ["h2_age_lower", "h2_age", true],
  ["h5_band", "h5_double_band", false],
  ["h5_low_floor", "h5_floor", false],
  // Conviction C (design D6, ordered pair): the balance maximum strictly under the minimum, so the neutral zone is never empty.
  ["wip_inflow_ratio_balance_max", "wip_inflow_ratio_min", true],
  // Conviction WIP-cycle-time (design D5, ordered pair): no positive association strictly under the rank minimum.
  ["wip_cycle_rank_null_max", "wip_cycle_rank_min", true],
];

// Same rounding as the verdict service, so that "equal" means the same thing there and here.
const arrondi = (x: number): number => Math.round(x * 1e9) / 1e9;

// The codes of the pairs that are not ordered in the history (the latest value of each code, the order of the date, then of the insertion).
export function couplesIncoherents(historique: ReadonlyArray<{ code: string; value: number; setOn: string }>): string[] {
  const dernier = (code: string): number | null => {
    const propres = historique.filter((h) => h.code === code).sort((a, b) => (a.setOn < b.setOn ? -1 : a.setOn > b.setOn ? 1 : 0));
    return propres.length === 0 ? null : propres[propres.length - 1].value;
  };
  const codes: string[] = [];
  for (const [bas, haut, strict] of COUPLES_SEUILS) {
    const vBas = dernier(bas);
    const vHaut = dernier(haut);
    if (vBas !== null && vHaut !== null && !(strict ? arrondi(vBas) < arrondi(vHaut) : arrondi(vBas) <= arrondi(vHaut))) {
      codes.push(bas, haut);
    }
  }
  return codes;
}
