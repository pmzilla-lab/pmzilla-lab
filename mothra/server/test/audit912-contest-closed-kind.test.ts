// Audit R-912, I7: on real data, a contest of a published sheet of a closed kind answers as its reading does: 404, nothing written.
// Storage double, fake access, invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

class ContestMemory extends DepotMemoire {
  written = 0;
  async addContest(entry: object) {
    this.written++;
    return { ...entry, id: "c1", date: "2026-10-05" };
  }
  async listContests() {
    return [];
  }
  async closeContest() {
    return false;
  }
}

const DATE = "2026-10-05";
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const TEXT = { text: "Stored text.", lang: "en" as const };
const author = { "x-mothra-user": "agile-lead-1" };
const reviewer = { "x-mothra-user": "agile-lead-2" };

async function mount(chart: string, state: "draft" | "reviewed" | "published") {
  const depot = new ContestMemory();
  const id = await depot.creer({ chart: chart as never, scope: SCOPE, dataDate: DATE, createdBy: "agile-lead-1", managementQuestion: "predictability", effect: TEXT, cause: TEXT });
  const stored = depot.fiches.get(id)!;
  stored.state = state;
  if (state === "published") {
    stored.published = { content: { method: { fingerprint: "f", version: 1 } }, fingerprint: "f", publishedBy: "agile-lead-1", publishedOn: DATE, version: 1 } as never;
  }
  const acces = new AccesFictif([]);
  const calcul = creerCalculCorps({ acces, contrat, seuil: null, depot, identifiantEquipe, mode: { jeu: "real" } } as never);
  const { app } = construireServeur({
    contrat,
    acces,
    journal: false,
    fiches: {
      depot,
      calculerCorps: calcul.calculerCorps,
      verifierCreation: calcul.verifierCreation,
      verifierLecture: calcul.verifierLecture,
      motifsNoms: [],
      aujourdhui: () => "2026-11-12",
    },
  });
  return { app, depot, acces, id };
}

test("real data, a contest of a published wip_age sheet: 404, nothing written", async () => {
  const { app, depot, id } = await mount("wip_age", "published");
  const response = await app.inject({ method: "POST", url: `/api/sheets/${id}/versions/1/contests`, headers: reviewer, payload: { reason: "data_error", text: "Invented contest." } });
  await app.close();
  assert.equal(response.statusCode, 404, response.body);
  assert.equal(depot.written, 0);
});
