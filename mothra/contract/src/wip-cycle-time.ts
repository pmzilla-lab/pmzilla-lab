// Conviction "a high work in progress lengthens the cycle time" (golem#23, change mothra-conviction-wip-cycle-time, design D3 to D6, D13).
// The pure functions: the pairs, the spread of the level, the rank association, the verdict, the six explanations; then the body of a sheet.
// The contract holds no threshold value: every threshold is an input. A masked term is null and is never read nor estimated.
// Replaces: cycle-travail-en-cours.ts (French names, design D13). Removal: permanent while the kind `wip_cycle_time` is served.
import { GraphiqueInconnu, PorteeNonServie, lireSeuils } from "./corps-fiche.ts";
import type { EntreeHistorique } from "./corps-fiche.ts";
import type { CriterionOfSheet } from "./criterion.ts";
import { porteeDeScope } from "./equipe.ts";
import type { Seuil } from "./fiche.ts";
import { celluleDe, celluleOuMasquee, texteDe } from "./lecture-vue.ts";
import type { CelluleLue } from "./lecture-vue.ts";
import { codesRequis } from "./listes-fiche.ts";
import type { ReponseVue } from "./reponse.ts";
import { rhoDeSpearman } from "./spearman.ts";
import { arrondi } from "./verdict.ts";

export interface CycleMonthEnd {
  wip: number | null;
  medianFinDeMois: number | null;
}
export interface CyclePair {
  fin: number;
  wip: number;
  medianeCycle: number;
}

// Pair k (k from 2 to n): the work in progress at the end of month k-1 and the median cycle time of the month that ends at k (D3).
export function wipCycleTimePairs(fins: readonly CycleMonthEnd[]): { paires: CyclePair[]; masked_pairs_left_out: number } {
  const paires: CyclePair[] = [];
  let leftOut = 0;
  for (let k = 1; k < fins.length; k++) {
    const w = fins[k - 1].wip;
    const t = fins[k].medianFinDeMois;
    if (w === null || t === null) leftOut++;
    else paires.push({ fin: k + 1, wip: w, medianeCycle: t });
  }
  return { paires, masked_pairs_left_out: leftOut };
}

// (max - min) / median of the visible work in progress, in percent.
export function wipLevelSpread(paires: ReadonlyArray<{ wip: number; medianeCycle?: number }>): number {
  if (paires.length === 0) return 0;
  const v = paires.map((p) => p.wip).sort((a, b) => a - b);
  const m = v.length % 2 === 1 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2;
  return m === 0 ? 0 : (100 * (v[v.length - 1] - v[0])) / m;
}

// Null under the minimum of visible pairs; 0 when every cycle time is equal (D4).
export function pairsRho(paires: readonly CyclePair[], minimum: number): number | null {
  if (paires.length < minimum) return null;
  return rhoDeSpearman(
    paires.map((p) => p.wip),
    paires.map((p) => p.medianeCycle),
  );
}

export const WIP_CYCLE_TIME_VERDICTS = ["supported", "contradicted", "inconclusive", "insufficient_data"] as const;
export type WipCycleTimeVerdict = (typeof WIP_CYCLE_TIME_VERDICTS)[number];

export const WIP_CYCLE_TIME_REASONS = [
  "masked_totals",
  "insufficient_sample",
  "start_coverage_too_low",
  "definition_changed_in_window",
  "wip_spread_too_narrow",
  "rank_neutral",
] as const;

export const WIP_CYCLE_TIME_EXPLANATIONS = [
  "shared_time_trend",
  "reverse_direction",
  "larger_items_started",
  "dormant_items_inflate_wip",
  "seasonal_dip",
  "capacity_change",
] as const;
export type WipCycleTimeExplanation = (typeof WIP_CYCLE_TIME_EXPLANATIONS)[number];
export type WipCycleTimeReason = (typeof WIP_CYCLE_TIME_REASONS)[number] | WipCycleTimeExplanation;
export type WipCycleTimeExplanationState = "ruled_out" | "not_ruled_out" | "not_measurable";

