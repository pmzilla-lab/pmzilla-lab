// Task 3.29 of mothra-bigroom-release-calendar, rows U5 and U6 (tasks 3.17 and 3.18; requirements "A release has a display name", "A release created before
// need 1b is shown as to be completed", "Free names are bounded in length", "A free name holding a sensitive name, a ticket key or an e-mail address is refused",
// BR46, BR50; "To confirm after ADR 0007 is amended", tested as written): written first by the tester agent, without reading the code. Level U: a storage that
// refuses every call, so that every refusal below is proved to come before any read or write. The stateful scenarios (Name changed, Release of need 1a listed,
// Release completed) are in the database test of the same need: the release storage double does not exist and its methods are not known to the tester.
// Assumptions of the tester (to confirm, never to weaken): the body of POST and PUT /api/big-room/releases gains `name` (display name) and `productId`
// and `valueStreamIds` (optional, all by default), both required at every write; TEXT_REFUSED answers { error, field, reason } plus { count, limit } for a
// length, with field "name" for the three free names; the options are those of organisation-aide.ts and `bigRoom: { depot, motifsNoms }`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ORG, appeler, depotQuiRefuse, monter, motifsNoms, SENSIBLE } from "./organisation-aide.ts";

const BASE = "/api/big-room/releases";
const CAL = { debut: "2027-01-04", fin: "2027-01-29", iterations: [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }] };
const corpsRelease = (extra: Record<string, unknown>) => ({ ...CAL, productId: "P1", ...extra });
const nomsEquipes = { ouvert: () => false, nom: () => undefined };

async function monterRefusant() {
  const { depot, appels } = depotQuiRefuse();
  const m = await monter({ organisation: { depot, motifsNoms, nomsEquipes }, bigRoom: { depot, motifsNoms } });
  return { ...m, appels };
}
const nonRefuse = (statut: number, corps: Record<string, unknown>) => statut !== 400 && corps.error !== "TEXT_REFUSED" && statut !== 403;
const quarante = (n: number) => "N".repeat(n);

test("Scenario \"Name missing\": a release created without a display name is 400 INVALID_REQUEST and nothing is read or stored", async () => {
  for (const corps of [corpsRelease({}), corpsRelease({ name: "" }), corpsRelease({ name: "    " })]) {
    const { app, appels } = await monterRefusant();
    const r = await appeler(app, "POST", BASE, "lead-a", corps);
    assert.equal(r.statut, 400, JSON.stringify(corps));
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
    assert.deepEqual(appels, []);
    await app.close();
  }
});

test("a release created without a product is 400 INVALID_REQUEST, nothing stored", async () => {
  const { app, appels } = await monterRefusant();
  const r = await appeler(app, "POST", BASE, "lead-a", { ...CAL, name: "R1" });
  assert.equal(r.statut, 400);
  assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
  assert.deepEqual(appels, []);
  await app.close();
});

test("Scenario \"Write without the missing fields\": editing the dates alone, without a display name and a product, is 400 INVALID_REQUEST, nothing stored", async () => {
  const { app, appels } = await monterRefusant();
  const r = await appeler(app, "PUT", BASE + "/release-synthetique-1", "lead-a", CAL);
  assert.equal(r.statut, 400);
  assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
  assert.deepEqual(appels, []);
  await app.close();
});

test("a value stream list that is not a list of identifiers is 400 INVALID_REQUEST, before any storage", async () => {
  for (const valueStreamIds of ["VS1", [], [1], [""]]) {
    const { app, appels } = await monterRefusant();
    const r = await appeler(app, "POST", BASE, "lead-a", corpsRelease({ name: "R1", valueStreamIds }));
    assert.equal(r.statut, 400, JSON.stringify(valueStreamIds));
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
    assert.deepEqual(appels, []);
    await app.close();
  }
});

test("Scenario \"Display name too long\": 41 characters are 400 TEXT_REFUSED with the field, the count 41 and the limit 40, on creation and on edition", async () => {
  for (const [methode, url] of [["POST", BASE], ["PUT", BASE + "/release-synthetique-1"]] as const) {
    const { app, appels, journal } = await monterRefusant();
    const r = await appeler(app, methode, url, "lead-a", corpsRelease({ name: quarante(41) }));
    assert.equal(r.statut, 400, methode);
    assert.equal(r.corps.error, "TEXT_REFUSED");
    assert.equal(r.corps.field, "name");
    assert.equal(r.corps.count, 41);
    assert.equal(r.corps.limit, 40);
    assert.ok(!r.brut.includes(quarante(10)), "the name is echoed");
    assert.ok(!journal.texte().includes(quarante(10)), "the name is logged");
    assert.deepEqual(appels, []);
    await app.close();
  }
});

