// Verdict of the wip_age sheet on the demo profile (mothra-public-demo-rebondine, scenario "Product sheets"; design D5), read through the real calculation of the
// server. When it differs, the data change, never a threshold: the values are the product defaults. Level B: skipped, never failed, without DBTEST_PORT; written
// for the run of `gestes.sh dbtest`, never run by a session.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesPostgres } from "../../src/db/base.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { creerCalculCorps } from "../../src/fiches/corps.ts";
import { SEUILS_PAR_DEFAUT } from "../../src/fiches/seuils-defaut.ts";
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

test("on the demo profile, the wip_age sheet of the product is contradicted", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const config = base.configuration();
  const access = creerAccesPostgres(config);
  const store = creerAccesStockage(config);
  try {
    for (const { code, value } of SEUILS_PAR_DEFAUT) await store.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
    const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => null, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
    const dataDate = new Date().toISOString().slice(0, 10);
    const id = await store.creer({ chart: "wip_age", scope: "product", dataDate, createdBy: "agile-lead-1" });
    const body = (await compute.calculerCorps({ id, chart: "wip_age", scope: "product", dataDate })) as unknown as { verdict: string; reasons?: string[] };
    assert.equal(body.verdict, "contradicted", JSON.stringify(body.reasons));
  } finally {
    await store.fermer();
    await access.fermer();
  }
});
