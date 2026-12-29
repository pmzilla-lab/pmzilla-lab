// masking-optional, task 7.2 (D6): the rule at the one read, on frozen bodies and on the reach; the setting read once per request; a sheet written
// while masking is on is stored masked. Storage and view doubles, invented figures, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ADMIN, AUTHOR, DATE, REVIEWER, ROUTE, SCOPE, Storage, call, mount, sheetViews, statusViews, storageWithThresholds } from "./small-numbers-aide.ts";
import type { Setting } from "./small-numbers-aide.ts";
import { corpsSynthetique } from "./depot-memoire.ts";

const STATUS = "/api/views/v_team_status";
const masked = (threshold: number) => ({ state: "masked", threshold });
const value = (n: number) => ({ state: "value", value: n });

async function counts(setting: Setting | null) {
  const { app } = mount(new Storage(setting), statusViews(0, 2, 3, 4, 5));
  const r = await call(app, "GET", STATUS);
  await app.close();
  assert.equal(r.status, 200, r.raw);
  const cells = (r.body.rows as Array<{ tickets: unknown }>).map((row) => row.tickets);
  // The answer keeps no team and reorders the rows: the cells are compared sorted, masked ones first.
  cells.sort((a: any, b: any) => (a.value ?? -1) - (b.value ?? -1));
  return { threshold: r.body.threshold, cells };
}

test("Activation at 5: counts under 5 are masked, 0 included, 5 is shown", async () => {
  const r = await counts({ enabled: true, threshold: 5 });
  assert.equal(r.threshold, 5);
  assert.deepEqual(r.cells, [masked(5), masked(5), masked(5), masked(5), value(5)]);
});

test("Activation at 3: 0 and 2 are masked, 3 is shown", async () => {
  const r = await counts({ enabled: true, threshold: 3 });
  assert.equal(r.threshold, 3);
  assert.deepEqual(r.cells, [masked(3), masked(3), value(3), value(4), value(5)]);
});

test("a recorded setting that is off masks nothing", async () => {
  const r = await counts({ enabled: false, threshold: 7 });
  assert.equal(r.threshold, null);
  assert.deepEqual(r.cells, [0, 2, 3, 4, 5].map(value));
});

test("a change applies from the next request, without a restart", async () => {
  const { app } = mount(new Storage(), statusViews(4));
  const first = await call(app, "GET", STATUS);
  assert.deepEqual(first.body.rows[0].tickets, value(4));
  assert.equal((await call(app, "PUT", ROUTE, ADMIN, { enabled: true, threshold: 5 })).status, 200);
  const second = await call(app, "GET", STATUS);
  assert.deepEqual(second.body.rows[0].tickets, masked(5), second.raw);
  await app.close();
});

test("Setting unreadable: 503, no number, on the views and on the reach", async () => {
  const storage = new Storage();
  storage.readFails = true;
  const { app } = mount(storage, statusViews(17));
  for (const [url, user] of [[STATUS, undefined], ["/api/reach/products/p1", AUTHOR]] as const) {
    const r = await call(app, "GET", url, user);
    assert.equal(r.status, 503, url + " " + r.raw);
    assert.deepEqual(r.body, { error: "DATABASE_UNAVAILABLE" });
  }
  await app.close();
});

test("Reach by release: a count under the number is masked, the others stay, and off shows them all", async () => {
  const storage = new Storage({ enabled: true, threshold: 5 });
  await storage.reach.insererDeclaration("r-a1", { solution: 2, need: 6, outcome: 7 });
  const { app } = mount(storage);
  const on = await call(app, "GET", "/api/reach/products/p1", AUTHOR);
  assert.equal(on.status, 200, on.raw);
  const counted = (body: any) => body.releases.find((r: any) => r.release === "r-a1").counts;
  assert.equal(counted(on.body).solution.state, "masked", on.raw);
  assert.equal(counted(on.body).solution.value, undefined);
  assert.equal(counted(on.body).need.value, 6);
  assert.equal(counted(on.body).outcome.value, 7);
  storage.setting = { enabled: false, threshold: 5 };
  const off = await call(app, "GET", "/api/reach/products/p1", AUTHOR);
  assert.equal(counted(off.body).solution.value, 2);
  await app.close();
});

