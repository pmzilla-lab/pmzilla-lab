// R-1109, first piece (waiting, lead_cycle_h1): the thresholds of the competing explanations are read, and the explanations are measured
// over the three closed quarters of the verdict. Written by the tester before the code. Invented team and figures, no real data.
// Values decided by the author on 26/12: blocked share 10 %, unplanned share 25 %, both strictly under. Coverage 80 % (already decided).
// Codes and reason as in the spec of Ada (H12: "capacity_ready_weeks_max"). Capacity: the ready queue in weeks of work at the throughput of each
// quarter, the highest of the three; its cases were added after the code, once the spec gave the rule (green from the start).
import assert from "node:assert/strict";
import { test } from "node:test";
import { Value } from "typebox/value";

import { BORNES_SEUILS, seuilDansLesBornes } from "../src/bornes-seuils.ts";
import { TOUS_LES_CODES_SEUILS, corpsBacklog, corpsDepuisVues } from "../src/corps-fiche.ts";
import type { EntreeCorps, EntreeHistorique } from "../src/corps-fiche.ts";
import { identifiantEquipe, scopeFiche } from "../src/equipe.ts";
import { SchemaReponseFiche } from "../src/fiche-schema.ts";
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
  lead?: number; // pooled-year lead median; the cycle median is 10, so 40 confirms and 12 refutes
  masking?: boolean;
  thresholds?: Array<[string, number, string?]>;
  chart?: "lead_cycle_h1" | "lead_cycle_h5";
  ready?: Array<number | "m" | null>; // ready items at each quarter end (null: no row)
  done?: Array<number | "m" | null>; // throughput of each quarter (null: no row)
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

function sheet(k: Case = {}) {
  const masking = k.masking ?? true;
  const lead = k.lead ?? 40;
  const line = (start: string | null): LigneReponse => ({
    team: TEAM, period: start === null ? "pooled_year" : "quarter", quarter_start: start,
    throughput: c(130), items_lt: c(130), items_ct: c(130), items_old: c(5), items_without_commitment: c(5),
    lead_median_days: c(lead), lead_p85_days: c(lead * 2), cycle_median_days: c(10), cycle_p85_days: c(20),
    lead_median_days_excl_old: c(lead), lead_p85_days_excl_old: c(lead * 2), cycle_median_days_excl_old: c(10), cycle_p85_days_excl_old: c(20),
  });
  const rows = teamViews(k);
  const vues: EntreeCorps["vues"] = {
    leadCycle: view("v_team_lead_time_throughput", [...DEBUTS.flatMap((d, i) => {
      const n = k.done === undefined ? 130 : k.done[i];
      return n === null ? [] : [{ ...line(d), throughput: c(n) }];
    }), line(null)], masking),
    sansEquipe: view("v_task_without_team_share", DEBUTS.map((d) => ({ quarter_start: d, tasks_done: c(130), tasks_without_team: c(13), share_percent: c(10) })), masking),
    nonPlanifie: view("v_unplanned_share", DEBUTS.map((d) => ({ quarter_start: d, unplanned_n: c(130), unplanned: c(13), share_percent: c(10) })), masking),
    fileEnAttente: rows.ready,
    bloque: rows.blocked,
    nonPlanifieEquipe: rows.unplanned,
  };
  return corpsDepuisVues({
    chart: k.chart ?? "lead_cycle_h1", scope: SCOPE, dataDate: DATE, premiereLecture: "2026-10-30",
    historique: history(k.thresholds ?? DECIDED), vues, identifiantEquipe, empreinte: "f".repeat(64),
  });
}

