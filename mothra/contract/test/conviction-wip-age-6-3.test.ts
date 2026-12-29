// The WIP-age conviction (change mothra-conviction-wip-age), task 6.3: the corrections of the review of 4768cfeba, contract side (design D6 step 2,
// D6 ordered pair, D11 exposure of the kind, H-14 to H-16). Written before the code. Pure functions, invented figures, no team, no key, no name.
// Scenarios: "Unordered ratio pair refused", "Kind hidden before its page", "Too few finished items for the reference" (the verdict input has no
// reference P85). Replaces: nothing. The hidden-kind cases fell at task 7.2, which exposes the kind with its page (D11); Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { COUPLES_SEUILS, couplesIncoherents } from "../src/bornes-seuils.ts";
import { lireSeuils, SeuilsIncoherents, SeuilsNonFixes } from "../src/corps-fiche.ts";
import type { EntreeHistorique } from "../src/corps-fiche.ts";
import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import type { EntreeAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import type { ReponseVue } from "../src/reponse.ts";

const BAS = "wip_inflow_ratio_balance_max";
const HAUT = "wip_inflow_ratio_min";
const ecrit = (code: string, value: number, setOn = "2026-12-10") => ({ code, value, setOn });
const SEPT: EntreeHistorique[] = [
  ecrit("wip_inflow_ratio_min", 1.2),
  ecrit("wip_inflow_ratio_balance_max", 1.1),
  ecrit("wip_age_rise_min", 20),
  ecrit("wip_age_month_ends_min", 6),
  ecrit("wip_age_trend_rank_min", 0.5),
  ecrit("sample_p85_min_items", 20),
  ecrit("wip_start_coverage_min", 80),
];
const sauf = (historique: readonly EntreeHistorique[], code: string, value: number): EntreeHistorique[] => [
  ...historique.filter((h) => h.code !== code),
  ecrit(code, value),
];

// ---- scenario Unordered ratio pair refused ---------------------------------------------------------------------------------------------
test("the ratio thresholds are a strictly ordered pair of the bounds: the pair is listed, strict", () => {
  assert.ok(COUPLES_SEUILS.some(([bas, haut, strict]) => bas === BAS && haut === HAUT && strict === true));
});

test("scenario Unordered ratio pair refused: 1.2 and 1.2, and 1.3 and 1.2, name both codes; 1.1 and 1.2 passes", () => {
  for (const [balance, minimum] of [[1.2, 1.2], [1.3, 1.2]]) {
    assert.deepEqual(couplesIncoherents([ecrit(BAS, balance), ecrit(HAUT, minimum)]).sort(), [BAS, HAUT].sort(), String(balance));
  }
  assert.deepEqual(couplesIncoherents([ecrit(BAS, 1.1), ecrit(HAUT, 1.2)]), []);
  // Only one of the two recorded: no pair to compare.
  assert.deepEqual(couplesIncoherents([ecrit(BAS, 1.5)]), []);
  assert.deepEqual(couplesIncoherents([ecrit(HAUT, 1.0)]), []);
});

test("the pair reads the latest value of each code: a later write that orders the pair repairs it, a later write that breaks it is named", () => {
  assert.deepEqual(couplesIncoherents([ecrit(BAS, 1.3, "2026-12-01"), ecrit(HAUT, 1.2, "2026-12-01"), ecrit(BAS, 1.1, "2026-12-05")]), []);
  assert.deepEqual(couplesIncoherents([ecrit(BAS, 1.1, "2026-12-01"), ecrit(HAUT, 1.2, "2026-12-01"), ecrit(BAS, 1.2, "2026-12-05")]).sort(), [BAS, HAUT].sort());
});

test("an unordered history is read as inconsistent thresholds, the declared 409 of the existing pairs, never a verdict and never a raw error", () => {
  for (const balance of [1.2, 1.3]) {
    const historique = sauf(SEPT, BAS, balance);
    assert.throws(() => lireSeuils(historique, [BAS, HAUT], null), (e: unknown) => e instanceof SeuilsIncoherents && e.codes.includes(BAS) && e.codes.includes(HAUT));
    assert.throws(() => corpsAgeTravailEnCours(entreeCorps(historique)), (e: unknown) => e instanceof SeuilsIncoherents && e instanceof SeuilsNonFixes);
  }
  assert.doesNotThrow(() => corpsAgeTravailEnCours(entreeCorps(SEPT)));
});

// ---- the verdict input holds no reference P85 (review of 4768cfeba, finding 8) -----------------------------------------------------------
// Slice 1 (task 10.1): the body serves the reference P85 of its view; the verdict input still holds none, and no null one is handed.
test("the verdict has no input referenceP85: it does not read it, and the body without the reference view does not hand a null one", () => {
  // Comments are not code: a note that says what the field replaced is allowed, a field or a read is not.
  const source = readFileSync(new URL("../src/corps-age-travail-en-cours.ts", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/[^\n]*/g, "");
  // Everything before the body section (the verdict, its input and its result), then the call of the verdict by the body.
  const verdict = source.slice(0, source.indexOf("export interface EntreeAgeTravailEnCours"));
  const appel = /const resultat = verdictAgeTravailEnCours\(\{[\s\S]*?\n  \}\);/.exec(source)?.[0] ?? "";
  assert.ok(verdict.includes("export function verdictAgeTravailEnCours"), "the verdict part is read");
  assert.ok(appel !== "", "the call of the verdict is read");
  for (const part of [verdict, appel]) assert.ok(!/referenceP85|vueReference|reference\b/.test(part), "the verdict does not read the reference");
  assert.ok(!("referenceP85" in corpsAgeTravailEnCours(entreeCorps(SEPT)).ageSnapshot), "no reference view, no field, never a null one");
});

function entreeCorps(historique: readonly EntreeHistorique[]): EntreeAgeTravailEnCours {
  const ligne = (week: string, s: number, f: number, a: number) => ({
    week,
    started_n: { state: "value", value: s },
    finished_n: { state: "value", value: f },
    abandoned_n: { state: "value", value: a },
  });
  const vue = { view: "v_wip_flow_weekly", threshold: 5, columns: [], rows: [ligne("2026-W40", 12, 9, 5), ligne("pooled_year", 125, 100, 30)], sources: ["flow"] };
  return {
    chart: KIND_AGE_TRAVAIL_EN_COURS,
    scope: "product",
    dataDate: "2026-12-14",
    premiereLecture: "2026-12-12",
    historique,
    vue: vue as unknown as ReponseVue,
    empreinte: "e".repeat(64),
  } as EntreeAgeTravailEnCours;
}