async function publishedSheet(storage: Storage, coverage: unknown): Promise<string> {
  const text = { text: "Stored text.", lang: "en" as const };
  const id = await storage.creer({ chart: "lead_cycle_h5" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR, managementQuestion: "predictability", effect: text, cause: text });
  const sheet = storage.fiches.get(id)!;
  const body = corpsSynthetique() as any;
  body.method.coverage = coverage;
  sheet.state = "published";
  sheet.published = { content: { ...body, effect: text, cause: text, managementQuestion: "predictability" }, fingerprint: "f", publishedBy: AUTHOR, publishedOn: DATE, version: 1 } as never;
  return id;
}

test("Sheet frozen before the activation: masked at reading, the stored version unchanged, shown again when off", async () => {
  const storage = new Storage();
  const id = await publishedSheet(storage, value(4));
  const stored = structuredClone(storage.fiches.get(id));
  const { app } = mount(storage, sheetViews());
  const coverage = async () => (await call(app, "GET", "/api/sheets/" + id)).body.method.coverage;
  const verdict = async () => (await call(app, "GET", "/api/sheets/" + id)).body.verdict;
  assert.deepEqual(await coverage(), value(4));
  storage.setting = { enabled: true, threshold: 5 };
  assert.deepEqual(await coverage(), masked(5));
  assert.equal(await verdict(), "masked");
  assert.deepEqual(storage.fiches.get(id), stored);
  storage.setting = { enabled: false, threshold: 5 };
  assert.deepEqual(await coverage(), value(4));
  await app.close();
});

test("Cell frozen masked: still masked with masking off", async () => {
  const storage = new Storage();
  const id = await publishedSheet(storage, masked(5));
  const { app } = mount(storage, sheetViews());
  const r = await call(app, "GET", "/api/sheets/" + id);
  await app.close();
  assert.deepEqual(r.body.method.coverage, masked(5), r.raw);
});

async function writeSheet(setting: Setting | null) {
  const storage = await storageWithThresholds(setting);
  const text = { text: "Stored text.", lang: "en" as const };
  const id = await storage.creer({ chart: "lead_cycle_h5" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR, managementQuestion: "predictability", effect: text, cause: text });
  const { app } = mount(storage, sheetViews());
  const reviewed = await call(app, "POST", "/api/sheets/" + id + "/review", REVIEWER, { managementQuestion: "predictability", effect: text, cause: text });
  assert.equal(reviewed.status, 200, reviewed.raw);
  const published = await call(app, "POST", "/api/sheets/" + id + "/publish", AUTHOR);
  assert.equal(published.status, 200, published.raw);
  return { app, storage, id, stored: JSON.stringify(storage.fiches.get(id)!.published!.content) };
}

test("Sheet written while masking is on: stored masked, turning masking off does not show the number", async () => {
  // The control: with masking off the small quarter is frozen as it is, so the absence below is the masking and not an absent measure.
  const control = await writeSheet(null);
  await control.app.close();
  assert.match(control.stored, /12\.5/);

  const { app, storage, id, stored } = await writeSheet({ enabled: true, threshold: 10 });
  assert.match(stored, /"state":"masked"/);
  assert.doesNotMatch(stored, /12\.5|"items":6\b|"value":6\b/);
  storage.setting = { enabled: false, threshold: 10 };
  const r = await call(app, "GET", "/api/sheets/" + id);
  assert.equal(r.status, 200, r.raw);
  assert.doesNotMatch(r.raw, /12\.5/);
  assert.match(r.raw, /"state":"masked"/);
  await app.close();
});

test("the setting is read once per request: views, sheet, reach", async () => {
  const storage = await storageWithThresholds({ enabled: true, threshold: 10 });
  const id = await storage.creer({ chart: "lead_cycle_h5" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR });
  const { app } = mount(storage, sheetViews());
  for (const [url, user] of [[STATUS, undefined], ["/api/sheets/" + id, undefined], ["/api/reach/products/p1", AUTHOR]] as const) {
    storage.reads = 0;
    const r = await call(app, "GET", url, user);
    assert.equal(r.status, 200, url + " " + r.raw);
    assert.equal(storage.reads, 1, url);
  }
  await app.close();
});
