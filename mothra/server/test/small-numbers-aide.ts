// Fixtures of the tests of the "Small numbers" setting (masking-optional D6, tasks 7.1 and 7.2), written first by the tester agent. The server is mounted
// through `preparer` with doubles: invented identifiers and figures, no database, no real data.
// Assumptions not settled by the design (to confirm, a single place to correct, never weaken a test): the storage offers
// `readSmallNumbers(): Promise<{ enabled, threshold } | null>` (null: no row) and `writeSmallNumbers({ enabled, threshold }): Promise<void>`,
// and fails with BaseIndisponible.
import type { Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { preparer } from "../src/demarrage.ts";
import { BaseIndisponible } from "../src/db/acces.ts";
import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { CHEMIN_CONTRAT, envMinimal } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { DepotBigRoomReach, DepotReachMemoire } from "./reach-aide.ts";

export interface Setting { enabled: boolean; threshold: number }

export const ADMIN = "admin-a";
export const AUTHOR = "agile-lead-1";
export const REVIEWER = "agile-lead-2";
export const ROUTE = "/api/settings/small-numbers";
export const DATE = "2026-10-05";
export const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];

export class Storage extends DepotMemoire {
  setting: Setting | null = null;
  reads = 0;
  writes: Setting[] = [];
  readFails = false;
  writeFails = false;
  reach = new DepotReachMemoire();
  bigRoom = new DepotBigRoomReach();

  constructor(setting: Setting | null = null) {
    super();
    this.setting = setting;
    this.utilisateurs.add(ADMIN);
    this.roles.set(ADMIN, ["admin"]);
  }

  async readSmallNumbers(): Promise<Setting | null> {
    this.reads += 1;
    if (this.readFails) throw new BaseIndisponible();
    return this.setting === null ? null : { ...this.setting };
  }
  async writeSmallNumbers(setting: Setting): Promise<void> {
    if (this.writeFails) throw new BaseIndisponible();
    this.writes.push({ ...setting });
    this.setting = { ...setting };
  }
  async fermer(): Promise<void> {}
  // The release calendar and the reach, so that the reach routes are registered too.
  lireReleases = () => this.bigRoom.lireReleases();
  lireRelease = (id: string) => this.bigRoom.lireRelease(id);
  lireOrganisation = () => this.bigRoom.lireOrganisation();
  creerRelease = async (): Promise<never> => { throw new Error("not in this test"); };
  modifierRelease = async (): Promise<never> => { throw new Error("not in this test"); };
  lireEvenement = async (): Promise<never> => { throw new Error("not in this test"); };
  lireEvenements = async (): Promise<never> => { throw new Error("not in this test"); };
  ecrireDateEvenement = async (): Promise<never> => { throw new Error("not in this test"); };
  insererDeclaration = (release: string, counts: { solution: number; need: number; outcome: number }) => this.reach.insererDeclaration(release, counts);
  lireDernieresDeclarations = (releases: string[]) => this.reach.lireDernieresDeclarations(releases);
}

export class Views implements AccesVues {
  rows = new Map<string, LigneBase[]>();
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    return this.rows.get(vue.name) ?? [];
  }
}

export function statusViews(...counts: number[]): Views {
  const views = new Views();
  views.rows.set("v_team_status", counts.map((tickets, i) => ({ team: "team-" + i, type: "Story", status_category: "Done", status: "Closed", tickets })));
  return views;
}

// The five views of a lead time sheet: the judged quarter has 6 items with a cycle time and a distinctive median of 12.5 days.
export function sheetViews(): Views {
  const views = new Views();
  const row = (start: string | null): LigneBase => {
    const small = start === QUARTERS[2];
    const cycle = small ? 12.5 : 10;
    return {
      team: "team-a", period: start === null ? "pooled_year" : "quarter", quarter_start: start, throughput: 30, items_lt: 30, items_ct: small ? 6 : 30,
      items_old: 0, items_without_commitment: 0, lead_median_days: 15, lead_p85_days: 30, cycle_median_days: cycle, cycle_p85_days: 20,
      lead_median_days_excl_old: 15, lead_p85_days_excl_old: 30, cycle_median_days_excl_old: cycle, cycle_p85_days_excl_old: 20,
    };
  };
  views.rows.set("v_team_lead_time_throughput", [...QUARTERS.map(row), row(null)]);
  views.rows.set("v_task_without_team_share", QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })));
  views.rows.set("v_unplanned_share", QUARTERS.map((d) => ({ quarter_start: d, unplanned: 16, unplanned_n: 80, share_percent: 20 })));
  views.rows.set("v_team_ready_queue", [{ team: "team-a", quarter_start: QUARTERS[2], ready: 12 }]);
  views.rows.set("v_team_blocked_share", [{ team: "team-a", quarter_start: QUARTERS[2], blocked_n: 30, blocked: 9, share_percent: 30 }]);
  return views;
}

// The thresholds of the sheets; the sample sizes are at their floor of 5, so that a median on 6 items is shown with masking off.
export async function storageWithThresholds(setting: Setting | null = null): Promise<Storage> {
  const storage = new Storage(setting);
  const values: Array<[string, number]> = [
    ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
    ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 5], ["sample_p85_min_items", 5],
  ];
  for (const [code, value] of values) await storage.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  return storage;
}

export function mount(storage: Storage, views: Views = statusViews()) {
  const { app, routes, equipes } = preparer(envMinimal({ MOTHRA_ADMIN_USER: ADMIN }), {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => views,
    creerStockage: () => storage as never,
    journal: false,
    avertir: () => {},
    aujourdhui: () => "2026-11-12",
  });
  // The teams seen in the import, read by the real start and not by `preparer`: without them no release is readable.
  equipes.set("team-a", "team-a");
  equipes.set("team-b", "team-b");
  return { app, routes };
}

export async function call(app: ReturnType<typeof mount>["app"], method: "GET" | "PUT" | "POST", url: string, user?: string, payload?: unknown) {
  const r = await app.inject({ method, url, ...(user === undefined ? {} : { headers: { "x-mothra-user": user } }), ...(payload === undefined ? {} : { payload: payload as object }) });
  return { status: r.statusCode, body: r.json() as any, raw: r.body };
}
