// Acceptance tests of mothra-conviction-published-sheets (R-1112), requirements of mothra-server, written before the code by the tester agent.
// Level U: the route over the storage double, invented figures, names and identifiers, no database.
// Assumption the spec leaves open (one place to correct, never to weaken a test): the sheet routes receive the team names as the organisation
// page does, `fiches.nomsEquipes: { ouvert(), nom(teamId) }`; the roles come from the storage.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

const NAME = "Atelier Test";
const TEAM = identifiantEquipe("team-a");
const SCOPE = scopeFiche({ kind: "team", team: TEAM });
const TEXT = { text: "Stored text.", lang: "en" as const };
const LEAD = "lead_cycle_h1";
const OTHER = "backlog_h2";

type Entry = Record<string, unknown> & { id: string };

interface Options {
  threshold?: number | null;
  names?: boolean;
  dataset?: "real" | "synthetic";
}

function store(): DepotMemoire {
  const depot = new DepotMemoire();
  const roles: Record<string, string[]> = { "admin-a": ["admin"], "lead-a": ["agile_lead", "author"] };
  for (const [user, held] of Object.entries(roles)) {
    depot.utilisateurs.add(user);
    depot.roles.set(user, held);
  }
  return depot;
}

function mount(depot: DepotMemoire, { threshold = null, names = false, dataset = "synthetic" }: Options = {}) {
  const setting = { threshold };
  const access = new AccesFictif([]);
  const real = creerCalculCorps({ acces: access, contrat, seuil: null, depot, identifiantEquipe, mode: { jeu: dataset } } as never);
  const { app } = construireServeur({
    contrat,
    acces: access,
    journal: false,
    lireSeuil: async () => setting.threshold,
    fiches: {
      depot,
      calculerCorps: async () => corpsSynthetique(),
      verifierLecture: real.verifierLecture,
      motifsNoms: [],
      aujourdhui: () => "2026-12-26",
      nomsEquipes: { ouvert: () => names, nom: (id: string) => (id === TEAM ? NAME : undefined) },
    },
  } as never);
  return { app, setting };
}

// A sheet stored as published (frozen), or in another state.
async function sheet(depot: DepotMemoire, o: { chart?: string; scope?: string; dataDate?: string; verdict?: string; count?: number; state?: "draft" | "reviewed" | "published" } = {}): Promise<string> {
  const { chart = LEAD, scope = SCOPE, dataDate = "2026-12-20", verdict = "confirmed", count = 12, state = "published" } = o;
  const id = await depot.creer({ chart: chart as never, scope, dataDate, createdBy: "lead-a", managementQuestion: "predictability", effect: TEXT, cause: TEXT });
  const stored = depot.fiches.get(id)!;
  stored.state = state;
  if (state === "published") {
    const body = corpsSynthetique({ verdict });
    (body.method as unknown as { coverage: unknown }).coverage = { state: "value", value: count };
    stored.published = { version: 1, publishedOn: "2026-12-21", publishedBy: "lead-a", fingerprint: body.method.fingerprint, content: { ...body, effect: TEXT, cause: TEXT, managementQuestion: "predictability" } } as never;
  }
  return id;
}

async function get(app: ReturnType<typeof mount>["app"], url: string, user?: string) {
  const r = await app.inject({ method: "GET", url, headers: user === undefined ? {} : { "x-mothra-user": user } });
  return { status: r.statusCode, body: r.json() as Record<string, unknown>, raw: r.body };
}

async function list(app: ReturnType<typeof mount>["app"], chart = LEAD, user?: string): Promise<{ entries: Entry[]; raw: string; more: unknown }> {
  const r = await get(app, "/api/sheets?state=published&chart=" + chart, user);
  assert.equal(r.status, 200, r.raw);
  return { entries: r.body.sheets as Entry[], raw: r.raw, more: r.body.more };
}

const ALLOWED = ["id", "chart", "scope", "dataDate", "state", "verdict", "team", "teamNumber"];

test("Same verdict on both sides: the list and each sheet, masking off then on at 5", async () => {
  const depot = store();
  const ids = [await sheet(depot, { verdict: "confirmed" }), await sheet(depot, { verdict: "refuted", count: 4 }), await sheet(depot, { verdict: "masked" })];
  const { app, setting } = mount(depot);
  for (const threshold of [null, 5]) {
    setting.threshold = threshold;
    const { entries } = await list(app);
    assert.deepEqual(entries.map((e) => e.id).sort(), [...ids].sort());
    for (const entry of entries) assert.equal(entry.verdict, (await get(app, "/api/sheets/" + entry.id)).body.verdict, "threshold " + threshold + " sheet " + entry.id);
  }
  await app.close();
});