type Body = ReturnType<typeof sheet>;
const explanation = (body: Body, name: "unplanned_work" | "capacity" | "dependencies") => body.explanations.find((e) => e.name === name)!;
const state = (body: Body, name: "unplanned_work" | "capacity" | "dependencies") => {
  const e = explanation(body, name);
  return [e.state, e.reason];
};
const RULED_OUT = ["ruled_out", undefined];
const AT_OR_ABOVE = ["not_ruled_out", "at_or_above_threshold"];
const measure = (body: Body, name: "unplanned_work" | "dependencies") => {
  const m = explanation(body, name).measure as { state: string; value?: number; items?: number; part?: number };
  return { ...m, ...(m.value === undefined ? {} : { value: Math.round(m.value * 10) / 10 }) };
};

test("blocked share is summed over the three quarters and ruled out under 10 %", () => {
  const body = sheet({ blocked: [[0, 20], [1, 20], [3, 20]], masking: false });
  assert.deepEqual(state(body, "dependencies"), RULED_OUT);
  assert.deepEqual(measure(body, "dependencies"), { state: "value", value: 6.7, items: 60, part: 4 });
});

test("quarters of unequal size give the share of the sums, never the mean of percentages", () => {
  const body = sheet({ blocked: [[0, 10], [0, 10], [12, 80]], masking: false });
  assert.deepEqual(state(body, "dependencies"), AT_OR_ABOVE);
  assert.deepEqual(measure(body, "dependencies"), { state: "value", value: 12, items: 100, part: 12 });
});

test("a share equal to its threshold is not ruled out", () => {
  const body = sheet({ blocked: [[2, 20], [2, 20], [2, 20]], unplanned: [[5, 20], [5, 20], [5, 20]] });
  assert.deepEqual(state(body, "dependencies"), AT_OR_ABOVE);
  assert.deepEqual(state(body, "unplanned_work"), AT_OR_ABOVE);
});

test("unplanned share is summed over the three quarters, not read on the judged one", () => {
  const body = sheet({ unplanned: [[5, 40], [5, 40], [12, 20]] });
  assert.deepEqual(state(body, "unplanned_work"), RULED_OUT);
  assert.deepEqual(measure(body, "unplanned_work"), { state: "value", value: 22, items: 100, part: 22 });
});

test("insufficient coverage of the defects' team field comes before the threshold", () => {
  const body = sheet({ coverage: 79 });
  assert.deepEqual(state(body, "unplanned_work"), ["not_measurable", "defects_team_coverage_insufficient"]);
  assert.equal(body.verdict, "not_settled");
});

test("a threshold absent from the history keeps the explanation not ruled out (green before the code)", () => {
  const body = sheet({ thresholds: [], blocked: UNDER });
  assert.deepEqual(state(body, "dependencies"), ["not_ruled_out", "no_adopted_threshold"]);
  assert.deepEqual(state(body, "unplanned_work"), ["not_ruled_out", "no_adopted_threshold"]);
});

test("the latest dated value of a threshold is in force", () => {
  const body = sheet({
    thresholds: [["dependencies_blocked_share_max", 5, "2026-11-01"], ["dependencies_blocked_share_max", 10, "2026-12-01"]],
    blocked: [[7, 100], [7, 100], [7, 100]],
  });
  assert.deepEqual(state(body, "dependencies"), RULED_OUT);
});

test("zero blocked items with masking off is ruled out at 0 %", () => {
  const body = sheet({ blocked: [[0, 20], [0, 20], [0, 20]], masking: false });
  assert.deepEqual(state(body, "dependencies"), RULED_OUT);
  assert.equal(measure(body, "dependencies").value, 0);
});

