// R-1109, second piece (stability, lead_cycle_h5): the thresholds of the competing explanations are read over the three closed quarters. Written by
// the tester before the code, from the draft spec of 26/12 (task 2.1). No capacity number reaches an answer: covered by sent-numbers.test.ts, which
// reads lead_cycle_h5 too. Invented team and figures, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import { corpsDepuisVues } from "../src/corps-fiche.ts";
import type { EntreeCorps, EntreeHistorique } from "../src/corps-fiche.ts";
import { identifiantEquipe, scopeFiche } from "../src/equipe.ts";
import { masquerCorps } from "../src/regle-petits-nombres.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";
import { DEPART_ECHANTILLON, DEPART_H1, DEPART_H5, DEPART_RATTACHEMENT } from "./depart.ts";

const DATE = "2026-10-05";
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"] as const; // the judged quarter is the last one
const TEAM = "team-a";
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe(TEAM) });

// A count of a quarter: a number, "m" (masked cell) or null (the quarter has no team row).
type Count = number | "m" | null;
type Pair = [Count, number]; // [counted, total]
const M = { state: "masked" as const, threshold: 5 };
const c = (x: number | "m") => (x === "m" ? M : { state: "value" as const, value: x });

interface Case {
  blocked?: Pair[];
  unplanned?: Pair[];
  coverage?: number;
  masking?: boolean;
  thresholds?: Array<[string, number, string?]>;
  ready?: Array<number | "m" | null>; // ready items at each quarter end (null: no row)
  done?: number[]; // throughput of each quarter
  tasksWithoutTeam?: [number, number, number]; // share in percent of each quarter (attachment signal)
}

const UNDER: Pair[] = [[1, 20], [1, 20], [1, 20]];
const LOW_UNPLANNED: Pair[] = [[2, 20], [2, 20], [2, 20]];
const DECIDED: Array<[string, number, string?]> = [
  ["dependencies_blocked_share_max", 10],
  ["unplanned_share_max", 25],
  ["capacity_ready_weeks_max", 4],
];

function view(name: string, rows: LigneReponse[], masking: boolean): ReponseVue {
  return { view: name, threshold: masking ? 5 : null, columns: [], rows, sources: ["flow"] } as ReponseVue;
}

const share = (n: number | "m", total: number) => c(n === "m" ? "m" : (100 * n) / total);

function history(extra: Array<[string, number, string?]>): EntreeHistorique[] {
  const base: Array<[string, number, string?]> = [
    ["h5_band", DEPART_H5.band], ["h5_double_band", DEPART_H5.doubleBand], ["h5_run_rises", DEPART_H5.runRises],
    ["h5_run_min_cumulative_rise", DEPART_H5.runMinCumulativeRise], ["h5_floor", DEPART_H5.floor], ["h5_low_floor", DEPART_H5.lowFloor],
    ["h1_lower", DEPART_H1.lower], ["h1_upper", DEPART_H1.upper], ["attachment_threshold_points", DEPART_RATTACHEMENT.thresholdPoints],
    ["sample_median_min_items", DEPART_ECHANTILLON.medianMinItems], ["sample_p85_min_items", DEPART_ECHANTILLON.p85MinItems],
    ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["defects_team_coverage_min", 80],
  ];
  return [...base, ...extra].map(([code, value, setOn]) => ({ code, value, setOn: setOn ?? "2026-10-01" }));
}

function teamViews(k: Case) {
  const masking = k.masking ?? true;
  const blocked = k.blocked ?? UNDER;
  const unplanned = k.unplanned ?? LOW_UNPLANNED;
  const blockedRows = blocked.flatMap(([n, total], i) =>
    n === null ? [] : [{ team: TEAM, quarter_start: DEBUTS[i], blocked_n: c(total), blocked: c(n), share_percent: share(n, total) }],
  );
  const unplannedRows = unplanned.flatMap(([n, total], i) => {
    const product = { team: null, quarter_start: DEBUTS[i], done: c(100), unplanned: c(10), share_percent: c(10), coverage_percent: c(k.coverage ?? 83) };
    return n === null ? [product] : [{ team: TEAM, quarter_start: DEBUTS[i], done: c(total), unplanned: c(n), share_percent: share(n, total), coverage_percent: null }, product];
  });
  return {
    ready: view("v_team_ready_queue", DEBUTS.flatMap((d, i) => {
      const n = k.ready === undefined ? (masking ? 5 : 1) : k.ready[i];
      return n === null ? [] : [{ team: TEAM, quarter_start: d, ready: c(n) }];
    }), masking),
    blocked: view("v_team_blocked_share", blockedRows, masking),
    unplanned: view("v_team_unplanned_share", unplannedRows as LigneReponse[], masking),
  };
}

