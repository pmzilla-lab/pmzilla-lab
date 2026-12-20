// Task 3.29 of mothra-bigroom-release-calendar, row U4 (task 3.18; requirement "A release covers one product, whole or restricted to some of its value
// streams", BR46), written first by the tester agent, without reading the code. Level U: the pure function `equipesDeLaRelease` of the contract sub-path
// `./big-room` (module `contract/src/big-room/pur.ts`), which does not exist yet: these tests are red by construction.
// Assumptions of the tester not settled by the spec (to confirm, never to weaken a test): the function takes
// { produitId, valueStreamIds?, produits: [{ id, retired }], valueStreams: [{ id, produitId, retired, teams }], perimetre } with invented identifiers
// (teams and scope are lists of opaque team identifiers) and returns { ok: true, valueStreams, equipes } with both lists sorted, or { ok: false, reason }
// with the code of the design as reason, like verifierCalendrier. The first matching code is, in this order: PRODUCT_UNKNOWN, RELEASE_PRODUCTS_MIXED,
// RELEASE_OUTSIDE_SCOPE. A value stream list left out (undefined) means every active value stream of the product.
// Scenarios: Value streams by default, Two products, Retired value stream, No team in the scope, Team outside the scope, Release read.
import assert from "node:assert/strict";
import { test } from "node:test";

import { equipesDeLaRelease } from "../src/big-room/pur.ts";

const PRODUITS = [{ id: "P1", retired: false }, { id: "P2", retired: false }, { id: "P3", retired: true }];
const FLUX = [
  { id: "VS1", produitId: "P1", retired: false, teams: ["team-a", "team-b"] },
  { id: "VS2", produitId: "P1", retired: false, teams: ["team-c"] },
  { id: "VS3", produitId: "P1", retired: true, teams: ["team-d"] },
  { id: "VS4", produitId: "P2", retired: false, teams: ["team-e"] },
  { id: "VS5", produitId: "P3", retired: false, teams: ["team-f"] },
];
const TOUT = ["team-a", "team-b", "team-c", "team-d", "team-e", "team-f"];
const calcul = (produitId: string, valueStreamIds: string[] | undefined, perimetre: string[]) =>
  equipesDeLaRelease({ produitId, ...(valueStreamIds === undefined ? {} : { valueStreamIds }), produits: PRODUITS, valueStreams: FLUX, perimetre });
const refus = (r: { ok: boolean; reason?: string }): string | undefined => (r.ok ? undefined : r.reason);

test("Scenario \"Value streams by default\": a release on P1 without value streams covers every active value stream of P1 and none that is retired", () => {
  const r = calcul("P1", undefined, TOUT);
  assert.equal(r.ok, true);
  if (r.ok) {
    assert.deepEqual(r.valueStreams, ["VS1", "VS2"]);
    assert.deepEqual(r.equipes, ["team-a", "team-b", "team-c"]);
  }
});

test("a release restricted to some value streams covers those only, and their teams only", () => {
  const r = calcul("P1", ["VS2"], TOUT);
  assert.equal(r.ok, true);
  if (r.ok) {
    assert.deepEqual(r.valueStreams, ["VS2"]);
    assert.deepEqual(r.equipes, ["team-c"]);
  }
});

test("Scenario \"Two products\": value streams of P1 and P2 are RELEASE_PRODUCTS_MIXED", () => {
  assert.equal(refus(calcul("P1", ["VS1", "VS4"], TOUT)), "RELEASE_PRODUCTS_MIXED");
  assert.equal(refus(calcul("P2", ["VS1", "VS4"], TOUT)), "RELEASE_PRODUCTS_MIXED");
});

test("Scenario \"Retired value stream\": a retired value stream, an unknown value stream, a retired product and an unknown product are PRODUCT_UNKNOWN", () => {
  assert.equal(refus(calcul("P1", ["VS3"], TOUT)), "PRODUCT_UNKNOWN");
  assert.equal(refus(calcul("P1", ["VS1", "VS3"], TOUT)), "PRODUCT_UNKNOWN");
  assert.equal(refus(calcul("P1", ["VS-inconnu"], TOUT)), "PRODUCT_UNKNOWN");
  assert.equal(refus(calcul("P3", undefined, TOUT)), "PRODUCT_UNKNOWN");
  assert.equal(refus(calcul("P-inconnu", undefined, TOUT)), "PRODUCT_UNKNOWN");
});

test("Scenario \"No team in the scope\": every team of the chosen value streams outside the scope is RELEASE_OUTSIDE_SCOPE, by default and restricted", () => {
  assert.equal(refus(calcul("P1", ["VS1"], ["team-e"])), "RELEASE_OUTSIDE_SCOPE");
  assert.equal(refus(calcul("P1", undefined, [])), "RELEASE_OUTSIDE_SCOPE");
  assert.equal(refus(calcul("P1", undefined, ["team-e", "team-f"])), "RELEASE_OUTSIDE_SCOPE");
});

test("a value stream with no attached team leaves no team: RELEASE_OUTSIDE_SCOPE, never an empty release", () => {
  const vide = [{ id: "VS9", produitId: "P1", retired: false, teams: [] as string[] }];
  assert.equal(refus(equipesDeLaRelease({ produitId: "P1", produits: PRODUITS, valueStreams: vide, perimetre: TOUT })), "RELEASE_OUTSIDE_SCOPE");
});

test("Scenarios \"Team outside the scope\" and \"Release read\": VS1 holds team A of the scope and team B outside it, the teams are team A only", () => {
  const r = calcul("P1", ["VS1"], ["team-a", "team-c"]);
  assert.equal(r.ok, true);
  if (r.ok) assert.deepEqual(r.equipes, ["team-a"]);
});

test("the deduction is a pure function of its input: the same input, the same answer, the input untouched", () => {
  const avant = JSON.stringify([PRODUITS, FLUX, TOUT]);
  assert.deepEqual(calcul("P1", undefined, TOUT), calcul("P1", undefined, TOUT));
  assert.equal(JSON.stringify([PRODUITS, FLUX, TOUT]), avant);
});

test("the codes of the release choice are exported with the codes of the design", async () => {
  const module = (await import("../src/big-room/pur.ts")) as Record<string, unknown>;
  const codes = module.CODES_RELEASE as readonly string[] | undefined;
  assert.ok(Array.isArray(codes), "CODES_RELEASE is exported by the sub-path");
  for (const c of ["PRODUCT_UNKNOWN", "RELEASE_PRODUCTS_MIXED", "RELEASE_OUTSIDE_SCOPE"]) assert.ok(codes?.includes(c), c);
});
