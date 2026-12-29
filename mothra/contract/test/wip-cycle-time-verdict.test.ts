// Conviction "a high work in progress lengthens the cycle time" (golem#23), slice 0, tasks 2.2 and 2.3 (verdict part).
// Written before the code: ../src/wip-cycle-time.ts does not exist yet. Synthetic inputs; thresholds are the defaults of the spec,
// passed by the caller (the contract holds no threshold value). The rank rho is an input: it is computed by pairsRho (see the pairs test).
import assert from "node:assert/strict";
import { test } from "node:test";

import { wipLevelSpread, wipCycleTimeExplanations, wipCycleTimePairs, pairsRho, wipCycleTimeVerdict } from "../src/wip-cycle-time.ts";
import { rhoDeSpearman } from "../src/spearman.ts";

const SEUILS = { wip_cycle_rank_min: 0.5, wip_cycle_rank_null_max: 0.1, wip_level_spread_min: 20, wip_cycle_pairs_min: 6, wip_start_coverage_min: 80 };
const TOUTES_ECARTEES = { shared_time_trend: "ruled_out", reverse_direction: "ruled_out", larger_items_started: "ruled_out", dormant_items_inflate_wip: "ruled_out", seasonal_dip: "ruled_out", capacity_change: "ruled_out" } as const;

const base = { visiblePairs: 8, rho: 0.7, spreadPercent: 40, startCoveragePercent: 95, totalsMasked: false, definitionChanged: false, explanations: TOUTES_ECARTEES, thresholds: SEUILS };
const avec = (changement: object) => wipCycleTimeVerdict({ ...base, ...changement } as typeof base);

test("5 paires visibles : insufficient_data, insufficient_sample, rho null, jamais contradicted, même avec un rho négatif fourni", () => {
  for (const rho of [-0.9, 0, 0.05, 0.7, null]) {
    const v = avec({ visiblePairs: 5, rho });
    assert.equal(v.verdict, "insufficient_data");
    assert.deepEqual(v.reasons, ["insufficient_sample"]);
    assert.equal(v.rho, null);
    assert.ok(v.limits.includes("correlation_not_causation"));
  }
});

test("le minimum de paires est celui du seuil enregistré, pas une valeur du contrat", () => {
  assert.equal(avec({ visiblePairs: 7, thresholds: { ...SEUILS, wip_cycle_pairs_min: 8 } }).verdict, "insufficient_data");
  assert.equal(avec({ visiblePairs: 6 }).verdict, "supported");
  assert.equal(avec({ visiblePairs: 6, rho: 0.05 }).verdict, "contradicted");
});

test("8 paires, écart 40 %, rho 0,7, toutes les explications écartées : supported avec correlation_not_causation", () => {
  const v = avec({});
  assert.equal(v.verdict, "supported");
  assert.deepEqual(v.reasons, []);
  assert.equal(v.rho, 0.7);
  assert.ok(v.limits.includes("correlation_not_causation"));
});

test("une explication non mesurable : inconclusive, son code est la raison ; une explication non écartée aussi", () => {
  const v = avec({ explanations: { ...TOUTES_ECARTEES, reverse_direction: "not_measurable" } });
  assert.equal(v.verdict, "inconclusive");
  assert.deepEqual(v.reasons, ["reverse_direction"]);
  const deux = avec({ explanations: { ...TOUTES_ECARTEES, seasonal_dip: "not_ruled_out", shared_time_trend: "not_measurable" } });
  assert.equal(deux.verdict, "inconclusive");
  assert.deepEqual([...deux.reasons].sort(), ["seasonal_dip", "shared_time_trend"]);
});

test("pas d'association : rho 0,05 et rho 0,1 donnent contradicted, quelles que soient les explications", () => {
  for (const rho of [0.05, 0.1, 0, -0.4]) {
    assert.equal(avec({ rho }).verdict, "contradicted", String(rho));
    assert.equal(avec({ rho, explanations: { ...TOUTES_ECARTEES, capacity_change: "not_measurable" } }).verdict, "contradicted", String(rho));
  }
});

test("zone neutre : rho 0,3 donne inconclusive, rank_neutral ; rho 0,5 avec toutes les explications écartées donne supported", () => {
  const neutre = avec({ rho: 0.3 });
  assert.equal(neutre.verdict, "inconclusive");
  assert.deepEqual(neutre.reasons, ["rank_neutral"]);
  assert.equal(avec({ rho: 0.5 }).verdict, "supported");
  assert.equal(avec({ rho: 0.1000001 }).verdict, "inconclusive");
});

test("travail en cours trop plat : écart 15 %, rho 0,8 donne inconclusive, wip_spread_too_narrow ; à 20 % l'écart suffit", () => {
  const plat = avec({ spreadPercent: 15, rho: 0.8 });
  assert.equal(plat.verdict, "inconclusive");
  assert.deepEqual(plat.reasons, ["wip_spread_too_narrow"]);
  assert.equal(avec({ spreadPercent: 15, rho: 0 }).verdict, "inconclusive", "un écart étroit passe avant contradicted");
  assert.equal(avec({ spreadPercent: 20, rho: 0.8 }).verdict, "supported");
});

test("couverture des départs : 79 % donne insufficient_data, start_coverage_too_low ; à 80 % cette raison est absente", () => {
  const bas = avec({ startCoveragePercent: 79 });
  assert.equal(bas.verdict, "insufficient_data");
  assert.deepEqual(bas.reasons, ["start_coverage_too_low"]);
  assert.equal(bas.rho, null);
  const ok = avec({ startCoveragePercent: 80 });
  assert.equal(ok.reasons.includes("start_coverage_too_low"), false);
  assert.equal(ok.verdict, "supported");
});

