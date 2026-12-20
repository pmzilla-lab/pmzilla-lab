// The WIP-age conviction (change mothra-conviction-wip-age), task 6.3: the corrections of the review of 4768cfeba, contract side (design D6 step 2,
// D6 ordered pair, D11 exposure of the kind, H-14 to H-16). Written before the code. Pure functions, invented figures, no team, no key, no name.
// Scenarios: "Unordered ratio pair refused", "Kind hidden before its page", "Too few finished items for the reference" (the verdict input has no
// reference P85). Replaces: nothing. Removal: the hidden-kind cases fall at task 7.2, which exposes the kind with its page (D11).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { COUPLES_SEUILS, couplesIncoherents } from "../src/bornes-seuils.ts";
import { corpsDepuisVues, lireSeuils, SeuilsIncoherents, SeuilsNonFixes, verifierCreation } from "../src/corps-fiche.ts";
import type { EntreeHistorique } from "../src/corps-fiche.ts";
import { GraphiqueInconnu } from "../src/corps-fiche.ts";
import { KIND_AGE_TRAVAIL_EN_COURS, corpsAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import type { EntreeAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import { GRAPHIQUES_DE_FICHE, estGraphiqueDeFiche } from "../src/listes-fiche.ts";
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
test("the contract has no field referenceP85: the verdict does not read it, and the body does not hand a null one", () => {
  for (const fichier of ["corps-age-travail-en-cours.ts"]) {
    // Comments are not code: a note that says what the field replaced is allowed, a field or a read is not.
    const source = readFileSync(new URL("../src/" + fichier, import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/[^\n]*/g, "");
    assert.ok(!/referenceP85/.test(source), "an input field the verdict does not read is not in its input: " + fichier);
  }
});

// ---- scenario Kind hidden before its page (review of 4768cfeba, findings 1 to 3 and 7; H-15) ---------------------------------------------
test("scenario Kind hidden before its page: wip_age is outside the closed list of sheet kinds", () => {
  assert.ok(!(GRAPHIQUES_DE_FICHE as readonly string[]).includes("wip_age"));
  assert.ok(!estGraphiqueDeFiche("wip_age"));
  assert.deepEqual([...GRAPHIQUES_DE_FICHE].sort(), ["epic_governance_wait", "lead_cycle_h1", "lead_cycle_h5"]);
});

test("scenario Kind hidden before its page: the creation check refuses wip_age with the unknown-kind error, in product scope and with the seven thresholds recorded", () => {
  assert.throws(() => verifierCreation("wip_age", SEPT, "product"), GraphiqueInconnu);
  assert.throws(() => verifierCreation("wip_age", [], "product"), GraphiqueInconnu);
});

test("scenario Kind hidden before its page: the body builder of the views refuses wip_age with the unknown-kind error, never a raw error", () => {
  const entree = { chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: "2026-12-12", historique: SEPT, vues: {}, identifiantEquipe: (x: string) => x, empreinte: "e".repeat(64) };
  assert.throws(() => corpsDepuisVues(entree as never), GraphiqueInconnu);
});

test("the kind constant and the body function of the kind remain for task 7.1, the kind alone is hidden", () => {
  assert.equal(KIND_AGE_TRAVAIL_EN_COURS, "wip_age");
  assert.doesNotThrow(() => corpsAgeTravailEnCours(entreeCorps(SEPT)));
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
