// Slice 1 of mothra-public-demo-complete-dataset (task 1.2; design DD10, task 3.2; scenario "Screen not walked"): written first by the tester agent, without
// reading the code. The front exports its closed screen list so that the end-to-end walk can fail naming each screen it did not reach.
// Assumptions of the tester, to confirm and never to weaken: the list is exported as `ECRANS` (a readonly array of the screen names, in the order of the type
// `Ecran` of Application.ts) from the new module `mothra/front/src/ecrans.ts`, which imports nothing (the walk imports it from the end-to-end test);
// `Application.ts` keeps `ecranDuHash` and every screen it answers is in the list. Slice 1: the seven screens of today; the screens of 1b and event-plan are
// added to the list, and to this test, in slice 2 (task 5.2).
import assert from "node:assert/strict";
import { test } from "node:test";

import { ecranDuHash } from "../src/Application.ts";
import { ADRESSE_BIG_ROOM, ADRESSE_COMPTES, ADRESSE_FICHES, ADRESSE_ORGANISATION, ADRESSE_REACH, ADRESSE_REGLAGES, ADRESSE_SMALL_NUMBERS, adresseConviction, adresseFiche } from "../src/api/adresse.ts";

async function lireListe(): Promise<readonly string[]> {
  const module = (await import("../src/ecrans.ts")) as { ECRANS?: readonly string[] };
  assert.ok(Array.isArray(module.ECRANS), "ECRANS is not exported by mothra/front/src/ecrans.ts");
  return module.ECRANS as readonly string[];
}

test("the front exports its closed screen list: the twelve screens (seven of slice 1, settings and organisation from main, reach, small numbers, published sheets of R-1112), without duplicate", async () => {
  const liste = await lireListe();
  assert.deepEqual([...liste].sort(), ["bigRoom", "comptes", "conviction", "fiche", "fiches", "organisation", "petitsNombres", "publishedSheets", "reach", "reglages", "squelette", "tableau"]);
  assert.equal(new Set(liste).size, liste.length, "no duplicate in the list");
});

test("every screen the address chooses is in the exported list, and every screen of the list is chosen by an address", async () => {
  const liste = await lireListe();
  const adresses = ["#/", "#/tableau", adresseConviction("lead_cycle_h1"), adresseConviction("lead_cycle_h1", "fiche-1"), ADRESSE_FICHES, adresseFiche("fiche-1"), ADRESSE_COMPTES, ADRESSE_BIG_ROOM, ADRESSE_REGLAGES, ADRESSE_ORGANISATION, ADRESSE_REACH, ADRESSE_SMALL_NUMBERS, "#/conviction-sheets/lead_cycle_h1"];
  const atteints = new Set(adresses.map((a) => ecranDuHash(a)));
  for (const ecran of atteints) assert.ok(liste.includes(ecran), "the address screen " + ecran + " is not in the list");
  for (const ecran of liste) assert.ok(atteints.has(ecran as never), "the list screen " + ecran + " is chosen by no address of this test");
});