test("un total nécessaire masqué : insufficient_data, masked_totals, rho null ; cette étape passe avant toutes les autres", () => {
  const v = avec({ totalsMasked: true, visiblePairs: 5, startCoveragePercent: 10, definitionChanged: true });
  assert.equal(v.verdict, "insufficient_data");
  assert.deepEqual(v.reasons, ["masked_totals"]);
  assert.equal(v.rho, null);
});

test("ordre des étapes : paires insuffisantes avant couverture, couverture avant définition changée, définition avant écart", () => {
  assert.deepEqual(avec({ visiblePairs: 5, startCoveragePercent: 10 }).reasons, ["insufficient_sample"]);
  assert.deepEqual(avec({ startCoveragePercent: 10, definitionChanged: true }).reasons, ["start_coverage_too_low"]);
  const defn = avec({ definitionChanged: true, spreadPercent: 5 });
  assert.equal(defn.verdict, "inconclusive");
  assert.deepEqual(defn.reasons, ["definition_changed_in_window"]);
});

test("rho est null à chaque sortie des étapes 1 à 3 et fourni ensuite", () => {
  assert.equal(avec({ totalsMasked: true }).rho, null);
  assert.equal(avec({ visiblePairs: 3 }).rho, null);
  assert.equal(avec({ startCoveragePercent: 0 }).rho, null);
  assert.equal(avec({ definitionChanged: true }).rho, 0.7);
  assert.equal(avec({ spreadPercent: 0 }).rho, 0.7);
});

test("chaque verdict porte la limite correlation_not_causation", () => {
  const cas = [{}, { rho: 0 }, { rho: 0.3 }, { visiblePairs: 2 }, { totalsMasked: true }, { definitionChanged: true }, { spreadPercent: 1 }];
  for (const c of cas) assert.ok(avec(c).limits.includes("correlation_not_causation"), JSON.stringify(c));
});

test("les six explications, avant toute mesure construite : non mesurables, capacity_change pour no_person_data, les cinq autres no_measure_available", () => {
  const e = wipCycleTimeExplanations();
  assert.deepEqual(e.map((x) => x.code), ["shared_time_trend", "reverse_direction", "larger_items_started", "dormant_items_inflate_wip", "seasonal_dip", "capacity_change"]);
  for (const x of e) {
    assert.equal(x.state, "not_measurable", x.code);
    assert.equal(x.reason, x.code === "capacity_change" ? "no_person_data" : "no_measure_available", x.code);
  }
});

test("avec les six explications construites sans mesure, la conviction est au mieux inconclusive", () => {
  const etat = Object.fromEntries(wipCycleTimeExplanations().map((x) => [x.code, x.state]));
  const v = avec({ explanations: etat });
  assert.equal(v.verdict, "inconclusive");
  assert.equal(v.reasons.length, 6);
});

// Argus review c910d6b6d, F2: scenario "Verdict read on the visible pairs only" (spec), from the month ends to the verdict, nothing handed in by hand.
// Nine month ends build eight pairs; two medians masked (null) leave six visible pairs: the verdict reads those six only, never a masked value.
const wipDuScenario = [10, 11, 12, 13, 14, 15, 16, 17, 18];
const deLaChaine = (wip: Array<number | null>, medianes: Array<number | null>) => {
  const lues = wipCycleTimePairs(wip.map((w, i) => ({ wip: w, medianFinDeMois: medianes[i] })));
  const rho = pairsRho(lues.paires, SEUILS.wip_cycle_pairs_min);
  const v = wipCycleTimeVerdict({ ...base, visiblePairs: lues.paires.length, rho, spreadPercent: wipLevelSpread(lues.paires), thresholds: SEUILS });
  return { lues, rho, v };
};

test("huit paires construites, deux médianes masquées : six paires visibles, le verdict est lu sur ces six seules (contradicted), jamais sur la valeur masquée", () => {
  const { lues, rho, v } = deLaChaine(wipDuScenario, [null, 22, null, 30, 25, 20, null, 28, 24]);
  assert.equal(lues.paires.length, 6);
  assert.equal(lues.masked_pairs_left_out, 2);
  assert.deepEqual(lues.paires.map((p) => p.fin), [2, 4, 5, 6, 8, 9]);
  assert.notEqual(rho, null);
  assert.equal(rho, rhoDeSpearman(lues.paires.map((p) => p.wip), lues.paires.map((p) => p.medianeCycle)));
  assert.ok((rho as number) <= SEUILS.wip_cycle_rank_null_max);
  assert.ok(wipLevelSpread(lues.paires) >= SEUILS.wip_level_spread_min);
  assert.equal(v.verdict, "contradicted");
  assert.equal(v.rho, rho);
});

test("trois médianes masquées : cinq paires visibles, insufficient_data, rho null, jamais contradicted", () => {
  const { lues, rho, v } = deLaChaine(wipDuScenario, [null, 20, null, 30, null, 22, null, 28, 24]);
  assert.equal(lues.paires.length, 5);
  assert.equal(lues.masked_pairs_left_out, 3);
  assert.equal(rho, null);
  assert.equal(v.verdict, "insufficient_data");
  assert.equal(v.rho, null);
  assert.deepEqual(v.reasons, ["insufficient_sample"]);
});
