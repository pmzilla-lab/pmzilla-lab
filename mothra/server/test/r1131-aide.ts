// Invented team and figures, no database, no real data. Sheets go through the routes, masking set as each case says.
import assert from "node:assert/strict";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { creerCalculTableau } from "../src/fiches/tableau.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const STARTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };
const THRESHOLDS: Array<[string, number]> = [
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["defects_team_coverage_min", 80], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25], ["capacity_ready_weeks_max", 4],
  ["h2_size", 100], ["h2_size_lower", 20], ["h2_age", 40], ["h2_age_lower", 5],
];

export interface Figures {
  // One pair per quarter: finished items, items with a cycle time.
  quarters?: Array<[number, number]>;
  // One pair per quarter: blocked items, total of the blocked share.
  blocked?: Array<[number, number]>;
  // Unplanned items and total of the product, the same on each quarter.
  product?: [number, number];
  backlog?: { items: number; overYear: number };
  // A quarter the view gives no row for, and columns written over the row of a quarter (0, 1, 2) or of the pooled year.
  absent?: number;
  patch?: (row: number | "year") => Record<string, number | null>;
}

export const thrice = <T>(x: T): T[] => [x, x, x];

function views(f: Figures): AccesVues {
  const quarters = f.quarters ?? thrice<[number, number]>([30, 30]);
  const blocked = f.blocked ?? thrice<[number, number]>([6, 35]);
  const [unplanned, unplannedTotal] = f.product ?? [10, 80];
  const backlog = f.backlog ?? { items: 40, overYear: 12 };
  const sum = (i: 0 | 1) => quarters.reduce((total, q, n) => total + (n === f.absent ? 0 : q[i]), 0);
  const lead = (quarter_start: string | null, done: number, cycle: number): LigneBase => ({
    team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: done, items_lt: done, items_ct: cycle, items_old: 0, items_without_commitment: done - cycle,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: STARTS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: backlog.items, age_mean_days: 420, age_median_days: 400, items_over_year: backlog.overYear, share_percent: (100 * backlog.overYear) / backlog.items })),
    v_team_lead_time_throughput: [
      ...STARTS.flatMap((d, i) => (i === f.absent ? [] : [{ ...lead(d, ...quarters[i]!), ...f.patch?.(i) }])),
      { ...lead(null, sum(0), sum(1)), ...f.patch?.("year") },
    ],
    v_task_without_team_share: STARTS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
    v_unplanned_share: STARTS.map((d) => ({ quarter_start: d, unplanned, unplanned_n: unplannedTotal, share_percent: (100 * unplanned) / unplannedTotal })),
    v_team_ready_queue: STARTS.map((quarter_start) => ({ team: "team-a", quarter_start, ready: 6 })),
    v_team_blocked_share: STARTS.map((quarter_start, i) => ({ team: "team-a", quarter_start, blocked: blocked[i]![0], blocked_n: blocked[i]![1], share_percent: (100 * blocked[i]![0]) / blocked[i]![1] })),
    v_team_unplanned_share: STARTS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done: 60, unplanned: 6, share_percent: 10, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 20, share_percent: 20, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

export interface Answer {
  id: string;
  verdict: string;
  verdictHidden?: string;
  explanations: Array<{ name: string; state: string; reason?: string; measure?: unknown }>;
  unplannedProductShare?: unknown;
  chart: { quarters: Array<{ lead: { items?: number }; cycle: { items?: number } }>; pooledYear: { cycle: { items?: number } } };
  backlog: Record<string, unknown>;
  method: { fingerprint: string; coverage?: unknown };
}

export interface Dashboard {
  teams: Array<{ points: Array<{ quarter: string; state?: string; lead?: unknown; cycle?: unknown }> }>;
}

export async function mount(figures: Figures) {
  const depot = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const setting: { value: number | null } = { value: null };
  const lireSeuil = async () => setting.value;
  const acces = views(figures);
  const body = creerCalculCorps({ acces, contrat, lireSeuil, depot, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces, lireSeuil, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
    // Without this option the server does not register the dashboard route.
    tableaux: { ...creerCalculTableau({ acces, contrat, lireSeuil, depot, identifiantEquipe, aujourdhui: () => "2026-11-12" }), mode: { jeu: "synthetic" } },
  });
  const call = async (method: "GET" | "POST", url: string, headers?: Record<string, string>, payload?: object) => {
    const r = await app.inject({ method, url, ...(headers === undefined ? {} : { headers }), ...(payload === undefined ? {} : { payload }) });
    assert.ok(r.statusCode === 200 || r.statusCode === 201, url + " " + r.body);
    return r.json() as Answer;
  };
  const create = async (chart: string) =>
    (await call("POST", "/api/sheets", AUTHOR, { chart, scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } })).id;
  const publish = async (id: string) => {
    await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
    await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  };
  return {
    depot,
    setting,
    create,
    publish,
    read: (id: string) => call("GET", "/api/sheets/" + id),
    dashboard: async () => (await call("GET", "/api/dashboards/lead_cycle")) as unknown as Dashboard,
    correct: async (id: string) => (await call("POST", "/api/sheets/" + id + "/corrections", AUTHOR)).id,
    close: () => app.close(),
  };
}

export const blockedShare = (answer: Answer): unknown => answer.explanations.find((e) => e.name === "dependencies")?.measure;
