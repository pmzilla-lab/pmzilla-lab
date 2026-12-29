// masking-optional D4: on real data REAL_DATA_SHEET_KINDS alone decides, at creation and at reading; no setting of the installation.
import assert from "node:assert/strict";
import { test } from "node:test";

import { REAL_DATA_SHEET_KINDS } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";

import { FicheNonServie, creerCalculCorps } from "../src/fiches/corps.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const FERMES = ["lead_cycle_h5", "epic_governance_wait", "wip_age", "wip_cycle_time", "unknown_kind"];

const calcul = (acces: AccesFictif) =>
  creerCalculCorps({ acces, contrat, seuil: null, depot: new DepotMemoire(), identifiantEquipe, mode: { jeu: "real" } } as never);

test("the list of the kinds open on real data holds lead_cycle_h1 and nothing else (backlog_h2 closed until R-1123, author 27/12)", () => {
  assert.deepEqual([...REAL_DATA_SHEET_KINDS], ["lead_cycle_h1"]);
  assert.ok(Object.isFrozen(REAL_DATA_SHEET_KINDS));
});

test("a kind of the list is read on real data without any setting", () => {
  assert.doesNotThrow(() => calcul(new AccesFictif([])).verifierLecture({ chart: "lead_cycle_h1" }));
});

test("backlog_h2 on real data (R-1117): not created nor computed, and nothing is read", async () => {
  const acces = new AccesFictif([]);
  const c = calcul(acces);
  const scope = "team-a";
  await assert.rejects(c.verifierCreation({ chart: "backlog_h2", scope }), FicheNonServie);
  await assert.rejects(c.calculerCorps({ id: "1", chart: "backlog_h2", scope, dataDate: "2026-10-01" }), FicheNonServie);
  assert.deepEqual(acces.appels, []);
});

for (const chart of FERMES) {
  test(`${chart} on real data: not served at creation, reading nor computation, and nothing is read`, async () => {
    const acces = new AccesFictif([]);
    const c = calcul(acces);
    const scope = "team-a";
    assert.throws(() => c.verifierLecture({ chart }), FicheNonServie);
    await assert.rejects(c.verifierCreation({ chart, scope }), FicheNonServie);
    await assert.rejects(c.calculerCorps({ id: "1", chart, scope, dataDate: "2026-10-01" }), FicheNonServie);
    assert.deepEqual(acces.appels, []);
  });
}
