// Task 6.1 (requirement "The demo walks the reach page", row B of "Tests"): the reach part of the seed against the server, on the throwaway database loaded with the demo profile alone. Skipped, never
// failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session. Level B. Written first by the tester agent, red by construction (`semerReach` does not exist yet).
// Same server setup and assumptions as demo-graine-big-room.test.ts (B) and reach-aide.ts: the reach option takes the same storage as the big room (`reach: { depot, jeu: "synthetic" }`).
// The design: on one fictitious product, four invented releases: three declared with visible totals and a falling share of Solution, one of them with a count under the threshold (masked with its
// complementary cell), and one release not declared; a second run adds nothing.
// masking-optional D15: with masking on, the total of the release with a masked count is masked too, so only two totals stay visible and the trend is held
// back by masking; with masking off the same data draws it.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

import { identifiantEquipe, motifsDeNoms } from "@mothra/contract";
import { readFileSync } from "node:fs";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const AUJOURDHUI = "2026-12-14";
const EXEMPLES = fileURLToPath(new URL("../../exemples/", import.meta.url));
const ORGANISATION = fileURLToPath(new URL("../../../../tests/mothra_donnees/demo_organisation.json", import.meta.url));
const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const equipesVues = (): string[] => (JSON.parse(readFileSync(ORGANISATION, "utf8")) as { value_streams: Array<{ equipes: string[] }> }).value_streams.flatMap((v) => v.equipes.map((e) => identifiantEquipe(e)));

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement(), undefined, { demo: true });
    depot = creerAccesStockage(base.configuration(), async () => equipesVues());
  }
});
after(async () => {
  await depot?.fermer();
  await base?.supprimer();
});

function serveur(seuil: number | null = 5) {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat, acces: new AccesFictif([]), lireSeuil: async () => seuil, journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, aujourdhui: () => AUJOURDHUI },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms, fichierModele: EXEMPLES + "big-room-modele-demo.json", fichierFeries: EXEMPLES + "big-room-feries-exemple.json" },
    reach: { depot, jeu: "synthetic" },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}
type Serveur = ReturnType<typeof serveur>;

async function semer(app: Serveur): Promise<void> {
  const module = (await import("../../../outils/graine.ts")) as Record<string, any>;
  assert.equal(typeof module.semerBigRoom, "function");
  assert.equal(typeof module.semerReach, "function", "semerReach absent de mothra/outils/graine.ts");
  const client = async (q: { methode: string; url: string; utilisateur: string; corps?: unknown }) => {
    const r = await app.inject({ method: q.methode as "GET" | "POST" | "PUT", url: q.url, headers: { "x-mothra-user": q.utilisateur }, payload: q.corps as object | undefined });
    let corps: unknown = null;
    try { corps = r.json(); } catch { corps = null; }
    return { statut: r.statusCode, corps };
  };
  await module.semerBigRoom(client, AUJOURDHUI);
  await module.semerReach(client, AUJOURDHUI);
}

async function lireReach(app: Serveur): Promise<Record<string, any>> {
  const produits = (await app.inject({ method: "GET", url: "/api/big-room/products", headers: { "x-mothra-user": "lead-a" } })).json().products as Array<{ id: string }>;
  assert.equal(produits.length, 1, "one demo product");
  const r = await app.inject({ method: "GET", url: "/api/reach/products/" + produits[0]!.id, headers: { "x-mothra-user": "lead-a" } });
  assert.equal(r.statusCode, 200, r.body);
  return r.json() as Record<string, any>;
}

test("the demo product holds four releases: one not declared, three declared, one of them with a masked count, its complementary cell and its total", { skip: saut }, async () => {
  const app = serveur();
  try {
    await semer(app);
    const r = await lireReach(app);
    const entrees = r.releases as Array<{ state: string; total?: { state: string }; counts?: Record<string, { state: string }> }>;
    assert.equal(entrees.length, 4);
    assert.equal(entrees.filter((e) => e.state === "not_declared").length, 1);
    const declarees = entrees.filter((e) => e.state === "declared");
    assert.equal(declarees.length, 3);
    const masquees = declarees.filter((e) => Object.values(e.counts!).some((c) => c.state === "masked"));
    assert.equal(masquees.length, 1, "exactly one declared release has a masked count");
    assert.ok(Object.values(masquees[0]!.counts!).filter((c) => c.state === "masked").length >= 2, "masked with its complementary cell, never alone");
    assert.equal(masquees[0]!.total!.state, "masked", "the total of the release with a masked count is masked (D15)");
    assert.equal(masquees[0]!.counts!.solution!.state, "value", "the count at or above the threshold stays visible");
    for (const e of declarees.filter((d) => d !== masquees[0])) assert.equal(e.total!.state, "value", "the total is visible");
  } finally {
    await app.close();
  }
});

test("the share of Solution falls over the visible releases, with masking on the trend is held back by the masked total, with masking off it is drawn, and the limits are carried", { skip: saut }, async () => {
  const app = serveur();
  try {
    await semer(app);
    const r = await lireReach(app);
    assert.equal(r.trend.drawn, false);
    assert.equal(r.trend.reason, "too_few_releases");
    assert.equal(r.trend.heldBackByMasking, true);
    assert.equal((r.trend.gaps as string[]).length, 1);
    const visibles = (r.releases as Array<{ state: string; shares?: Record<string, { state: string; value?: number }> }>).filter((e) => e.state === "declared" && e.shares!.solution!.state === "value").map((e) => e.shares!.solution!.value!);
    assert.equal(visibles.length, 2);
    assert.ok(visibles[0]! > visibles[1]!, "falling share of Solution: " + visibles.join(" then "));
    assert.equal(r.limits.length, 4);
  } finally {
    await app.close();
  }
  const off = serveur(null);
  try {
    const r = await lireReach(off);
    assert.equal(r.trend.drawn, true);
    assert.deepEqual(r.trend.gaps, []);
    const declarees = (r.releases as Array<{ state: string; total?: { state: string } }>).filter((e) => e.state === "declared");
    assert.deepEqual(declarees.map((e) => e.total!.state), ["value", "value", "value"]);
  } finally {
    await off.close();
  }
});

test("a second run of the reach seed adds nothing: still four releases and three declarations", { skip: saut }, async () => {
  const app = serveur();
  try {
    await semer(app);
    await semer(app);
    const r = await lireReach(app);
    assert.equal(r.releases.length, 4);
    assert.equal((r.releases as Array<{ state: string }>).filter((e) => e.state === "declared").length, 3);
  } finally {
    await app.close();
  }
});
