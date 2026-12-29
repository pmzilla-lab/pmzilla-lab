// masking-optional D15, blocker P5 of the review of the branch: guard tests of rules already coded, written by the tester agent. Storage and view
// doubles, invented figures, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculPanneaux } from "../src/fiches/panneaux.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { AUTHOR, DATE, SCOPE, call, mount, sheetViews, storageWithThresholds } from "./small-numbers-aide.ts";
import type { Setting } from "./small-numbers-aide.ts";

const ON = { enabled: true, threshold: 5 };
const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const masked = { state: "masked", threshold: 5 };

test("Percentage that would give the number back: 12 done defects shown, the 36 done stories and the share of 25 % masked", async () => {
  const rows: LigneBase[] = QUARTERS.flatMap((quarter_start) => {
    const row = (team: string, type_group: string, done: number) => ({ team, quarter_start, type_group, created: 30, done });
    return [row("(produit)", "defect", 12), row("(produit)", "story", 36), row("team-a", "story", 4), row("team-b", "story", 32)];
  });
  const access: AccesVues = { lireVue: async (view: Vue) => (view.name === "v_team_flow_inout" ? rows : []) };
  const calcul = creerCalculPanneaux({ acces: access, contrat, lireSeuil: async () => 5, identifiantEquipe });
  const { app } = construireServeur({
    contrat, acces: access, lireSeuil: async () => 5, journal: false,
    panneaux: { ...calcul, mode: { jeu: "synthetic" }, aujourdhui: () => "2026-11-19" },
  });
  const r = await app.inject({ method: "GET", url: "/api/panels/correction-share?from=2026-Q1&to=2026-Q3" });
  await app.close();
  assert.equal(r.statusCode, 200, r.body);
  for (const point of (r.json() as { points: Array<Record<string, unknown>> }).points) {
    assert.deepEqual([point.defectsDone, point.storiesDone, point.share], [{ state: "value", value: 12 }, masked, masked]);
  }
});

// "Team with 12 items, all with a commitment". The verdict "confirmed" of the scenario cannot be produced by the service (the capacity and
// dependencies explanations are never ruled out): the sheet is compared with the one read with masking off instead.
async function sheet(setting: Setting | null) {
  const storage = await storageWithThresholds(setting);
  for (const code of ["sample_median_min_items", "sample_p85_min_items"]) await storage.ajouterSeuil({ code, value: 10, setOn: "2026-10-28", setBy: "author-1", setByRole: "author" });
  const views = sheetViews();
  for (const row of views.rows.get("v_team_lead_time_throughput")!) {
    Object.assign(row, { throughput: 12, items_lt: 12, items_ct: 12, items_without_commitment: 0, cycle_median_days: 10, cycle_median_days_excl_old: 10 });
  }
  const id = await storage.creer({ chart: "lead_cycle_h5" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR });
  const { app } = mount(storage, views);
  const r = await call(app, "GET", "/api/sheets/" + id);
  await app.close();
  assert.equal(r.status, 200, r.raw);
  return r;
}

test("Team with 12 items, all with a commitment: masking changes neither the positions nor the verdict, and masks the lead time counts", async () => {
  const off = await sheet(null);
  const on = await sheet(ON);
  const { body, raw } = on;
  assert.ok(off.body.throughputPositions.length > 0, "control: positions are given");
  assert.deepEqual(body.throughputPositions, off.body.throughputPositions);
  assert.ok(body.throughputPositions.every((p: unknown) => JSON.stringify(p).includes("within")), JSON.stringify(body.throughputPositions));
  assert.deepEqual([body.verdict, body.verdictFindings], [off.body.verdict, off.body.verdictFindings]);
  assert.deepEqual(body.verdictFindings, ["confirmation_barred"], "the figures confirm, the explanations alone bar it");
  assert.notEqual(body.verdict, "masked");
  assert.ok(!raw.includes("throughput_masked"));
  for (const point of [...body.chart.quarters]) {
    assert.deepEqual([point.cycle.items, point.lead], [12, masked]);
  }
  assert.doesNotMatch(raw, /"(throughput|itemsWithoutCommitment|items_without_commitment)":(\d|\{)/);
});
