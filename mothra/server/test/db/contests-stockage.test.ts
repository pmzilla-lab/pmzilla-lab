// Change mothra-slice-2, task 28.1 (design D7), blocker of the Argus review of 1cae7b2a6: the storage of the contests and of a published
// correction, on the throwaway database only. Skipped without DBTEST_PORT. Written by the tester, never run by a session outside dbtest.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage, parametresStockage } from "../../src/db/stockage.ts";
import { empreinte } from "../../src/fiches/depot.ts";
import type { ContenuFige } from "../../src/fiches/depot.ts";
import { sautBaseJetable } from "../aide.ts";
import { corpsSynthetique } from "../depot-memoire.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (saut === false) base = await creerBaseJetable(lireEnvironnement());
});

after(async () => {
  await base?.supprimer();
});

function acces() {
  assert.ok(base !== null, "the throwaway database was not created");
  return creerAccesStockage(base.configuration());
}

const content = (): ContenuFige => ({ ...corpsSynthetique(), effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" }, managementQuestion: "predictability" }) as ContenuFige;
type Storage = ReturnType<typeof acces>;

async function published(depot: Storage, replaces?: { id: string; version: number }): Promise<string> {
  const id = await depot.creer({ chart: "backlog_h2", scope: "team-a", dataDate: "2026-10-05", createdBy: "agile-lead-1", ...(replaces === undefined ? {} : { replaces: replaces.id }) });
  await depot.relire(id, "agile-lead-2");
  await depot.publier(id, { content: content(), fingerprint: empreinte(content()), publishedBy: "agile-lead-1", ...(replaces === undefined ? {} : { version: replaces.version, replaces: replaces.id }) });
  return id;
}

const contestOf = (sheet: string) => ({ sheet, version: 1, contester: "agile-lead-2", role: "agile_lead", reason: "data_error" as const, text: "A wrong figure." });

test("a contest is stored and read back; it closes once, a second closing writes nothing", { skip: saut }, async () => {
  const depot = acces();
  try {
    const sheet = await published(depot);
    const contest = await depot.addContest(contestOf(sheet));
    assert.equal((await depot.listContests(sheet)).length, 1);
    assert.equal(await depot.closeContest(contest.id, "withdrawn"), true);
    assert.equal(await depot.closeContest(contest.id, "corrected"), false);
    assert.equal((await depot.listContests(sheet))[0].closedCause, "withdrawn");
  } finally {
    await depot.fermer();
  }
});

test("insert only: the storage role neither updates nor deletes a contest or its closing", { skip: saut }, async () => {
  assert.ok(base !== null);
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    for (const sql of ["UPDATE mothra.contests SET body = 'x'", "DELETE FROM mothra.contests", "UPDATE mothra.contest_closings SET cause = 'corrected'", "DELETE FROM mothra.contest_closings"]) {
      await assert.rejects(client.query(sql), /permission denied/, sql);
    }
  } finally {
    await client.end();
  }
});

test("a published correction replaces the former sheet and closes its contests in one transaction; a second correction is refused", { skip: saut }, async () => {
  const depot = acces();
  try {
    const sheet = await published(depot);
    await depot.addContest(contestOf(sheet));
    await published(depot, { id: sheet, version: 2 });
    assert.equal((await depot.lire(sheet))?.state, "replaced");
    assert.equal((await depot.listContests(sheet))[0].closedCause, "corrected");
    await assert.rejects(published(depot, { id: sheet, version: 2 }), { name: "SheetNoLongerPublished" });
    await assert.rejects(depot.addContest(contestOf(sheet)), { name: "SheetNoLongerPublished" });
    assert.equal((await depot.listContests(sheet)).length, 1);
  } finally {
    await depot.fermer();
  }
});