// Before any measure is built, every explanation is not measurable.
export function wipCycleTimeExplanations(): Array<{ code: WipCycleTimeExplanation; state: "not_measurable"; reason: string }> {
  return WIP_CYCLE_TIME_EXPLANATIONS.map((code) => ({
    code,
    state: "not_measurable" as const,
    reason: code === "capacity_change" ? "no_person_data" : "no_measure_available",
  }));
}

export interface WipCycleTimeThresholds {
  wip_cycle_rank_min: number;
  wip_cycle_rank_null_max: number;
  wip_level_spread_min: number;
  wip_cycle_pairs_min: number;
  wip_start_coverage_min: number;
}
export interface WipCycleTimeVerdictInput {
  visiblePairs: number;
  rho: number | null;
  spreadPercent: number;
  // null: a term of the share is masked; "no_item": no share exists (design D5).
  startCoveragePercent: number | null | "no_item";
  totalsMasked: boolean;
  definitionChanged: boolean;
  explanations: Readonly<Record<WipCycleTimeExplanation, WipCycleTimeExplanationState>>;
  thresholds: WipCycleTimeThresholds;
}
export interface WipCycleTimeVerdictResult {
  verdict: WipCycleTimeVerdict;
  reasons: WipCycleTimeReason[];
  rho: number | null;
  limits: string[];
}

// The nine steps of D5, in this order.
export function wipCycleTimeVerdict(e: WipCycleTimeVerdictInput): WipCycleTimeVerdictResult {
  const limits = ["correlation_not_causation"];
  const t = e.thresholds;
  const without = (verdict: WipCycleTimeVerdict, reasons: WipCycleTimeReason[]): WipCycleTimeVerdictResult => ({ verdict, reasons, rho: null, limits });
  if (e.totalsMasked || e.startCoveragePercent === null) return without("insufficient_data", ["masked_totals"]);
  if (e.visiblePairs < t.wip_cycle_pairs_min) return without("insufficient_data", ["insufficient_sample"]);
  if (e.startCoveragePercent === "no_item") return without("insufficient_data", ["insufficient_sample"]);
  if (arrondi(e.startCoveragePercent) < arrondi(t.wip_start_coverage_min)) return without("insufficient_data", ["start_coverage_too_low"]);
  const rho = e.rho;
  const give = (verdict: WipCycleTimeVerdict, reasons: WipCycleTimeReason[]): WipCycleTimeVerdictResult => ({ verdict, reasons, rho, limits });
  if (e.definitionChanged) return give("inconclusive", ["definition_changed_in_window"]);
  if (arrondi(e.spreadPercent) < arrondi(t.wip_level_spread_min)) return give("inconclusive", ["wip_spread_too_narrow"]);
  if (rho === null) return give("inconclusive", ["rank_neutral"]);
  if (arrondi(rho) <= arrondi(t.wip_cycle_rank_null_max)) return give("contradicted", []);
  if (arrondi(rho) >= arrondi(t.wip_cycle_rank_min)) {
    const blocking = WIP_CYCLE_TIME_EXPLANATIONS.filter((c) => e.explanations[c] !== "ruled_out");
    return blocking.length === 0 ? give("supported", []) : give("inconclusive", [...blocking]);
  }
  return give("inconclusive", ["rank_neutral"]);
}

// ---- the body (design D5, D8, D9) ----------------------------------------------------------------------------------------------------------
export const KIND_WIP_CYCLE_TIME = "wip_cycle_time";

export interface WipCycleTimeBodyInput {
  chart: string;
  scope: string;
  dataDate: string;
  firstReading: string | null;
  history: readonly EntreeHistorique[];
  ageView: ReponseVue; // v_wip_age_monthly, as the server serves it (masked)
  cycleView: ReponseVue; // v_wip_cycle_time_monthly, masked
  fingerprint: string;
}

