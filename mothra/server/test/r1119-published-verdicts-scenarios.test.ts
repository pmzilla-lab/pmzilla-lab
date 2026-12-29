// masking-published-verdicts (R-1119): the scenarios of the change that had no test (design "Tests"). Written by the tester before the code.
// Invented team and figures; no database, no real data. Sheets are published through the routes with masking off, then read at 5; where a
// computation cannot give the stored case, the frozen body is written here and read through the one masking function.
import assert from "node:assert/strict";
import { test } from "node:test";

import { corpsAgeTravailEnCours, masquerCorps } from "@mothra/contract";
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
const COMMON: Array<[string, number]> = [
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["defects_team_coverage_min", 80], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];

interface Answer {
  id: string;
  verdict: string;
  verdictReasons: unknown[];
  h1Reasons: string[];
  verdictFindings?: string[];
  verdictHidden?: string;
  effect: { text: string };
  explanations: Array<{ name: string; state: string; reason?: string; measure?: { state: string } }>;
  backlog?: Record<string, unknown>;
  method: { insufficientSamples: string[] };
}

interface Figures {
  lead: LigneBase[];
  items?: number;
  overYear?: number;
  share?: number;
  ready: number;
  blocked: number;
  blockedTotal: number;
  unplanned?: number;
}

const leadRow = (quarter_start: string | null, done: number, old = 0): LigneBase => ({
  team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
  throughput: done, items_lt: done, items_ct: done, items_old: old, items_without_commitment: 0,
  lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
  lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
});
const threeQuarters = (done: number): LigneBase[] => [...QUARTERS.map((d) => leadRow(d, done)), leadRow(null, 3 * done)];

function views(f: Figures): AccesVues {
  const unplanned = f.unplanned ?? 6;
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: f.items ?? 200, age_mean_days: 420, age_median_days: 400, items_over_year: f.overYear ?? 120, share_percent: f.share ?? 60 })),
    v_team_lead_time_throughput: f.lead,
    v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
    v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
    v_team_ready_queue: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, ready: f.ready })),
    v_team_blocked_share: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, blocked_n: f.blockedTotal, blocked: f.blocked, share_percent: (100 * f.blocked) / f.blockedTotal })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done: 60, unplanned, share_percent: (100 * unplanned) / 60, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 20, share_percent: 20, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

// Publishes one sheet with masking off and reads it, then reads it with masking on at 5.
async function publishThenRead(chart: string, figures: Figures, extra: Array<[string, number]>, effect = "Effect."): Promise<{ before: Answer; read: Answer }> {
  const depot = new DepotMemoire();
  for (const [code, value] of [...COMMON, ...extra]) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const setting: { value: number | null } = { value: null };
  const lireSeuil = async () => setting.value;
  const acces = views(figures);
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
  const { id } = await call("POST", "/api/sheets", AUTHOR, { chart, scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: effect, lang: "en" }, cause: { text: "Cause.", lang: "en" } });
  await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent(effect));
  await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  const before = await call("GET", "/api/sheets/" + id);
  setting.value = 5;
  const read = await call("GET", "/api/sheets/" + id);
  await app.close();
  return { before, read };
}

const assertHidden = (read: Answer): void => {
  assert.equal(read.verdict, "masked");
  assert.equal(read.verdictHidden, "other_masking_setting");
  assert.deepEqual(read.verdictReasons, []);
  assert.deepEqual(read.h1Reasons, []);
  assert.deepEqual(read.verdictFindings ?? [], []);
  assert.deepEqual(read.method.insufficientSamples, []);
};

test("Total of 10 with no old item, then 3: both verdicts masked, the two answers differ by the identifier alone", async () => {
  const extra: Array<[string, number]> = [["capacity_ready_weeks_max", 4]];
  const run = (old: [number, number]) =>
    publishThenRead("lead_cycle_h1", { lead: [leadRow("2026-04-01", 5, old[0]), leadRow("2026-07-01", 5, old[1]), leadRow(null, 10, old[0] + old[1])], ready: 6, blocked: 6, blockedTotal: 35 }, extra);
  const none = await run([0, 0]);
  const three = await run([1, 2]);
  assert.notEqual(none.before.verdict, "insufficient_sample", "the case under test: a verdict is given with no old item");
  assert.equal(three.before.verdict, "insufficient_sample", "the case under test");
  assertHidden(none.read);
  assertHidden(three.read);
  assert.deepEqual({ ...none.read, id: "" }, { ...three.read, id: "" });
});

