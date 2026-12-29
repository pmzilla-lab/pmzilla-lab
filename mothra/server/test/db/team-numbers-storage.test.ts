// The stored team numbers on the throwaway database (mothra-bigroom-team-labels, R-1114, design D1 to D3), written before the code by the tester agent.
// Level B: skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`. Invented identifiers only.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import pg from "pg";

import { lireEnvironnement } from "../../src/config/index.ts";
import { creerAccesStockage, parametresStockage } from "../../src/db/stockage.ts";
import { sautBaseJetable } from "../aide.ts";
import { creerBaseJetable } from "./base-jetable.ts";
import type { BaseJetable } from "./base-jetable.ts";

const saut = sautBaseJetable();
let base: BaseJetable | null = null;
const TEAMS = ["equipe-n1", "equipe-n2", "equipe-n3"];
type Numbers = { numerosEquipes(teams: readonly string[]): Promise<Map<string, number>>; fermer(): Promise<void> };

before(async () => {
  if (saut === false) base = await creerBaseJetable(lireEnvironnement());
});
after(async () => {
  await base?.supprimer();
});

function access(): Numbers {
  assert.ok(base !== null, "the throwaway database was not created");
  return creerAccesStockage(base.configuration()) as unknown as Numbers;
}

async function asRole<T>(run: (client: pg.Client) => Promise<T>): Promise<T> {
  const client = new pg.Client(parametresStockage(base!.configuration()));
  await client.connect();
  try {
    return await run(client);
  } finally {
    await client.end();
  }
}

test("Two readings at once: both receive the same numbers and three are stored; Number kept after a restart", { skip: saut }, async () => {
  const [one, two] = [access(), access()];
  const [first, second] = await Promise.all([one.numerosEquipes(TEAMS), two.numerosEquipes([...TEAMS].reverse())]);
  await one.fermer();
  await two.fermer();
  for (const team of TEAMS) assert.equal(first.get(team), second.get(team), team);
  assert.deepEqual([...first.values()].sort(), [1, 2, 3]);
  const restarted = access();
  const again = await restarted.numerosEquipes(TEAMS);
  const more = await restarted.numerosEquipes([...TEAMS, "equipe-n4"]);
  await restarted.fermer();
  for (const team of TEAMS) {
    assert.equal(again.get(team), first.get(team), team);
    assert.equal(more.get(team), first.get(team), team);
  }
  assert.equal(more.get("equipe-n4"), 4);
  const rows = await asRole((c) => c.query("SELECT count(*)::int AS n FROM mothra.team_numbers"));
  assert.equal(rows.rows[0].n, 4);
});

test("Stored number cannot be changed: update, delete and truncate are refused to the storage role", { skip: saut }, async () => {
  await asRole(async (client) => {
    for (const sql of ["UPDATE mothra.team_numbers SET number = number", "DELETE FROM mothra.team_numbers", "TRUNCATE mothra.team_numbers"]) {
      await assert.rejects(client.query(sql), (error: { code?: string }) => error.code === "42501", sql);
    }
  });
});
