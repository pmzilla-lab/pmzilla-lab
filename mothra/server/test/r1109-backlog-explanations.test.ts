// R-1109, third piece (backlog, backlog_h2): the thresholds of the competing explanations are read on the last closed quarter, and the throughput
// view is read by the backlog sheet (decision of the author, 26/12). Written by the tester before the code, from the draft spec of 26/12 (task 3.1).
// Server level, so that no name of a field of the contract is assumed. Invented team and figures; no database, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"]; // the backlog is judged on the last one (92 days)
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const BASE_THRESHOLDS: Array<[string, number]> = [
  ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20],
  ["sample_median_min_items", 10], ["sample_p85_min_items", 20], ["defects_team_coverage_min", 80],
];
const DECIDED: Array<[string, number]> = [["capacity_ready_weeks_max", 4], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25]];

interface Case {
  items?: number;
  done?: Array<number | null>; // throughput of each quarter (null: no row)
  ready?: Array<number | null>; // ready items at each quarter end (null: no row)
  blocked?: number[]; // blocked items of each quarter, out of 20
  masking?: number | null;
  thresholds?: Array<[string, number]>;
}

function views(k: Case): AccesVues {
  const done = k.done ?? [26, 26, 26];
  const ready = k.ready ?? [6, 6, 6];
  const blocked = k.blocked ?? [1, 1, 1];
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: k.items ?? 200, age_mean_days: 420, age_median_days: 400, items_over_year: 120, share_percent: 60 })),
    v_team_lead_time_throughput: QUARTERS.flatMap((quarter_start, i) =>
      done[i] === null ? [] : [{ team: "team-a", period: "quarter", quarter_start, throughput: done[i]!, items_lt: done[i]!, items_ct: done[i]! }]),
    v_team_ready_queue: QUARTERS.flatMap((quarter_start, i) => (ready[i] === null ? [] : [{ team: "team-a", quarter_start, ready: ready[i]! }])),
    v_team_blocked_share: QUARTERS.map((quarter_start, i) => ({ team: "team-a", quarter_start, blocked_n: 20, blocked: blocked[i]!, share_percent: blocked[i]! * 5 })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done: 60, unplanned: 6, share_percent: 10, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 10, share_percent: 10, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

interface Explanation {
  name: string;
  state: string;
  reason?: string;
  measure?: { state: string; value?: number };
}
interface Answer {
  id: string;
  verdict: string;
  verdictReasons: Array<{ explanation: string; state: string; reason: string }>;
  explanations: Explanation[];
  method: { fingerprint: string; limits: string[]; thresholds: Array<{ code: string; value: number }> };
}

async function sheet(k: Case = {}): Promise<Answer> {
  const depot = new DepotMemoire();
  for (const [code, value] of [...BASE_THRESHOLDS, ...(k.thresholds ?? DECIDED)]) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const lireSeuil = async () => k.masking ?? null;
  const acces = views(k);
  const body = creerCalculCorps({ acces, contrat, lireSeuil, depot, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces, lireSeuil, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: { chart: "backlog_h2", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } } });
  assert.equal(created.statusCode, 200, created.body);
  const read = await app.inject({ method: "GET", url: "/api/sheets/" + (created.json() as { id: string }).id });
  assert.equal(read.statusCode, 200, read.body);
  await app.close();
  return read.json() as Answer;
}

const explanation = (answer: Answer, name: string) => answer.explanations.find((e) => e.name === name)!;
const state = (answer: Answer, name: string) => [explanation(answer, name).state, explanation(answer, name).reason];
const RULED_OUT = ["ruled_out", undefined];
const onlyReason = (answer: Answer, reason: Answer["verdictReasons"][number]) => {
  assert.equal(answer.verdict, "not_settled");
  assert.deepEqual(answer.verdictReasons, [reason]);
};

test("backlog confirmed: the figures confirm and the three explanations are ruled out", async () => {
  const answer = await sheet();
  for (const name of ["unplanned_work", "capacity", "dependencies"]) assert.deepEqual(state(answer, name), RULED_OUT, name);
  assert.equal(answer.verdict, "confirmed");
  assert.deepEqual(answer.verdictReasons, []);
  for (const [code, value] of DECIDED) assert.equal(answer.method.thresholds.find((t) => t.code === code)?.value, value, code);
  assert.ok(!answer.method.limits.includes("capacity_dependencies_no_adopted_threshold"));
});

test("backlog reads the last closed quarter alone: an earlier long queue does not count", async () => {
  assert.deepEqual(state(await sheet({ ready: [10, 4, 4] }), "capacity"), RULED_OUT);
});

test("backlog: four weeks of work or more in the last quarter is the only reason", async () => {
  onlyReason(await sheet({ ready: [1, 1, 10] }), { explanation: "capacity", state: "not_ruled_out", reason: "at_or_above_threshold" });
});

test("backlog: the blocked share of the last quarter is read, not the sum of the three", async () => {
  const answer = await sheet({ blocked: [0, 1, 3] });
  onlyReason(answer, { explanation: "dependencies", state: "not_ruled_out", reason: "at_or_above_threshold" });
  assert.equal(explanation(answer, "dependencies").measure?.value, 15);
});

test("backlog, masking off: a throughput absent or zero gives a capacity not measurable", async () => {
  for (const done of [[26, 26, null], [26, 26, 0]]) {
    onlyReason(await sheet({ ready: [3, 3, 3], done }), { explanation: "capacity", state: "not_measurable", reason: "no_data" });
  }
});

test("backlog, masking on: a masked throughput gives a capacity not measurable, masked", async () => {
  const answer = await sheet({ done: [26, 26, 3], blocked: [5, 5, 5], thresholds: DECIDED, masking: 5 });
  assert.deepEqual(state(answer, "capacity"), ["not_measurable", "masked"]);
});

test("backlog: refuted whatever the explanations", async () => {
  for (const blocked of [[1, 1, 1], [8, 8, 8]]) assert.equal((await sheet({ items: 40, blocked })).verdict, "refuted", String(blocked));
});

test("backlog: no capacity number, no throughput and no team unplanned share in the answer (green before the code)", async () => {
  for (const masking of [null, 5]) {
    const answer = await sheet({ done: [37, 37, 37], blocked: [5, 5, 5], masking });
    assert.equal(explanation(answer, "capacity").measure, undefined, String(masking));
    assert.equal(explanation(answer, "unplanned_work").measure, undefined, String(masking));
    assert.ok(!/:37[,}\]]/.test(JSON.stringify(answer)), "the throughput is sent, masking " + masking);
  }
});

test("backlog: a throughput of 37 or 36, not sent, gives the same fingerprint under masking (green before the code)", async () => {
  const [a, b] = [await sheet({ done: [37, 37, 37], masking: 5 }), await sheet({ done: [36, 36, 36], masking: 5 })];
  assert.deepEqual(a.explanations.map((e) => [e.state, e.reason]), b.explanations.map((e) => [e.state, e.reason]));
  assert.equal(a.method.fingerprint, b.method.fingerprint);
});

test("backlog: a threshold absent from the history keeps the explanation not ruled out (green before the code)", async () => {
  const answer = await sheet({ thresholds: [] });
  assert.deepEqual(state(answer, "dependencies"), ["not_ruled_out", "no_adopted_threshold"]);
  assert.deepEqual(state(answer, "capacity"), ["not_ruled_out", "no_adopted_threshold"]);
});
