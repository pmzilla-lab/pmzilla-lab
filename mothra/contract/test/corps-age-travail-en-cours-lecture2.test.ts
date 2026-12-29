// Slice 1 of mothra-conviction-wip-age, task 10.1: the U rows of the body (design "Tests", D3, D6 step 3, D8, H-14, H-17), written before the code.
// Synthetic rows of the two views of slice 1, invented figures, no team, no key. Shapes fixed by these tests (the spec leaves them open): the body input takes
// `vueMensuelle` (v_wip_age_monthly) and `vueReference` (v_wip_cycle_time_reference), both optional so that the slice 0 rows stand unchanged; a month end of the body holds
// monthEnd, wip, atypical, dormant, startUnknown, defectsWip, medianAge, p85Age, medianAgeWithoutAtypical. Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";

import { corpsAgeTravailEnCours, verdictAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";

const M = { state: "masked" as const, threshold: 5 };
const v = (x: number | "m") => (x === "m" ? M : { state: "value" as const, value: x });
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
];
const FINS = ["2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30"];

interface Fin { wip?: number | "m"; unknown?: number | "m"; median?: number | "m" }
const reponse = (view: string, rows: unknown[]): ReponseVue => ({ view, threshold: 5, columns: [], rows: rows as LigneReponse[], sources: ["flow"] }) as unknown as ReponseVue;
// A rising median, 100 to 122, one point of the series per month end.
function mensuelle(dernier: Fin = {}, toutes: (i: number) => Fin = () => ({})): ReponseVue {
  return reponse("v_wip_age_monthly", FINS.map((month_end, i) => {
    const f: Fin = { wip: 80, unknown: 6, median: 100 + 2 * i, ...toutes(i), ...(i === FINS.length - 1 ? dernier : {}) };
    return {
      month_end, wip_n: v(f.wip!), atypical_n: v(7), dormant_n: v(8), start_unknown_n: v(f.unknown!), defects_wip_n: v(9),
      median_age_days: v(f.median!), p85_age_days: v(300), median_age_without_atypical_days: v(f.median === "m" ? "m" : f.median! - 10),
    };
  }));
}
const REFERENCE = reponse("v_wip_cycle_time_reference", [{ period: "pooled_year", p85_cycle_days: v(40) }]);
const hebdo = reponse("v_wip_flow_weekly", [{ week: "pooled_year", started_n: v(125), finished_n: v(100), abandoned_n: v(30) }]);

const corps = (vueMensuelle: ReponseVue = mensuelle(), seuils: Array<[string, number]> = SEPT) =>
  corpsAgeTravailEnCours({
    chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: null,
    historique: seuils.map(([code, value]) => ({ code, value, setOn: "2026-12-10" })), vue: hebdo, vueMensuelle, vueReference: REFERENCE, empreinte: "f".repeat(64),
  } as never);

test("the body reads the twelve month ends from the monthly view, counts and statistics as served, and the verdict is read on them", () => {
  const b = corps();
  const fins = b.ageSnapshot.monthEnds as unknown as Array<Record<string, unknown>>;
  assert.deepEqual(fins.map((f) => f.monthEnd), FINS);
  const dernier = fins[fins.length - 1];
  assert.deepEqual(
    ["wip", "atypical", "dormant", "startUnknown", "defectsWip", "medianAge", "p85Age", "medianAgeWithoutAtypical"].map((k) => dernier[k]),
    [80, 7, 8, 6, 9, 122, 300, 112].map(v),
  );
  assert.deepEqual(b.trend, { rises: true, risesWithoutAtypical: true });
  assert.equal(b.verdict, "inconclusive", "five explanations are not measurable: never supported");
  assert.equal(b.explanationReasons.length, 5);
});

test("the limits of D8 served in slice 1: start_unknown_left_out and dormant_shown_apart, never history_truncated (not served)", () => {
  const b = corps();
  assert.ok(b.limits.includes("start_unknown_left_out"));
  assert.ok(b.limits.includes("dormant_shown_apart"));
  assert.ok(!b.limits.includes("history_truncated"));
});

