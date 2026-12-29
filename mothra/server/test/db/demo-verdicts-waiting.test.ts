// Task 2.1 of mothra-public-demo-rebondine (R-835, design D3, D6; scenarios "Thresholds are the product defaults" and "Explanations under their thresholds"):
// the real seed records its thresholds through the threshold route, then the history is read and the waiting sheet of Catalogue is computed by the real
// calculation with those values. The sheet bodies of the seed run are doubles: only the recorded history is read from it.
// Level B: skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { creerAccesPostgres } from "../../src/db/base.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import { creerCalculCorps } from "../../src/fiches/corps.ts";
import { EXPLANATION_DEFAULT_THRESHOLDS } from "../../src/fiches/seuils-defaut.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { semer } from "../../../outils/graine.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import type { BaseJetable } from "./base-jetable.ts";
import { createDemoBase } from "./demo-verdicts-aide.ts";

const skip = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (skip === false) base = await createDemoBase();
});

after(async () => {
  await base?.supprimer();
});

test("after the seed, the explanation thresholds in force are the product defaults and rule out the three explanations of Catalogue", { skip }, async () => {
  const config = base!.configuration();
  const access = creerAccesPostgres(config);
  const store = creerAccesStockage(config);
  const today = new Date().toISOString().slice(0, 10);
  const options = {
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => null,
    journal: false,
    fiches: { depot: store, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => today },
  };
  const { app } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  try {
    await semer(async (q) => {
      const r = await app.inject({ method: q.methode as "GET" | "POST", url: q.url, headers: { "x-mothra-user": q.utilisateur }, payload: q.corps as object | undefined });
      return { statut: r.statusCode, corps: r.body === "" ? null : (r.json() as unknown) };
    }, today);

    // The history comes in date order: the last row of a code is the one in force.
    const inForce = new Map((await store.seuils()).map((t) => [t.code, t.value]));
    assert.deepEqual(
      EXPLANATION_DEFAULT_THRESHOLDS.map(({ code }) => [code, inForce.get(code)]),
      EXPLANATION_DEFAULT_THRESHOLDS.map(({ code, value }) => [code, value]),
    );

    const scope = "team." + identifiantEquipe("Démo Catalogue");
    // lireSeuil null: masking off, as when the demo opens.
    const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => null, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
    const id = await store.creer({ chart: "lead_cycle_h1", scope, dataDate: today, createdBy: "agile-lead-1" });
    const body = (await compute.calculerCorps({ id, chart: "lead_cycle_h1", scope, dataDate: today })) as unknown as {
      verdict: string;
      explanations: Array<{ name: string; state: string }>;
    };
    assert.deepEqual(body.explanations.map((e) => e.state), ["ruled_out", "ruled_out", "ruled_out"], JSON.stringify(body.explanations));
    assert.equal(body.verdict, "confirmed");
  } finally {
    await app.close();
    await store.fermer();
    await access.fermer();
  }
});
