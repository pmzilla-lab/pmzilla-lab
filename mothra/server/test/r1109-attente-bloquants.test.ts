// R-1109, first piece (waiting): red tests for the blockers of the review of b2218183f. Written by the tester before the fix. Spec "Capacity numbers
// never sent" and D15 of masking-optional. Invented team and figures; no database, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import { masquerCorps } from "@mothra/contract";
import type { Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };
const THRESHOLDS: Array<[string, number]> = [
  ["h5_band", 0.1], ["h5_double_band", 0.2], ["h5_run_rises", 3], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["defects_team_coverage_min", 80], ["capacity_ready_weeks_max", 4], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];

// Figures of one quarter: finished items (throughput and lead time), items with a cycle time, ready items, blocked items.
interface Quarter {
  done: number;
  lead: number;
  withCycle: number;
  ready: number;
  blocked: number;
}
const USUAL: Quarter = { done: 37, lead: 36, withCycle: 36, ready: 7, blocked: 5 };

function views(quarters: Quarter[]): AccesVues {
  const sum = (key: keyof Quarter) => quarters.reduce((total, q) => total + q[key], 0);
  const line = (quarter_start: string | null, q: { done: number; lead: number; withCycle: number }): LigneBase => ({
    team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: q.done, items_lt: q.lead, items_ct: q.withCycle, items_old: 0, items_without_commitment: 0,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const year = { done: sum("done"), lead: sum("lead"), withCycle: sum("withCycle") };
  const rows: Record<string, LigneBase[]> = {
    v_team_lead_time_throughput: [...quarters.map((q, i) => line(QUARTERS[i]!, q)), line(null, year)],
    v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
    v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
    v_team_ready_queue: quarters.map((q, i) => ({ team: "team-a", quarter_start: QUARTERS[i]!, ready: q.ready })),
    v_team_blocked_share: quarters.map((q, i) => ({ team: "team-a", quarter_start: QUARTERS[i]!, blocked_n: q.done, blocked: q.blocked, share_percent: (100 * q.blocked) / q.done })),
    v_team_unplanned_share: quarters.flatMap((q, i) => [
      { team: "team-a", quarter_start: QUARTERS[i]!, done: q.done, unplanned: Math.min(6, q.done), share_percent: (100 * Math.min(6, q.done)) / q.done, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start: QUARTERS[i]!, done: 100, unplanned: 10, share_percent: 10, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

interface Explanation {
  name: string;
  state: string;
  reason?: string;
  measure?: { state: string };
}
interface Answer {
  id?: string;
  verdict: string;
  explanations: Explanation[];
}
const explanation = (answer: Answer, name: string) => answer.explanations.find((e) => e.name === name)!;

async function mount(quarters: Quarter[], masking: number | null) {
  const depot = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const setting = { value: masking };
  const lireSeuil = async () => setting.value;
  const acces = views(quarters);
  const body = creerCalculCorps({ acces, contrat, lireSeuil, depot, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces, lireSeuil, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const call = async (method: "GET" | "POST", url: string, headers?: Record<string, string>, payload?: object) => {
    const r = await app.inject({ method, url, ...(headers === undefined ? {} : { headers }), ...(payload === undefined ? {} : { payload }) });
    assert.equal(r.statusCode, 200, url + " " + r.body);
    return r.json() as Answer;
  };
  const create = () =>
    call("POST", "/api/sheets", AUTHOR, { chart: "lead_cycle_h1", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
  const publish = async (id: string) => {
    await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
    return call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  };
  return { app, depot, setting, call, create, publish };
}

for (const masking of [null, 5]) {
  test("capacity and unplanned work of the team: no answer carries a measure, so no throughput, ready count or weeks (masking " + masking + ")", async () => {
    const s = await mount([USUAL, USUAL, USUAL], masking);
    const created = await s.create();
    const draft = await s.call("GET", "/api/sheets/" + created.id);
    const published = await s.publish(created.id!);
    const read = await s.call("GET", "/api/sheets/" + created.id);
    for (const [step, answer] of Object.entries({ created, draft, published, read })) {
      if (answer.explanations === undefined) continue;
      assert.equal(explanation(answer, "capacity").state, "ruled_out", step);
      assert.equal(explanation(answer, "capacity").measure, undefined, step + ": capacity measure sent");
      // The page shows the measure of the dependencies only (Fiche.ts): the team's unplanned share is shown nowhere.
      assert.equal(explanation(answer, "unplanned_work").measure, undefined, step + ": unplanned measure sent");
      assert.equal(explanation(answer, "dependencies").measure?.state, "value", step);
      assert.ok(!/:37[,}\]]/.test(JSON.stringify(answer)), step + ": the throughput is sent");
    }
    assert.equal(draft.explanations.length, 3);
    assert.equal(read.explanations.length, 3);
    await s.app.close();
  });
}

test("masking on: the verdict reasons are the same with and without one blocked item behind the masked share", async () => {
  const answer = async (blocked: number) => {
    const small: Quarter = { done: 3, lead: 3, withCycle: 3, ready: 6, blocked: 0 };
    const s = await mount([small, small, { ...small, blocked }], 5);
    const created = await s.create();
    const { id: _, ...draft } = await s.call("GET", "/api/sheets/" + created.id);
    await s.app.close();
    return draft;
  };
  const [none, one] = [await answer(0), await answer(1)];
  assert.equal(none.verdict, "insufficient_sample", "the case under test: the data is really short");
  assert.equal(explanation(none as Answer, "dependencies").reason, "masked");
  assert.deepEqual(none, one);
});

for (const hidden of [0, 1, 2]) {
  test("a sheet frozen with masking off and read at 5 masks the capacity as the direct computation does: quarter " + hidden + " with 3 items with a cycle time", async () => {
    const usual: Quarter = { done: 8, lead: 8, withCycle: 8, ready: 10, blocked: 0 };
    const quarters = [0, 1, 2].map((i) => (i === hidden ? { ...usual, withCycle: 3 } : usual));

    const direct = await mount(quarters, 5);
    const live = await direct.call("GET", "/api/sheets/" + (await direct.create()).id);
    assert.deepEqual([explanation(live, "capacity").state, explanation(live, "capacity").reason], ["not_measurable", "masked"], "the direct computation");
    await direct.app.close();

    const s = await mount(quarters, null);
    const { id } = await s.create();
    await s.publish(id!);
    s.setting.value = 5;
    const stored = s.depot.fiches.get(id!)!.published!.content as unknown as Parameters<typeof masquerCorps>[0];
    const masked = masquerCorps(stored, 5) as unknown as Answer;
    assert.equal(explanation(masked, "capacity").measure?.state, "masked");
    const read = await s.call("GET", "/api/sheets/" + id);
    assert.notEqual(explanation(read, "capacity").measure?.state, "value", "the served sheet");
    assert.equal(read.verdict, "masked", "the served sheet");
    await s.app.close();
  });
}
