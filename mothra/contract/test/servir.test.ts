// Change masking-optional (design D3, D4): the service functions no longer reduce or refuse on real data; they set the dataset code and
// leave the team names out unless the setting is on. Synthetic objects only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { servirCorps, servirTableau, servirVue } from "../src/servir.ts";
import type { ReponseVue } from "../src/reponse.ts";
import { fiche, TROIS } from "./fiche-de-vues.ts";

const REEL = { jeu: "real" as const, afficherNoms: false };

const reponse: ReponseVue = {
  view: "v_team_status",
  threshold: null,
  columns: ["team", "tickets"],
  rows: [
    { team: "team-a", tickets: { state: "value", value: 0 } },
    { team: "team-b", tickets: { state: "value", value: 4 } },
  ],
  sources: ["flow"],
};

test("Real dataset mode: a view keeps every count and loses the team column", () => {
  const servie = servirVue(reponse, REEL);
  assert.deepEqual(servie.columns, ["tickets"]);
  assert.deepEqual(servie.rows.map((r) => (r.tickets as { value: number }).value).sort(), [0, 4]);
  assert.ok(servie.rows.every((r) => !("team" in r) && r.kind === "team"));
  assert.equal(servie.threshold, null);
});

test("Real dataset mode: a sheet body is complete, only its dataset code changes", () => {
  const corps = fiche("lead_cycle_h1", TROIS);
  assert.deepEqual(servirCorps(corps, REEL), { ...corps, dataset: "real" });
});

test("Real dataset mode: a dashboard keeps its points and drops the team names", () => {
  const point = { quarter: "2026-Q3", items: { state: "value" as const, value: 4 } };
  const entree = { teams: [{ teamId: "bbb", team: "team-b", points: [point] }, { teamId: "aaa", team: "team-a", points: [point] }] };
  const servi = servirTableau(entree as never, REEL) as unknown as { dataset: string; teams: unknown[] };
  assert.equal(servi.dataset, "real");
  assert.deepEqual(servi.teams, [{ teamId: "aaa", points: [point] }, { teamId: "bbb", points: [point] }]);
});
