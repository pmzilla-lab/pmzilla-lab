// Unit test of the backlog panel on real data (R-1117, decision of the author, 27/12, until R-1123): the panel is closed, its view not read.
// The view is not in the served views of GET /api/views/:view, on either dataset (UNKNOWN_VIEW); the real dataset asks the access key of the
// start (masking-optional D5).
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";
import Fastify from "fastify";

import type { AccesVues } from "../src/db/acces.ts";
import { demarrer } from "../src/demarrage.ts";
import { createBacklogReader } from "../src/fiches/backlog.ts";
import { enregistrerTableaux, ROUTE_BACKLOG_AGE } from "../src/routes/tableaux.ts";
import { CHEMIN_CONTRAT, contrat, envMinimal } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

async function panel(dataset: "real" | "synthetic") {
  const read: string[] = [];
  const views: AccesVues = {
    async lireVue(view) {
      read.push(view.name);
      return [];
    },
  };
  const mode = { jeu: dataset };
  const app = Fastify();
  enregistrerTableaux(app, {
    calculerTableau: async () => {
      throw new Error("not under test");
    },
    mode,
    readBacklog: createBacklogReader({ acces: views, contrat, lireSeuil: async () => null, identifiantEquipe, mode }),
    aujourdhui: () => "2026-10-05",
  });
  const response = await app.inject({ method: "GET", url: ROUTE_BACKLOG_AGE });
  await app.close();
  return { response, read };
}

test("Backlog panel on real data: closed, its view not read", async () => {
  const { response, read } = await panel("real");
  assert.deepEqual([response.statusCode, response.json()], [404, { error: "NOT_FOUND" }]);
  assert.deepEqual(read, []);
});

test("Backlog panel on synthetic data: served", async () => {
  const { response, read } = await panel("synthetic");
  assert.equal(response.statusCode, 200, response.body);
  assert.deepEqual(read, ["v_team_backlog_age"]);
});

async function viewRoute(dataset: "real" | "synthetic") {
  const read: string[] = [];
  let key = "";
  const { app: server } = await demarrer(envMinimal({ MOTHRA_DATASET: dataset }), {
    writeTerminal: (text) => {
      key = /#key=([A-Za-z0-9_-]+)/.exec(text)?.[1] ?? "";
    },
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => ({
      async lireVue(view) {
        read.push(view.name);
        return [];
      },
    }),
    creerStockage: () => Object.assign(new DepotMemoire(), { roleCourant: async () => "x", fermer: async () => {} }),
    lireMarqueur: async () => dataset === "synthetic",
    journal: false,
    avertir: () => {},
  });
  read.length = 0; // the start reads the team names
  const response = await server.inject({ method: "GET", url: "/api/views/v_team_backlog_age", headers: key === "" ? {} : { "x-mothra-key": key } });
  await server.close();
  return { response, read };
}

test("View route of the backlog ages on real data: not served by the route, no view read", async () => {
  const { response, read } = await viewRoute("real");
  assert.deepEqual([response.statusCode, response.json()], [404, { error: "UNKNOWN_VIEW" }]);
  assert.deepEqual(read, []);
});

test("View route of the backlog ages on synthetic data: not served by the route, no view read", async () => {
  const { response, read } = await viewRoute("synthetic");
  assert.deepEqual([response.statusCode, response.json()], [404, { error: "UNKNOWN_VIEW" }]);
  assert.deepEqual(read, []);
});