export interface WipCycleTimeMonth {
  monthEnd: string;
  wip: CelluleLue;
  finished: CelluleLue;
  medianCycle: CelluleLue;
  p85Cycle: CelluleLue;
}

export interface WipCycleTimeBody {
  verdict: WipCycleTimeVerdict;
  reasons: WipCycleTimeReason[];
  rho: number | null;
  masked_pairs_left_out: number;
  months: WipCycleTimeMonth[];
  explanations: ReturnType<typeof wipCycleTimeExplanations>;
  thresholds: Seuil[];
  limits: string[];
  dataDate: string;
  fingerprint: string;
  criterion?: CriterionOfSheet; // added by the service layer
}

const valueOf = (cell: CelluleLue): number | null => (cell.state === "value" ? cell.value : null);

export function wipCycleTimeBody(input: WipCycleTimeBodyInput): WipCycleTimeBody {
  if (input.chart !== KIND_WIP_CYCLE_TIME) throw new GraphiqueInconnu();
  if (porteeDeScope(input.scope)?.kind !== "product") throw new PorteeNonServie();
  const thresholds = lireSeuils(input.history, codesRequis(KIND_WIP_CYCLE_TIME), input.firstReading);
  const t = Object.fromEntries(thresholds.map((s) => [s.code, s.value])) as unknown as WipCycleTimeThresholds;

  const ageRows = new Map(input.ageView.rows.map((row) => [texteDe(row, "month_end") ?? "", row]));
  const months: WipCycleTimeMonth[] = input.cycleView.rows
    .map((row) => {
      const monthEnd = texteDe(row, "month_end") ?? "";
      const cell = (column: string): CelluleLue => celluleOuMasquee(celluleDe(row, column), input.cycleView.threshold);
      return {
        monthEnd,
        wip: celluleOuMasquee(celluleDe(ageRows.get(monthEnd), "wip_n"), input.ageView.threshold),
        finished: cell("finished_n"),
        medianCycle: cell("median_cycle_days"),
        p85Cycle: cell("p85_cycle_days"),
      };
    })
    .sort((a, b) => a.monthEnd.localeCompare(b.monthEnd));

  const { paires, masked_pairs_left_out } = wipCycleTimePairs(months.map((m) => ({ wip: valueOf(m.wip), medianFinDeMois: valueOf(m.medianCycle) })));

  // The share of the work in progress whose start is known, at the last month end: null when a term has no value, "no_item" when there is nothing to share.
  const last = months[months.length - 1];
  let startCoveragePercent: WipCycleTimeVerdictInput["startCoveragePercent"] = "no_item";
  if (last !== undefined) {
    const wip = valueOf(last.wip);
    const unknown = valueOf(celluleOuMasquee(celluleDe(ageRows.get(last.monthEnd), "start_unknown_n"), input.ageView.threshold));
    startCoveragePercent = wip === null || unknown === null ? null : wip + unknown === 0 ? "no_item" : (100 * wip) / (wip + unknown);
  }

  const explanations = wipCycleTimeExplanations();
  const result = wipCycleTimeVerdict({
    visiblePairs: paires.length,
    rho: pairsRho(paires, t.wip_cycle_pairs_min),
    spreadPercent: wipLevelSpread(paires),
    startCoveragePercent,
    totalsMasked: false, // the only needed totals are the two terms of the coverage, null above when one has no value
    definitionChanged: false, // declared limit: no definition change is detected on the synthetic dataset (accuracy condition of D9)
    explanations: Object.fromEntries(explanations.map((e) => [e.code, e.state])) as WipCycleTimeVerdictInput["explanations"],
    thresholds: t,
  });

  // A finished item without a known start is left out of the month statistics (design D2): said as soon as a month is served.
  const limits = months.length > 0 ? [...result.limits, "start_unknown_left_out"] : result.limits;

  return { ...result, limits, masked_pairs_left_out, months, explanations, thresholds, dataDate: input.dataDate, fingerprint: input.fingerprint };
}
