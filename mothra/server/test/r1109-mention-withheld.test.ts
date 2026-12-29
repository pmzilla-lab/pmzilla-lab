// R-1109, group 6 (design D7, author 27/12): no threshold mention is sent beside something masked, and a sheet published before the
// rule gets the mention of a first value at reading. Written by the tester before the code. Through the routes, over the storage double and
// view doubles: invented team and figures, no database, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { AUTHOR, DATE, REVIEWER, SCOPE, sheetViews } from "./small-numbers-aide.ts";
import { readContent } from "./review-read.ts";

const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const ENDS = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"];
const FIRST_READ = "2026-10-30"; // the creation day of the storage double
const BEFORE = "2026-10-27";
const AFTER = "2026-11-05";
const LATER = "2026-11-20";
const CODES: Array<[string, number]> = [
  ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["defects_team_coverage_min", 80],
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["wip_start_coverage_min", 80], ["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1],
  ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6],
  ["capacity_ready_weeks_max", 1], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];

type Entry = [string, number, string]; // code, value, day

// The common history, every value before the first reading, except the codes given, replaced by their own entries.
function history(replaced: Entry[] = []): Entry[] {
  const own = new Set(replaced.map(([code]) => code));
  return [...CODES.filter(([code]) => !own.has(code)).map(([code, value]): Entry => [code, value, BEFORE]), ...replaced];
}
const allAfter = (): Entry[] => CODES.map(([code, value]): Entry => [code, value, AFTER]);

type Rows = Record<string, LigneBase[]>;

// The waiting sheet: lead time against cycle time, with the views of the three explanations over three quarters.
// `apart`: per quarter, the items with no commitment date and the old items. With 0, masking at 5 hides the old items and the lead time count (0 apart).
function leadRows(counts: [number, number, number], pooled: number, median = 40, apart = 0): LigneBase[] {
  const row = (start: string | null, n: number, out = start === null ? 3 * apart : apart): LigneBase => ({
    team: "team-a", period: start === null ? "pooled_year" : "quarter", quarter_start: start, throughput: n, items_lt: n, items_ct: n - out, items_old: out,
    items_without_commitment: out, lead_median_days: median, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: median, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  return [...QUARTERS.map((d, i) => row(d, counts[i]!)), row(null, pooled)];
}

function waitingRows(done: number, unplanned: number, ready: number, blocked: number, apart = 0): Rows {
  return {
    v_team_lead_time_throughput: leadRows([done, done, done], 3 * done, 40, apart),
    v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 60, tasks_without_team: 12, share_percent: 20 })),
    v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
    v_team_ready_queue: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, ready })),
    v_team_blocked_share: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, blocked_n: done, blocked, share_percent: (100 * blocked) / done })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done, unplanned, share_percent: (100 * unplanned) / done, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 10, share_percent: 10, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
}

function ageRows(finished: [number, number]): Rows {
  const week = (name: string, started_n: number, finished_n: number, abandoned_n: number) => ({ week: name, started_n, finished_n, abandoned_n });
  return {
    v_wip_flow_weekly: [week("2026-W38", 20, finished[0], 6), week("2026-W39", 20, finished[1], 6), week("pooled_year", 40, finished[0] + finished[1], 12)],
    v_wip_age_monthly: ENDS.map((month_end) => ({ month_end, wip_n: 40, atypical_n: 6, dormant_n: 6, start_unknown_n: 6, defects_wip_n: 6, median_age_days: 30, p85_age_days: 50, median_age_without_atypical_days: 28 })),
    v_wip_cycle_time_reference: [{ period: "pooled_year", p85_cycle_days: 40 }],
  };
}

// A month with `few` finished items hides its median under masking, and so its pair.
function cycleRows(few: number[]): Rows {
  return {
    v_wip_age_monthly: ENDS.map((month_end, i) => ({ month_end, wip_n: 40 + i, atypical_n: 6, dormant_n: 6, start_unknown_n: 6, defects_wip_n: 6, median_age_days: 30, p85_age_days: 50, median_age_without_atypical_days: 28 })),
    v_wip_cycle_time_monthly: ENDS.map((month_end, i) => ({ month_end, finished_n: few.includes(i) ? 3 : 25, median_cycle_days: 20 + i, p85_cycle_days: 40 })),
  };
}

