// Change mothra-bigroom-release-product-fixed (reserve#358), tests U of the edit route PUT /api/big-room/releases/:releaseId, written first by the tester
// agent, without reading the route (requirement "The coverage of a release is fixed once set"; design PF1, PF2; Q1 settled by Ulysse: the dedicated code
// 422 RELEASE_COVERAGE_FIXED). Level U: a release storage double that holds state and records its writes, no database. Synthetic data only: products
// p-s1 and p-s2, value streams v-s1, v-s2 (of p-s1) and v-s3 (of p-s2), teams team-a and team-b.
// Scenarios: Edit without the coverage, Edit repeating the coverage, Other product refused, Other value streams refused, Release to be completed unchanged.
// Assumptions of the tester not settled by the spec, pinned here so that a single place is corrected (to confirm, never to weaken): the storage double
// is the interface of server/src/big-room/depot.ts (lireRelease, lireReleases, modifierRelease, lireOrganisation); a release answer is the release itself or
// holds it under `release`; the edit of a release that keeps its coverage hands the storage no `choix` (the interface says it is absent otherwise).
// Red for the right reason: today the route requires productId (400) or silently keeps the stored coverage and drops the body's (200 instead of 422).
import assert from "node:assert/strict";
import { test } from "node:test";

import { DepotOrganisationMemoire, appeler, monter, motifsNoms } from "./organisation-aide.ts";

const BASE = "/api/big-room/releases";
const ID = "release-synthetique-1";
const CAL = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
const NOUVEAU = { debut: "2027-02-01", fin: "2027-02-26", iterations: [{ debut: "2027-02-01", fin: "2027-02-12" }, { debut: "2027-02-15", fin: "2027-02-26" }] };
const IDENTIFIANTS = ["p-s1", "p-s2", "v-s1", "v-s2", "v-s3"];

type Stockee = { id: string; debut: string; fin: string; iterations: unknown[]; name: string | null; productId: string | null; valueStreamIds: string[]; teams: string[] };

function releaseAvecProduit(): Stockee {
  return { id: ID, ...CAL, name: "Release Synthetique", productId: "p-s1", valueStreamIds: ["v-s1", "v-s2"], teams: ["team-a", "team-b"] };
}
function releaseSansProduit(): Stockee {
  return { id: ID, ...CAL, name: null, productId: null, valueStreamIds: [], teams: [] };
}

async function monterAvec(stockee: Stockee) {
  const ecritures: unknown[] = [];
  let courante = structuredClone(stockee);
  const refuse = async (): Promise<never> => { throw new Error("not used"); };
  const depot = Object.assign(new DepotOrganisationMemoire(), {
    lireReleases: async () => [structuredClone(courante)],
    lireRelease: async (id: string) => (id === courante.id ? structuredClone(courante) : null),
    creerRelease: refuse,
    modifierRelease: async (id: string, entree: { debut: string; fin: string; iterations: unknown[]; name: string }) => {
      ecritures.push(structuredClone(entree));
      if (id !== courante.id) return null;
      courante = { ...courante, debut: entree.debut, fin: entree.fin, iterations: entree.iterations, name: entree.name };
      return structuredClone(courante);
    },
  });
  depot.produits.push(
    { id: "p-s1", name: "P1", retired: false, valueStreams: [{ id: "v-s1", name: "VS1", retired: false, teams: ["team-a"] }, { id: "v-s2", name: "VS2", retired: false, teams: ["team-b"] }] },
    { id: "p-s2", name: "P2", retired: false, valueStreams: [{ id: "v-s3", name: "VS3", retired: false, teams: [] }] },
  );
  const m = await monter({ bigRoom: { depot, motifsNoms } });
  return { ...m, ecritures, lue: () => structuredClone(courante) };
}

const liberee = (corps: Record<string, unknown>) => (corps.release ?? corps) as Partial<Stockee>;
const corps = (extra: Record<string, unknown>) => ({ ...NOUVEAU, name: "Release Synthetique", ...extra });

test("Scenario \"Edit without the coverage\": the dates are edited with no productId and no valueStreamIds, 200, the product, the value streams and the teams unchanged", async () => {
  const { app, ecritures, lue } = await monterAvec(releaseAvecProduit());
  const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps({}));
  assert.equal(r.statut, 200, r.brut);
  const servie = liberee(r.corps);
  assert.equal(servie.debut, NOUVEAU.debut);
  assert.equal(servie.fin, NOUVEAU.fin);
  assert.equal(servie.productId, "p-s1");
  assert.deepEqual([...(servie.valueStreamIds ?? [])].sort(), ["v-s1", "v-s2"]);
  assert.deepEqual([...(servie.teams ?? [])].sort(), ["team-a", "team-b"]);
  assert.equal(ecritures.length, 1);
  assert.equal((ecritures[0] as { choix?: unknown }).choix, undefined, "the coverage and the teams are handed to the storage again");
  assert.equal(lue().debut, NOUVEAU.debut);
  const liste = await appeler(app, "GET", BASE, "lead-a");
  assert.equal(liste.statut, 200, liste.brut);
  const trouvee = (liste.corps.releases as Stockee[]).find((x) => x.id === ID);
  assert.deepEqual([trouvee?.productId, trouvee?.valueStreamIds, trouvee?.teams], ["p-s1", ["v-s1", "v-s2"], ["team-a", "team-b"]]);
  await app.close();
});

