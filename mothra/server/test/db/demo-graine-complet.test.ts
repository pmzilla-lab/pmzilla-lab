// Slice 1 of mothra-public-demo-complete-dataset (task 1.1; design DD7, row B of "Tests"; scenario "Sheets published for every conviction"): written first by
// the tester agent, without reading the code. Level B: the seed against the server, on the throwaway database loaded with the demo profile alone.
// Skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session. Same assumptions as db/demo-graine.test.ts and
// demo-graine-complet.test.ts; the demo profile is requested from the helper by the option `demo` (added to base-jetable.ts: jeu_synthetique.py --profil demo).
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

const AUJOURDHUI = "2026-12-14";
const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement(), undefined, { demo: true });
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

test("on the demo profile, four sheets or more are published, one per computed kind at least, on demo teams of two value streams or more", { skip: saut }, async () => {
  const app = serveur();
  try {
    await lancerGraine(app);
    const fiches = await publiees(app);
    assert.ok(fiches.length >= 4, "four published sheets or more, found " + fiches.length);
    for (const graphique of SHEET_CHARTS.filter((g) => g !== "epic_governance_wait")) {
      assert.ok(fiches.some((f) => f.chart === graphique), "no published sheet for " + graphique);
    }
    const org = JSON.parse(readFileSync(new URL("../../../../tests/mothra_donnees/demo_organisation.json", import.meta.url), "utf8")) as {
      value_streams: Array<{ nom: string; equipes: string[] }>;
    };
    const flux = new Map<string, string>();
    for (const vs of org.value_streams) for (const e of vs.equipes) flux.set("team." + identifiantEquipe(e), vs.nom);
    const touches = new Set<string>();
    const auProduit = ["wip_age", "wip_cycle_time"];
    for (const genre of auProduit) {
      assert.ok(fiches.filter((f) => f.chart === genre).every((f) => f.scope === "product"), "the kind " + genre + " is seeded at the product scope");
    }
    for (const f of fiches.filter((x) => !auProduit.includes(x.chart))) {
      assert.ok(flux.has(f.scope), "the sheet " + f.id + " is not on a demo team");
      touches.add(flux.get(f.scope)!);
    }
    assert.ok(touches.size >= 2, "two value streams or more, found " + touches.size);
  } finally {
    await app.close();
  }
});

test("a second run on the same database publishes nothing: the published count is unchanged", { skip: saut }, async () => {
  const app = serveur();
  try {
    const avant = (await publiees(app)).length;
    await lancerGraine(app);
    assert.equal((await publiees(app)).length, avant);
  } finally {
    await app.close();
  }
});
