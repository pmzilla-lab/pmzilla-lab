// Task 3.1 (both catalogues, requirement "Reach levels are a closed list of three") and task 5.1 (requirements "The reach is labelled declarative and indirect",
// "The reach is product-level and ranks nothing"): the texts of the page "Reach by release" in the catalogues `en.json` and `fr.json` of the front, under key parity.
// Written first by the tester agent, without reading the code. Level U. Assumptions of the tester, to confirm and never to weaken: the keys are
// `reach.level.<code>.label|definition|example`, `reach.limit.<code>`, `reach.explanation.<code>`, `reach.criterion`, `reach.title`, `reach.menu`,
// `reach.state.not_declared`, `reach.cell.under_threshold`, `reach.reason.too_few_releases`; the page file is `mothra/front/src/pages/PageReach.ts`.
// The generic examples are those of the design, D1. The reading criterion is the one of design D6, written before any measure.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";

import { REACH_LIMITS } from "@mothra/contract/reach";
import { catalogues } from "../src/i18n/langue.ts";

const en = catalogues.en as Record<string, string>;
const fr = catalogues.fr as Record<string, string>;
const NIVEAUX = ["solution", "need", "outcome"];
const LIMITES = ["declared_not_measured", "indirect_indicator", "coverage_unknown", "competing_explanations"];
const EXPLICATIONS = ["product_mix", "epic_size", "season", "declarer_change"];
const cles = (c: Record<string, string>) => Object.keys(c).filter((k) => k.startsWith("reach.")).sort();

function clesAttendues(): string[] {
  const k = ["reach.title", "reach.menu", "reach.criterion", "reach.state.not_declared", "reach.cell.under_threshold", "reach.reason.too_few_releases"];
  for (const n of NIVEAUX) k.push(`reach.level.${n}.label`, `reach.level.${n}.definition`, `reach.level.${n}.example`);
  for (const l of LIMITES) k.push("reach.limit." + l);
  for (const x of EXPLICATIONS) k.push("reach.explanation." + x);
  return k;
}

test("Three levels in a fixed order: each level has a label, a definition and an example in both catalogues", () => {
  for (const [nom, c] of [["en", en], ["fr", fr]] as const) {
    for (const cle of clesAttendues()) assert.ok(typeof c[cle] === "string" && c[cle]!.trim() !== "", nom + ": " + cle);
  }
});

test("Key parity: the reach keys of the two catalogues are the same", () => {
  assert.deepEqual(cles(fr), cles(en));
  assert.ok(cles(en).length >= clesAttendues().length);
});

test("The level labels are the ones of the design, in both languages", () => {
  assert.deepEqual(NIVEAUX.map((n) => en[`reach.level.${n}.label`]), ["Solution", "Need", "Outcome"]);
  assert.deepEqual(NIVEAUX.map((n) => fr[`reach.level.${n}.label`]), ["Solution", "Besoin", "Objectif"]);
});

test("The generic examples are the ones of the design (no invented domain wording)", () => {
  assert.match(en["reach.level.solution.example"]!, /export button to the report screen/);
  assert.match(en["reach.level.need.example"]!, /re-enter the same data in two screens/);
  assert.match(en["reach.level.outcome.example"]!, /reduce the time from request to first answer/);
});

test("The reading criterion is written as text, before any measure, and states no target", () => {
  assert.match(en["reach.criterion"]!.toLowerCase(), /a falling share of solution over three consecutive releases with visible totals is a sign worth discussing, never a result/);
  assert.doesNotMatch(en["reach.criterion"]!, /\b(?:target|goal|must reach|should reach)\b/i);
});

test("No text ranks, grades, blames or states a cause about a team or a person", () => {
  const interdit = /\b(?:rank(?:ing)?|best|worst|better|worse|score|grade|leaderboard|underperform\w*|fault|blame|because of the team|classement|meilleure?s?|pire|note|faute)\b/i;
  for (const [nom, c] of [["en", en], ["fr", fr]] as const) {
    for (const cle of cles(c)) assert.doesNotMatch(c[cle]!, interdit, nom + ": " + cle);
  }
});

test("No job title or person name in the reach texts", () => {
  const titres = /\b(?:Agile Lead|Agile Coach|Product Owner|Scrum Master|Manager|Chef de projet)\b/i;
  for (const c of [en, fr]) for (const cle of cles(c)) assert.doesNotMatch(c[cle]!, titres, cle);
});

test("The page file exists, uses the contract function, and never orders by a count", () => {
  const chemin = new URL("../src/pages/PageReach.ts", import.meta.url);
  assert.ok(existsSync(chemin), "mothra/front/src/pages/PageReach.ts is absent");
  const source = readFileSync(chemin, "utf8");
  assert.doesNotMatch(source, /\.sort\(/, "the table keeps the order of the answer (release date), nothing is sorted by the page");
  assert.doesNotMatch(source, /\b(?:rank|leaderboard|grade)\b/i);
  assert.match(source, /reach\.criterion/);
  assert.match(source, /reading\.limits\.map\(/, "the limits shown are those of the answer");
  assert.match(source, /formatMessage\(\{ id: "reach\.limit\." \+ code \}\)/, "each limit is shown from its key");
  assert.deepEqual([...REACH_LIMITS], LIMITES, "the answer carries these limits, in this order");
  for (const l of LIMITES) {
    assert.ok(source.includes("reach.limit."), "the limits are shown from their keys");
    for (const [nom, c] of [["en", en], ["fr", fr]] as const) assert.ok(c["reach.limit." + l]?.trim(), nom + ": reach.limit." + l);
  }
});
