// Slice 1 of mothra-public-demo-local (task 4.1; design DM6, row B of "Tests"; scenario "Sheets published for every conviction"): written first by the tester
// agent, without reading the code. Level B: the seed against the server, on the throwaway database loaded with the synthetic dataset of slice 1. Skipped,
// never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session. Synthetic users author-synth and reviewer-synth.
// Assumptions of the tester, to confirm and never to weaken: `semer(client)` of `mothra/outils/graine.ts` (see demo-graine.test.ts for the client);
// the client is built over the server of the test (inject); a second run on the same database is idempotent (no duplicate) or refused with a code
// (hypothesis of the design, decided at slice 1): the test accepts either, and fails on a duplicate.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";

import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";
import { identifiantEquipe, motifsDeNoms } from "@mothra/contract";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

// Date of the seed and of the server clock of the test: one value, so the seed and the server agree (the seed is dated by a parameter).
const AUJOURDHUI = "2026-12-14";
const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement(), undefined, { tranche1: true });
    depot = creerAccesStockage(base.configuration());
  }
});

after(async () => {
  await depot?.fermer();
  await base?.supprimer();
});

function serveur() {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => AUJOURDHUI },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}

async function publiees(app: ReturnType<typeof serveur>): Promise<Array<{ id: string; chart: string; scope: string }>> {
  const r = await app.inject({ method: "GET", url: "/api/sheets?state=published" });
  assert.equal(r.statusCode, 200);
  return (r.json() as { sheets: Array<{ id: string; chart: string; scope: string }> }).sheets;
}

async function lancerGraine(app: ReturnType<typeof serveur>): Promise<void> {
  const module = (await import("../../../outils/graine.ts")) as { semer?: (c: unknown, aujourdhui?: string) => Promise<unknown> };
  assert.equal(typeof module.semer, "function", "semer absent de mothra/outils/graine.ts");
  const client = async (q: { methode: string; url: string; utilisateur: string; corps?: unknown }) => {
    const r = await app.inject({ method: q.methode as "GET" | "POST" | "PUT", url: q.url, headers: { "x-mothra-user": q.utilisateur }, payload: q.corps as object | undefined });
    let corps: unknown = null;
    try {
      corps = r.json();
    } catch {
      corps = null;
    }
    return { statut: r.statusCode, corps };
  };
  await module.semer!(client, AUJOURDHUI);
}

test("after the seed, every conviction served has at least one published sheet on a synthetic team", { skip: saut }, async () => {
  const app = serveur();
  try {
    await lancerGraine(app);
    const fiches = await publiees(app);
    // Only the kinds the server computes are seeded (decision of 15/12): epic_governance_wait is left out until its body is wired.
    const amorces = SHEET_CHARTS.filter((g) => g !== "epic_governance_wait");
    assert.deepEqual([...amorces].sort(), ["backlog_h2", "lead_cycle_h1", "lead_cycle_h5", "wip_age", "wip_cycle_time"], "the seeded kinds are the two lead-cycle kinds, the WIP-age kind (mothra-conviction-wip-age, task 7.2) and the backlog kind (mothra-slice-2)");
    for (const graphique of amorces) {
      assert.ok(fiches.some((f) => f.chart === graphique), `no published sheet for ${graphique}`);
    }
    assert.ok(!fiches.some((f) => f.chart === "epic_governance_wait"), "epic_governance_wait must not be seeded");
    assert.ok(fiches.every((f) => typeof f.scope === "string" && f.scope.length > 0));
    // "On a synthetic team" (aligned on DD11, need 370): a team scope is the opaque identifier of a demo team of tests/mothra_donnees/demo_organisation.json
    // (the seed publishes on demo teams); the product scope is still tolerated by this check but the seed does not create one.
    const org = JSON.parse(readFileSync(new URL("../../../../tests/mothra_donnees/demo_organisation.json", import.meta.url), "utf8")) as {
      value_streams: Array<{ equipes: string[] }>;
    };
    const synthetiques = new Set(org.value_streams.flatMap((vs) => vs.equipes).map((e) => `team.${identifiantEquipe(e)}`));
    for (const fiche of fiches) {
      assert.ok(fiche.scope === "product" || synthetiques.has(fiche.scope), `the published sheet ${fiche.id} is not on a synthetic team of the dataset`);
    }
  } finally {
    await app.close();
  }
});

test("a second run on the same database adds no duplicate sheet (idempotent, or refused with a code)", { skip: saut }, async () => {
  const app = serveur();
  try {
    const avant = (await publiees(app)).length;
    await lancerGraine(app).catch(() => undefined);
    assert.equal((await publiees(app)).length, avant, "a second run must not add a sheet");
  } finally {
    await app.close();
  }
});
