// Task 4.12 of mothra-bigroom-event-plan (task 4.13; requirements "Levels of the big room model are capped at three" (scenarios "Two levels", "Program Sync on a
// release covering one value stream", "Program Sync over one group of level 3 is warned") and "The value streams of the covered product are the level-2 groups of
// the big room model" (scenario "Two value streams"), need 1b; design BR28, BR33): written first by the tester agent, without reading the code. Level B: only a real
// database holds the value streams covered by a release (migration 0052). Throwaway database only, skipped, never failed, without DBTEST_PORT; written for the
// run of `gestes.sh dbtest`, never run by a session. Synthetic data only (invented names, invented dates, synthetic users). Red by construction: no route
// carries `program_sync_single_group` yet and the sync placement reads no covered value stream.
// Assumptions of the tester not settled by the spec, pinned here so that a single place is corrected (to confirm, never to weaken): a release is created with
// `valueStreamIds` (the body of the routes of need 1b); the event plan answer holds { avertissements, synchros } and each cycle of the annual calendar holds
// { id, avertissements, synchros } with the shapes of contract/test/big-room-synchros.test.ts (type "group" | "program", rank = the iteration, date, level for a group sync);
// the three-level model declares its level-3 group sync at `syncs.groupLevel3` (design BR33). The warning does not depend on the event date: it is read once the
// date is set, to read the plan. Not pinned (open point reported to Ulysse): the task text says "one group sync per covered value stream" where the spec says
// "one group sync occurrence" per Program Sync; only the spec form is asserted, plus that no sync is held at the product level (no other type than group and program).
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { AccesStockageComplet } from "../../src/db/stockage.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { avec, modeleDeuxNiveaux } from "../modele-synthetique.ts";
import type { Modele } from "../modele-synthetique.ts";
import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
let depot: AccesStockageComplet | null = null;

const BASE = "/api/big-room";
const WARNING = "program_sync_single_group";
const EQUIPES = ["equipe-f1", "equipe-f2", "equipe-f3"];
const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const DOSSIER = mkdtempSync(join(tmpdir(), "mothra-br-flux-couverts-db-"));
let compteur = 0;
let rang = 0;
let produit = "";
const flux: string[] = [];

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement());
    depot = creerAccesStockage(base.configuration(), async () => [...EQUIPES]);
    await amorcer();
  }
});
after(async () => {
  await depot?.fermer();
  await base?.supprimer();
});

function ecrire(contenu: unknown): string {
  compteur += 1;
  const chemin = join(DOSSIER, `f-${compteur}.json`);
  writeFileSync(chemin, JSON.stringify(contenu));
  return chemin;
}

function serveur(fichierModele: string) {
  assert.ok(depot !== null, "the storage access was not created");
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    administrateur: "admin-a",
    organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => false, nom: () => undefined } },
    bigRoom: { depot, motifsNoms, fichierModele, fichierFeries: ecrire({ calendars: { "cal-a": [] } }) },
  };
  return construireServeur(options as unknown as Parameters<typeof construireServeur>[0]).app;
}
async function appeler(fichierModele: string, methode: "GET" | "POST" | "PUT", url: string, utilisateur: string, corps?: unknown) {
  const app = serveur(fichierModele);
  try {
    const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": utilisateur }, payload: corps as object | undefined });
    return { statut: r.statusCode, corps: r.json() as Record<string, any> };
  } finally {
    await app.close();
  }
}

async function amorcer(): Promise<void> {
  const modele = ecrire(modeleDeuxNiveaux());
  const p = await appeler(modele, "POST", "/api/organisation/products", "admin-a", { name: "Produit Synthetique Flux" });
  assert.ok(p.statut === 200 || p.statut === 201, JSON.stringify(p.corps));
  produit = String(p.corps.id ?? p.corps.product?.id);
  for (const [i, equipe] of EQUIPES.entries()) {
    const f = await appeler(modele, "POST", `/api/organisation/products/${produit}/value-streams`, "admin-a", { name: `Flux Synthetique ${i + 1}` });
    assert.ok(f.statut === 200 || f.statut === 201, JSON.stringify(f.corps));
    const id = String(f.corps.id ?? f.corps.valueStream?.id);
    flux.push(id);
    const a = await appeler(modele, "PUT", `/api/organisation/teams/${equipe}`, "admin-a", { valueStreamId: id });
    assert.equal(a.statut, 200, JSON.stringify(a.corps));
  }
}

