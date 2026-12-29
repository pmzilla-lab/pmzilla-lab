// R-1109: the smallest quarterly count behind a measure read on several quarters (smallestPeriodCount) stays in the stored sheet, for the masking at
// reading, and no answer of the sheet routes carries it. Written by the tester after the code. Invented team and figures; no database, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";
import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const KEY = "smallestPeriodCount";
const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };

const lead = (quarter_start: string | null): LigneBase => ({
  team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
  throughput: 30, items_lt: 30, items_ct: 30, items_old: 5, items_without_commitment: 0,
  lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
  lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
});

const ROWS: Record<string, LigneBase[]> = {
  v_team_lead_time_throughput: [...QUARTERS.map(lead), lead(null)],
  v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
  v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
  v_team_ready_queue: QUARTERS.map((d) => ({ team: "team-a", quarter_start: d, ready: 6 })),
  v_team_blocked_share: QUARTERS.map((d) => ({ team: "team-a", quarter_start: d, blocked_n: 30, blocked: 6, share_percent: 20 })),
};

const views: AccesVues = { lireVue: async (view: Vue) => ROWS[view.name] ?? [] };

const THRESHOLDS: Array<[string, number]> = [
  ["h1_lower", 1.5], ["h1_upper", 3], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["capacity_ready_weeks_max", 4], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];

test("no answer of the sheet routes carries the smallest quarterly count, which the stored sheet keeps", async () => {
  const depot = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const body = creerCalculCorps({ acces: views, contrat, lireSeuil: async () => 5, depot, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces: views, lireSeuil: async () => 5, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const served = async (step: string, request: { method: "GET" | "POST" | "PATCH"; url: string; headers?: Record<string, string>; payload?: object }) => {
    const r = await app.inject(request);
    assert.equal(r.statusCode, 200, step + " " + r.body);
    assert.ok(!r.body.includes(KEY), step + " serves " + KEY);
    return r.json() as { id?: string; explanations?: Array<{ name: string; measure?: { state: string } }> };
  };

  const { id } = await served("creation", {
    method: "POST", url: "/api/sheets", headers: AUTHOR,
    payload: { chart: "lead_cycle_h1", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } },
  });
  const url = "/api/sheets/" + id;
  const draft = await served("draft", { method: "GET", url });
  assert.equal(draft.explanations?.find((e) => e.name === "dependencies")?.measure?.state, "value", "a measure read on several quarters is on the sheet");
  await served("change", { method: "PATCH", url, headers: AUTHOR, payload: { effect: { text: "Effect, changed.", lang: "en" } } });
  await served("review", { method: "POST", url: url + "/review", headers: REVIEWER, payload: readContent("Effect, changed.") });
  await served("publication", { method: "POST", url: url + "/publish", headers: AUTHOR });
  assert.ok(JSON.stringify(depot.fiches.get(id!)?.published?.content).includes(KEY), "the stored sheet keeps it: without it this test would prove nothing");
  await served("published sheet", { method: "GET", url });
  await app.close();
});