test("scenario Start coverage too low: 79 in progress with a start and 21 without give insufficient_data, start_coverage_too_low; 80 and 20 do not", () => {
  const bas = corps(mensuelle({ wip: 79, unknown: 21 }));
  assert.equal(bas.verdict, "insufficient_data");
  assert.deepEqual(bas.reasons, ["start_coverage_too_low"]);
  const juste = corps(mensuelle({ wip: 80, unknown: 20 }));
  assert.ok(!juste.reasons.includes("start_coverage_too_low"));
  assert.notEqual(juste.verdict, "insufficient_data");
});

test("scenario Start coverage masked: start_unknown or the work in progress masked at the last month end gives masked_totals, never start_coverage_too_low", () => {
  for (const dernier of [{ unknown: "m" as const }, { wip: "m" as const }, { wip: "m" as const, unknown: 21 }]) {
    const b = corps(mensuelle(dernier));
    assert.equal(b.verdict, "insufficient_data", JSON.stringify(dernier));
    assert.deepEqual(b.reasons, ["masked_totals"], JSON.stringify(dernier));
  }
});

test("scenario Start coverage masked: the verdict takes a null start coverage as masked", () => {
  const fin = { medianAge: v(100), medianAgeWithoutAtypical: v(90) };
  const r = verdictAgeTravailEnCours({
    started: v(125), finished: v(100), monthEnds: Array.from({ length: 8 }, () => fin), startCoverage: null, definitionChangedInWindow: false,
    explanations: ["dormant_items_inflate_wip", "waiting_not_working", "larger_items_started", "capacity_change", "seasonal_dip"].map((name) => ({ name, state: "ruled_out" })),
    thresholds: { inflowRatioMin: 1.2, inflowRatioBalanceMax: 1.1, ageRiseMin: 20, monthEndsMin: 6, trendRankMin: 0.5, p85MinItems: 20, startCoverageMin: 80 },
  } as never);
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["masked_totals"]);
});

test("scenario Common window of the two series: 6 month ends visible among 12 give a trend read on those 6 only; 5 give insufficient_sample", () => {
  // Visible 6..11 (rising from 112 to 122 would be under 20 percent): the window values rise from 100 to 130.
  const six = corps(mensuelle({}, (i) => ({ median: i < 6 ? "m" : 100 + 6 * (i - 6) })));
  assert.deepEqual(six.trend, { rises: true, risesWithoutAtypical: true });
  const cinq = corps(mensuelle({}, (i) => ({ median: i < 7 ? "m" : 100 + 8 * (i - 7) })));
  assert.equal(cinq.verdict, "insufficient_data");
  assert.deepEqual(cinq.reasons, ["insufficient_sample"]);
  assert.equal(cinq.trend, null);
});

test("scenario No item at the last month end (H-21): 0 in progress and 0 of unknown start give insufficient_data, insufficient_sample, with enough earlier month ends", () => {
  const vue = mensuelle({ wip: 0, unknown: 0 });
  const dernier = vue.rows[vue.rows.length - 1] as unknown as Record<string, unknown>;
  for (const column of ["median_age_days", "p85_age_days", "median_age_without_atypical_days"]) dernier[column] = { state: "no_data" };
  const b = corps(vue);
  assert.equal(b.verdict, "insufficient_data");
  assert.deepEqual(b.reasons, ["insufficient_sample"]);
});

// The minimum raised to 100 pins the coverage itself: any share under 100 % would then give start_coverage_too_low.
test("scenario Every start known: 12 in progress and a start_unknown of 0 at the last month end give a coverage of 100 %, neither masked_totals nor start_coverage_too_low", () => {
  const vue = mensuelle({ wip: 12, unknown: 0 });
  const tout = SEPT.map(([code, value]): [string, number] => [code, code === "wip_start_coverage_min" ? 100 : value]);
  for (const seuils of [SEPT, tout]) {
    const b = corps(vue, seuils);
    assert.ok(!b.reasons.includes("masked_totals"), JSON.stringify(b.reasons));
    assert.ok(!b.reasons.includes("start_coverage_too_low"), JSON.stringify(b.reasons));
    assert.notEqual(b.verdict, "insufficient_data");
  }
});
