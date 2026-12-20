// Review P1 (Argus, 77934801a): the reduced response schema must still OMIT a count carried by a team point, ordinary or gap (no_data),
// never refuse the whole answer (500). Real mode registration, the service entry replaced by the identity so only the serializer acts.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat } from "./aide.ts";

const SENTINELLE_COMPTE = 6173;
const REEL: ModeDonnees = { jeu: "real", comptesAutorises: false };

const accesVide = { async lireVue() { return []; } };

async function repondre(points: unknown[]) {
  const reponse = { threshold: 5, dataDate: "2026-10-05", product: [], teams: [{ teamId: "abcd", points }] };
  const { app } = construireServeur({
    contrat,
    acces: accesVide,
    reglageSeuil: null,
    journal: false,
    tableaux: {
      calculerTableau: async () => reponse as never,
      mode: REEL,
      servir: (r) => r as never,
    },
  });
  const r = await app.inject({ method: "GET", url: "/api/dashboards/lead_cycle" });
  await app.close();
  return r;
}

const compte = { state: "value", value: SENTINELLE_COMPTE };
const ordinaire = { quarter: "2026-Q3", lead: { state: "value", value: 15 }, cycle: { state: "insufficient_sample" }, items: compte };

test("gap series, reduced schema: a count on an ordinary team point is omitted from the point, the answer stays 200", async () => {
  const r = await repondre([ordinaire]);
  assert.equal(r.statusCode, 200);
  assert.ok(!r.body.includes('"items"'));
  assert.ok(!r.body.includes(String(SENTINELLE_COMPTE)));
  const point = (r.json() as { teams: { points: Record<string, unknown>[] }[] }).teams[0].points[0];
  assert.deepEqual(point, { quarter: "2026-Q3", lead: { state: "value", value: 15 }, cycle: { state: "insufficient_sample" } });
});

test("gap series, reduced schema: a count on a no_data team point is omitted from the point, the answer stays 200", async () => {
  const r = await repondre([ordinaire, { quarter: "2026-Q4", state: "no_data", items: compte }]);
  assert.equal(r.statusCode, 200);
  assert.ok(!r.body.includes('"items"'));
  assert.ok(!r.body.includes(String(SENTINELLE_COMPTE)));
  const points = (r.json() as { teams: { points: Record<string, unknown>[] }[] }).teams[0].points;
  assert.equal(points.length, 2);
  assert.deepEqual(points[1], { quarter: "2026-Q4", state: "no_data" });
});
