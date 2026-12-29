// Unit tests of the backlog code (mothra-slice-2, D4 to D6): the panel answer and the sheet body of hypothesis 2, with a share over a year
// of 0, 100 and masked (masking on), and shown as it is with masking off.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backlogAgeAnswer, corpsBacklog, identifiantEquipe, scopeFiche, shareState, sizeState } from "../src/index.ts";
import type { ReponseVue } from "../src/index.ts";
import { maskZeroOrFull, overYearCells } from "../src/lecture-vue.ts";

const value = (v: number) => ({ state: "value" as const, value: v });
const masked = { state: "masked" as const, threshold: 5 };
const QUARTER = "2026-07-01";

function view(name: string, rows: Array<Record<string, string | number | null>>): ReponseVue {
  const cells = rows.map((row) => Object.fromEntries(Object.entries(row).map(([k, v]) => [k, v === null ? (k === "team" ? null : masked) : typeof v === "number" ? value(v) : v])));
  return { view: name, threshold: 5, columns: [], rows: cells, sources: ["flow"] } as unknown as ReponseVue;
}

const backlog = (over: number | null, share: number | null) =>
  view("v_team_backlog_age", [
    { team: "team-b", kind: "backlog", quarter_start: QUARTER, items: 80, age_mean_days: 40, age_median_days: 35, items_over_year: over, share_percent: share },
    { team: "team-b", kind: "portfolio", quarter_start: QUARTER, items: 12, age_mean_days: 10, age_median_days: 9, items_over_year: 6, share_percent: 50 },
    { team: "team-a", kind: "backlog", quarter_start: QUARTER, items: 9, age_mean_days: 40, age_median_days: 35, items_over_year: 6, share_percent: 66 },
  ]);

test("the cells of a zero or full share are masked, another share is kept", () => {
  assert.deepEqual(maskZeroOrFull(value(0), 5), masked);
  assert.deepEqual(maskZeroOrFull(value(100), 5), masked);
  assert.deepEqual(maskZeroOrFull(value(40), 5), value(40));
  assert.deepEqual(overYearCells(value(0), masked, 5), { count: masked, share: masked });
  assert.deepEqual(overYearCells(value(80), value(100), 5), { count: masked, share: masked });
  assert.deepEqual(overYearCells(value(40), value(50), 5), { count: value(40), share: value(50) });
});

test("the states of the size and the share, against their thresholds", () => {
  assert.equal(sizeState(masked, 50), "backlog_size_masked");
  assert.equal(sizeState(value(51), 50), "backlog_size_above_threshold");
  assert.equal(sizeState(value(50), 50), "backlog_size_not_above_threshold");
  for (const share of [masked, value(0), value(100)]) assert.equal(shareState(share, 25), "share_not_shown");
  assert.equal(shareState(value(40), undefined), "share_not_shown");
  assert.equal(shareState(value(40), 25), "share_over_year_above_age_threshold");
  assert.equal(shareState(value(25), 25), "share_over_year_not_above_age_threshold");
});

test("the panel answer: with masking on a share of 0 or 100 reads as masked; teams in neutral order, filtered by team and quarter", () => {
  const answer = (over: number | null, share: number | null) =>
    backlogAgeAnswer({ view: backlog(over, share), dataset: "synthetic", dataDate: "2026-10-05", showNames: true });
  assert.deepEqual(answer(0, 0), answer(null, null));
  assert.deepEqual(answer(80, 100), answer(null, null));
  const full = answer(40, 50);
  assert.deepEqual(full.teams.map((t) => t.team), ["team-a", "team-b"]);
  assert.deepEqual(full.teams[1].points[0].backlog.sharePercent, value(50));
  assert.equal("portfolio" in full.teams[1].points[0], false); // R-20261223-24: no measure of epics or initiatives per team
  const off = backlogAgeAnswer({ view: { ...backlog(0, 0), threshold: null }, dataset: "synthetic", dataDate: "2026-10-05", showNames: true });
  assert.deepEqual(off.teams[1].points[0].backlog.sharePercent, value(0)); // masking off: a zero share is shown (R-20261222-160)
  const one = backlogAgeAnswer({ view: backlog(40, 50), dataset: "synthetic", dataDate: "2026-10-05", showNames: false, team: identifiantEquipe("team-a"), quarters: ["2020-Q1"] });
  assert.equal(one.teams.length, 1);
  assert.equal(one.teams[0].team, undefined);
  assert.deepEqual(one.teams[0].points, []);
});

const history = Object.entries({ h2_size: 50, h2_size_lower: 30, h2_age: 25, h2_age_lower: 15, sample_median_min_items: 10, sample_p85_min_items: 20, defects_team_coverage_min: 75 }).map(
  ([code, v]) => ({ code, value: v, setOn: "2026-10-01" }),
);

function sheet(over: number | null, share: number | null, coverage = 80) {
  return corpsBacklog({
    scope: scopeFiche({ kind: "team", team: identifiantEquipe("team-b") }),
    dataDate: "2026-10-05",
    premiereLecture: null,
    historique: history,
    vues: {
      backlog: backlog(over, share),
      leadCycle: view("v_team_lead_time_throughput", []),
      fileEnAttente: view("v_team_ready_queue", [{ team: "team-b", quarter_start: QUARTER, ready: 7 }]),
      bloque: view("v_team_blocked_share", [{ team: "team-b", quarter_start: QUARTER, blocked_n: null, blocked: null, share_percent: null }]),
      nonPlanifieEquipe: view("v_team_unplanned_share", [
        { team: "team-b", quarter_start: QUARTER, done: 50, unplanned: 5, share_percent: 10, coverage_percent: null },
        { team: null, quarter_start: QUARTER, share_percent: 10, coverage_percent: coverage, defects_done: 100, defects_with_team: coverage },   // counts of the coverage (D13)
      ]),
    },
    identifiantEquipe,
    empreinte: "f".repeat(64),
  });
}

test("the sheet body of hypothesis 2: a zero or full share gives the body of a masked one, a zero or full coverage is insufficient", () => {
  assert.deepEqual(sheet(0, 0), sheet(null, null));
  assert.deepEqual(sheet(80, 100), sheet(null, null));
  assert.equal(sheet(null, null).verdict, "insufficient_sample");
  assert.deepEqual(sheet(40, 50).backlog?.sharePercent, value(50));
  const unplanned = (coverage: number) => sheet(40, 50, coverage).explanations.find((e) => e.name === "unplanned_work");
  assert.equal(unplanned(80)?.state, "not_ruled_out");
  for (const coverage of [0, 100]) assert.equal(unplanned(coverage)?.reason, "defects_team_coverage_insufficient");
});
