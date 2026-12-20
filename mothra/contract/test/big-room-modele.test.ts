// Task 4.1 of mothra-bigroom-event-plan (tasks 4.2 and 4.3; requirements "The big room model is one configuration per organisation, read from the deployment
// configuration", "The big room model holds no person, address or free text", "Levels of the big room model are capped at three"; BR25, BR26, BR28):
// written first by the tester agent, without reading the code, on synthetic models only (./modele-synthetique.ts). Level U. The module does not export
// these functions yet: the tests are red by construction (import failure, then the checks).
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: `validerModele(modele, catalogues)` is exported by
// `contract/src/big-room/pur.ts` (sub-path ./big-room); it answers { ok: true } or { ok: false, code: "BIG_ROOM_MODEL_INVALID", positions: string[] }, the
// positions being paths of keys (for instance "levels", "syncs.program"), NEVER a value of the file; `catalogues` is { en, fr }, the two key -> text maps
// (the contract imports no other package, so it receives them); a label variant is listed when `bigRoom.label.<notion>.<variant>` is in BOTH.
import assert from "node:assert/strict";
import { test } from "node:test";

import { validerModele } from "../src/big-room/pur.ts";
import { SENTINELLE_VALEUR, avec, cataloguesSynthetiques, modeleDeuxNiveaux, modeleUnNiveau } from "./modele-synthetique.ts";

const cat = cataloguesSynthetiques();
const verdict = (m: unknown) => validerModele(m, cat) as { ok: boolean; code?: string; positions?: string[] };

function invalide(m: unknown, quoi: string): { ok: boolean; code?: string; positions?: string[] } {
  const v = verdict(m);
  assert.equal(v.ok, false, quoi);
  assert.equal(v.code, "BIG_ROOM_MODEL_INVALID", quoi);
  assert.ok(Array.isArray(v.positions) && v.positions.length >= 1, `${quoi} : a position of the fault is given`);
  return v;
}

test("the synthetic example model (one level) and the two-level model are valid", () => {
  assert.equal(verdict(modeleUnNiveau()).ok, true);
  assert.equal(verdict(modeleDeuxNiveaux()).ok, true);
});

// Scenario "Unknown key in the model".
test("Unknown key: a key outside the closed schema makes the model invalid, at the top level and in a nested record, and its value is never reported", () => {
  const haut = invalide(avec(modeleUnNiveau(), (m) => { m.surprise = SENTINELLE_VALEUR; }), "top-level key");
  assert.ok(!JSON.stringify(haut).includes(SENTINELLE_VALEUR), "the value of the fault is not in the verdict");
  assert.ok(haut.positions!.some((p) => p.includes("surprise")), "the position names the key");
  const imbrique = invalide(avec(modeleUnNiveau(), (m) => { m.syncs.group.surprise = SENTINELLE_VALEUR; }), "nested key");
  assert.ok(!JSON.stringify(imbrique).includes(SENTINELLE_VALEUR));
  invalide(avec(modeleUnNiveau(), (m) => { m.milestones[0].note = SENTINELLE_VALEUR; }), "key in a milestone");
});

test("Out of range: a missing required value, a negative offset, an unknown anchor weekday and a malformed leave period are invalid", () => {
  invalide(avec(modeleUnNiveau(), (m) => { delete m.timeZone; }), "time zone is required, no default (BR35)");
  invalide(avec(modeleUnNiveau(), (m) => { delete m.cadence.iterationsPerCycle; }), "iterations of each cycle are required, no default (BR35)");
  invalide(avec(modeleUnNiveau(), (m) => { m.milestones[0].offsetDays = -1; }), "negative offset");
  invalide(avec(modeleUnNiveau(), (m) => { m.milestones[0].anchor = "someday"; }), "anchor");
  invalide(avec(modeleUnNiveau(), (m) => { m.leavePeriods = [{ from: "2027-08-27", to: "2027-08-02" }]; }), "leave period ending before its start");
  invalide(avec(modeleUnNiveau(), (m) => { m.leavePeriods = [{ from: "not-a-date", to: "2027-08-02" }]; }), "leave period date");
});

