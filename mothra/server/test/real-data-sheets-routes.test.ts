// masking-optional D4, through the routes: on real data a stored sheet of a kind that is not open is neither read, changed, reviewed nor
// published, and the stored row is left as it was. Storage double, fake access, invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const DATE = "2026-10-05";
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const TEXT = { text: "Stored text.", lang: "en" as const };
const author = { "x-mothra-user": "agile-lead-1" };
const reviewer = { "x-mothra-user": "agile-lead-2" };

async function mount(chart: string, state: "draft" | "reviewed" | "published") {
  const depot = new DepotMemoire();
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

const CASES = [
  ["GET a draft", "draft", "GET", "", author, undefined],
  ["GET a published sheet", "published", "GET", "", author, undefined],
  ["PATCH a draft", "draft", "PATCH", "", author, { effect: { text: "Another text.", lang: "en" } }],
  ["review a draft", "draft", "POST", "/review", reviewer, readContent()],
  ["publish a reviewed sheet", "reviewed", "POST", "/publish", author, undefined],
] as const;

for (const chart of ["lead_cycle_h5", "epic_governance_wait", "wip_age", "wip_cycle_time"]) {
  for (const [name, state, method, suffix, headers, payload] of CASES) {
    test(`real data, ${chart}, ${name}: 404, nothing read, the stored row unchanged`, async () => {
      const { app, depot, acces, id } = await mount(chart, state);
      const before = structuredClone(depot.fiches.get(id));
      const response = await app.inject({ method, url: `/api/sheets/${id}${suffix}`, headers, ...(payload === undefined ? {} : { payload }) });
      await app.close();
      assert.equal(response.statusCode, 404, response.body);
      assert.deepEqual(response.json(), { error: "NOT_FOUND" });
      assert.deepEqual(depot.fiches.get(id), before);
      assert.deepEqual(acces.appels, []);
    });
  }
}
