// The WIP-age conviction (conviction C, change mothra-conviction-wip-age), slice 0, tasks 6.1 and 6.2: the verdict and the body of the sheet kind
// "wip_age" from synthetic inputs, with the default thresholds of design D6 GIVEN BY THE TEST (the contract holds no threshold value, H-11).
// Pure functions, no I/O, no clock. Invented figures, no team, no key, no name. Design D3, D5, D6, D7, D8, D10, D11, H-1, H-8, H-9, R-20261219-13.
// The rank coefficient is Spearman's rho (H-1). The series below are built from a rank permutation, so that their rho is known and checked here
// by an independent computation (a fixture that drifts fails before the function under test is blamed).
// Shapes fixed by these tests (the spec leaves them open): the result {verdict, reasons, explanationReasons, balance, trend, limits}, the body
// fields, the columns started_n, finished_n, abandoned_n and week of the weekly view. Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SeuilsNonFixes, GraphiqueInconnu, PorteeNonServie } from "../src/corps-fiche.ts";
import type { EntreeHistorique } from "../src/corps-fiche.ts";
import {
  CODES_MOTIFS_AGE_TRAVAIL_EN_COURS,
  CODES_VERDICT_AGE_TRAVAIL_EN_COURS,
  EXPLICATIONS_AGE_TRAVAIL_EN_COURS,
  KIND_AGE_TRAVAIL_EN_COURS,
  corpsAgeTravailEnCours,
  verdictAgeTravailEnCours,
} from "../src/corps-age-travail-en-cours.ts";
import type { EntreeAgeTravailEnCours, EntreeVerdictAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import { codeDeSeuilConnu, seuilDansLesBornes } from "../src/bornes-seuils.ts";
import { CODES_LIMITES, CODES_SEUILS, isSheetChart } from "../src/listes-fiche.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";

const M = { state: "masked" as const, threshold: 5 };
const v = (x: number | "m" | null) => (x === null ? null : x === "m" ? M : { state: "value" as const, value: x });

// The default thresholds of design D6 (R-20261219-08), written by the test. Percent for the rise and the coverage, as the history holds them.
const SEUILS = {
  inflowRatioMin: 1.2,
  inflowRatioBalanceMax: 1.1,
  ageRiseMin: 20,
  monthEndsMin: 6,
  trendRankMin: 0.5,
  p85MinItems: 20,
  startCoverageMin: 80,
};
const CODES_SEPT = [
  "wip_inflow_ratio_min",
  "wip_inflow_ratio_balance_max",
  "wip_age_rise_min",
  "wip_age_month_ends_min",
  "wip_age_trend_rank_min",
  "sample_p85_min_items",
  "wip_start_coverage_min",
];
const VALEURS_SEPT: Record<string, number> = {
  wip_inflow_ratio_min: 1.2,
  wip_inflow_ratio_balance_max: 1.1,
  wip_age_rise_min: 20,
  wip_age_month_ends_min: 6,
  wip_age_trend_rank_min: 0.5,
  sample_p85_min_items: 20,
  wip_start_coverage_min: 80,
};
const NOMS = ["dormant_items_inflate_wip", "waiting_not_working", "larger_items_started", "capacity_change", "seasonal_dip"];

// ---- the series: a rank permutation fixes the rho, the first and last values fix the relative rise -------------------------------------------
function rho(rangs: readonly number[]): number {
  const n = rangs.length;
  const somme = rangs.reduce((s, r, i) => s + (r - (i + 1)) ** 2, 0);
  return 1 - (6 * somme) / (n * (n * n - 1));
}
// Eight month ends, first and last ranks 1 and 8, the values linear in the rank between the first and the last value.
const PERMUTATIONS = {
  rho06: [1, 2, 5, 6, 7, 4, 3, 8], // 0.619
  rho04: [1, 3, 7, 6, 5, 4, 2, 8], // 0.405
  rho07: [1, 2, 4, 6, 7, 5, 3, 8], // 0.690
  rho05: [1, 3, 5, 6, 7, 4, 2, 8], // exactly 0.5
  rho0476: [1, 3, 5, 7, 6, 4, 2, 8], // 0.476
};
function serie(rangs: readonly number[], premier: number, dernier: number): number[] {
  return rangs.map((r) => premier + ((dernier - premier) * (r - 1)) / 7);
}
test("the fixtures: the rho of each permutation is the one its name says (independent computation)", () => {
  assert.ok(Math.abs(rho(PERMUTATIONS.rho06) - 0.62) < 0.03);
  assert.ok(Math.abs(rho(PERMUTATIONS.rho04) - 0.4) < 0.03);
  assert.ok(Math.abs(rho(PERMUTATIONS.rho07) - 0.7) < 0.03);
  assert.equal(rho(PERMUTATIONS.rho05), 0.5);
  assert.ok(rho(PERMUTATIONS.rho0476) < 0.5);
});

// A rising series: +25 percent, rho about 0.6, both for the median and for the median without the atypical items.
const HAUSSE = serie(PERMUTATIONS.rho06, 100, 125);
const PLATE = serie(PERMUTATIONS.rho06, 100, 100);
const fins = (medianes: readonly number[], sans: readonly number[] = medianes) =>
  medianes.map((m, i) => ({ medianAge: v(m) as { state: "value"; value: number }, medianAgeWithoutAtypical: v(sans[i]) as { state: "value"; value: number } }));

const TOUS_ECARTES = NOMS.map((name) => ({ name, state: "ruled_out" as const }));
const NON_MESURABLES = NOMS.map((name) => ({
  name,
  state: "not_measurable" as const,
  reason: name === "capacity_change" ? "no_person_data" : "no_measure_available",
}));

interface Opts {
  started?: number | "m" | null;
  finished?: number | "m" | null;
  monthEnds?: ReturnType<typeof fins>;
  coverage?: number;
  changed?: boolean;
  explanations?: Array<{ name: string; state: "ruled_out" | "not_ruled_out" | "not_measurable"; reason?: string }>;
}
function verdict(o: Opts = {}) {
  const entree = {
    started: v(o.started === undefined ? 125 : o.started),
    finished: v(o.finished === undefined ? 100 : o.finished),
    monthEnds: o.monthEnds ?? fins(HAUSSE),
    startCoverage: o.coverage ?? 100,
    definitionChangedInWindow: o.changed ?? false,
    explanations: o.explanations ?? NON_MESURABLES,
    thresholds: SEUILS,
  } as unknown as EntreeVerdictAgeTravailEnCours;
  return verdictAgeTravailEnCours(entree);
}

// ---- the verdict: scenarios of the delta spec --------------------------------------------------------------------------------------------
test("scenario Data agree, explanations not measurable: 125 for 100, both series up 25 percent at rho 0.6, one explanation not measurable: inconclusive, its code as the reason", () => {
  const e = TOUS_ECARTES.map((x) => (x.name === "larger_items_started" ? { name: x.name, state: "not_measurable" as const, reason: "no_measure_available" } : x));
  const r = verdict({ explanations: e });
  assert.equal(r.verdict, "inconclusive");
  assert.deepEqual(r.explanationReasons.map((x) => [x.explanation, x.state, x.reason]), [["larger_items_started", "not_measurable", "no_measure_available"]]);
  assert.equal(r.balance, "more_started");
  assert.deepEqual(r.trend, { rises: true, risesWithoutAtypical: true });
});

test("scenario Data agree, explanations ruled out: supported, with the limit correlation_not_causation", () => {
  const r = verdict({ explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "supported");
  assert.deepEqual(r.reasons, []);
  assert.deepEqual(r.explanationReasons, []);
  assert.ok(r.limits.includes("correlation_not_causation"));
});

test("one explanation not ruled out forbids supported, whatever the others", () => {
  const e = TOUS_ECARTES.map((x) => (x.name === "seasonal_dip" ? { name: x.name, state: "not_ruled_out" as const } : x));
  const r = verdict({ explanations: e });
  assert.equal(r.verdict, "inconclusive");
  assert.deepEqual(r.explanationReasons.map((x) => x.explanation), ["seasonal_dip"]);
});

test("scenario Flow in balance and age stable: 105 for 100 and a median up 10 percent: contradicted, whatever the explanations", () => {
  const dix = serie(PERMUTATIONS.rho06, 100, 110);
  for (const explanations of [NON_MESURABLES, TOUS_ECARTES]) {
    const r = verdict({ started: 105, monthEnds: fins(dix), explanations });
    assert.equal(r.verdict, "contradicted");
    assert.equal(r.balance, "in_balance");
  }
});

test("scenario Age carried by a few atypical items: the median rises, the median without the atypical items does not: contradicted", () => {
  const r = verdict({ monthEnds: fins(HAUSSE, PLATE), explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "contradicted");
  assert.deepEqual(r.trend, { rises: true, risesWithoutAtypical: false });
});

test("scenario Start coverage too low: 79 percent gives insufficient_data and start_coverage_too_low; at 80 percent that reason is absent", () => {
  const bas = verdict({ coverage: 79, explanations: TOUS_ECARTES });
  assert.equal(bas.verdict, "insufficient_data");
  assert.deepEqual(bas.reasons, ["start_coverage_too_low"]);
  const juste = verdict({ coverage: 80, explanations: TOUS_ECARTES });
  assert.ok(!juste.reasons.includes("start_coverage_too_low"));
  assert.equal(juste.verdict, "supported");
});

// Review of 4768cfeba, finding 4 (task 6.3): step 2 shows no age trend at ANY of its exits, the finished-items exit included (it computed one).
// Review of 4768cfeba, finding 8: the verdict input holds no reference P85 (step 2 reads the count of finished items), so the fixture gives none.
test("scenario Too few finished items for the reference: 19 finished items give insufficient_data, insufficient_sample and no age trend, though the series rise", () => {
  const r = verdict({ finished: 19, started: 24, explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
  assert.equal(r.trend, null);
  const vingt = verdict({ finished: 20, started: 25, explanations: TOUS_ECARTES });
  assert.ok(!vingt.reasons.includes("insufficient_sample"));
  assert.equal(vingt.verdict, "supported");
});

test("scenario Too few month ends: 5 visible month ends give insufficient_data, insufficient_sample and no trend", () => {
  const r = verdict({ monthEnds: fins([100, 105, 112, 118, 125]), explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
  assert.equal(r.trend, null);
});

test("6 visible month ends is the minimum: the trend is read; a masked month end is not a visible one", () => {
  const six = verdict({ monthEnds: fins([100, 105, 112, 118, 122, 125]), explanations: TOUS_ECARTES });
  assert.notEqual(six.trend, null);
  assert.equal(six.verdict, "supported");
  // 8 month ends, 3 of them with a masked median: 5 visible.
  const huit = fins(HAUSSE);
  const masques = huit.map((m, i) => (i === 2 || i === 4 || i === 5 ? { ...m, medianAge: M, medianAgeWithoutAtypical: M } : m));
  const r = verdict({ monthEnds: masques as unknown as ReturnType<typeof fins>, explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
  assert.equal(r.trend, null);
});

// Review of 4768cfeba, finding 5 (task 6.3, H-14, confirmed by R-20261219-16, count refined by task 6.4: the common window of the two series
// below): a median without the atypical items masked under the floor is not a visible month end, and a conclusion is never drawn from masked cells.
const masquerSansAtypiques = (serie: ReturnType<typeof fins>, indices: readonly number[]) =>
  serie.map((m, i) => (indices.includes(i) ? { ...m, medianAgeWithoutAtypical: M } : m)) as unknown as ReturnType<typeof fins>;
const masquerMedianes = (serie: ReturnType<typeof fins>, indices: readonly number[]) =>
  serie.map((m, i) => (indices.includes(i) ? { ...m, medianAge: M } : m)) as unknown as ReturnType<typeof fins>;

test("scenario Too few month ends without the atypical items: 8 visible medians, 3 visible medians without atypical items: insufficient_data, insufficient_sample, no trend, never contradicted", () => {
  const huit = fins(HAUSSE);
  const troisSansAtypiques = masquerSansAtypiques(huit, [1, 2, 4, 5, 6]);
  for (const explanations of [TOUS_ECARTES, NON_MESURABLES]) {
    const r = verdict({ monthEnds: troisSansAtypiques, explanations });
    assert.equal(r.verdict, "insufficient_data");
    assert.deepEqual(r.reasons, ["insufficient_sample"]);
    assert.equal(r.trend, null);
    assert.deepEqual(r.explanationReasons, []);
  }
});

test("6 visible month ends is enough and 5 is not, on either series, the other series being complete (the common window is then the visible series)", () => {
  const huit = fins(HAUSSE);
  // 6 visible without the atypical items (2 masked): both series are read, the verdict is not stopped at step 2.
  const six = verdict({ monthEnds: masquerSansAtypiques(huit, [2, 4]), explanations: TOUS_ECARTES });
  assert.deepEqual(six.trend, { rises: true, risesWithoutAtypical: true });
  assert.equal(six.verdict, "supported");
  // 5 visible without the atypical items (3 masked).
  const cinq = verdict({ monthEnds: masquerSansAtypiques(huit, [2, 4, 5]), explanations: TOUS_ECARTES });
  assert.equal(cinq.verdict, "insufficient_data");
  assert.deepEqual(cinq.reasons, ["insufficient_sample"]);
  assert.equal(cinq.trend, null);
  // The median short and the median without the atypical items complete: either short stops at step 2.
  const medianeCourte = verdict({ monthEnds: masquerMedianes(huit, [2, 4, 5]), explanations: TOUS_ECARTES });
  assert.equal(medianeCourte.verdict, "insufficient_data");
  assert.deepEqual(medianeCourte.reasons, ["insufficient_sample"]);
  assert.equal(medianeCourte.trend, null);
});

test("a month end visible for the median and masked without the atypical items does not count: the second series is never read from masked cells", () => {
  // Median flat and complete over 8 month ends; without the atypical items only 4 visible: no 'does not rise' read from the masked ones.
  const r = verdict({ started: 105, monthEnds: masquerSansAtypiques(fins(PLATE), [0, 1, 2, 3]), explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
  assert.equal(r.trend, null);
});

test("every exit of step 2 shows no trend: finished items, median month ends, month ends without the atypical items", () => {
  const sorties = [
    verdict({ finished: 19, started: 24, explanations: TOUS_ECARTES }),
    verdict({ monthEnds: fins([100, 105, 112, 118, 125]), explanations: TOUS_ECARTES }),
    verdict({ monthEnds: masquerSansAtypiques(fins(HAUSSE), [1, 2, 4, 5, 6]), explanations: TOUS_ECARTES }),
  ];
  for (const r of sorties) {
    assert.equal(r.verdict, "insufficient_data");
    assert.deepEqual(r.reasons, ["insufficient_sample"]);
    assert.equal(r.trend, null);
  }
});

test("scenario Rise without a steady trend: 8 month ends, +30 percent, rho about 0.4: the median does not rise, the verdict is not supported", () => {
  const r = verdict({ monthEnds: fins(serie(PERMUTATIONS.rho04, 100, 130)), explanations: TOUS_ECARTES });
  assert.equal(r.trend?.rises, false);
  assert.notEqual(r.verdict, "supported");
});

test("scenario Rise under the threshold: 8 month ends, +15 percent, rho about 0.7: the median does not rise", () => {
  const r = verdict({ monthEnds: fins(serie(PERMUTATIONS.rho07, 100, 115)), explanations: TOUS_ECARTES });
  assert.equal(r.trend?.rises, false);
  assert.notEqual(r.verdict, "supported");
});

test("both tests are at or above: exactly +20 percent with a rho of exactly 0.5 rises; just under on either side it does not", () => {
  assert.equal(verdict({ monthEnds: fins(serie(PERMUTATIONS.rho05, 100, 120)) }).trend?.rises, true);
  assert.equal(verdict({ monthEnds: fins(serie(PERMUTATIONS.rho05, 100, 119)) }).trend?.rises, false);
  assert.equal(verdict({ monthEnds: fins(serie(PERMUTATIONS.rho0476, 100, 130)) }).trend?.rises, false);
});

test("a falling series does not rise (negative rho, negative difference)", () => {
  const baisse = serie(PERMUTATIONS.rho06, 125, 100);
  assert.equal(verdict({ monthEnds: fins(baisse) }).trend?.rises, false);
});

test("the rise of the median and the rise without the atypical items are judged separately", () => {
  const r = verdict({ monthEnds: fins(HAUSSE, serie(PERMUTATIONS.rho04, 100, 130)) });
  assert.deepEqual(r.trend, { rises: true, risesWithoutAtypical: false });
});

// ---- the neutral zone (R-20261219-08, H-6) ---------------------------------------------------------------------------------------------
test("scenario Neutral zone of the ratio: 115 for 100, both series up 25 percent at rho 0.6: inconclusive, inflow_ratio_neutral, no statement on the balance", () => {
  for (const explanations of [NON_MESURABLES, TOUS_ECARTES]) {
    const r = verdict({ started: 115, explanations });
    assert.equal(r.verdict, "inconclusive");
    assert.deepEqual(r.reasons, ["inflow_ratio_neutral"]);
    assert.equal(r.balance, null);
  }
});

test("scenario Bounds of the neutral zone: 110 for 100 without a rise is contradicted; 120 for 100 reaches the minimum, it is not the neutral zone", () => {
  const plate = fins(PLATE);
  const dix = verdict({ started: 110, monthEnds: plate });
  assert.equal(dix.verdict, "contradicted");
  assert.equal(dix.balance, "in_balance");
  const vingt = verdict({ started: 120, explanations: TOUS_ECARTES });
  assert.equal(vingt.verdict, "supported");
  assert.ok(!vingt.reasons.includes("inflow_ratio_neutral"));
  assert.equal(vingt.balance, "more_started");
});

test("scenario Neutral zone with age carried by atypical items: 115 for 100, median up 25 percent, without the atypical items flat: contradicted", () => {
  const r = verdict({ started: 115, monthEnds: fins(HAUSSE, PLATE) });
  assert.equal(r.verdict, "contradicted");
  assert.ok(!r.reasons.includes("inflow_ratio_neutral"));
});

// ---- the order of D6 and the cases the scenarios do not name ---------------------------------------------------------------------------
test("step 1: a masked or absent total gives insufficient_data with masked_totals, before every other case", () => {
  for (const o of [{ started: "m" as const }, { finished: "m" as const }, { started: null }, { finished: null }]) {
    const r = verdict({ ...o, coverage: 10, changed: true, monthEnds: fins([100]) });
    assert.equal(r.verdict, "insufficient_data", JSON.stringify(o));
    assert.deepEqual(r.reasons, ["masked_totals"], JSON.stringify(o));
    assert.equal(r.balance, null);
  }
});

test("step 2 comes before step 3: too few finished items and a low coverage give insufficient_sample only", () => {
  const r = verdict({ finished: 10, started: 13, coverage: 10 });
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
});

test("step 3 comes before step 4: a low coverage and a definition changed in the window give start_coverage_too_low", () => {
  const r = verdict({ coverage: 50, changed: true });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["start_coverage_too_low"]);
});

test("step 4: a definition changed in the window gives inconclusive with definition_changed_in_window, even for data that would support or contradict", () => {
  for (const o of [{ explanations: TOUS_ECARTES }, { started: 105, monthEnds: fins(PLATE) }]) {
    const r = verdict({ ...o, changed: true });
    assert.equal(r.verdict, "inconclusive");
    assert.deepEqual(r.reasons, ["definition_changed_in_window"]);
  }
});

test("step 5 holds whatever the states of the explanations: contradicted data stay contradicted", () => {
  const mixtes = [
    { name: NOMS[0], state: "not_ruled_out" as const },
    { name: NOMS[1], state: "not_measurable" as const, reason: "no_measure_available" },
    { name: NOMS[2], state: "ruled_out" as const },
    { name: NOMS[3], state: "not_measurable" as const, reason: "no_person_data" },
    { name: NOMS[4], state: "ruled_out" as const },
  ];
  assert.equal(verdict({ started: 100, monthEnds: fins(PLATE), explanations: mixtes }).verdict, "contradicted");
});

test("step 9: a ratio in balance with both series rising, or a ratio above the minimum with no rise, is inconclusive, never contradicted nor supported", () => {
  const equilibre = verdict({ started: 105, explanations: TOUS_ECARTES });
  assert.equal(equilibre.verdict, "inconclusive");
  const sansHausse = verdict({ started: 125, monthEnds: fins(PLATE), explanations: TOUS_ECARTES });
  assert.equal(sansHausse.verdict, "inconclusive");
});

test("the five explanations are required, each once", () => {
  assert.throws(() => verdict({ explanations: TOUS_ECARTES.slice(0, 4) }), /explications/);
  assert.throws(() => verdict({ explanations: [...TOUS_ECARTES.slice(0, 4), TOUS_ECARTES[0]] }), /explications/);
  assert.throws(() => verdict({ explanations: [...TOUS_ECARTES.slice(0, 4), { name: "unplanned_work", state: "ruled_out" as const }] }), /explications/);
});

test("the limit correlation_not_causation is carried by every verdict", () => {
  const cas: Opts[] = [
    { explanations: TOUS_ECARTES },
    {},
    { started: 105, monthEnds: fins(PLATE) },
    { coverage: 10 },
    { started: "m" },
    { started: 115 },
    { changed: true },
    { monthEnds: fins([1, 2]) },
  ];
  for (const o of cas) assert.ok(verdict(o).limits.includes("correlation_not_causation"), JSON.stringify(o));
});

test("the closed lists of the kind: four verdict codes, the reasons of D6 and D10, the five explanations; every result stays inside them (H-9)", () => {
  assert.deepEqual([...CODES_VERDICT_AGE_TRAVAIL_EN_COURS].sort(), ["contradicted", "inconclusive", "insufficient_data", "supported"]);
  assert.deepEqual(
    [...CODES_MOTIFS_AGE_TRAVAIL_EN_COURS].sort(),
    ["definition_changed_in_window", "inflow_ratio_neutral", "insufficient_sample", "masked_totals", "start_coverage_too_low"],
  );
  assert.deepEqual([...EXPLICATIONS_AGE_TRAVAIL_EN_COURS], NOMS);
  const cas: Opts[] = [{ explanations: TOUS_ECARTES }, {}, { coverage: 10 }, { started: "m" }, { started: 115 }, { changed: true }, { finished: 10 }];
  for (const o of cas) {
    const r = verdict(o);
    assert.ok((CODES_VERDICT_AGE_TRAVAIL_EN_COURS as readonly string[]).includes(r.verdict));
    for (const m of r.reasons) assert.ok((CODES_MOTIFS_AGE_TRAVAIL_EN_COURS as readonly string[]).includes(m), m);
  }
});

test("the verdict reads the thresholds it is given, none of its own: another minimum ratio moves the neutral zone", () => {
  const entree = {
    started: v(130),
    finished: v(100),
    monthEnds: fins(HAUSSE),
    startCoverage: 100,
    definitionChangedInWindow: false,
    explanations: TOUS_ECARTES,
    thresholds: { ...SEUILS, inflowRatioMin: 1.4 },
  } as unknown as EntreeVerdictAgeTravailEnCours;
  const r = verdictAgeTravailEnCours(entree);
  assert.equal(r.verdict, "inconclusive");
  assert.deepEqual(r.reasons, ["inflow_ratio_neutral"]);
});

// ---- the body (reading 1, slice 0) -----------------------------------------------------------------------------------------------------
const DATE = "2026-12-14";
const historique = (sans: string[] = []): EntreeHistorique[] =>
  CODES_SEPT.filter((code) => !sans.includes(code)).map((code) => ({ code, value: VALEURS_SEPT[code], setOn: "2026-12-10" }));

interface Semaine {
  week: string;
  s: number | "m";
  f: number | "m";
  a: number | "m";
}
const ligne = (s: Semaine): LigneReponse => ({ week: s.week, started_n: v(s.s), finished_n: v(s.f), abandoned_n: v(s.a) }) as unknown as LigneReponse;
const SEMAINES: Semaine[] = [
  { week: "2026-W40", s: 12, f: 9, a: 5 }, // net -2
  { week: "2026-W41", s: 15, f: 10, a: 6 }, // net -1, running -3
  { week: "2026-W42", s: 11, f: 8, a: "m" }, // net masked, running masked from here
  { week: "2026-W43", s: 9, f: 7, a: 5 }, // net -3, running still masked
];
function vue(semaines: Semaine[] = SEMAINES, total: Semaine | null = { week: "pooled_year", s: 125, f: 100, a: 30 }): ReponseVue {
  const rows = semaines.map(ligne);
  if (total !== null) rows.push(ligne(total));
  return { view: "v_wip_flow_weekly", threshold: 5, columns: [], rows, sources: ["flow"] } as unknown as ReponseVue;
}
function entree(sur: Partial<EntreeAgeTravailEnCours> = {}, semaines?: Semaine[], total?: Semaine | null): EntreeAgeTravailEnCours {
  return {
    chart: KIND_AGE_TRAVAIL_EN_COURS,
    scope: "product",
    dataDate: DATE,
    premiereLecture: "2026-12-12",
    historique: historique(),
    vue: vue(semaines, total),
    empreinte: "e".repeat(64),
    ...sur,
  } as EntreeAgeTravailEnCours;
}
const corps = (sur: Partial<EntreeAgeTravailEnCours> = {}, semaines?: Semaine[], total?: Semaine | null) => corpsAgeTravailEnCours(entree(sur, semaines, total));

test("the seven threshold codes are known codes of the closed list, and the default values of design D6 are inside their bounds (else the history refuses them)", () => {
  for (const code of CODES_SEPT) {
    assert.ok(codeDeSeuilConnu(code), code);
    assert.ok(seuilDansLesBornes(code, VALEURS_SEPT[code]), code);
  }
  // the whole-number minimums are whole numbers, never a fraction
  assert.ok(!seuilDansLesBornes("wip_age_month_ends_min", 5.5));
  assert.ok(!seuilDansLesBornes("wip_age_month_ends_min", 0));
});

// Design D11, exposure of the kind: since task 7.2 the kind is IN the closed list of sheet kinds, with its page (inverted from "outside the closed list
// until its page", which the header of the hidden-kind cases made fall at 7.2). Its seven threshold codes stay declared, by the lists of codes.
test("the kind wip_age is in the closed list of sheet kinds since its page, its seven threshold codes stay declared", () => {
  assert.equal(KIND_AGE_TRAVAIL_EN_COURS, "wip_age");
  assert.ok(isSheetChart("wip_age"));
  assert.deepEqual([...CODES_SEUILS.wip, "sample_p85_min_items"].sort(), [...CODES_SEPT].sort());
});

test("scenario Weekly balance: a week with three visible counts gives the three counts, the net flow and the running sum", () => {
  const b = corps();
  const [s1, s2] = b.inflowOutflow.weeks;
  assert.equal(s1.week, "2026-W40");
  assert.deepEqual([s1.started, s1.finished, s1.abandoned], [v(12), v(9), v(5)]);
  assert.deepEqual(s1.netFlow, { state: "value", value: -2 });
  assert.deepEqual(s1.runningSum, { state: "value", value: -2 });
  assert.deepEqual(s2.netFlow, { state: "value", value: -1 });
  assert.deepEqual(s2.runningSum, { state: "value", value: -3 });
});

test("scenario Net flow with a masked term: the net flow of that week and the running sum from that week on are masked, never estimated", () => {
  const b = corps();
  const [, , s3, s4] = b.inflowOutflow.weeks;
  for (const cellule of [s3.netFlow, s3.runningSum, s4.runningSum]) {
    assert.equal(cellule.state, "masked");
    assert.ok(!("value" in cellule));
  }
  // The following week's own net flow is still computable from its visible terms.
  assert.deepEqual(s4.netFlow, { state: "value", value: -3 });
  assert.deepEqual(s3.abandoned, M);
});

test("a masked started or finished count masks the net flow as well", () => {
  const b = corps({}, [{ week: "2026-W40", s: "m", f: 9, a: 5 }, { week: "2026-W41", s: 12, f: "m", a: 5 }, { week: "2026-W42", s: 12, f: 9, a: 5 }]);
  const [a, c, d] = b.inflowOutflow.weeks;
  assert.equal(a.netFlow.state, "masked");
  assert.equal(c.netFlow.state, "masked");
  assert.equal(c.runningSum.state, "masked");
  assert.deepEqual(d.netFlow, { state: "value", value: -2 });
  assert.equal(d.runningSum.state, "masked");
});

test("reading 1 carries no verdict of its own and no creation count: only started, finished, abandoned, net flow and running sum per week", () => {
  const b = corps();
  for (const w of b.inflowOutflow.weeks) {
    assert.deepEqual(Object.keys(w).sort(), ["abandoned", "finished", "netFlow", "runningSum", "started", "week"]);
  }
});

test("scenario No measure built: the five explanations are not measurable, capacity_change with no_person_data, the four others with no_measure_available", () => {
  const b = corps();
  assert.deepEqual(b.explanations.map((e) => e.name), NOMS);
  for (const e of b.explanations) {
    assert.equal(e.state, "not_measurable");
    assert.equal(e.reason, e.name === "capacity_change" ? "no_person_data" : "no_measure_available");
    assert.ok(!("measure" in e));
  }
});

test("H-8: reading 2 is not built, the month-end series is empty: insufficient_data, insufficient_sample, no trend, an empty snapshot", () => {
  const b = corps();
  assert.equal(b.verdict, "insufficient_data");
  assert.deepEqual(b.reasons, ["insufficient_sample"]);
  assert.equal(b.trend, null);
  assert.deepEqual(b.ageSnapshot.monthEnds, []);
});

test("a masked total of the pooled year gives insufficient_data with masked_totals, in the body too; no total row is the same", () => {
  for (const total of [{ week: "pooled_year", s: "m" as const, f: 100, a: 30 }, { week: "pooled_year", s: 125, f: "m" as const, a: 30 }, null]) {
    const b = corps({}, undefined, total);
    assert.equal(b.verdict, "insufficient_data");
    assert.deepEqual(b.reasons, ["masked_totals"]);
  }
});

test("the limits of the sheet: correlation_not_causation, from the closed list of limits", () => {
  const b = corps();
  assert.ok(b.limits.includes("correlation_not_causation"));
  for (const limite of b.limits) assert.ok((CODES_LIMITES as readonly string[]).includes(limite), "liste fermee : " + limite);
});

test("the body holds the thresholds read from the history, with their dates", () => {
  const b = corps();
  assert.deepEqual(b.thresholds.map((s) => s.code).sort(), [...CODES_SEPT].sort());
  assert.equal(b.thresholds.find((s) => s.code === "wip_inflow_ratio_min")?.value, 1.2);
  assert.equal(b.thresholds.find((s) => s.code === "wip_inflow_ratio_min")?.fixedOn, "2026-12-10");
});

test("a threshold set after the first reading is flagged, as for every sheet", () => {
  const tard: EntreeHistorique[] = [...historique(), { code: "wip_inflow_ratio_min", value: 1.3, setOn: "2026-12-13" }];
  const b = corps({ historique: tard, premiereLecture: "2026-12-12" });
  const s = b.thresholds.find((x) => x.code === "wip_inflow_ratio_min");
  assert.equal(s?.value, 1.3);
  assert.deepEqual(s?.modifiedAfterReading, { formerValue: 1.2, formerDate: "2026-12-10" });
});

test("a threshold missing from the history gives THRESHOLDS_NOT_SET naming the code, whichever of the seven it is, and no body", () => {
  for (const code of CODES_SEPT) {
    assert.throws(
      () => corps({ historique: historique([code]) }),
      (e: unknown) => e instanceof SeuilsNonFixes && e.codes.includes(code),
      code,
    );
  }
  assert.throws(() => corps({ historique: [] }), SeuilsNonFixes);
});

test("the scope: product is served; a team scope and a component scope are refused; another kind is refused", () => {
  assert.doesNotThrow(() => corps({ scope: "product" }));
  assert.throws(() => corps({ scope: "team.alpha" }), PorteeNonServie);
  assert.throws(() => corps({ scope: "component.alpha" }), PorteeNonServie);
  assert.throws(() => corps({ chart: "lead_cycle_h1" }), GraphiqueInconnu);
});

test("the body holds no team, no person, no key: nothing of the sheet names one", () => {
  const texte = JSON.stringify(corps());
  assert.ok(!/team|person|\bkey\b|assignee/i.test(texte.replace(/"scope":"product"/, "").replaceAll("no_person_data", "")), texte.slice(0, 200));
});

test("the body takes its weeks as the view gives them: no week added, none dropped, in the order served", () => {
  const b = corps();
  assert.deepEqual(b.inflowOutflow.weeks.map((w) => w.week), SEMAINES.map((s) => s.week));
  assert.deepEqual(b.inflowOutflow.pooledYear, { started: v(125), finished: v(100), abandoned: v(30) });
});

// ---- task 6.4, H-14 (R-20261219-16): the common window of the two series -------------------------------------------------------------------
// The month ends counted against wip_age_month_ends_min are those visible in BOTH series; both rises are read over them only. The pooled year
// has 12 month ends here, so that each series can hide a different set of them. A masking never leads to contradicted.
const DOUZE = 12;
const masquerLesDeux = (serie: ReturnType<typeof fins>, medianes: readonly number[], sans: readonly number[]) =>
  serie.map((m, i) => ({
    ...m,
    medianAge: medianes.includes(i) ? M : m.medianAge,
    medianAgeWithoutAtypical: sans.includes(i) ? M : m.medianAgeWithoutAtypical,
  })) as unknown as ReturnType<typeof fins>;
const plage = (de: number, a: number) => Array.from({ length: a - de + 1 }, (_, i) => de + i);
const lineaire = (n: number, premier: number, dernier: number) => Array.from({ length: n }, (_, i) => premier + ((dernier - premier) * i) / (n - 1));

test("scenario Common window of the two series: 8 visible month ends for the median, 7 without the atypical items, 5 in common: insufficient_sample, no trend, never contradicted", () => {
  // Median hidden at 0..3 (8 visible), without atypical items hidden at 2..6 (7 visible), visible in both: 7..11 = 5.
  const serie = masquerLesDeux(fins(lineaire(DOUZE, 100, 125)), plage(0, 3), plage(2, 6));
  for (const explanations of [TOUS_ECARTES, NON_MESURABLES]) {
    const r = verdict({ monthEnds: serie, explanations });
    assert.equal(r.verdict, "insufficient_data");
    assert.notEqual(r.verdict, "contradicted");
    assert.deepEqual(r.reasons, ["insufficient_sample"]);
    assert.equal(r.trend, null);
    assert.deepEqual(r.explanationReasons, []);
  }
});

test("scenario Common window of the two series: 6 visible in both is enough, the verdict is read", () => {
  // Median hidden at 0..3 (8 visible), without atypical items hidden at 1..5 (7 visible), visible in both: 6..11 = 6.
  const valeurs = [...Array(6).fill(100), ...lineaire(6, 100, 125)]; // the common window rises by 25 percent
  const serie = masquerLesDeux(fins(valeurs), plage(0, 3), plage(1, 5));
  const r = verdict({ monthEnds: serie, explanations: TOUS_ECARTES });
  assert.deepEqual(r.trend, { rises: true, risesWithoutAtypical: true });
  assert.equal(r.verdict, "supported");
});

test("the count is on the common window, not on each series: 6 visible in each series, only 4 in common, is insufficient_sample", () => {
  // 8 month ends, the median hidden at 0 and 1, the median without the atypical items hidden at 6 and 7: 6 visible each, 4 in common.
  const huit = masquerLesDeux(fins(HAUSSE), [0, 1], [6, 7]);
  const r = verdict({ monthEnds: huit, explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
  assert.equal(r.trend, null);
  // No month end in common at all: 6 visible each, none shared.
  const disjoints = masquerLesDeux(fins(lineaire(DOUZE, 100, 125)), plage(0, 5), plage(6, 11));
  const d = verdict({ monthEnds: disjoints, explanations: TOUS_ECARTES });
  assert.equal(d.verdict, "insufficient_data");
  assert.deepEqual(d.reasons, ["insufficient_sample"]);
  assert.equal(d.trend, null);
});

test("the two rises are read over the common window only: visible cells outside it, for either series, do not change the reading", () => {
  const commune = lineaire(6, 100, 125); // month ends 6..11, rises, rho 1
  const plat = [100, 100, 100, 100, 100, 100];
  // Outside the window the median shows two LOW visible cells (4, 5) and the series without atypical items one low cell (0): read on its own
  // cells each series would rise, read on the window (flat) neither does.
  const sansHausse = fins([...[0, 0, 0, 0, 50, 50], ...plat], [...[50, 0, 0, 0, 0, 0], ...plat]);
  const a = verdict({ started: 125, monthEnds: masquerLesDeux(sansHausse, plage(0, 3), plage(1, 5)), explanations: TOUS_ECARTES });
  assert.deepEqual(a.trend, { rises: false, risesWithoutAtypical: false });
  assert.equal(a.verdict, "inconclusive");
  // The reverse: outside the window the cells are HIGH, so that on its own cells each series would fall, on the window both rise.
  const avecHausse = fins([...[0, 0, 0, 0, 200, 200], ...commune], [...[200, 0, 0, 0, 0, 0], ...commune]);
  const b = verdict({ monthEnds: masquerLesDeux(avecHausse, plage(0, 3), plage(1, 5)), explanations: TOUS_ECARTES });
  assert.deepEqual(b.trend, { rises: true, risesWithoutAtypical: true });
  assert.equal(b.verdict, "supported");
});

test("a masking never leads to contradicted: the data disagree (balance 100 for 100) and the common window is short, the verdict stays insufficient_sample", () => {
  const serie = masquerLesDeux(fins(lineaire(DOUZE, 100, 125)), plage(0, 3), plage(2, 6));
  const r = verdict({ started: 100, monthEnds: serie, explanations: TOUS_ECARTES });
  assert.equal(r.verdict, "insufficient_data");
  assert.deepEqual(r.reasons, ["insufficient_sample"]);
  assert.equal(r.trend, null);
});

// Floor of the minimum of month ends (design D6, task 6.5, R-20261219-18): the guarantee "under 6 month ends, never contradicted" is held by the contract.
test("scenario Minimum of month ends under 6 refused: wip_age_month_ends_min 5 is out of the bounds, 6 is inside", () => {
  assert.equal(seuilDansLesBornes("wip_age_month_ends_min", 1), false);
  assert.equal(seuilDansLesBornes("wip_age_month_ends_min", 5), false);
  assert.equal(seuilDansLesBornes("wip_age_month_ends_min", 6), true);
  assert.equal(seuilDansLesBornes("wip_age_month_ends_min", 120), true);
});
