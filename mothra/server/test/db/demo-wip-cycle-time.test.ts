// Scenario "Demo walk of the WIP-cycle-time conviction" (mothra-conviction-wip-cycle-time, task 6.2; review of R-828, P1): the verdict of the demo, computed on the
// demo profile alone, on the throwaway database. The end-to-end run loads the witness dataset together with the demo one, where the verdict differs, so the verdict
// is read here and the end-to-end step reads the page. Skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesPostgres } from "../../src/db/base.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { creerCalculCorps } from "../../src/fiches/corps.ts";
import { contrat, sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (saut === false) base = await creerBaseJetable(lireEnvironnement(), undefined, { demo: true });
});

after(async () => {
  await base?.supprimer();
});

// The default thresholds of design D5, recorded in the empty history of the throwaway database.
const THRESHOLDS = [
  ["wip_cycle_rank_min", 0.5],
  ["wip_cycle_rank_null_max", 0.1],
  ["wip_level_spread_min", 20],
  ["wip_cycle_pairs_min", 6],
  ["wip_start_coverage_min", 80],
] as const;

interface Body {
  verdict: string;
  reasons: string[];
  masked_pairs_left_out: number;
  months: unknown[];
  explanations: Array<{ state: string }>;
  limits: string[];
}

test("on the demo profile alone, the wip_cycle_time sheet of the product is contradicted: eight visible pairs or more, one left out, six explanations not measurable", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const config = base.configuration();
  const access = creerAccesPostgres(config);
  const store = creerAccesStockage(config);
  try {
    for (const [code, value] of THRESHOLDS) await store.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
    const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => null, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
    const dataDate = new Date().toISOString().slice(0, 10);
    const id = await store.creer({ chart: "wip_cycle_time", scope: "product", dataDate, createdBy: "agile-lead-1" });
    const body = (await compute.calculerCorps({ id, chart: "wip_cycle_time", scope: "product", dataDate })) as unknown as Body;

    const read = JSON.stringify([body.verdict, body.reasons, body.masked_pairs_left_out]);
    assert.equal(body.verdict, "contradicted", read);
    assert.equal(body.explanations.length, 6);
    assert.ok(body.explanations.every((e) => e.state === "not_measurable"));
    assert.deepEqual(body.reasons, [], read);
    assert.ok(body.masked_pairs_left_out >= 1, read);
    assert.ok(body.months.length - 1 - body.masked_pairs_left_out >= 8, read);
    for (const code of ["correlation_not_causation", "start_unknown_left_out"]) assert.ok(body.limits.includes(code), code);
  } finally {
    await store.fermer();
    await access.fermer();
  }
});
