// Task 3.29 of mothra-bigroom-release-calendar, row U3 (task 3.17; requirements "A team seen in the import belongs to at most one value stream" and "Team
// names on the organisation page follow the setting reserved to the account role agile_lead", BR45, R-20261205-22): written first by the tester agent,
// without reading the code. Level U. Synthetic team identifiers team-a, team-b, team-c (seen in the import) and team-z (not seen); the synthetic name of
// team-a is "Equipe Synthetique A". Scenarios: Move a team, Unknown team, Administrator without / with the account role agile_lead, Setting closed.
import assert from "node:assert/strict";
import { test } from "node:test";

import { DepotOrganisationMemoire, ORG, appeler, monter, motifsNoms } from "./organisation-aide.ts";

const NOM = "Equipe Synthetique A";
type Equipe = { id: string; name?: string; valueStreamId: string | null };

async function avecProduit(ouvert: boolean, administrateur = "admin-a") {
  const depot = new DepotOrganisationMemoire();
  depot.produits.push({ id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v1", name: "VS1", retired: false, teams: [] }, { id: "v2", name: "VS2", retired: false, teams: [] }] });
  const m = await monter({ administrateur, organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => ouvert, nom: (t: string) => (t === "team-a" ? NOM : undefined) } } });
  return { ...m, depot, admin: administrateur };
}
const equipes = (corps: Record<string, unknown>) => corps.teams as Equipe[];

test("a team seen in the import is attached to a value stream by its identifier", async () => {
  const { app, depot } = await avecProduit(false);
  const r = await appeler(app, "PUT", `${ORG}/teams/team-a`, "admin-a", { valueStreamId: "v1" });
  assert.equal(r.statut, 200, r.brut);
  assert.deepEqual(depot.produits[0]?.valueStreams[0]?.teams, ["team-a"]);
  await app.close();
});

test("Scenario \"Move a team\": team A attached to VS1 then to VS2 belongs to VS2 only", async () => {
  const { app, depot } = await avecProduit(false);
  await appeler(app, "PUT", `${ORG}/teams/team-a`, "admin-a", { valueStreamId: "v1" });
  const r = await appeler(app, "PUT", `${ORG}/teams/team-a`, "admin-a", { valueStreamId: "v2" });
  assert.equal(r.statut, 200, r.brut);
  assert.deepEqual(depot.produits[0]?.valueStreams[0]?.teams, []);
  assert.deepEqual(depot.produits[0]?.valueStreams[1]?.teams, ["team-a"]);
  const lu = await appeler(app, "GET", ORG, "admin-a");
  assert.equal(equipes(lu.corps).find((t) => t.id === "team-a")?.valueStreamId, "v2");
  await app.close();
});

test("Scenario \"Unknown team\": an identifier absent from the teams seen in the import is 422 TEAM_UNKNOWN, nothing stored, the identifier not echoed", async () => {
  const { app, depot } = await avecProduit(false);
  const r = await appeler(app, "PUT", `${ORG}/teams/team-z`, "admin-a", { valueStreamId: "v1" });
  assert.equal(r.statut, 422);
  assert.deepEqual(r.corps, { error: "TEAM_UNKNOWN" });
  assert.ok(!r.brut.includes("team-z"));
  assert.deepEqual(depot.ecritures, []);
  await app.close();
});

test("a team name typed by hand is refused: the body names no team name, an undeclared field is 400 INVALID_REQUEST", async () => {
  const { app, depot } = await avecProduit(true);
  const r = await appeler(app, "PUT", `${ORG}/teams/team-a`, "admin-a", { valueStreamId: "v1", name: "Equipe tapee" });
  assert.equal(r.statut, 400);
  assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
  assert.deepEqual(depot.ecritures, []);
  await app.close();
});

test("the unattached teams come first on the page", async () => {
  const { app } = await avecProduit(false);
  await appeler(app, "PUT", `${ORG}/teams/team-a`, "admin-a", { valueStreamId: "v1" });
  const lu = await appeler(app, "GET", ORG, "admin-a");
  const ordre = equipes(lu.corps).map((t) => t.valueStreamId === null);
  assert.deepEqual(ordre, [...ordre].sort((a, b) => Number(b) - Number(a)), "attached teams listed before an unattached one");
  assert.equal(equipes(lu.corps).length, 3);
  await app.close();
});

test("Scenario \"Administrator without the account role agile_lead\": the setting is open, the teams are shown by their opaque identifier only", async () => {
  const { app } = await avecProduit(true, "admin-a");
  const lu = await appeler(app, "GET", ORG, "admin-a");
  assert.equal(lu.statut, 200);
  assert.ok(!lu.brut.includes(NOM), "a team name reached an administrator without agile_lead");
  for (const t of equipes(lu.corps)) assert.equal(t.name, undefined, t.id);
  await app.close();
});

test("Scenario \"Administrator with the account role agile_lead\": the setting is open, the teams are shown by their name", async () => {
  const { app } = await avecProduit(true, "admin-lead");
  const lu = await appeler(app, "GET", ORG, "admin-lead");
  assert.equal(lu.statut, 200, lu.brut);
  assert.equal(equipes(lu.corps).find((t) => t.id === "team-a")?.name, NOM);
  await app.close();
});

test("Scenario \"Setting closed\": the teams are shown by their opaque identifier, whatever the roles of the account", async () => {
  for (const administrateur of ["admin-a", "admin-lead"]) {
    const { app } = await avecProduit(false, administrateur);
    const lu = await appeler(app, "GET", ORG, administrateur);
    assert.ok(!lu.brut.includes(NOM), administrateur);
    for (const t of equipes(lu.corps)) assert.equal(t.name, undefined, `${administrateur} ${t.id}`);
    await app.close();
  }
});
