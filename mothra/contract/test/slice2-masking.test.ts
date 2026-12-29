// Change mothra-slice-2, blockers of the Argus review of 1cae7b2a6 (tester): what the contract hides on the two views of hypothesis 2 when masking
// is on. The secondary masking of the views and the reduced form left the application (masking-optional, task 4.1). Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer, corpsBacklog, identifiantEquipe, scopeFiche, unplannedWorkExplanation } from "../src/index.ts";
import type { ReponseVue } from "../src/index.ts";

const Q = "2026-07-01";

const value = (v: number) => ({ state: "value", value: v });
function view(name: string, rows: Array<Record<string, unknown>>): ReponseVue {
  return { view: name, threshold: 5, columns: [], rows, sources: ["flow"] } as unknown as ReponseVue;
}
const hiddenCell = { state: "masked", threshold: 5 };
// A row as a source that would leave the ages beside a hidden share: the contract hides them anyway.
const half = view("v_team_backlog_age", [{ team: "a", kind: "backlog", quarter_start: Q, items: value(80), age_mean_days: value(400), age_median_days: value(390), items_over_year: hiddenCell, share_percent: hiddenCell }]);

const history = Object.entries({ h2_size: 50, h2_size_lower: 30, h2_age: 25, h2_age_lower: 15, sample_median_min_items: 10, sample_p85_min_items: 20 }).map(([code, v]) => ({ code, value: v, setOn: "2026-10-01" }));
const body = (backlog: ReponseVue) =>
  corpsBacklog({ scope: scopeFiche({ kind: "team", team: identifiantEquipe("a") }), dataDate: "2026-10-05", premiereLecture: null, historique: history, vues: { backlog, leadCycle: view("v_team_lead_time_throughput", []), fileEnAttente: view("v_team_ready_queue", []), bloque: view("v_team_blocked_share", []) }, identifiantEquipe, empreinte: "f".repeat(64) });

test("panel and sheet hold no mean or median age when the share is not shown", () => {
  const cell = backlogAgeAnswer({ view: half, dataset: "synthetic", dataDate: "2026-10-05", showNames: false }).teams[0].points[0].backlog;
  assert.deepEqual([cell.ageMeanDays.state, cell.ageMedianDays.state], ["masked", "masked"], "panel");
  const sheet = body(half);
  assert.deepEqual([sheet.backlog?.ageMeanDays.state, sheet.backlog?.ageMedianDays.state], ["masked", "masked"], "sheet");
});

test("with masking on, a zero or full share hides the mean and the median with it", () => {
  const ages = (over: number) => {
    const row = { team: "a", kind: "backlog", quarter_start: Q, items: value(30), age_mean_days: value(400), age_median_days: value(390), items_over_year: value(over), share_percent: value(Math.round((1000 * over) / 30) / 10) };
    const cell = backlogAgeAnswer({ view: view("v_team_backlog_age", [row]), dataset: "synthetic", dataDate: "2026-10-05", showNames: false }).teams[0].points[0].backlog;
    return [cell.sharePercent?.state, cell.ageMeanDays.state, cell.ageMedianDays.state];
  };
  for (const over of [0, 30]) assert.deepEqual(ages(over), ["masked", "masked", "masked"], String(over));
  assert.deepEqual(ages(12), ["value", "value", "value"]);
});

// The view publishes no team row for a quarter whose team cells are all hidden (0060): the sheet reads the absent row as a masked one, never as a zero.
test("an absent team row of the unplanned view reads on the sheet as a masked one", () => {
  const product = { team: null, quarter_start: Q, done: value(35), unplanned: value(15), share_percent: value(42.9), coverage_percent: value(90) };
  const team = { team: "a", quarter_start: Q, done: hiddenCell, unplanned: hiddenCell, share_percent: hiddenCell, coverage_percent: hiddenCell };
  const sheet = (rows: Array<Record<string, unknown>>) => {
    const vues = { backlog: half, leadCycle: view("v_team_lead_time_throughput", []), fileEnAttente: view("v_team_ready_queue", []), bloque: view("v_team_blocked_share", []), nonPlanifieEquipe: view("v_team_unplanned_share", rows) };
    return corpsBacklog({ scope: scopeFiche({ kind: "team", team: identifiantEquipe("a") }), dataDate: "2026-10-05", premiereLecture: null, historique: [...history, { code: "defects_team_coverage_min", value: 80, setOn: "2026-10-01" }], vues, identifiantEquipe, empreinte: "f".repeat(64) });
  };
  assert.deepEqual(sheet([product]), sheet([team, product]));
});

test("defectsCarryTeam no longer exists: a team sheet with no team state is refused whatever it says", () => {
  const entry = { scope: "team", productState: "ruled_out", defectsCarryTeam: false } as unknown as Parameters<typeof unplannedWorkExplanation>[0];
  assert.throws(() => unplannedWorkExplanation(entry));
});