test("Masked verdict keeps its line: the entry is present at its date with the verdict masked", async () => {
  const depot = store();
  const id = await sheet(depot, { verdict: "masked", dataDate: "2026-12-26" });
  const { app } = mount(depot, { threshold: 5 });
  const { entries } = await list(app);
  assert.deepEqual(entries.map((e) => [e.id, e.dataDate, e.verdict]), [[id, "2026-12-26", "masked"]]);
  await app.close();
});

test("Nothing beside the verdict: two sheets that differ by a count of 3 or 4 differ by the identifier only", async () => {
  const depot = store();
  await sheet(depot, { count: 3 });
  await sheet(depot, { count: 4 });
  const { app } = mount(depot, { threshold: 5 });
  const { entries } = await list(app);
  assert.equal(entries.length, 2);
  const { id: _a, ...first } = entries[0]!;
  const { id: _b, ...second } = entries[1]!;
  assert.deepEqual(first, second);
  assert.ok("verdict" in first);
  for (const key of Object.keys(first)) assert.ok(ALLOWED.includes(key), key);
  await app.close();
});

test("Sheet frozen before masking: the list gives confirmed and masked, as their two pages do", async () => {
  const depot = store();
  const before = await sheet(depot, { verdict: "confirmed" });
  const { app, setting } = mount(depot);
  setting.threshold = 5;
  const after = await sheet(depot, { verdict: "masked" });
  const { entries } = await list(app);
  assert.equal(entries.find((e) => e.id === before)?.verdict, "confirmed");
  assert.equal(entries.find((e) => e.id === after)?.verdict, "masked");
  assert.equal((await get(app, "/api/sheets/" + before)).body.verdict, "confirmed");
  assert.equal((await get(app, "/api/sheets/" + after)).body.verdict, "masked");
  await app.close();
});

test("No number in the list of a sheet frozen before masking: its entry holds no count, share or statistic", async () => {
  const depot = store();
  await sheet(depot, { verdict: "confirmed", count: 4 });
  const { app, setting } = mount(depot);
  setting.threshold = 5;
  const { entries } = await list(app);
  assert.equal(entries.length, 1);
  assert.equal(entries[0]!.verdict, "masked");
  for (const [key, value] of Object.entries(entries[0]!)) {
    assert.ok(ALLOWED.includes(key), key);
    if (key !== "teamNumber") assert.equal(typeof value, "string", key);
  }
  assert.equal(entries[0]!.teamNumber, 1);
  await app.close();
});

test("No verdict outside the published sheets of a kind", async () => {
  const depot = store();
  await sheet(depot, { state: "draft" });
  await sheet(depot);
  const { app } = mount(depot);
  for (const url of ["/api/sheets?state=draft&chart=" + LEAD, "/api/sheets?state=published"]) {
    const r = await get(app, url);
    assert.equal(r.status, 200, url + " " + r.raw);
    assert.ok((r.body.sheets as Entry[]).length > 0, url);
    assert.ok(!r.raw.includes("verdict"), url);
  }
  await app.close();
});

test("Unknown kind: 400 and the storage is not read", async () => {
  const depot = store();
  const { app } = mount(depot);
  for (const chart of ["other", "LEAD_CYCLE_H1", ""]) {
    const r = await get(app, "/api/sheets?state=published&chart=" + chart);
    assert.equal(r.status, 400, chart);
    assert.deepEqual(r.body, { error: "INVALID_REQUEST" }, chart);
  }
  assert.ok(!depot.appels.includes("lister"));
  await app.close();
});

test("The answer of a kind says whether older sheets are left out: false under the limit, without any total", async () => {
  const depot = store();
  await sheet(depot);
  const { app } = mount(depot);
  const r = await get(app, "/api/sheets?state=published&chart=" + LEAD);
  assert.equal(r.status, 200, r.raw);
  assert.equal(r.body.more, false);
  assert.deepEqual(Object.keys(r.body).sort(), ["more", "sheets"]);
  await app.close();
});

test("Administrator: a number and no name, anywhere in the answer", async () => {
  const depot = store();
  await sheet(depot);
  const { app } = mount(depot, { names: true });
  const { entries, raw } = await list(app, LEAD, "admin-a");
  assert.equal(entries[0]!.teamNumber, 1);
  assert.equal(entries[0]!.team, undefined);
  assert.ok(!raw.includes(NAME));
  await app.close();
});

test("Agile Lead with names on: the entry holds the team name", async () => {
  const depot = store();
  await sheet(depot);
  const { app } = mount(depot, { names: true });
  const { entries } = await list(app, LEAD, "lead-a");
  assert.equal(entries[0]!.team, NAME);
  await app.close();
});