function jour(decalage: number): string {
  return new Date(Date.UTC(2027, 0, 4) + decalage * 86_400_000).toISOString().slice(0, 10);
}
// A release of two weeks, a Monday to a Friday, one iteration, never overlapping another (a step of 14 days); the event date is 14 days after its end.
async function creerRelease(fichier: string, nombreDeFlux: number): Promise<{ id: string; fichier: string }> {
  const debut = jour(14 * rang);
  const fin = jour(14 * rang + 11);
  const corps = { name: `Release Synthetique Flux ${rang}`, productId: produit, debut, fin, iterations: [{ debut, fin }], valueStreamIds: flux.slice(0, nombreDeFlux) };
  const dateEvenement = jour(14 * rang + 25);
  rang += 1;
  const c = await appeler(fichier, "POST", `${BASE}/releases`, "lead-a", corps);
  assert.ok(c.statut === 200 || c.statut === 201, JSON.stringify(c.corps));
  const id = String(c.corps.id ?? c.corps.release?.id);
  const e = await appeler(fichier, "PUT", `${BASE}/releases/${id}/event-date`, "lead-a", { date: dateEvenement });
  assert.equal(e.statut, 200, JSON.stringify(e.corps));
  return { id, fichier };
}
async function plan(r: { id: string; fichier: string }) {
  const lu = await appeler(r.fichier, "GET", `${BASE}/releases/${r.id}/event-plan`, "lead-a");
  assert.equal(lu.statut, 200, JSON.stringify(lu.corps));
  return lu.corps;
}
async function cycleDuCalendrier(r: { id: string; fichier: string }) {
  const lu = await appeler(r.fichier, "GET", `${BASE}/annual-calendar?year=2027`, "lead-a");
  assert.equal(lu.statut, 200, JSON.stringify(lu.corps));
  const cycle = (lu.corps.cycles as Array<Record<string, any>>).find((c) => String(c.id) === r.id);
  assert.ok(cycle !== undefined, "the release is in the annual calendar of its year");
  return cycle;
}
function troisNiveaux(niveau3: number): Modele {
  return avec(modeleDeuxNiveaux(), (m) => {
    m.levels = 3;
    m.groups = { level3: niveau3 };
    m.syncs.group = { ...m.syncs.group, weekday: "monday" };
    m.syncs.groupLevel3 = { ...m.syncs.group, weekday: "tuesday" };
    m.syncs.program = { ...m.syncs.program, weekday: "wednesday" };
  });
}
const avertissements = (o: Record<string, any>): string[] => (o.avertissements ?? []) as string[];

// Scenario "Program Sync on a release covering one value stream".
test("Program Sync on a release covering one value stream: the event plan and the annual calendar answer 200 with program_sync_single_group, never BIG_ROOM_MODEL_INVALID", { skip: saut }, async () => {
  const r = await creerRelease(ecrire(modeleDeuxNiveaux()), 1);
  assert.ok(avertissements(await plan(r)).includes(WARNING), "event plan");
  assert.ok(avertissements(await cycleDuCalendrier(r)).includes(WARNING), "annual calendar, for that release");
});

// Scenario "Two value streams" and the count that comes from the covered streams, never from the model.
test("Two value streams under a two-level model: the level-2 groups are the covered streams, group syncs are placed, no warning and no sync at the level of the product", { skip: saut }, async () => {
  const r = await creerRelease(ecrire(modeleDeuxNiveaux()), 2);
  for (const lu of [await plan(r), await cycleDuCalendrier(r)]) {
    assert.ok(!avertissements(lu).includes(WARNING));
    const synchros = lu.synchros as Array<Record<string, any>>;
    assert.ok(synchros.some((s) => s.type === "group"), "a group sync is placed");
    assert.ok(synchros.every((s) => s.type === "group" || s.type === "program"), "no sync at the level of the product");
  }
});

