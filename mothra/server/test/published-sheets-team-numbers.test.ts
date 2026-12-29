// Acceptance tests of mothra-bigroom-team-labels (R-1114), the list of published sheets on the lasting team number (requirement of mothra-server), written
// before the code by the tester agent. Level U: storage doubles, invented identifiers. The stored numbers (7 and 3) are ones that no order of sheets gives.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { BaseIndisponible } from "../src/db/acces.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { DepotOrganisationMemoire, motifsNoms } from "./organisation-aide.ts";

const A = identifiantEquipe("team-a");
const B = identifiantEquipe("team-b");
const CHART = "lead_cycle_h1";
const URL_LIST = "/api/sheets?state=published&chart=" + CHART;
const TEXT = { text: "Stored text.", lang: "en" as const };

function mount() {
  const sheets = new DepotMemoire();
  sheets.utilisateurs.add("admin-a");
  sheets.roles.set("admin-a", ["admin"]);
  sheets.numbers.stored = new Map([[A, 7], [B, 3]]);
  const organisation = new DepotOrganisationMemoire();
  organisation.equipesVues = new Set([A, B]);
  organisation.numbers = sheets.numbers;
  const journal = journalCapture();
  const nomsEquipes = { ouvert: () => true, nom: () => "Atelier Test" };
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    journal: { level: "info", stream: journal.stream },
    lireSeuil: async () => null,
    administrateur: "admin-a",
    fiches: { depot: sheets, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-12-26", nomsEquipes },
    organisation: { depot: organisation, motifsNoms, nomsEquipes },
  } as never);
  return { app, sheets, journal };
}

async function publish(depot: DepotMemoire, team: string, publishedOn = "2026-12-21", state: "published" | "draft" = "published"): Promise<string> {
  const id = await depot.creer({ chart: CHART as never, scope: scopeFiche({ kind: "team", team }), dataDate: "2026-12-20", createdBy: "lead-a", managementQuestion: "predictability", effect: TEXT, cause: TEXT });
  const stored = depot.fiches.get(id)!;
  stored.state = state;
  if (state === "published") {
    const body = corpsSynthetique({ verdict: "confirmed" });
    stored.published = { version: 1, publishedOn, publishedBy: "lead-a", fingerprint: body.method.fingerprint, content: { ...body, effect: TEXT, cause: TEXT, managementQuestion: "predictability" } } as never;
  }
  return id;
}

async function get(app: ReturnType<typeof mount>["app"], url: string) {
  const r = await app.inject({ method: "GET", url, headers: { "x-mothra-user": "admin-a" } });
  return { status: r.statusCode, body: r.json() as Record<string, unknown>, raw: r.body };
}

async function numbersOfList(app: ReturnType<typeof mount>["app"]): Promise<Record<string, unknown>> {
  const r = await get(app, URL_LIST);
  assert.equal(r.status, 200, r.raw);
  return Object.fromEntries((r.body.sheets as Array<{ scope: string; teamNumber?: number }>).map((s) => [s.scope, s.teamNumber]));
}

test("Same number on both pages: the organisation page and the list give the same team the same number", async () => {
  const { app, sheets } = mount();
  await publish(sheets, A);
  const listed = await numbersOfList(app);
  const page = await get(app, "/api/organisation");
  assert.equal(page.status, 200, page.raw);
  const team = (page.body.teams as Array<{ id: string; teamNumber?: number }>).find((t) => t.id === A);
  assert.equal(listed[scopeFiche({ kind: "team", team: A })], 7);
  assert.equal(team?.teamNumber, 7);
  await app.close();
});

test("Sheet replaced: the oldest sheet replaced and an older draft of another team published move no number", async () => {
  const { app, sheets } = mount();
  const oldest = await publish(sheets, A);
  const olderDraft = await publish(sheets, B, "2026-12-21", "draft");
  await publish(sheets, B);
  const expected = { [scopeFiche({ kind: "team", team: A })]: 7, [scopeFiche({ kind: "team", team: B })]: 3 };
  assert.deepEqual(await numbersOfList(app), expected);
  sheets.fiches.get(oldest)!.state = "replaced";
  await publish(sheets, A, "2026-12-22");
  const draft = sheets.fiches.get(olderDraft)!;
  draft.state = "published";
  draft.published = structuredClone(sheets.fiches.get(oldest)!.published);
  assert.deepEqual(await numbersOfList(app), expected);
  await app.close();
});

test("Number storage unavailable: the list answers 503 DATABASE_UNAVAILABLE, with no identifier in the answer or the log", async () => {
  const { app, sheets, journal } = mount();
  await publish(sheets, A);
  sheets.numbers.failure = new BaseIndisponible();
  const r = await get(app, URL_LIST);
  assert.equal(r.status, 503, r.raw);
  assert.deepEqual(r.body, { error: "DATABASE_UNAVAILABLE" });
  for (const secret of [A, "Atelier Test"]) assert.ok(!(r.raw + journal.texte()).includes(secret), secret);
  await app.close();
});