test("Scenario \"Spaces at both ends\": 40 characters preceded and followed by two spaces are accepted by the control (counted after trimming)", async () => {
  const { app } = await monterRefusant();
  const r = await appeler(app, "POST", BASE, "lead-a", corpsRelease({ name: "  " + quarante(40) + "  " }));
  assert.ok(nonRefuse(r.statut, r.corps), `refused: ${r.brut}`);
  await app.close();
});

test("a display name of 40 Unicode characters outside the basic plane is accepted: the count is of characters, not of code units", async () => {
  const { app } = await monterRefusant();
  const r = await appeler(app, "POST", BASE, "lead-a", corpsRelease({ name: "😀".repeat(40) }));
  assert.ok(nonRefuse(r.statut, r.corps), `refused: ${r.brut}`);
  const trop = await appeler(app, "POST", BASE, "lead-a", corpsRelease({ name: "😀".repeat(41) }));
  assert.equal(trop.corps.count, 41);
  await app.close();
});

test("Scenario \"Product name too long\": 61 characters are 400 TEXT_REFUSED with the count 61 and the limit 60, 60 are accepted; same for a value stream", async () => {
  for (const [url, corps] of [[ORG + "/products", (n: number) => ({ name: "é".repeat(n) })], [ORG + "/products/p1/value-streams", (n: number) => ({ name: "é".repeat(n) })]] as const) {
    const { app, appels, journal } = await monterRefusant();
    const r = await appeler(app, "POST", url, "admin-a", corps(61));
    assert.equal(r.statut, 400, url);
    assert.equal(r.corps.error, "TEXT_REFUSED");
    assert.equal(r.corps.field, "name");
    assert.equal(r.corps.count, 61);
    assert.equal(r.corps.limit, 60);
    assert.ok(!r.brut.includes("ééé") && !journal.texte().includes("ééé"), "the name is echoed or logged");
    assert.deepEqual(appels, []);
    const juste = await appeler(app, "POST", url, "admin-a", corps(60));
    assert.ok(nonRefuse(juste.statut, juste.corps), `60 refused: ${juste.brut}`);
    await app.close();
  }
});

const REFUSES: Array<[string, string, string, (nom: string) => unknown, string]> = [
  ["Sensitive name", "POST", BASE, (nom) => corpsRelease({ name: nom }), SENSIBLE],
  ["Sensitive name in a product", "POST", ORG + "/products", (nom) => ({ name: nom }), SENSIBLE],
  ["Ticket key", "POST", ORG + "/products/p1/value-streams", (nom) => ({ name: nom }), "PROJ-1234"],
  ["Ticket key in a release", "POST", BASE, (nom) => corpsRelease({ name: nom }), "release PROJ-1234"],
  ["E-mail address", "POST", ORG + "/products", (nom) => ({ name: nom }), "agnes.dupont@example.org"],
  ["E-mail address in a release", "PUT", BASE + "/release-synthetique-1", (nom) => corpsRelease({ name: nom }), "agnes.dupont@example.org"],
  ["Sensitive name renaming", "PUT", ORG + "/products/p1", (nom) => ({ name: nom }), "Equipe " + SENSIBLE],
];

test("Scenarios \"Sensitive name\", \"Ticket key\" and \"E-mail address\": 400 TEXT_REFUSED with the field and the reason, the text never echoed nor logged, nothing stored", async () => {
  for (const [nom, methode, url, corps, texte] of REFUSES) {
    const { app, appels, journal } = await monterRefusant();
    const utilisateur = url.startsWith(ORG) ? "admin-a" : "lead-a";
    const r = await appeler(app, methode as "POST", url, utilisateur, corps(texte));
    assert.equal(r.statut, 400, nom);
    assert.equal(r.corps.error, "TEXT_REFUSED", nom);
    assert.equal(r.corps.field, "name", nom);
    assert.ok(typeof r.corps.reason === "string" && r.corps.reason.length > 0, `${nom}: no reason`);
    for (const motif of [SENSIBLE, "PROJ-1234", "agnes.dupont", "@example.org"]) {
      assert.ok(!r.brut.includes(motif), `${nom}: the answer holds the matched text`);
      assert.ok(!journal.texte().includes(motif), `${nom}: the log holds the matched text`);
    }
    assert.deepEqual(appels, [], nom);
    await app.close();
  }
});

test("a refused role is decided before the control of the free names: lead-a writing a product with a sensitive name is 403 ROLE_REQUIRED", async () => {
  const { app } = await monterRefusant();
  const r = await appeler(app, "POST", ORG + "/products", "lead-a", { name: SENSIBLE });
  assert.equal(r.statut, 403);
  assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" });
  await app.close();
});
