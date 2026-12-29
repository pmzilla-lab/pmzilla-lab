// Acceptance tests of mothra-conviction-published-sheets (R-1112), "The list of a kind is ordered by date and bounded per kind" and
// "Closed sheets do not fill the limit": through the route over the real storage, on the throwaway database only (tools/dbtest.sh). Skipped,
// never failed, without it. Written before the code by the tester agent. Invented identifiers and figures.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage } from "../../src/db/stockage.ts";
import type { ContenuFige } from "../../src/fiches/depot.ts";
import { construireServeur } from "../../src/routes/serveur.ts";
import { creerCalculCorps } from "../../src/fiches/corps.ts";
import { identifiantEquipe } from "@mothra/contract/equipe";

import { AccesFictif, contrat, sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const skip = sautBaseJetable();
const TEXT = { text: "Stored text.", lang: "en" as const };
type Storage = ReturnType<typeof creerAccesStockage>;

// One throwaway database per test: each test counts the sheets it stores.
async function withStorage(run: (storage: Storage) => Promise<void>): Promise<void> {
  const base: BaseJetable = await creerBaseJetable(lireEnvironnement());
  const storage = creerAccesStockage(base.configuration());
  try {
    await run(storage);
  } finally {
    await storage.fermer();
    await base.supprimer();
  }
}

const create = (storage: Storage, chart: string, dataDate: string) =>
  storage.creer({ chart, scope: "product", dataDate, createdBy: "agile-lead-1", managementQuestion: "predictability", effect: TEXT, cause: TEXT });

async function publish(storage: Storage, id: string, verdict = "confirmed"): Promise<void> {
  const body = corpsSynthetique({ verdict });
  await storage.relire(id, "agile-lead-2");
  await storage.publier(id, { content: { ...body, effect: TEXT, cause: TEXT, managementQuestion: "predictability" } as ContenuFige, fingerprint: body.method.fingerprint, publishedBy: "agile-lead-1" });
}

async function get(storage: Storage, url: string, dataset: "real" | "synthetic" = "synthetic") {
  const access = new AccesFictif([]);
  const service = creerCalculCorps({ acces: access, contrat, seuil: null, depot: storage, identifiantEquipe, mode: { jeu: dataset } } as never);
  const { app } = construireServeur({
    contrat,
    acces: access,
    journal: false,
    fiches: { depot: storage, calculerCorps: service.calculerCorps, verifierLecture: service.verifierLecture, motifsNoms: [] },
  } as never);
  const r = await app.inject({ method: "GET", url });
  await app.close();
  assert.equal(r.statusCode, 200, r.body);
  const body = r.json() as { sheets: Array<{ id: string }>; more?: boolean };
  return { ids: body.sheets.map((s) => s.id), more: body.more };
}

const LIST = "/api/sheets?state=published&chart=lead_cycle_h1";

test("Same data date: the newest publication first, and reversed when the publications are swapped", { skip }, async () => {
  for (const swapped of [false, true]) {
    await withStorage(async (storage) => {
      const refuted = await create(storage, "lead_cycle_h1", "2026-12-20");
      const confirmed = await create(storage, "lead_cycle_h1", "2026-12-20");
      const order = swapped ? [confirmed, refuted] : [refuted, confirmed];
      for (const id of order) await publish(storage, id);
      assert.deepEqual((await get(storage, LIST)).ids, [...order].reverse(), "swapped " + swapped);
    });
  }
});

test("The data date comes before the publication: an older date published last stays below", { skip }, async () => {
  await withStorage(async (storage) => {
    const recent = await create(storage, "lead_cycle_h1", "2026-12-26");
    const old = await create(storage, "lead_cycle_h1", "2026-12-20");
    await publish(storage, recent, "refuted");
    await publish(storage, old, "confirmed");
    assert.deepEqual((await get(storage, LIST)).ids, [recent, old]);
  });
});

test("Many sheets of other kinds: the older sheets of the kind are listed and no older one is left out", { skip }, async () => {
  await withStorage(async (storage) => {
    const mine = [await create(storage, "lead_cycle_h1", "2026-11-01"), await create(storage, "lead_cycle_h1", "2026-10-01")];
    for (const id of mine) await publish(storage, id);
    for (let i = 0; i < 100; i += 1) await publish(storage, await create(storage, "backlog_h2", "2026-12-20"));
    assert.deepEqual(await get(storage, LIST), { ids: mine, more: false });
  });
});

test("More sheets than the limit: the 100 newest dates, and the answer says that older ones exist", { skip }, async () => {
  await withStorage(async (storage) => {
    const oldest = await create(storage, "lead_cycle_h1", "2026-10-01");
    await publish(storage, oldest);
    for (let i = 0; i < 100; i += 1) await publish(storage, await create(storage, "lead_cycle_h1", "2026-12-20"));
    const got = await get(storage, LIST);
    assert.equal(got.ids.length, 100);
    assert.ok(!got.ids.includes(oldest));
    assert.equal(got.more, true);
  });
});

test("Closed sheets do not fill the limit: on real data the open draft is listed behind 100 newer closed drafts", { skip }, async () => {
  await withStorage(async (storage) => {
    const open = await create(storage, "lead_cycle_h1", "2026-10-01");
    for (let i = 0; i < 100; i += 1) await create(storage, "wip_age", "2026-12-20");
    assert.deepEqual((await get(storage, "/api/sheets?state=draft", "real")).ids, [open]);
  });
});