// Scenario "Two levels": three covered value streams.
test("Two levels over three covered value streams: no warning, and each Program Sync occurrence is preceded, in the same iteration, by a group sync occurrence", { skip: saut }, async () => {
  const r = await creerRelease(ecrire(modeleDeuxNiveaux()), 3);
  for (const lu of [await plan(r), await cycleDuCalendrier(r)]) {
    assert.ok(!avertissements(lu).includes(WARNING));
    const synchros = lu.synchros as Array<{ type: string; rank: number; date: string }>;
    assert.ok(synchros.length > 0 && synchros.every((s) => typeof s.rank === "number" && Number.isInteger(s.rank)), "every occurrence carries its iteration under `rank` (the route answers rank, not iteration)");
    const programmes = synchros.filter((s) => s.type === "program");
    assert.ok(programmes.length >= 1);
    for (const p of programmes) {
      assert.ok(synchros.some((g) => g.type === "group" && g.rank === p.rank && g.date < p.date), `iteration rank ${p.rank}`);
    }
  }
});

// Scenario "Program Sync over one group of level 3 is warned".
test("Three levels, one group of level 3, a release covering two value streams: 200 with program_sync_single_group on the plan and on the calendar, the model stays valid", { skip: saut }, async () => {
  const r = await creerRelease(ecrire(troisNiveaux(1)), 2);
  assert.ok(avertissements(await plan(r)).includes(WARNING), "event plan");
  assert.ok(avertissements(await cycleDuCalendrier(r)).includes(WARNING), "annual calendar");
});

test("Three levels, two groups of level 3, two covered value streams: no warning (the count of level-3 groups is the model's, the streams are the release's)", { skip: saut }, async () => {
  const r = await creerRelease(ecrire(troisNiveaux(2)), 2);
  assert.ok(!avertissements(await plan(r)).includes(WARNING));
  assert.ok(!avertissements(await cycleDuCalendrier(r)).includes(WARNING));
});

test("Three levels with a count of level-3 groups of 0 and of 1 over three covered streams: 200 with the warning, never a refusal", { skip: saut }, async () => {
  for (const n of [0, 1]) {
    const r = await creerRelease(ecrire(troisNiveaux(n)), 3);
    assert.ok(avertissements(await plan(r)).includes(WARNING), `level3 = ${n}`);
  }
});

// The warning belongs to the release, not to the year.
test("the warning is carried by the release that causes it only: in the same annual calendar, the release over one stream has it, the release over three has not", { skip: saut }, async () => {
  const fichier = ecrire(modeleDeuxNiveaux());
  const une = await creerRelease(fichier, 1);
  const trois = await creerRelease(fichier, 3);
  const calendrier = await appeler(fichier, "GET", `${BASE}/annual-calendar?year=2027`, "lead-a");
  assert.equal(calendrier.statut, 200, JSON.stringify(calendrier.corps));
  const cycles = calendrier.corps.cycles as Array<Record<string, any>>;
  assert.ok(avertissements(cycles.find((c) => String(c.id) === une.id)!).includes(WARNING));
  assert.ok(!avertissements(cycles.find((c) => String(c.id) === trois.id)!).includes(WARNING));
});

test("an inactive Program Sync gives no warning, even over one value stream", { skip: saut }, async () => {
  const fichier = ecrire(avec(modeleDeuxNiveaux(), (m) => { m.syncs.program.active = false; }));
  const r = await creerRelease(fichier, 1);
  assert.ok(!avertissements(await plan(r)).includes(WARNING));
  assert.ok(!avertissements(await cycleDuCalendrier(r)).includes(WARNING));
});

// Masking and the closed answer: the covered streams add no count, name or team to the answers.
test("the answers carry no name of a value stream, no team and no count of streams", { skip: saut }, async () => {
  const r = await creerRelease(ecrire(modeleDeuxNiveaux()), 3);
  for (const lu of [await plan(r), await cycleDuCalendrier(r)]) {
    const texte = JSON.stringify(lu);
    assert.ok(!/Flux Synthetique|equipe-f|Produit Synthetique/.test(texte), "no name, no team");
    const cles = (o: unknown): string[] => (o !== null && typeof o === "object" ? Object.entries(o as object).flatMap(([k, v]) => [k, ...cles(v)]) : []);
    for (const k of cles(lu)) assert.doesNotMatch(k, /team|equipe|count|total|valueStream|flux/i, `key ${k}`);
  }
});