// Hypothesis 5: the same median, P85 and throughput in the three quarters confirm; a judged throughput under 60 % of the reference refutes.
function sheet(k: Case = {}) {
  const masking = k.masking ?? true;
  const done = k.done ?? [130, 130, 130];
  const line = (start: string | null, throughput: number): LigneReponse => ({
    team: TEAM, period: start === null ? "pooled_year" : "quarter", quarter_start: start,
    throughput: c(throughput), items_lt: c(130), items_ct: c(130), items_old: c(5), items_without_commitment: c(5),
    lead_median_days: c(40), lead_p85_days: c(80), cycle_median_days: c(10), cycle_p85_days: c(20),
    lead_median_days_excl_old: c(40), lead_p85_days_excl_old: c(80), cycle_median_days_excl_old: c(10), cycle_p85_days_excl_old: c(20),
  });
  const shares = k.tasksWithoutTeam ?? [10, 10, 10];
  const rows = teamViews(k);
  const vues: EntreeCorps["vues"] = {
    leadCycle: view("v_team_lead_time_throughput", [...DEBUTS.map((d, i) => line(d, done[i]!)), line(null, done[0]! + done[1]! + done[2]!)], masking),
    sansEquipe: view("v_task_without_team_share", DEBUTS.map((d, i) => ({ quarter_start: d, tasks_done: c(100), tasks_without_team: c(shares[i]!), share_percent: c(shares[i]!) })), masking),
    nonPlanifie: view("v_unplanned_share", DEBUTS.map((d) => ({ quarter_start: d, unplanned_n: c(130), unplanned: c(13), share_percent: c(10) })), masking),
    fileEnAttente: rows.ready,
    bloque: rows.blocked,
    nonPlanifieEquipe: rows.unplanned,
  };
  return corpsDepuisVues({
    chart: "lead_cycle_h5", scope: SCOPE, dataDate: DATE, premiereLecture: "2026-10-30",
    historique: history(k.thresholds ?? DECIDED), vues, identifiantEquipe, empreinte: "f".repeat(64),
  });
}

type Body = ReturnType<typeof sheet>;
type Name = "unplanned_work" | "capacity" | "dependencies";
const explanation = (body: Body, name: Name) => body.explanations.find((e) => e.name === name)!;
const state = (body: Body, name: Name) => [explanation(body, name).state, explanation(body, name).reason];
const measure = (body: Body, name: Name) => {
  const m = explanation(body, name).measure as { state: string; value?: number; items?: number; part?: number } | undefined;
  return m?.value === undefined ? m : { ...m, value: Math.round(m.value * 10) / 10 };
};
const RULED_OUT = ["ruled_out", undefined];
const AT_OR_ABOVE = ["not_ruled_out", "at_or_above_threshold"];
const onlyReason = (body: Body, reason: { explanation: string; state: string; reason: string }) => {
  assert.equal(body.verdict, "not_settled");
  assert.deepEqual(body.verdictReasons, [reason]);
};

test("stability confirmed: the figures confirm and the three explanations are ruled out", () => {
  const body = sheet();
  for (const name of ["unplanned_work", "capacity", "dependencies"] as const) assert.deepEqual(state(body, name), RULED_OUT, name);
  assert.equal(body.verdict, "confirmed");
  assert.deepEqual(body.verdictReasons, []);
});

test("stability: the method face lists the dated explanation thresholds and drops the no-threshold limit", () => {
  const body = sheet();
  for (const [code, value] of DECIDED) {
    const shown = body.method.thresholds.find((t) => t.code === code);
    assert.deepEqual([shown?.value, shown?.fixedOn], [value, "2026-10-01"], code);
  }
  assert.ok(!body.method.limits.includes("capacity_dependencies_no_adopted_threshold"));
});