test("masking: one masked quarter makes the explanation not measurable, and no sum of the visible quarters is given", () => {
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

test("a quarter without a row makes the explanation not measurable, never estimated", () => {
  const body = sheet({ blocked: [[null, 20], [1, 20], [1, 20]], masking: false });
  assert.deepEqual(state(body, "dependencies"), ["not_measurable", "no_data"]);
});

test("confirmed: the figures confirm and the three explanations are ruled out", () => {
  const body = sheet();
  for (const name of ["unplanned_work", "capacity", "dependencies"] as const) assert.deepEqual(state(body, name), RULED_OUT, name);
  assert.equal(body.verdict, "confirmed");
  assert.deepEqual(body.verdictReasons, []);
});

test("refuted whatever the explanations", () => {
  const clear = sheet({ lead: 12 });
  assert.equal(clear.verdict, "refuted");
  assert.deepEqual(state(clear, "dependencies"), RULED_OUT);
  const blocked = sheet({ lead: 12, blocked: [[8, 20], [8, 20], [8, 20]] });
  assert.equal(blocked.verdict, "refuted");
  assert.deepEqual(state(blocked, "dependencies"), AT_OR_ABOVE);
});

test("not settled: one explanation at or above its threshold is the only reason", () => {
  const body = sheet({ blocked: [[8, 20], [8, 20], [8, 20]] });
  assert.equal(body.verdict, "not_settled");
  assert.deepEqual(body.verdictReasons, [{ explanation: "dependencies", state: "not_ruled_out", reason: "at_or_above_threshold" }]);
});

test("not settled: one explanation not measured is the only reason", () => {
  const body = sheet({ blocked: [["m", 20], [1, 20], [1, 20]] });
  assert.equal(body.verdict, "not_settled");
  assert.deepEqual(body.verdictReasons, [{ explanation: "dependencies", state: "not_measurable", reason: "masked" }]);
});

test("the method face lists the dated explanation thresholds and drops the no-threshold limit", () => {
  const body = sheet();
  for (const [code, value] of DECIDED.slice(0, 2)) {
    const shown = body.method.thresholds.find((t) => t.code === code);
    assert.deepEqual([shown?.value, shown?.fixedOn], [value, "2026-10-01"], code);
  }
  assert.ok(!body.method.limits.includes("capacity_dependencies_no_adopted_threshold"));
});

test("the two share thresholds are in the closed list, bounded from 0 to 100", () => {
  for (const code of ["dependencies_blocked_share_max", "unplanned_share_max"]) {
    assert.ok(TOUS_LES_CODES_SEUILS.includes(code), code);
    assert.ok(Object.hasOwn(BORNES_SEUILS, code), code);
    assert.deepEqual([-1, 0, 100, 101].map((v) => seuilDansLesBornes(code, v)), [false, true, true, false], code);
  }
});

test("piece 2: lead_cycle_h5 reads the thresholds of the history as lead_cycle_h1 does", () => {
  const body = sheet({ chart: "lead_cycle_h5" });
  assert.deepEqual(state(body, "dependencies"), ["ruled_out", undefined]);
  assert.deepEqual(state(body, "capacity"), ["ruled_out", undefined]);
});

test("piece 3: backlog_h2 reads the thresholds of the history on the last closed quarter", () => {
  const rows = teamViews({});
  const body = corpsBacklog({
    scope: SCOPE, dataDate: DATE, premiereLecture: "2026-10-30", historique: history(DECIDED), identifiantEquipe, empreinte: "f".repeat(64),
    vues: {
      backlog: view("v_team_backlog_age", [{ team: TEAM, kind: "backlog", quarter_start: DEBUTS[2], items: c(200), items_over_year: c(100), share_percent: c(50), age_mean_days: c(400), age_median_days: c(390) }], true),
      leadCycle: view("v_team_lead_time_throughput", [{ team: TEAM, period: "quarter", quarter_start: DEBUTS[2], throughput: c(130), items_ct: c(130) }], true),
      fileEnAttente: rows.ready,
      bloque: rows.blocked,
      nonPlanifieEquipe: rows.unplanned,
    },
  });
  assert.deepEqual(state(body, "dependencies"), ["ruled_out", undefined]);
  assert.deepEqual(state(body, "capacity"), ["ruled_out", undefined]);
});

// Capacity. The three quarters of 2026 read here have 90, 91 and 92 days.
const weeks = (body: Body) => {
  const m = explanation(body, "capacity").measure as { state: string; value?: number } | undefined;
  return m?.value === undefined ? m?.state : Math.round(m.value * 10) / 10;
};

test("capacity is the highest of the three quarter-end queues in weeks of work at each quarter's throughput", () => {
  const body = sheet({ ready: [10, 4, 4], done: [26, 26, 26], masking: false });
  assert.deepEqual(state(body, "capacity"), AT_OR_ABOVE);
  assert.equal(weeks(body), 4.9);
});

test("exactly four weeks of ready work is not ruled out, strictly under is", () => {
  // 92 days are 92/7 weeks: 49 items for 161 finished are 4 weeks in the last quarter.
  const at = sheet({ ready: [5, 5, 49], done: [161, 161, 161] });
  assert.deepEqual(state(at, "capacity"), AT_OR_ABOVE);
  assert.equal(weeks(at), 4);
  const under = sheet({ ready: [5, 5, 48], done: [161, 161, 161] });
  assert.deepEqual(state(under, "capacity"), RULED_OUT);
});

test("the same queue for a slower team is not ruled out", () => {
  assert.deepEqual(state(sheet({ ready: [7, 7, 7], done: [26, 26, 26] }), "capacity"), RULED_OUT);
  assert.deepEqual(state(sheet({ ready: [7, 7, 7], done: [13, 13, 13] }), "capacity"), AT_OR_ABOVE);
});

test("throughput absent or zero: capacity not measurable, no number of weeks", () => {
  for (const done of [[130, null, 130], [130, 0, 130]]) {
    const body = sheet({ ready: [3, 3, 3], done, masking: false });
    assert.deepEqual(state(body, "capacity"), ["not_measurable", "no_data"], JSON.stringify(done));
    assert.equal(explanation(body, "capacity").measure, undefined, JSON.stringify(done));
  }
});

test("masking: a masked throughput or ready count gives no number of weeks", () => {
  for (const k of [{ done: [130, "m", 130] }, { ready: [5, "m", 5] }] as Case[]) {
    const body = sheet(k);
    assert.deepEqual(state(body, "capacity"), ["not_measurable", "masked"], JSON.stringify(k));
    assert.equal(weeks(body), "masked", JSON.stringify(k));
  }
});

test("a quarter without a ready queue row is not a queue of zero: not settled, capacity the only reason", () => {
  const body = sheet({ ready: [1, null, 1], masking: false });
  assert.equal(body.verdict, "not_settled");
  assert.deepEqual(body.verdictReasons, [{ explanation: "capacity", state: "not_measurable", reason: "no_data" }]);
});

// Decision of the author (27/12, point 2): a threshold fixed for the first time after the creation of the sheet (the first reading, that day included)
// carries the mention of a threshold "modified after reading"; no former value exists, so it gives the date of the first value. No verdict changes.
const SHARE_CODES = ["dependencies_blocked_share_max", "unplanned_share_max"] as const;
const fixed = (setOn: string): Array<[string, number, string?]> => DECIDED.map(([code, value]) => [code, value, setOn]);
const shownThreshold = (body: Body, code: string) =>
  body.method.thresholds.find((t) => t.code === code) as
    | { modifiedAfterReading?: unknown; firstSetAfterReading?: unknown }
    | undefined;
const mentions = (body: Body, code: string) => {
  const t = shownThreshold(body, code);
  assert.ok(t !== undefined, code + " is not listed");
  return [t.firstSetAfterReading, t.modifiedAfterReading];
};
const FIRST_SET = (day: string) => [{ firstSetOn: day }, undefined];
const NO_MENTION = [undefined, undefined];

function backlog(thresholds: Array<[string, number, string?]>) {
  const rows = teamViews({});
  return corpsBacklog({
    scope: SCOPE, dataDate: DATE, premiereLecture: "2026-10-30", historique: history(thresholds), identifiantEquipe, empreinte: "f".repeat(64),
    vues: {
      backlog: view("v_team_backlog_age", [{ team: TEAM, kind: "backlog", quarter_start: DEBUTS[2], items: c(200), items_over_year: c(100), share_percent: c(50), age_mean_days: c(400), age_median_days: c(390) }], true),
      leadCycle: view("v_team_lead_time_throughput", [{ team: TEAM, period: "quarter", quarter_start: DEBUTS[2], throughput: c(130), items_ct: c(130) }], true),
      fileEnAttente: rows.ready,
      bloque: rows.blocked,
      nonPlanifieEquipe: rows.unplanned,
    },
  });
}

const KINDS: Array<[string, (t: Array<[string, number, string?]>) => Body]> = [
  ["lead_cycle_h1", (t) => sheet({ thresholds: t })],
  ["lead_cycle_h5", (t) => sheet({ thresholds: t, chart: "lead_cycle_h5" })],
  ["backlog_h2", (t) => backlog(t) as Body],
];

for (const [kind, make] of KINDS) {
  test("first set after the creation of the sheet carries the mention, verdict unchanged: " + kind, () => {
    const after = make(fixed("2026-11-05"));
    for (const code of SHARE_CODES) assert.deepEqual(mentions(after, code), FIRST_SET("2026-11-05"), code);
    const before = make(fixed("2026-10-29"));
    for (const code of SHARE_CODES) assert.deepEqual(mentions(before, code), NO_MENTION, code);
    assert.equal(after.verdict, before.verdict);
    assert.deepEqual(after.verdictReasons, before.verdictReasons);
    assert.deepEqual(after.explanations, before.explanations);
  });
}

test("first set on the day of the creation carries the mention, the day before does not", () => {
  for (const code of SHARE_CODES) {
    assert.deepEqual(mentions(sheet({ thresholds: fixed("2026-10-30") }), code), FIRST_SET("2026-10-30"), code);
    assert.deepEqual(mentions(sheet({ thresholds: fixed("2026-10-29") }), code), NO_MENTION, code);
  }
});

test("two values, both after the creation: the mention gives the date of the first, the latest value is in force", () => {
  const code = "dependencies_blocked_share_max";
  const body = sheet({ thresholds: [[code, 5, "2026-11-20"], [code, 10, "2026-11-05"]] });
  assert.deepEqual(mentions(body, code), FIRST_SET("2026-11-05"));
  assert.equal(body.method.thresholds.find((t) => t.code === code)?.value, 5);
});

test("a value before and a value after the creation keep the mention with the former value only", () => {
  const code = "dependencies_blocked_share_max";
  const body = sheet({ thresholds: [[code, 5, "2026-10-01"], [code, 10, "2026-11-05"]] });
  assert.deepEqual(mentions(body, code), [undefined, { formerValue: 5, formerDate: "2026-10-01" }]);
});

test("an absent threshold does not refuse the sheet and carries no mention, beside one first set after the creation (backlog_h2 included)", () => {
  for (const [kind, make] of KINDS) {
    const body = make([["unplanned_share_max", 25, "2026-11-05"]]);
    assert.equal(shownThreshold(body, "dependencies_blocked_share_max"), undefined, kind);
    assert.deepEqual(state(body, "dependencies"), ["not_ruled_out", "no_adopted_threshold"], kind);
    assert.deepEqual(mentions(body, "unplanned_share_max"), FIRST_SET("2026-11-05"), kind);
  }
});

test("the sheet schema accepts the mention of a first value, and a threshold without it", () => {
  const schema = SchemaReponseFiche.properties.method.properties.thresholds;
  const plain = { code: "unplanned_share_max", value: 25, fixedOn: "2026-11-05", fixedBy: "author_alone" };
  assert.equal(Value.Check(schema, [plain]), true);
  assert.equal(Value.Check(schema, [{ ...plain, firstSetAfterReading: { firstSetOn: "2026-11-05" } }]), true);
});
