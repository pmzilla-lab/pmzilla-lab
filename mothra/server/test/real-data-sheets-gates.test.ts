// R-814, end-of-slice review of slice 2, finding P3 (masking-optional D4, scenario "Kind not validated"): on real data the publication and the
// correction of a kind that is not open are refused by their own gate. The body of a sheet is a double that would answer, so that only the gate of the
// route refuses: without its call the test is red. Storage double, fake access, invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

const DATE = "2026-10-05";
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const TEXT = { text: "Stored text.", lang: "en" as const };
const author = { "x-mothra-user": "agile-lead-1" };

class Storage extends DepotMemoire {
  async listContests(sheet: string) {
    return [{ id: "1", sheet, contester: "agile-lead-2", role: "agile_lead", reason: "data_error" as const, text: "Contest.", date: DATE }];
  }
  async addContest(): Promise<never> {
    throw new Error("not in this test");
  }
  async closeContest(): Promise<never> {
    throw new Error("not in this test");
  }
}

for (const chart of ["lead_cycle_h5", "epic_governance_wait", "wip_age", "wip_cycle_time"]) {
  for (const [action, state, suffix] of [["publish", "reviewed", "/publish"], ["correct", "published", "/corrections"]] as const) {
    test(`real data, ${chart}, ${action}: refused by the gate with 404 NOT_FOUND, no view read, nothing written`, async () => {
      const depot = new Storage();
      const id = await depot.creer({ chart: chart as never, scope: SCOPE, dataDate: DATE, createdBy: "agile-lead-1", managementQuestion: "predictability", effect: TEXT, cause: TEXT });
      const stored = depot.fiches.get(id)!;
      stored.state = state;
      if (state === "published") {
        stored.published = { content: { method: { fingerprint: "f", version: 1 } }, fingerprint: "f", publishedBy: "agile-lead-1", publishedOn: DATE, version: 1 } as never;
      }
      const access = new AccesFictif([]);
      const real = creerCalculCorps({ acces: access, contrat, seuil: null, depot, identifiantEquipe, mode: { jeu: "real" } } as never);
      const { app } = construireServeur({
        contrat,
        acces: access,
        journal: false,
        fiches: {
          depot,
          calculerCorps: async () => corpsSynthetique(),
          verifierCreation: real.verifierCreation,
          verifierPublication: real.verifierPublication,
          motifsNoms: [],
          aujourdhui: () => "2026-11-12",
        },
      });
      const before = structuredClone([...depot.fiches]);
      const response = await app.inject({ method: "POST", url: "/api/sheets/" + id + suffix, headers: author });
      await app.close();
      assert.equal(response.statusCode, 404, response.body);
      assert.deepEqual(response.json(), { error: "NOT_FOUND" });
      assert.deepEqual([...depot.fiches], before);
      assert.deepEqual(access.appels, []);
    });
  }
}
