// Slice 2 of mothra-public-demo-complete-dataset (task 5.2; design DD8, row B of "Tests"; scenarios "Big room planned" and "Second run of the big room seed"):
// written first by the tester agent, without reading the code to write. Level B: the big room part of the seed against the server, on the throwaway database loaded
// with the demo profile alone. Skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`, never run by a session. Same assumptions as
// demo-graine-big-room.test.ts (U) and db/demo-graine-complet.test.ts; the teams seen in the import are the twelve demo teams (opaque identifiers of the organisation
// file), handed to the storage as the other database tests do; the model and holiday files are the synthetic examples of mothra/server/exemples/. The year read is
// the year of the release the seed created (the annual calendar of that year holds its event date, milestones and syncs).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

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
const EXEMPLES = fileURLToPath(new URL("../../exemples/", import.meta.url));
const ORGANISATION = fileURLToPath(new URL("../../../../tests/mothra_donnees/demo_organisation.json", import.meta.url));
const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);

function organisation(): { produit: string; value_streams: Array<{ nom: string; equipes: string[] }> } {
  return JSON.parse(readFileSync(ORGANISATION, "utf8"));
}
const equipesVues = (): string[] => organisation().value_streams.flatMap((v) => v.equipes.map((e) => identifiantEquipe(e)));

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

function serveur() {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => AUJOURDHUI },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms, fichierModele: EXEMPLES + "big-room-modele-demo.json", fichierFeries: EXEMPLES + "big-room-feries-exemple.json" },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}
type Serveur = ReturnType<typeof serveur>;

async function lancerGraine(app: Serveur): Promise<void> {
  const module = (await import("../../../outils/graine.ts")) as { semerBigRoom?: (c: unknown, aujourdhui?: string) => Promise<unknown> };
  assert.equal(typeof module.semerBigRoom, "function", "semerBigRoom absent de mothra/outils/graine.ts");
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
  await module.semerBigRoom!(client, AUJOURDHUI);
}

async function lire(app: Serveur, url: string, utilisateur = "lead-a"): Promise<Record<string, any>> {
  const r = await app.inject({ method: "GET", url, headers: { "x-mothra-user": utilisateur } });
  assert.equal(r.statusCode, 200, url + " answered " + r.statusCode + " " + r.body);
  return r.json() as Record<string, any>;
}

test("the big room is planned: one product with four value streams, a release serving the twelve demo teams, an annual calendar with its event date, milestones and syncs", { skip: saut }, async () => {
  const app = serveur();
  try {
    await lancerGraine(app);
    const org = organisation();
    const produits = (await lire(app, "/api/big-room/products")).products as Array<{ name: string; valueStreams: Array<{ name: string }> }>;
    assert.equal(produits.length, 1, "one product");
    assert.equal(produits[0].name, org.produit);
    assert.deepEqual(produits[0].valueStreams.map((f) => f.name).sort(), org.value_streams.map((v) => v.nom).sort());
    const releases = ((await lire(app, "/api/big-room/releases")).releases as Array<{ id: string; debut: string; fin: string; teams: string[] }>).sort((a, b) => a.debut.localeCompare(b.debut));
    assert.equal(releases.length, 2, "the current release and the next one");
    assert.ok(releases[1].debut > releases[0].fin, "the releases are consecutive, in order");
    assert.deepEqual([...releases[0].teams].sort(), equipesVues().sort(), "the current release serves the twelve demo teams");
    assert.deepEqual([...releases[1].teams].sort(), equipesVues().sort(), "the next release serves the twelve demo teams");
    const annee = releases[0].debut.slice(0, 4);
    const cycles = (await lire(app, "/api/big-room/annual-calendar?year=" + annee)).cycles as Array<{ id: string; dateEvenement: string | null; jalons: unknown[]; synchros: unknown[] }>;
    const cycle = cycles.find((c) => c.id === releases[0].id);
    assert.ok(cycle !== undefined, "the annual calendar of " + annee + " holds the release");
    assert.ok(typeof cycle!.dateEvenement === "string", "the event date is set on the current release");
    assert.ok(cycle!.jalons.length > 0, "milestones");
    assert.ok(cycle!.synchros.length > 0, "sync dates");
  } finally {
    await app.close();
  }
});

test("a second run of the big room seed on the same database creates no second product, value stream or release", { skip: saut }, async () => {
  const app = serveur();
  try {
    await lancerGraine(app);
    await lancerGraine(app);
    const produits = (await lire(app, "/api/big-room/products")).products as Array<{ valueStreams: unknown[] }>;
    assert.equal(produits.length, 1);
    assert.equal(produits[0].valueStreams.length, 4);
    assert.equal(((await lire(app, "/api/big-room/releases")).releases as unknown[]).length, 2, "two releases");
  } finally {
    await app.close();
  }
});
