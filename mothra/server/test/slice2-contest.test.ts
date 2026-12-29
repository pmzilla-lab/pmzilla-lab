// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Task 28.1 (design D7): contest routes and codes. The storage port of the contests is a hypothesis of the tester, held by the double below:
// addContest, listContests, closeContest. Storage insert-only and one transaction are tested on the throwaway database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

interface Contest { id: string; sheet: string; contester: string; reason: string; text: string; closedCause?: string }

class DepotContest extends DepotMemoire {
  contests: Contest[] = [];
  async addContest(e: Omit<Contest, "id">): Promise<Contest> {
    const c = { ...e, id: String(this.contests.length + 1) };
    this.contests.push(c);
    return c;
  }
  async listContests(sheet: string): Promise<Contest[]> {
    return this.contests.filter((c) => c.sheet === sheet);
  }
  async closeContest(id: string, cause: string): Promise<void> {
    const c = this.contests.find((x) => x.id === id);
    if (c !== undefined) c.closedCause = cause;
  }
}

const A = { "x-mothra-user": "agile-lead-1" };
const B = { "x-mothra-user": "agile-lead-2" };
const BODY = { reason: "data_error", text: "A wrong figure." };

async function setup() {
  const depot = new DepotContest();
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const post = async (url: string, headers: Record<string, string>, payload?: object) => app.inject({ method: "POST", url, headers, payload });
  const make = async (upTo: "draft" | "reviewed" | "published") => {
    const c = await post("/api/sheets", A, { chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01", managementQuestion: "predictability", effect: { text: "E.", lang: "en" }, cause: { text: "C.", lang: "en" } });
    const id = (c.json() as { id: string }).id;
    if (upTo !== "draft") await post("/api/sheets/" + id + "/review", B, readContent("E.", "C."));
    if (upTo === "published") await post("/api/sheets/" + id + "/publish", A);
    return id;
  };
  const read = async (id: string) => (await app.inject({ method: "GET", url: "/api/sheets/" + id, headers: A })).json() as Record<string, unknown>;
  const contest = (id: string, headers = B) => post("/api/sheets/" + id + "/versions/1/contests", headers, BODY);
  return { app, depot, post, make, read, contest };
}

test("Contest of a published version: 201, shows contested, content and verdict unchanged", async () => {
  const { make, read, contest } = await setup();
  const id = await make("published");
  const before = await read(id);
  const r = await contest(id);
  assert.equal(r.statusCode, 201, r.body);
  const after = await read(id);
  assert.equal(after.state, "contested");
  assert.equal(after.verdict, before.verdict);
  assert.deepEqual(after.effect, before.effect);
});

test("Contest of a draft or a reviewed sheet: 409 NOT_PUBLISHED, nothing stored", async () => {
  const { make, contest, depot } = await setup();
  for (const state of ["draft", "reviewed"] as const) {
    const r = await contest(await make(state));
    assert.deepEqual([r.statusCode, r.json()], [409, { error: "NOT_PUBLISHED" }]);
  }
  assert.equal(depot.contests.length, 0);
});

test("Contest of a replaced version: 409 VERSION_REPLACED, nothing stored", async () => {
  const { make, contest, depot } = await setup();
  const id = await make("published");
  (depot.fiches.get(id) as unknown as { state: string }).state = "replaced";
  const r = await contest(id);
  assert.deepEqual([r.statusCode, r.json()], [409, { error: "VERSION_REPLACED" }]);
  assert.equal(depot.contests.length, 0);
});

test("a contest refuses an unknown reason, a text over 500 characters, an unknown sheet", async () => {
  const { make, post, depot } = await setup();
  const id = await make("published");
  const url = "/api/sheets/" + id + "/versions/1/contests";
  assert.equal((await post(url, B, { reason: "mood", text: "x" })).statusCode, 400);
  const long = await post(url, B, { reason: "other", text: "a".repeat(501) });
  assert.deepEqual([long.statusCode, (long.json() as { error: string }).error], [400, "TEXT_REFUSED"]);
  const unknown = await post("/api/sheets/99/versions/1/contests", B, BODY);
  assert.deepEqual([unknown.statusCode, unknown.json()], [404, { error: "UNKNOWN_SHEET" }]);
  assert.equal(depot.contests.length, 0);
});

test("Withdrawal by the contester: 200, the version no longer shows contested; a second one: 409 CONTEST_CLOSED", async () => {
  const { make, contest, post, read } = await setup();
  const id = await make("published");
  const cid = ((await contest(id)).json() as { contest: { id: string } }).contest.id;
  const url = "/api/sheets/" + id + "/contests/" + cid + "/withdraw";
  assert.equal((await post(url, B)).statusCode, 200);
  assert.equal((await read(id)).state, "published");
  const again = await post(url, B);
  assert.deepEqual([again.statusCode, again.json()], [409, { error: "CONTEST_CLOSED" }]);
});

test("Withdrawal by another user: 403 NOT_CONTESTER, the contest stays open", async () => {
  const { make, contest, post, depot } = await setup();
  const id = await make("published");
  const cid = ((await contest(id)).json() as { contest: { id: string } }).contest.id;
  const r = await post("/api/sheets/" + id + "/contests/" + cid + "/withdraw", A);
  assert.deepEqual([r.statusCode, r.json()], [403, { error: "NOT_CONTESTER" }]);
  assert.equal(depot.contests[0].closedCause, undefined);
});

test("Correction: 409 NOT_CONTESTED without a contest; with one, a draft of version 2 (201)", async () => {
  const { make, contest, post } = await setup();
  const id = await make("published");
  const none = await post("/api/sheets/" + id + "/corrections", A);
  assert.deepEqual([none.statusCode, none.json()], [409, { error: "NOT_CONTESTED" }]);
  await contest(id);
  assert.equal((await post("/api/sheets/" + id + "/corrections", A)).statusCode, 201);
});

// Blockers of the Argus review of 1cae7b2a6: blank text, concurrent closing, sheet replaced between the check and the write.
test("a contest whose text is only blanks: 400, nothing stored", async () => {
  const { make, post, depot } = await setup();
  const id = await make("published");
  for (const text of ["   ", "\n\t "]) {
    const r = await post("/api/sheets/" + id + "/versions/1/contests", B, { reason: "other", text });
    assert.equal(r.statusCode, 400, r.body);
  }
  assert.equal(depot.contests.length, 0);
});

test("Withdrawal of a contest closed in the meantime by a correction: 409 CONTEST_CLOSED, never 200", async () => {
  const { make, contest, post, depot } = await setup();
  const id = await make("published");
  const cid = ((await contest(id)).json() as { contest: { id: string } }).contest.id;
  depot.closeContest = (async () => false) as never; // the storage wrote nothing: another request closed it first
  const r = await post("/api/sheets/" + id + "/contests/" + cid + "/withdraw", B);
  assert.deepEqual([r.statusCode, r.json()], [409, { error: "CONTEST_CLOSED" }]);
});

test("Contest of a sheet replaced between the check and the write: 409, never a server error", async () => {
  const { make, contest, depot } = await setup();
  const id = await make("published");
  const { SheetNoLongerPublished } = (await import("../src/fiches/depot.ts")) as unknown as { SheetNoLongerPublished: new () => Error };
  depot.addContest = (async () => {
    throw new SheetNoLongerPublished();
  }) as never;
  const r = await contest(id);
  assert.equal(r.statusCode, 409, r.body);
  assert.ok(["VERSION_REPLACED", "NOT_PUBLISHED"].includes((r.json() as { error: string }).error), r.body);
});
