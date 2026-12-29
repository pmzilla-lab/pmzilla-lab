// Acceptance tests of mothra-bigroom-team-labels (R-1114), the organisation route (requirements of mothra-bigroom-preparation and mothra-server), written
// before the code by the tester agent. Level U: storage doubles, invented names and identifiers.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { BaseIndisponible } from "../src/db/acces.ts";
import { DepotOrganisationMemoire, ORG, appeler, monter, motifsNoms } from "./organisation-aide.ts";

const NAME = "Atelier Test";
const A = identifiantEquipe("team-a");
const B = identifiantEquipe("team-b");
const C = identifiantEquipe("team-c");
type Team = { id: string; name?: string; teamNumber?: number; valueStreamId: string | null };

async function mount({ open = true, admin = "admin-a", names = { [A]: NAME } as Record<string, string>, numbers = { [A]: 3, [B]: 1, [C]: 2 } } = {}) {
  const depot = new DepotOrganisationMemoire();
  depot.equipesVues = new Set([A, B, C]);
  depot.numbers.stored = new Map(Object.entries(numbers));
  const m = await monter({ administrateur: admin, organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => open, nom: (id: string) => names[id] } } });
  return { ...m, depot };
}

async function read(app: Awaited<ReturnType<typeof mount>>["app"], admin = "admin-a") {
  const r = await appeler(app, "GET", ORG, admin);
  assert.equal(r.statut, 200, r.brut);
  return { teams: r.corps.teams as Team[], raw: r.brut };
}
const byId = (teams: Team[], id: string) => teams.find((t) => t.id === id)!;

test("Administrator without the account role agile_lead: the number 3 and no name, the name nowhere in the answer", async () => {
  const { app } = await mount();
  const { teams, raw } = await read(app);
  assert.deepEqual(byId(teams, A), { id: A, teamNumber: 3, valueStreamId: null });
  assert.ok(!raw.includes(NAME));
  await app.close();
});

test("Administrator with the account role agile_lead: the teams by their name, their entries with no number", async () => {
  const names = { [A]: NAME, [B]: "Atelier Deux", [C]: "Atelier Trois" };
  const { app } = await mount({ admin: "admin-lead", names });
  const { teams } = await read(app, "admin-lead");
  for (const id of [A, B, C]) assert.deepEqual(byId(teams, id), { id, name: names[id], valueStreamId: null });
  await app.close();
});

test("Setting closed: a number and no name for each team, whatever the roles", async () => {
  for (const admin of ["admin-a", "admin-lead"]) {
    const { app } = await mount({ open: false, admin });
    const { teams, raw } = await read(app, admin);
    assert.deepEqual(teams.map((t) => t.teamNumber).sort(), [1, 2, 3], admin);
    assert.ok(teams.every((t) => !("name" in t)) && !raw.includes(NAME), admin);
    await app.close();
  }
});

test("Name missing with names on: that team has the number 2, the others their name only", async () => {
  const { app } = await mount({ admin: "admin-lead", names: { [A]: NAME, [B]: "Atelier Deux" } });
  const { teams } = await read(app, "admin-lead");
  assert.deepEqual(byId(teams, C), { id: C, teamNumber: 2, valueStreamId: null });
  for (const id of [A, B]) assert.equal(byId(teams, id).teamNumber, undefined);
  await app.close();
});

test("Order of the teams: team 1 attached, 3 and 2 not, the answer lists 2, 3, 1", async () => {
  const { app, depot } = await mount({ open: false, numbers: { [A]: 1, [B]: 3, [C]: 2 } });
  depot.produits.push({ id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v1", name: "VS1", retired: false, teams: [A] }] });
  assert.deepEqual((await read(app)).teams.map((t) => t.teamNumber), [2, 3, 1]);
  await app.close();
});

test("Number storage unavailable: 503 DATABASE_UNAVAILABLE, no identifier and no name in the answer or the log", async () => {
  const { app, depot, journal } = await mount({ admin: "admin-lead", names: { [A]: NAME } });
  depot.numbers.failure = new BaseIndisponible();
  const r = await appeler(app, "GET", ORG, "admin-lead");
  assert.equal(r.statut, 503, r.brut);
  assert.deepEqual(r.corps, { error: "DATABASE_UNAVAILABLE" });
  for (const secret of [A, B, C, NAME]) assert.ok(!(r.brut + journal.texte()).includes(secret), secret);
  await app.close();
});