// Requirement "Levels ... capped at three", scenario "Four levels"; one to three accepted, any other count refused.
test("Four levels: the model is invalid; one, two and three are accepted; zero, a fraction and a text are refused", () => {
  invalide(avec(modeleUnNiveau(), (m) => { m.levels = 4; }), "four levels");
  invalide(avec(modeleUnNiveau(), (m) => { m.levels = 0; }), "zero level");
  invalide(avec(modeleUnNiveau(), (m) => { m.levels = 1.5; }), "fraction");
  invalide(avec(modeleUnNiveau(), (m) => { m.levels = "2"; }), "text");
  assert.equal(verdict(avec(modeleDeuxNiveaux(), (m) => { m.levels = 3; m.groups = { level3: 2 }; })).ok, true, "three levels");
});

// Requirement "Levels ... capped at three" as amended on 2026-12-16 (R-20261215-114 (1), R-20261116-09): the level-2 groups are the value streams covered by
// a release, the model holds no count of them; an active Program Sync with few groups is a warning of the routes (task 4.12), never an invalid model.
// The assertion that refused an active Program Sync with one group of level 2 is aligned here by that decision: a two-level model with an active Program Sync
// and no level-2 count is valid.
test("Two levels with an active Program Sync and no level-2 count: the model is valid (the single-group case is a warning of the routes, not a fault of the model)", () => {
  const m = modeleDeuxNiveaux() as Record<string, any>;
  assert.equal(m.levels, 2);
  assert.equal(m.syncs.program.active, true);
  assert.equal(m.groups.level2, undefined, "the synthetic model holds no level-2 count");
  assert.equal(verdict(m).ok, true, JSON.stringify(verdict(m)));
  assert.equal(verdict(avec(m, (x) => { x.syncs.program.active = false; })).ok, true, "inactive Program Sync");
});

// Task 4.14, scenario "Program Sync over one group of level 3 keeps the model valid" (precision of 2026-12-16, R-20261215-114 (1)): no count of groups
// makes the model invalid at syncs.program; the single-group case is a warning of the routes. Red against commit a621c9c12, which still refuses it.
test("Three levels with active group syncs and an active Program Sync, one group of level 3 (then none): the model is valid, no position syncs.program", () => {
  for (const n of [1, 0]) {
    const m = avec(modeleDeuxNiveaux(), (x) => { x.levels = 3; x.groups = { level3: n }; });
    const mm = m as Record<string, any>;
    assert.equal(mm.syncs.group.active, true, "group syncs active");
    assert.equal(mm.syncs.program.active, true, "Program Sync active");
    assert.equal(mm.syncs.group.weekday, "tuesday");
    assert.equal(mm.syncs.program.weekday, "wednesday", "Program Sync after the group syncs in the order of days");
    const v = verdict(m);
    assert.equal(v.ok, true, `groups.level3 = ${n} : ${JSON.stringify(v)}`);
    assert.ok(!(v.positions ?? []).some((p) => p.startsWith("syncs.program")), "no position syncs.program");
  }
});

// Scenario "Level-2 count in the model".
test("Level-2 count in the model: a model declaring groups.level2 is invalid at that position, whatever the value, and the value is never reported", () => {
  for (const valeur of [0, 1, 3]) {
    const v = invalide(avec(modeleDeuxNiveaux(), (m) => { m.groups = { level2: valeur, level3: 0 }; }), `groups.level2 = ${valeur}`);
    assert.ok(v.positions!.includes("groups.level2"), `the position is groups.level2, got ${JSON.stringify(v.positions)}`);
  }
  invalide(avec(modeleUnNiveau(), (m) => { m.groups = { level2: 0, level3: 0 }; }), "one level, groups.level2 declared");
  invalide(avec(modeleDeuxNiveaux(), (m) => { m.levels = 3; m.groups = { level2: 3, level3: 2 }; }), "three levels, groups.level2 declared");
  const sent = invalide(avec(modeleDeuxNiveaux(), (m) => { m.groups = { level2: SENTINELLE_VALEUR, level3: 0 }; }), "groups.level2 declared with a text");
  assert.ok(!JSON.stringify(sent).includes(SENTINELLE_VALEUR), "the value of the fault is not in the verdict");
});

