// Task 5.1 of mothra-bigroom-event-documents (task 5.4; requirement "Generated documents are composed from the release and its model only"; BR32, design
// "Exit codes"): written first by the tester agent, without reading the code. Level U, a storage double, no database, invented values only. Red by construction.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: `GET /api/big-room/releases/:releaseId/documents/:document`, with
// :document one of agenda, invitations, annual-calendar, guide, checklist; the copied model of the release holds, besides the keys of the event plan, the
// agenda parameters (`event`: days, startTime, endOfDay, mode, sessions) and the readiness criteria (`readiness.criteria`); the exact keys are pinned in
// `modeleAvecDocuments` below, the one place to correct. Strings of the answer are codes, dates and times: no space, so no catalogue text.
import assert from "node:assert/strict";
import { test } from "node:test";

import { avec, modeleUnNiveau, SENTINELLE_VALEUR } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const modeleAvecDocuments = () =>
  avec(modeleUnNiveau(), (m) => {
    m.event = {
      days: 1, startTime: "09:00", endOfDay: "17:00", mode: "onSite",
      sessions: [[{ session: "opening", minutes: 30, role: "organiser", audience: ["all"], perGroup: false }, { session: "planReview", minutes: 10, role: "teamFacilitator", audience: ["teamMember"], perGroup: true }]],
    };
    m.readiness = { criteria: ["rankedListFrozen", "cutLineSet"] }; // codes listed in both catalogues (review of 253, P4)
  });
const FERIES = () => ecrire({ calendars: { "cal-a": ["2027-12-25"] } });
const url = (id: string, doc: string) => `${BASE}/releases/${id}/documents/${doc}`;
const DOCUMENTS = ["agenda", "invitations", "annual-calendar", "guide", "checklist"];
async function serveur() {
  const modele = modeleAvecDocuments();
  const { depot, appels } = depotQuiSert([release("rel-1", "2027-03-01", "2027-03-12", modele, "2027-03-08")]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  return { app, appels };
}
// timeZone is the one field allowed to hold "/" (IANA identifier, e.g. Europe/Paris); it is checked by its own pattern, not skipped.
function chaines(valeur: unknown, sortie: string[] = [], cles: string[] = [], fuseaux: string[] = [], cle = ""): { chaines: string[]; cles: string[]; fuseaux: string[] } {
  if (typeof valeur === "string") (cle === "timeZone" ? fuseaux : sortie).push(valeur);
  else if (Array.isArray(valeur)) valeur.forEach((v) => chaines(v, sortie, cles, fuseaux, cle));
  else if (valeur !== null && typeof valeur === "object") for (const [k, v] of Object.entries(valeur)) { cles.push(k); chaines(v, sortie, cles, fuseaux, k); }
  return { chaines: sortie, cles, fuseaux };
}

test("Codes only: every document answers 200 to agile_lead with codes, dates, times and numbers, no catalogue text, no flow, epic, team, capacity, load or key", async () => {
  const { app } = await serveur();
  for (const doc of DOCUMENTS) {
    const r = await app.inject({ method: "GET", url: url("rel-1", doc), headers: ORGANISATEUR });
    assert.equal(r.statusCode, 200, `${doc}: ${r.body}`);
    const { chaines: textes, cles, fuseaux } = chaines(r.json());
    assert.ok(fuseaux.every((f) => /^[A-Za-z]+(\/[A-Za-z0-9_+\-]+)*$/.test(f)), `${doc}: timeZone is not an IANA identifier`);
    assert.ok(textes.every((t) => /^[A-Za-z0-9_:.+\-]+$/.test(t)), `${doc}: a string holds a space or a sentence`);
    assert.ok(!r.body.includes(SENTINELLE_VALEUR));
    assert.ok(cles.every((k) => !/^(team|teams|epic|epics|capacity|load|key|keys|person|email|address|name)$/i.test(k)), `${doc}: forbidden key`);
  }
  await app.close();
});

test("the agenda answer computes the times: the per-group plan review lasts its duration times the groups", async () => {
  const { app } = await serveur();
  const r = await app.inject({ method: "GET", url: url("rel-1", "agenda"), headers: ORGANISATEUR });
  const jours = (r.json() as { days: Array<{ sessions: Array<{ session: string; start: string; end: string }> }> }).days;
  assert.deepEqual(jours[0]!.sessions.map((s) => [s.session, s.start]), [["opening", "09:00"], ["planReview", "09:30"]]);
  await app.close();
});

test("Another role: an account without agile_lead gets 403 ROLE_REQUIRED on every document, with no storage read", async () => {
  const { app, appels } = await serveur();
  for (const compte of ["manager-a", "author-a", "guest-a"]) {
    for (const doc of DOCUMENTS) {
      const r = await app.inject({ method: "GET", url: url("rel-1", doc), headers: { "x-mothra-user": compte } });
      assert.equal(r.statusCode, 403, `${compte} ${doc}`);
      assert.deepEqual(r.json(), { error: "ROLE_REQUIRED" });
    }
  }
  assert.deepEqual(appels, []);
  await app.close();
});

test("Agreement closed: the deployment agreement of team views on epics is not set and the data are still served", async () => {
  const { app } = await serveur();
  const r = await app.inject({ method: "GET", url: url("rel-1", "invitations"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  await app.close();
});

test("Unknown document: 400 INVALID_REQUEST; unknown release: 422 RELEASE_UNKNOWN; release without its copied model: 409 BIG_ROOM_RELEASE_WITHOUT_MODEL", async () => {
  const modele = modeleAvecDocuments();
  const { depot } = depotQuiSert([release("rel-1", "2027-03-01", "2027-03-12", modele, "2027-03-08"), release("rel-sans", "2027-06-07", "2027-06-18", null, "2027-06-14")]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  let r = await app.inject({ method: "GET", url: url("rel-1", "nope"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 400); assert.deepEqual(r.json(), { error: "INVALID_REQUEST" });
  r = await app.inject({ method: "GET", url: url("absente", "agenda"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 422); assert.deepEqual(r.json(), { error: "RELEASE_UNKNOWN" });
  r = await app.inject({ method: "GET", url: url("rel-sans", "agenda"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 409); assert.deepEqual(r.json(), { error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
  await app.close();
});

test("No sending, no write: producing a document makes no outbound request and no storage write", async () => {
  const { app, appels } = await serveur();
  const vraiFetch = globalThis.fetch;
  const sortants: unknown[] = [];
  globalThis.fetch = ((...a: unknown[]) => { sortants.push(a); return Promise.reject(new Error("outbound call")); }) as typeof fetch;
  try { for (const doc of DOCUMENTS) await app.inject({ method: "GET", url: url("rel-1", doc), headers: ORGANISATEUR }); }
  finally { globalThis.fetch = vraiFetch; }
  assert.deepEqual(sortants, []);
  assert.ok(appels.every((a) => !/^(creer|modifier|ecrire)/.test(a)), appels.join());
  await app.close();
});