interface Threshold {
  code: string;
  value: number;
  fixedOn: string;
  modifiedAfterReading?: { formerValue: number; formerDate: string };
  firstSetAfterReading?: { firstSetOn: string };
}
interface Answer {
  verdict: string;
  method?: { thresholds: Threshold[]; fingerprint: string; thresholdFixedAfterReading?: boolean };
  thresholds?: Threshold[];
  criterion?: { rules: unknown; setOn: string | null; setAfterReading: boolean };
  explanations?: Array<{ name?: string; state: string; reason?: string }>;
}

const thresholdsOf = (a: Answer): Threshold[] => a.method?.thresholds ?? a.thresholds ?? [];
const thresholdOf = (a: Answer, code: string): Threshold => thresholdsOf(a).find((t) => t.code === code)!;
const mentioned = (a: Answer) => thresholdsOf(a).filter((t) => t.modifiedAfterReading !== undefined || t.firstSetAfterReading !== undefined).map((t) => t.code);

async function mount(rows: Rows, entries: Entry[]) {
  const store = new DepotMemoire();
  for (const [code, value, setOn] of entries) await store.ajouterSeuil({ code, value, setOn, setBy: "author-1", setByRole: "author" });
  const setting: { value: number | null } = { value: null };
  const lireSeuil = async () => setting.value;
  const acces: AccesVues = { lireVue: async (view: Vue) => rows[view.name] ?? [] };
  const body = creerCalculCorps({ acces, contrat, lireSeuil, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces, lireSeuil, journal: false,
    fiches: { depot: store, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, verifierLecture: body.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const call = async (method: "GET" | "POST", url: string, user?: string, payload?: object) => {
    const r = await app.inject({ method, url, ...(user === undefined ? {} : { headers: { "x-mothra-user": user } }), ...(payload === undefined ? {} : { payload }) });
    assert.equal(r.statusCode, 200, url + " " + r.body);
    return r.json() as Answer;
  };
  const create = async (chart: string): Promise<string> => {
    const scope = chart.startsWith("wip_") ? "product" : SCOPE;
    const made = await call("POST", "/api/sheets", AUTHOR, { chart, scope, dataDate: DATE, managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
    return (made as unknown as { id: string }).id;
  };
  const publish = async (id: string) => {
    await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
    await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  };
  const read = (id: string) => call("GET", "/api/sheets/" + id, AUTHOR);
  return { app, store, setting, create, publish, read };
}

// ---- Masked verdict --------------------------------------------------------------------------------------------------------------------
const MASKED_DRAFTS: Array<[string, () => Rows]> = [
  ["wip_age", () => ageRows([3, 40])],
  ["wip_cycle_time", () => cycleRows([1, 2, 3])],
  ["lead_cycle_h1", () => ({ ...Object.fromEntries(sheetViews().rows), v_team_lead_time_throughput: leadRows([12, 9, 3], 24, 25) })],
];

for (const [chart, rows] of MASKED_DRAFTS) {
  test("a " + chart + " draft with the verdict masked holds no mention, that of the criterion included", async () => {
    const s = await mount(rows(), allAfter());
    const id = await s.create(chart);
    const off = await s.read(id);
    assert.notEqual(off.verdict, "masked", "control, masking off");
    assert.ok(mentioned(off).length > 0, "control, masking off: the mentions are there");

    s.setting.value = 5;
    const on = await s.read(id);
    assert.equal(on.verdict, "masked", "the case under test");
    assert.ok(thresholdsOf(on).length > 0, "the thresholds are still listed");
    assert.deepEqual(mentioned(on), []);
    assert.ok(on.criterion === undefined || on.criterion.setAfterReading === false, "the mark of the criterion is sent");
    // Only a sheet with a statement above its thresholds says that one was fixed after the reading.
    assert.equal(on.method?.thresholdFixedAfterReading, chart === "lead_cycle_h1" ? true : undefined);
    if (chart !== "lead_cycle_h1") assert.ok(!JSON.stringify(on).includes("thresholdFixedAfterReading"));
    await s.app.close();
  });
}

test("the criterion replaced after the reading, beside a masked verdict: no mark, the rules, their values and the date unchanged", async () => {
  const rows = { ...Object.fromEntries(sheetViews().rows), v_team_lead_time_throughput: leadRows([12, 9, 3], 24, 25) };
  const s = await mount(rows, history([["h1_upper", 4, "2026-10-20"], ["h1_upper", 3, AFTER]]));
  const id = await s.create("lead_cycle_h1");
  const off = await s.read(id);
  assert.equal(off.criterion?.setAfterReading, true, "control, masking off");
  s.setting.value = 5;
  const on = await s.read(id);
  assert.equal(on.verdict, "masked");
  assert.equal(on.criterion?.setAfterReading, false);
  assert.deepEqual(on.criterion?.rules, off.criterion?.rules);
  assert.equal(on.criterion?.setOn, off.criterion?.setOn);
  assert.deepEqual(mentioned(on), []);
  await s.app.close();
});

// ---- Published sheet with a masked measure, and the same read again with masking off ----------------------------------------------------
const FORMER: Entry[] = [["unplanned_share_max", 35, "2026-10-20"], ["unplanned_share_max", 25, AFTER]];

async function publishedWaiting(unplanned: number) {
  const s = await mount(waitingRows(12, unplanned, 4, 3), history(FORMER));
  const id = await s.create("lead_cycle_h1");
  await s.publish(id);
  return { ...s, id };
}

test("published with masking off, read at 5: no mention, neither the former value nor its date; then given back with masking off", async () => {
  const s = await publishedWaiting(3);
  const before = await s.read(s.id);
  assert.deepEqual(thresholdOf(before, "unplanned_share_max").modifiedAfterReading, { formerValue: 35, formerDate: "2026-10-20" }, "control");
  const stored = JSON.stringify(s.store.fiches.get(s.id)!.published);

  s.setting.value = 5;
  const on = await s.read(s.id);
  assert.ok(on.explanations!.some((e) => e.reason === "masked"), "the case under test: a measure is masked");
  assert.deepEqual(mentioned(on), []);
  assert.doesNotMatch(JSON.stringify(on), /2026-10-20|:35[,}\]]/);
  assert.equal(on.method?.thresholdFixedAfterReading, true);
  assert.equal(on.criterion?.setAfterReading ?? false, false);
  const inForce = thresholdOf(on, "unplanned_share_max");
  assert.deepEqual([inForce.value, inForce.fixedOn], [25, AFTER], "the threshold in force is unchanged");

  s.setting.value = null;
  const off = await s.read(s.id);
  assert.deepEqual(thresholdOf(off, "unplanned_share_max").modifiedAfterReading, { formerValue: 35, formerDate: "2026-10-20" });
  assert.equal(off.method?.fingerprint, before.method?.fingerprint);
  assert.equal(JSON.stringify(s.store.fiches.get(s.id)!.published), stored, "the stored version and its fingerprint are unchanged");
  await s.app.close();
});

test("two published sheets on either side of the former value, read at 5: the same thresholds, statement and criterion, with no mention", async () => {
  const reads: Answer[] = [];
  for (const unplanned of [3, 4]) {
    const s = await publishedWaiting(unplanned);
    s.setting.value = 5;
    reads.push(await s.read(s.id));
    await s.app.close();
  }
  const [a, b] = reads as [Answer, Answer];
  assert.deepEqual(thresholdsOf(a), thresholdsOf(b));
  assert.deepEqual(a.criterion, b.criterion);
  assert.deepEqual([a.method?.thresholdFixedAfterReading, b.method?.thresholdFixedAfterReading], [true, true]);
  assert.deepEqual([mentioned(a), mentioned(b)], [[], []]);
});

test("masking on with nothing masked: the mention of a first value is shown with its date, as with masking off", async () => {
  const s = await mount(waitingRows(60, 12, 12, 9, 6), history([["unplanned_share_max", 25, AFTER]]));
  const id = await s.create("lead_cycle_h1");
  const off = await s.read(id);
  s.setting.value = 5;
  const on = await s.read(id);
  assert.doesNotMatch(JSON.stringify(on), /"masked"|_masked|masked_totals/, "control: nothing is masked");
  assert.deepEqual(thresholdOf(on, "unplanned_share_max").firstSetAfterReading, { firstSetOn: AFTER });
  assert.deepEqual(thresholdOf(off, "unplanned_share_max").firstSetAfterReading, { firstSetOn: AFTER });
  await s.app.close();
});

// ---- Sheets published before this rule ----------------------------------------------------------------------------------------------------
const LEGACY_ROWS = (): Rows => ({
  ...waitingRows(30, 6, 12, 6),
  ...ageRows([30, 30]),
  ...cycleRows([]),
  v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: 200, age_mean_days: 420, age_median_days: 400, items_over_year: 120, share_percent: 60 })),
});
const KINDS: Array<[string, string, number]> = [
  ["lead_cycle_h1", "h1_upper", 3],
  ["lead_cycle_h5", "h5_floor", 0.8],
  ["backlog_h2", "h2_size", 100],
  ["wip_age", "wip_inflow_ratio_min", 1.2],
  ["wip_cycle_time", "wip_cycle_rank_min", 0.5],
];

