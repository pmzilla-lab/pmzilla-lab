// R-1117, decision of the author, 27/12: on real data the backlog panel is closed, so no figure of it leaves the server; the synthetic
// dataset is unchanged. R-1123 reopens it. Run through the started server, whatever the place of the closing. Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { demarrer } from "../src/demarrage.ts";
import { CHEMIN_CONTRAT, envMinimal } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const ROW = { team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items: 7919, age_mean_days: 420, age_median_days: 400, items_over_year: 6007, share_percent: 75.86 };
const FIGURES = [7919, 420, 400, 6007, 75.86];
const QUERIES = ["", "?team=" + identifiantEquipe("team-a")];

async function panel(dataset: "real" | "synthetic", query: string) {
  const read: string[] = [];
  let key = "";
  const { app } = await demarrer(envMinimal({ MOTHRA_DATASET: dataset }), {
    writeTerminal: (text) => {
      key = /#key=([A-Za-z0-9_-]+)/.exec(text)?.[1] ?? "";
    },
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => ({
      async lireVue(view) {
        read.push(view.name);
        if (view.name !== "v_team_backlog_age") return [];
        return [ROW];
      },
    }),
    creerStockage: () => Object.assign(new DepotMemoire(), { roleCourant: async () => "x", fermer: async () => {} }),
    lireMarqueur: async () => dataset === "synthetic",
    journal: false,
    avertir: () => {},
  });
  read.length = 0; // the start reads the team names
  const response = await app.inject({ method: "GET", url: "/api/dashboards/backlog_age" + query, headers: key === "" ? {} : { "x-mothra-key": key } });
  await app.close();
  return { response, read };
}

test("Backlog panel closed on real data: refused, the view not read, no team and no figure in the answer", async () => {
  for (const query of QUERIES) {
    const { response, read } = await panel("real", query);
    assert.deepEqual([response.statusCode, response.json()], [404, { error: "NOT_FOUND" }], query);
    assert.deepEqual(read, [], query);
    for (const leak of [identifiantEquipe("team-a"), ...FIGURES.map(String)]) assert.ok(!response.body.includes(leak), `${query} ${leak}: ${response.body}`);
  }
});

test("Backlog panel on synthetic data unchanged: served, its view read", async () => {
  for (const query of QUERIES) {
    const { response, read } = await panel("synthetic", query);
    assert.equal(response.statusCode, 200, response.body);
    assert.equal(response.json().dataset, "synthetic");
    assert.deepEqual(read, ["v_team_backlog_age"], query);
  }
});