test("Names off or caller unknown: 200, the number and no name", async () => {
  const depot = store();
  await sheet(depot);
  for (const [names, user] of [[false, "lead-a"], [true, undefined]] as const) {
    const { app } = mount(depot, { names });
    const { entries, raw } = await list(app, LEAD, user);
    assert.equal(entries[0]!.teamNumber, 1, String(user));
    assert.ok(!raw.includes(NAME), String(user));
    await app.close();
  }
});

test("Same number in two lists", async () => {
  const depot = store();
  await sheet(depot, { scope: scopeFiche({ kind: "team", team: identifiantEquipe("team-b") }), chart: OTHER });
  await sheet(depot, { chart: LEAD });
  await sheet(depot, { chart: OTHER });
  const { app } = mount(depot);
  const number = async (chart: string): Promise<unknown> => (await list(app, chart)).entries.find((e) => e.scope === SCOPE)?.teamNumber;
  const first = await number(LEAD);
  assert.equal(typeof first, "number");
  assert.equal(await number(OTHER), first);
  await app.close();
});

test("A product sheet holds neither a name nor a number", async () => {
  const depot = store();
  await sheet(depot, { scope: "product" });
  const { app } = mount(depot, { names: true });
  const { entries } = await list(app, LEAD, "lead-a");
  assert.equal(entries[0]!.verdict, "confirmed");
  assert.equal(entries[0]!.team, undefined);
  assert.equal(entries[0]!.teamNumber, undefined);
  await app.close();
});

// Closed kinds, dataset real.
test("Closed kind asked: 404, the same with and without a stored sheet of that kind", async () => {
  const depot = store();
  const { app } = mount(depot, { dataset: "real" });
  const url = "/api/sheets?state=published&chart=wip_age";
  const empty = await get(app, url);
  await sheet(depot, { chart: "wip_age", scope: "product" });
  const stored = await get(app, url);
  for (const r of [empty, stored]) {
    assert.equal(r.status, 404, r.raw);
    assert.deepEqual(r.body, { error: "NOT_FOUND" });
  }
  await app.close();
});

test("Open kind asked: 200 with its verdict", async () => {
  const depot = store();
  const id = await sheet(depot);
  const { app } = mount(depot, { dataset: "real" });
  const { entries } = await list(app);
  assert.deepEqual(entries.map((e) => [e.id, e.verdict]), [[id, "confirmed"]]);
  await app.close();
});

test("List without a kind on real data holds the open kinds only; synthetic data keeps the others", async () => {
  for (const dataset of ["real", "synthetic"] as const) {
    const depot = store();
    const ids: Record<string, string[]> = {};
    for (const state of ["draft", "reviewed", "published"] as const) ids[state] = [await sheet(depot, { state }), await sheet(depot, { state, chart: "wip_age", scope: "product" })];
    const { app } = mount(depot, { dataset });
    for (const state of ["draft", "reviewed", "published"]) {
      const r = await get(app, "/api/sheets?state=" + state);
      assert.equal(r.status, 200, r.raw);
      const got = (r.body.sheets as Entry[]).map((e) => e.id).sort();
      assert.deepEqual(got, (dataset === "real" ? [ids[state]![0]!] : ids[state]!).sort(), dataset + " " + state);
      assert.ok(!("more" in r.body), "nothing says that sheets were left out");
    }
    await app.close();
  }
});

// Stale sheets (requirement of mothra-argument-sheets).
async function stale(chart: string, state: "draft" | "reviewed") {
  const depot = store();
  const id = await sheet(depot, { chart, state, dataDate: "2026-12-15" });
  const access = new AccesFictif([]);
  const service = creerCalculCorps({ acces: access, contrat, seuil: null, depot, identifiantEquipe, mode: { jeu: "real" } } as never);
  const { app } = construireServeur({
    contrat,
    acces: access,
    journal: false,
    fiches: { depot, calculerCorps: service.calculerCorps, verifierLecture: service.verifierLecture, motifsNoms: [], aujourdhui: () => "2027-01-02" },
  } as never);
  const r = await get(app as never, "/api/sheets/" + id);
  await app.close();
  return { r, access };
}

for (const state of ["draft", "reviewed"] as const) {
  test("Stale sheet of a closed kind on real data, " + state + ": 404 and none of the written texts", async () => {
    const { r, access } = await stale("wip_age", state);
    assert.equal(r.status, 404, r.raw);
    assert.deepEqual(r.body, { error: "NOT_FOUND" });
    assert.doesNotMatch(r.raw, /Stored text|predictability/);
    assert.deepEqual(access.appels, []);
  });
}

test("Stale draft of an open kind on real data: still served without its body", async () => {
  const { r } = await stale(LEAD, "draft");
  assert.equal(r.status, 200, r.raw);
  assert.equal(r.body.bodyState, "DATA_DATE_STALE");
});