test("stability: the blocked share is summed over the three quarters, and quarters of unequal size give the share of the sums", () => {
  const under = sheet({ blocked: [[0, 20], [1, 20], [3, 20]], masking: false });
  assert.deepEqual(state(under, "dependencies"), RULED_OUT);
  assert.deepEqual(measure(under, "dependencies"), { state: "value", value: 6.7, items: 60, part: 4 });
  const unequal = sheet({ blocked: [[0, 10], [0, 10], [12, 80]], masking: false });
  assert.deepEqual(state(unequal, "dependencies"), AT_OR_ABOVE);
  assert.deepEqual(measure(unequal, "dependencies"), { state: "value", value: 12, items: 100, part: 12 });
});

test("stability: the unplanned share is summed over the three quarters, not read on the judged one", () => {
  const body = sheet({ unplanned: [[5, 40], [5, 40], [12, 20]] });
  assert.deepEqual(state(body, "unplanned_work"), RULED_OUT);
});

test("stability: capacity is the highest of the three quarter-end queues in weeks of work", () => {
  const body = sheet({ ready: [10, 4, 4], done: [26, 26, 26], masking: false });
  assert.deepEqual(state(body, "capacity"), AT_OR_ABOVE);
  assert.equal((measure(body, "capacity") as { value: number }).value, 4.9);
});

test("stability: one explanation at or above its threshold is the only reason", () => {
  onlyReason(sheet({ blocked: [[8, 20], [8, 20], [8, 20]] }), { explanation: "dependencies", state: "not_ruled_out", reason: "at_or_above_threshold" });
});

test("stability: a quarter without a ready queue row is not a queue of zero", () => {
  onlyReason(sheet({ ready: [1, null, 1], masking: false }), { explanation: "capacity", state: "not_measurable", reason: "no_data" });
});

test("stability, masking: one masked quarter makes the explanation not measurable, and no sum of the visible quarters is given", () => {
  for (const masked of [0, 1, 2]) {
    const pairs = UNDER.map((p, i): Pair => (i === masked ? ["m", 20] : [6, 100]));
    const body = sheet({ blocked: pairs, unplanned: pairs });
    for (const name of ["dependencies", "unplanned_work"] as const) {
      assert.deepEqual(state(body, name), ["not_measurable", "masked"], name + " quarter " + masked);
      const m = explanation(body, name).measure;
      assert.ok(m === undefined || m.state === "masked", name + " shows a figure beside a masked quarter");
    }
  }
});

test("stability, frozen with masking off and read at 5: one quarter under the number masks the blocked share of the period", () => {
  for (const small of [0, 1, 2]) {
    const pairs: Pair[] = [0, 1, 2].map((i): Pair => (i === small ? [1, 20] : [6, 20]));
    const body = sheet({ blocked: pairs, masking: false });
    const read = masquerCorps(body, 5);
    assert.deepEqual(read.explanations.find((e) => e.name === "dependencies")!.measure, { state: "masked", threshold: 5 }, "quarter " + small);
    assert.equal(read.verdict, "masked", "quarter " + small);
  }
});

test("stability: the attachment signal forbids confirmed with the three explanations ruled out", () => {
  const body = sheet({ tasksWithoutTeam: [10, 10, 40] });
  for (const name of ["unplanned_work", "capacity", "dependencies"] as const) assert.deepEqual(state(body, name), RULED_OUT, name);
  onlyReason(body, { explanation: "tasks_attachment", state: "not_ruled_out", reason: "tasks_attachment_signal" });
});

test("stability: refuted whatever the explanations", () => {
  const clear = sheet({ done: [130, 130, 60] });
  assert.equal(clear.verdict, "refuted");
  assert.deepEqual(state(clear, "dependencies"), RULED_OUT);
  const blocked = sheet({ done: [130, 130, 60], blocked: [[8, 20], [8, 20], [8, 20]] });
  assert.equal(blocked.verdict, "refuted");
  assert.deepEqual(state(blocked, "dependencies"), AT_OR_ABOVE);
});

test("stability: insufficient coverage of the defects' team field comes before the threshold", () => {
  assert.deepEqual(state(sheet({ coverage: 79 }), "unplanned_work"), ["not_measurable", "defects_team_coverage_insufficient"]);
});

test("stability: a threshold absent from the history keeps the explanation not ruled out (green before the code)", () => {
  const body = sheet({ thresholds: [] });
  assert.deepEqual(state(body, "dependencies"), ["not_ruled_out", "no_adopted_threshold"]);
  assert.deepEqual(state(body, "capacity"), ["not_ruled_out", "no_adopted_threshold"]);
});
