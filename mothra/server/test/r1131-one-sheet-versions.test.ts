// masking-one-sheet (R-1131): a count hidden on one sheet stays hidden in its versions. Written before the code.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { SheetStore } from "../src/fiches/depot.ts";
import type { DepotMemoire } from "./depot-memoire.ts";
import { blockedShare, mount, thrice } from "./r1131-aide.ts";
import type { Figures } from "./r1131-aide.ts";

const quarters: Array<[number, number]> = [[20, 20], [20, 18], [20, 18]];
// 2 old items in each quarter, 6 in the year, as in the first scenario of the spec: with none, the year is masked by the rule of masking-optional D15.
const patch: Figures["patch"] = (row) => ({ items_old: row === "year" ? 6 : 2 });
const EIGHTEEN: Figures = { quarters, patch, blocked: thrice<[number, number]>([6, 20]) };
const SEVENTEEN: Figures = { quarters, patch, blocked: [[6, 19], [6, 19], [5, 19]] };
const THIRTY = { state: "value", value: 30, countsHiddenAt: 5 };

// What the storage does and the memory double does not: an open contest on a published sheet, the link from a correction to the version it
// replaces, and that version set replaced when the correction is published.
function withReplacement(depot: DepotMemoire): void {
  const create = depot.creer.bind(depot);
  const publish = depot.publier.bind(depot);
  Object.assign(depot, {
    creer: async (entry: Parameters<SheetStore["creer"]>[0]) => {
      const id = await create(entry);
      if (entry.replaces !== undefined) depot.fiches.get(id)!.replaces = entry.replaces;
      return id;
    },
    listContests: async (sheet: string) =>
      depot.fiches.get(sheet)?.state === "published" ? [{ id: "1", sheet, contester: "agile-lead-2", reason: "data_error", text: "A wrong figure." }] : [],
    publier: async (id: string, entry: Parameters<SheetStore["publier"]>[1]) => {
      const published = await publish(id, entry);
      if (entry.replaces !== undefined) depot.fiches.get(entry.replaces)!.state = "replaced";
      return published;
    },
  });
}

async function publishedAtFive(figures: Figures) {
  const app = await mount(figures);
  app.setting.value = 5;
  const id = await app.create("lead_cycle_h1");
  await app.publish(id);
  return { app, id };
}

test("Published while masking is on: 30 without counts at 5 and off, the same verdict and fingerprint, neither 18 nor 60 stored", async () => {
  const { app, id } = await publishedAtFive(EIGHTEEN);
  const atFive = await app.read(id);
  app.setting.value = null;
  const off = await app.read(id);
  const stored = (await app.depot.lire(id))!.published!;
  await app.close();
  assert.deepEqual(blockedShare(atFive), THIRTY);
  assert.deepEqual(blockedShare(off), THIRTY);
  assert.equal(off.verdict, atFive.verdict);
  assert.equal(atFive.method.fingerprint, (stored.content as { method: { fingerprint: string } }).method.fingerprint);
  assert.equal(off.method.fingerprint, atFive.method.fingerprint);
  assert.deepEqual(blockedShare(stored.content as never), THIRTY);
});

test("Two totals behind one percentage: 18 of 60 and 17 of 57 give the same fingerprint", async () => {
  const read = async (figures: Figures) => {
    const { app, id } = await publishedAtFive(figures);
    const answer = await app.read(id);
    await app.close();
    return answer;
  };
  const [a, b] = [await read(EIGHTEEN), await read(SEVENTEEN)];
  assert.deepEqual(blockedShare(a), THIRTY);
  assert.deepEqual(blockedShare(b), THIRTY);
  assert.equal(a.method.fingerprint, b.method.fingerprint);
});

test("Number raised after the publication: the blocked share and the verdict are masked", async () => {
  const { app, id } = await publishedAtFive(EIGHTEEN);
  app.setting.value = 8;
  const read = await app.read(id);
  await app.close();
  assert.deepEqual(blockedShare(read), { state: "masked", threshold: 8 });
  assert.equal(read.verdict, "masked");
});

test("Number raised after the publication, product share stored masked with its total: no total at 15, kept at 5 and off", async () => {
  const { app, id } = await publishedAtFive({ product: [10, 12] });
  const atFive = await app.read(id);
  app.setting.value = null;
  const off = await app.read(id);
  app.setting.value = 15;
  const read = await app.read(id);
  await app.close();
  const stored = { state: "masked", threshold: 5, items: 12 };
  assert.deepEqual(atFive.unplannedProductShare, stored, "the case under test: written masked with its total");
  assert.deepEqual(off.unplannedProductShare, stored);
  assert.deepEqual(read.unplannedProductShare, { state: "masked", threshold: 15 });
  assert.ok(!JSON.stringify(read).includes('"items":12'));
});

test("Number raised after the publication, 98 of 100 blocked: no total at 8, where 100 - 40 - 40 - 15 would give 5", async () => {
  const { app, id } = await publishedAtFive({ quarters: [[20, 15], [40, 20], [40, 20]], blocked: [[19, 20], [39, 40], [40, 40]] });
  const atFive = await app.read(id);
  app.setting.value = 8;
  const read = await app.read(id);
  await app.close();
  assert.deepEqual(blockedShare(atFive), { state: "masked", threshold: 5, items: 100 }, "the case under test: written masked with its total");
  assert.deepEqual(blockedShare(read), { state: "masked", threshold: 8 });
  assert.ok(!JSON.stringify(read).includes('"items":100'));
});

test("Published before masking, then replaced: share, verdict and fingerprint of the former version masked, all back with masking off", async () => {
  const app = await mount({ quarters: thrice<[number, number]>([20, 15]), blocked: [[20, 20], [20, 20], [18, 20]] });
  withReplacement(app.depot);
  const former = await app.create("lead_cycle_h1");
  await app.publish(former);
  const stored = await app.read(former);
  await app.publish(await app.correct(former));
  assert.equal((await app.depot.lire(former))!.state, "replaced", "the case under test: a replaced version");
  app.setting.value = 5;
  const read = await app.read(former);
  app.setting.value = null;
  const off = await app.read(former);
  await app.close();
  assert.deepEqual(blockedShare(read), { state: "masked", threshold: 5, items: 60 });
  assert.equal(read.verdict, "masked");
  assert.equal(read.method.fingerprint, "masked");
  assert.deepEqual(blockedShare(off), { state: "value", value: (100 * 58) / 60, items: 60, part: 58 });
  assert.equal(off.verdict, stored.verdict);
});