// Requirement "holds no person, address or free text".
test("Address in the model: an e-mail-shaped value anywhere makes the model invalid and no value is reported", () => {
  const adresse = "jane.doe@example.org";
  for (const poser of [
    (m: Record<string, any>) => { m.roles.organiser.label = adresse; },
    (m: Record<string, any>) => { m.timeZone = adresse; },
    (m: Record<string, any>) => { m.calendars.organiser = adresse; },
    (m: Record<string, any>) => { m.milestones[0].label = adresse; },
  ]) {
    const v = invalide(avec(modeleUnNiveau(), poser), "e-mail-shaped value");
    assert.ok(!JSON.stringify(v).includes("jane.doe"), "no value of the model in the verdict");
    assert.ok(!JSON.stringify(v).includes("@"), "no value of the model in the verdict");
  }
});

test("No free text, no person: a name, a mailing list or a free sentence in a label, a role or a calendar code is refused; groups carry no name", () => {
  invalide(avec(modeleUnNiveau(), (m) => { m.roles.organiser.label = "Zorglub Martin"; }), "a person's name as a role label");
  invalide(avec(modeleUnNiveau(), (m) => { m.milestones[0].label = "Send the big email to everybody"; }), "free text as a milestone label");
  invalide(avec(modeleUnNiveau(), (m) => { m.roles.organiser.owner = "Zorglub Martin"; }), "an owner key");
  invalide(avec(modeleDeuxNiveaux(), (m) => { m.groups = { level3: ["Alpha", "Beta", "Gamma"] }; }), "groups designated by a name: only a count of level 3 (BR26, BR28)");
  invalide(avec(modeleUnNiveau(), (m) => { m.mailingList = "all-hands"; }), "a mailing list key");
});

// Scenario "Unknown label variant".
test("Unknown label variant: a variant absent from the catalogues makes the model invalid, a variant in one catalogue only too", () => {
  invalide(avec(modeleUnNiveau(), (m) => { m.labels.cycle = "epoch"; }), "variant absent from both");
  const seulEn = cataloguesSynthetiques();
  delete seulEn.fr["bigRoom.label.cycle.quarter"];
  const v = validerModele(avec(modeleUnNiveau(), (m) => { m.labels.cycle = "quarter"; }), seulEn) as { ok: boolean };
  assert.equal(v.ok, false, "listed in the English catalogue only");
  assert.equal(verdict(avec(modeleUnNiveau(), (m) => { m.labels.cycle = "quarter"; })).ok, true, "listed in both");
});

test("the words withdrawn from the label variants (increment, tribe) are refused as variants", () => {
  const cats = cataloguesSynthetiques();
  for (const mot of ["increment", "tribe"]) {
    cats.en[`bigRoom.label.level2.${mot}`] = mot;
    cats.fr[`bigRoom.label.level2.${mot}`] = mot;
    const v = validerModele(avec(modeleUnNiveau(), (m) => { m.labels.level2 = mot; }), cats) as { ok: boolean };
    assert.equal(v.ok, false, `${mot} is a framework term, never a variant of the model`);
  }
});

// Review of 253, P4 (BR34, scenario "One language"): a readiness criterion is a code whose text is in both catalogues, like a session type.
test("Readiness criteria: a code at the right pattern but absent from a catalogue makes the model invalid at readiness.criteria; listed in both, it is valid", () => {
  const avecCritere = (m: Record<string, any>) => { m.readiness = { criteria: ["criterionOne"] }; };
  const cats = cataloguesSynthetiques();
  const sans = validerModele(avec(modeleUnNiveau(), avecCritere), cats) as { ok: boolean; positions?: string[] };
  assert.equal(sans.ok, false, "listed in neither catalogue");
  assert.ok(sans.positions!.includes("readiness.criteria"));
  cats.en["bigRoom.doc.criterion.criterionOne"] = "One";
  assert.equal((validerModele(avec(modeleUnNiveau(), avecCritere), cats) as { ok: boolean }).ok, false, "listed in the English catalogue only");
  cats.fr["bigRoom.doc.criterion.criterionOne"] = "Un";
  assert.equal((validerModele(avec(modeleUnNiveau(), avecCritere), cats) as { ok: boolean }).ok, true, "listed in both");
  cats.fr["bigRoom.doc.criterion.criterionOne"] = "  ";
  assert.equal((validerModele(avec(modeleUnNiveau(), avecCritere), cats) as { ok: boolean }).ok, false, "an empty text is not listed");
});

test("a verdict is pure: the same input gives the same verdict and the model is not modified", () => {
  const m = avec(modeleUnNiveau(), (x) => { x.levels = 4; });
  const copie = structuredClone(m);
  assert.deepEqual(verdict(m), verdict(m));
  assert.deepEqual(m, copie);
});