test("Scenario \"Edit repeating the coverage\": productId p-s1 and valueStreamIds in another order are 200, the coverage and the teams unchanged", async () => {
  const { app, ecritures } = await monterAvec(releaseAvecProduit());
  const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps({ productId: "p-s1", valueStreamIds: ["v-s2", "v-s1"] }));
  assert.equal(r.statut, 200, r.brut);
  const servie = liberee(r.corps);
  assert.equal(servie.productId, "p-s1");
  assert.deepEqual([...(servie.valueStreamIds ?? [])].sort(), ["v-s1", "v-s2"]);
  assert.deepEqual([...(servie.teams ?? [])].sort(), ["team-a", "team-b"]);
  assert.equal(ecritures.length, 1);
  assert.equal((ecritures[0] as { choix?: unknown }).choix, undefined);
  await app.close();
});

test("Edit repeating the product alone (valueStreamIds omitted): 200", async () => {
  const { app } = await monterAvec(releaseAvecProduit());
  const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps({ productId: "p-s1" }));
  assert.equal(r.statut, 200, r.brut);
  await app.close();
});

test("Scenario \"Other product refused\": productId p-s2 is 422 RELEASE_COVERAGE_FIXED, nothing stored, the release read again unchanged, no identifier logged", async () => {
  for (const extra of [{ productId: "p-s2" }, { productId: "p-s2", valueStreamIds: ["v-s3"] }, { productId: "p-s2", valueStreamIds: ["v-s1", "v-s2"] }]) {
    const { app, ecritures, lue, journal } = await monterAvec(releaseAvecProduit());
    const avant = lue();
    const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps(extra));
    assert.equal(r.statut, 422, JSON.stringify(extra) + " " + r.brut);
    assert.deepEqual(r.corps, { error: "RELEASE_COVERAGE_FIXED" });
    assert.deepEqual(ecritures, []);
    assert.deepEqual(lue(), avant);
    const liste = await appeler(app, "GET", BASE, "lead-a");
    assert.deepEqual((liste.corps.releases as Stockee[]).find((x) => x.id === ID), avant);
    for (const id of IDENTIFIANTS) assert.ok(!journal.texte().includes(id), "the log holds the identifier " + id);
    await app.close();
  }
});

test("Scenario \"Other value streams refused\": productId p-s1 with valueStreamIds v-s1 only (or more, or other) is 422 RELEASE_COVERAGE_FIXED, nothing stored, the release unchanged, no identifier logged", async () => {
  for (const valueStreamIds of [["v-s1"], ["v-s2"], ["v-s1", "v-s2", "v-s3"], ["v-s3"]]) {
    const { app, ecritures, lue, journal } = await monterAvec(releaseAvecProduit());
    const avant = lue();
    const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps({ productId: "p-s1", valueStreamIds }));
    assert.equal(r.statut, 422, JSON.stringify(valueStreamIds) + " " + r.brut);
    assert.deepEqual(r.corps, { error: "RELEASE_COVERAGE_FIXED" });
    assert.deepEqual(ecritures, []);
    assert.deepEqual(lue(), avant);
    for (const id of IDENTIFIANTS) assert.ok(!journal.texte().includes(id), "the log holds the identifier " + id);
    await app.close();
  }
});

test("Scenario \"Other value streams refused\" (duplicates): a list with a repeated value stream (v-s1 twice, v-s2 twice) names another set than the stored one, so 422 RELEASE_COVERAGE_FIXED, nothing stored, the release unchanged", async () => {
  for (const valueStreamIds of [["v-s1", "v-s1"], ["v-s2", "v-s2"]]) {
    const { app, ecritures, lue, journal } = await monterAvec(releaseAvecProduit());
    const avant = lue();
    const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps({ productId: "p-s1", valueStreamIds }));
    assert.equal(r.statut, 422, JSON.stringify(valueStreamIds) + " " + r.brut);
    assert.deepEqual(r.corps, { error: "RELEASE_COVERAGE_FIXED" });
    assert.deepEqual(ecritures, []);
    assert.deepEqual(lue(), avant);
    for (const id of IDENTIFIANTS) assert.ok(!journal.texte().includes(id), "the log holds the identifier " + id);
    await app.close();
  }
});

test("a malformed coverage on a release that has a product is 400 INVALID_REQUEST (design PF2), nothing stored; the refusal of the coverage never answers for a malformed body", async () => {
  const mal: Array<Record<string, unknown>> = [{ productId: "" }, { productId: 5 }, { productId: "p-s1", valueStreamIds: "v-s1" }, { productId: "p-s1", valueStreamIds: [1] }];
  for (const extra of mal) {
    const { app, ecritures } = await monterAvec(releaseAvecProduit());
    const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps(extra));
    assert.equal(r.statut, 400, JSON.stringify(extra) + " " + r.brut);
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
    assert.deepEqual(ecritures, []);
    await app.close();
  }
});

test("order of the checks (design PF2): an unknown release is 422 RELEASE_UNKNOWN even with another product, and a role without right is 403 before the coverage", async () => {
  const { app, ecritures } = await monterAvec(releaseAvecProduit());
  const inconnue = await appeler(app, "PUT", BASE + "/release-inconnue", "lead-a", corps({ productId: "p-s2" }));
  assert.equal(inconnue.statut, 422);
  assert.deepEqual(inconnue.corps, { error: "RELEASE_UNKNOWN" });
  const sansDroit = await appeler(app, "PUT", BASE + "/" + ID, "guest-a", corps({ productId: "p-s2" }));
  assert.equal(sansDroit.statut, 403);
  assert.deepEqual(ecritures, []);
  await app.close();
});

test("Scenario \"Release to be completed unchanged\": a release without a product edited with no productId is 400 INVALID_REQUEST, nothing stored", async () => {
  const { app, ecritures, lue } = await monterAvec(releaseSansProduit());
  const avant = lue();
  const r = await appeler(app, "PUT", BASE + "/" + ID, "lead-a", corps({}));
  assert.equal(r.statut, 400, r.brut);
  assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
  assert.deepEqual(ecritures, []);
  assert.deepEqual(lue(), avant);
  await app.close();
});