for (const [chart, code, value] of KINDS) {
  test("a " + chart + " sheet published before this rule gets the mention of its first value at reading, nothing else changing", async () => {
    const s = await mount(LEGACY_ROWS(), history([[code, value, AFTER], [code, value, LATER]]));
    const id = await s.create(chart);
    await s.publish(id);
    // The stored version as the code before the rule wrote it: the value in force with its date, and no mention.
    const content = s.store.fiches.get(id)!.published!.content as unknown as Answer;
    delete thresholdOf(content, code).firstSetAfterReading;
    assert.equal(thresholdOf(content, code).fixedOn, LATER, "the case under test");
    const stored = JSON.stringify(s.store.fiches.get(id)!.published);

    const read = await s.read(id);
    assert.deepEqual(thresholdOf(read, code).firstSetAfterReading, { firstSetOn: AFTER });
    assert.equal(thresholdOf(read, code).modifiedAfterReading, undefined);
    assert.deepEqual([thresholdOf(read, code).value, thresholdOf(read, code).fixedOn], [value, LATER]);
    assert.deepEqual(mentioned(read), [code]);
    assert.equal(read.verdict, content.verdict);
    assert.equal((read as unknown as { publishedOn: string }).publishedOn, "2026-11-09");
    assert.equal(read.method?.fingerprint, content.method?.fingerprint);
    assert.equal((read as unknown as { fingerprint?: string }).fingerprint, (content as unknown as { fingerprint?: string }).fingerprint);
    assert.equal(JSON.stringify(s.store.fiches.get(id)!.published), stored, "the stored version does not change");
    await s.app.close();
  });
}

test("a published sheet whose threshold came before the reading: another value recorded later changes nothing, no mention (green before the code)", async () => {
  const s = await mount(LEGACY_ROWS(), history([["h1_upper", 3, "2026-10-29"]]));
  const id = await s.create("lead_cycle_h1");
  await s.publish(id);
  await s.store.ajouterSeuil({ code: "h1_upper", value: 4, setOn: "2026-12-10", setBy: "author-1", setByRole: "author" });
  assert.ok(FIRST_READ > "2026-10-29");
  const read = await s.read(id);
  assert.deepEqual([thresholdOf(read, "h1_upper").value, thresholdOf(read, "h1_upper").fixedOn], [3, "2026-10-29"]);
  assert.deepEqual(mentioned(read), []);
  await s.app.close();
});