test("Backlog with no item over a year, then 3: both verdicts masked, the backlog figures identical", async () => {
  const extra: Array<[string, number]> = [["h2_size", 100], ["h2_size_lower", 20], ["h2_age", 40], ["h2_age_lower", 5], ["capacity_ready_weeks_max", 4]];
  const run = (overYear: number) =>
    publishThenRead("backlog_h2", { lead: threeQuarters(26), items: 40, overYear, share: (100 * overYear) / 40, ready: 6, blocked: 6, blockedTotal: 100 }, extra);
  const none = await run(0);
  const three = await run(3);
  assert.equal(none.before.verdict, "insufficient_sample", "the case under test");
  assert.equal(three.before.verdict, "not_settled", "the case under test");
  assertHidden(none.read);
  assertHidden(three.read);
  assert.deepEqual(none.read.backlog, three.read.backlog);
  const backlog = none.read.backlog as Record<string, unknown>;
  assert.deepEqual(backlog.items, { state: "value", value: 40 });
  for (const figure of ["itemsOverYear", "sharePercent", "ageMeanDays", "ageMedianDays"]) assert.deepEqual(backlog[figure], { state: "masked", threshold: 5 }, figure);
});

test("Refuted, then insufficient sample, one explanation resting on 3 items: both verdicts masked", async () => {
  const extra: Array<[string, number]> = [["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["capacity_ready_weeks_max", 4]];
  const figures = { lead: threeQuarters(26), ready: 6, blocked: 3, blockedTotal: 100 };
  const refuted = await publishThenRead("backlog_h2", { ...figures, items: 40, overYear: 12, share: 30 }, extra);
  const short = await publishThenRead("backlog_h2", { ...figures, items: 200, overYear: 0, share: 0 }, extra);
  assert.equal(refuted.before.verdict, "refuted", "the case under test");
  assert.equal(short.before.verdict, "insufficient_sample", "the case under test");
  assertHidden(refuted.read);
  assertHidden(short.read);
});

test("Finding of the verdict hidden: a sheet not settled with confirmation_barred reads masked, without the finding", async () => {
  const { before, read } = await publishThenRead("lead_cycle_h1", { lead: threeQuarters(30), ready: 4, blocked: 4, blockedTotal: 30 }, [["capacity_ready_weeks_max", 4]]);
  assert.equal(before.verdict, "not_settled", "the case under test");
  assert.deepEqual(before.verdictFindings, ["confirmation_barred"], "the case under test");
  assert.equal(read.explanations.find((e) => e.name === "dependencies")?.reason, "masked", "the case under test: one of the three measures is hidden");
  assertHidden(read);
  assert.ok(!JSON.stringify(read).includes("confirmation_barred"));
});

test("Written texts kept: the verdict is masked, the effect still reads as written", async () => {
  const extra: Array<[string, number]> = [["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["capacity_ready_weeks_max", 4]];
  const { before, read } = await publishThenRead("backlog_h2", { lead: threeQuarters(26), ready: 6, blocked: 3, blockedTotal: 100 }, extra, "Confirmed, on 3 items");
  assert.equal(before.verdict, "confirmed", "the case under test");
  assertHidden(read);
  assert.equal(read.effect.text, "Confirmed, on 3 items");
});

test("No number hidden: the verdict, reasons, findings stay those of the stored version, without verdictHidden", async () => {
  const extra: Array<[string, number]> = [["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["capacity_ready_weeks_max", 8]];
  const { before, read } = await publishThenRead("backlog_h2", { lead: threeQuarters(30), ready: 12, blocked: 12, blockedTotal: 200, unplanned: 12 }, extra);
  assert.equal(before.verdict, "confirmed", "the case under test");
  assert.ok(!JSON.stringify(read).includes('"masked"'), "the case under test: no number is masked at 5");
  assert.equal(read.verdict, "confirmed");
  assert.deepEqual(read.verdictReasons, before.verdictReasons);
  assert.deepEqual(read.verdictFindings, before.verdictFindings);
  assert.ok(!("verdictHidden" in read));
});

const value = (n: number) => ({ state: "value" as const, value: n });

test("Coverage alone hidden: coverage 4, explanations on 12 or more: coverage and verdict masked, no position, no finding", () => {
  const explanation = (name: string) => ({ name, state: "ruled_out", measure: { state: "value", value: 6, items: 200, part: 12 } });
  const stored = {
    verdict: "confirmed", verdictReasons: [], h1Reasons: [], h5Reasons: [], verdictFindings: ["h1_above_upper"],
    throughputPositions: [{ quarter: "2026-Q3", position: "above" }],
    explanations: ["unplanned_work", "capacity", "dependencies"].map(explanation),
    method: { hypothesis: "h5", fingerprint: "f".repeat(64), coverage: value(4), insufficientSamples: [], thresholds: [] },
  };
  const read = masquerCorps(stored as unknown as Parameters<typeof masquerCorps>[0], 5) as unknown as Answer & { throughputPositions: unknown[]; method: { coverage: { state: string } } };
  assert.equal(read.method.coverage.state, "masked");
  assert.equal(read.verdict, "masked");
  assert.equal(read.verdictHidden, "other_masking_setting");
  assert.deepEqual(read.verdictFindings, []);
  assert.deepEqual(read.throughputPositions, []);
  assert.ok(!JSON.stringify(read).includes('"confirmed"'));
  assert.ok(!JSON.stringify(read).includes("h1_above_upper"));
});

test("Starts unknown in the work in progress: 12 in progress and 4 unknown, insufficient data frozen, reads masked without its reason", () => {
  const thresholds: Record<string, number> = {
    wip_inflow_ratio_min: 1.2, wip_inflow_ratio_balance_max: 1.1, wip_age_rise_min: 20, wip_age_month_ends_min: 6,
    wip_age_trend_rank_min: 0.5, sample_p85_min_items: 20, wip_start_coverage_min: 80,
  };
  const answer = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow_app"] });
  const cells = (row: Record<string, number | string>) => Object.fromEntries(Object.entries(row).map(([k, x]) => [k, typeof x === "number" ? value(x) : x]));
  const months = ["2026-04-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-08-31", "2026-09-30"];
  const stored = corpsAgeTravailEnCours({
    chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: "2026-12-12",
    historique: Object.entries(thresholds).map(([code, v]) => ({ code, value: v, setOn: "2026-12-10" })),
    vue: answer("v_wip_flow_weekly", [cells({ week: "2026-W41", started_n: 15, finished_n: 9, abandoned_n: 6 }), cells({ week: "pooled_year", started_n: 125, finished_n: 100, abandoned_n: 30 })]),
    vueMensuelle: answer("v_wip_age_monthly", months.map((month_end) => cells({ month_end, wip_n: 12, atypical_n: 6, dormant_n: 6, start_unknown_n: 4, defects_wip_n: 6, median_age_days: 40, p85_age_days: 90, median_age_without_atypical_days: 33 }))),
    vueReference: answer("v_wip_cycle_time_reference", [cells({ period: "pooled_year", p85_cycle_days: 21 })]),
    empreinte: "e".repeat(64),
  } as unknown as Parameters<typeof corpsAgeTravailEnCours>[0]);
  assert.equal(stored.verdict, "insufficient_data", "the case under test");
  assert.deepEqual(stored.reasons, ["start_coverage_too_low"], "the case under test");
  const read = masquerCorps(stored as unknown as Parameters<typeof masquerCorps>[0], 5) as unknown as Answer & { reasons: string[]; explanationReasons: unknown[]; balance: unknown; trend: unknown };
  assert.equal(read.verdict, "masked");
  assert.equal(read.verdictHidden, "other_masking_setting");
  assert.deepEqual(read.reasons, []);
  assert.deepEqual(read.explanationReasons, []);
  assert.equal(read.balance, null);
  assert.equal(read.trend, null);
  const sent = JSON.stringify(read);
  assert.ok(!sent.includes("start_coverage_too_low") && !sent.includes('"insufficient_data"'));
});
