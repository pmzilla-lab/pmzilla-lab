// Slice 1 of mothra-conviction-wip-age, task 10.2, scenario "Default edited" (row B of "Tests"): a threshold recorded at another value than the default is the one read,
// with its date, from the history of the throwaway database. Skipped, never failed, without DBTEST_PORT; written for the dbtest, never run by a session. Not seen red.
// The views are a double (the history is what is under test). Invented figures. Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { creerServiceAgeTravail } from "../../src/fiches/age-travail.ts";
import { contrat, sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (saut === false) base = await creerBaseJetable(lireEnvironnement());
});

after(async () => {
  await base?.supprimer();
});

test("scenario Default edited: wip_inflow_ratio_min recorded at 1.3 instead of 1.2: the verdict reads the recorded value and its date", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const stockage = creerAccesStockage(base.configuration());
  try {
    const SEPT: Array<[string, number]> = [
      ["wip_inflow_ratio_min", 1.3], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
      ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80],
    ];
    for (const [code, value] of SEPT) await stockage.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
    // 125 started for 100 finished: 1.25 is "more started" at the default 1.2 and the neutral zone at 1.3.
    const acces = {
      async lireVue(vue: { name: string }) {
        return vue.name === "v_wip_flow_weekly" ? [{ week: "pooled_year", started_n: 125, finished_n: 100, abandoned_n: 30, defects_started_n: 9, defects_finished_n: 9, defects_abandoned_n: 9 }] : [];
      },
    };
    const service = creerServiceAgeTravail({ acces, contrat, lireSeuil: async () => null, depot: stockage, identifiantEquipe: (x: string) => x, mode: { jeu: "synthetic" } } as never);
    const corps = (await service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: "2026-11-05" })) as unknown as {
      balance: string | null;
      thresholds: Array<{ code: string; value: number; fixedOn: string }>;
    };
    const seuil = corps.thresholds.find((s) => s.code === "wip_inflow_ratio_min");
    assert.deepEqual([seuil?.value, seuil?.fixedOn], [1.3, "2026-10-27"]);
    assert.equal(corps.balance, null, "1.25 is in the neutral zone of the recorded value");
  } finally {
    await stockage.fermer();
  }
});
