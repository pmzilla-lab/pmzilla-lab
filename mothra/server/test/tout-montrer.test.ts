// masking-optional, slice 1 (D3): with no setting recorded, every count is served as the view gives it, `threshold` is null, NULL is no_data.
// Synthetic dataset, fake access, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { preparer } from "../src/demarrage.ts";
import { AccesFictif, CHEMIN_CONTRAT, envMinimal, ligneStatut } from "./aide.ts";

// The storage of a start with no recorded setting of the small numbers: no row, so masking is off. Without this double the real storage is
// mounted, and with no database the setting is unreadable (503, masking-optional D6).
const noSetting = () => ({ readSmallNumbers: async () => null, writeSmallNumbers: async () => {}, fermer: async () => {} }) as never;

test("counts of 0, 1 and 4 are value cells, the threshold is null and no cell is masked", async () => {
  const acces = new AccesFictif([ligneStatut("Team A", 0), ligneStatut("Team B", 1), ligneStatut("Team C", 4)]);
  const { app } = preparer(envMinimal(), { cheminContrat: CHEMIN_CONTRAT, creerAcces: () => acces, creerStockage: noSetting, journal: false, avertir: () => {} });
  const reponse = await app.inject({ method: "GET", url: "/api/views/v_team_status" });
  await app.close();
  assert.equal(reponse.statusCode, 200);
  const corps = reponse.json() as { threshold: unknown; rows: Array<{ tickets: unknown }> };
  assert.equal(corps.threshold, null);
  assert.deepEqual(
    corps.rows.map((l) => l.tickets).sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b))),
    [0, 1, 4].map((value) => ({ state: "value", value })),
  );
  assert.ok(!reponse.body.includes("masked"));
});

test("a NULL count of a view is no_data, never 0", async () => {
  const acces = new AccesFictif([ligneStatut("Team A", null)]);
  const { app } = preparer(envMinimal(), { cheminContrat: CHEMIN_CONTRAT, creerAcces: () => acces, creerStockage: noSetting, journal: false, avertir: () => {} });
  const reponse = await app.inject({ method: "GET", url: "/api/views/v_team_status" });
  await app.close();
  assert.deepEqual((reponse.json() as { rows: Array<{ tickets: unknown }> }).rows[0].tickets, { state: "no_data" });
});
