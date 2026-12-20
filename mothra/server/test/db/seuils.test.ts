// Task 18.1 (design D21, ADR 0006): the threshold history through the storage connection, on the throwaway database only. Skipped, never
// failed, without DBTEST_PORT (same guard as stockage.test.ts). Written for the author's run (tools/dbtest.sh), never run by a session.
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

before(async () => {
  if (saut === false) {
    base = await creerBaseJetable(lireEnvironnement());
  }
});

after(async () => {
  await base?.supprimer();
});

test("a threshold is inserted with its date and author and read back in date order, as a date text and a number", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const acces = creerAccesStockage(base.configuration());
  try {
    await acces.ajouterSeuil({ code: "h5_band", value: 0.3, setOn: "2026-11-02", setBy: "author-1", setByRole: "author" });
    await acces.ajouterSeuil({ code: "h5_band", value: 0.2, setOn: "2026-10-30", setBy: "author-1", setByRole: "author" });
    const lus = await acces.seuils();
    assert.deepEqual(
      lus.map((s) => [s.code, s.value, s.setOn, s.setBy]),
      [
        ["h5_band", 0.2, "2026-10-30", "author-1"],
        ["h5_band", 0.3, "2026-11-02", "author-1"],
      ],
    );
  } finally {
    await acces.fermer();
  }
});

// Task 5.3 (design L2, L7; decisions R-20261116-23 Q1 (a) and R-20261116-52 Q14): the role of the author is written with the entry, and the
// storage refuses an entry without it, with a code, writing nothing (the count of rows is the same before and after). Replaces the test of
// task 3.2 "a threshold entry records the role of its author, not_recorded when the route gives none".
test("a threshold entry records the role of its author, and the storage refuses an entry without role and writes nothing", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const acces = creerAccesStockage(base.configuration());
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    const compter = async () => Number((await client.query("SELECT count(*) AS n FROM mothra.threshold_history")).rows[0].n);
    const avant = await compter();
    const sansRole = { code: "h5_band", value: 0.4, setOn: "2026-11-03", setBy: "role-sans" } as unknown as Parameters<typeof acces.ajouterSeuil>[0];
    await assert.rejects(acces.ajouterSeuil(sansRole), (e: Error & { code?: string }) => e.code === "ROLE_REQUIRED" && e.name !== "BaseIndisponible");
    assert.equal(await compter(), avant, "nothing written on a refusal");
    await acces.ajouterSeuil({ code: "h5_band", value: 0.5, setOn: "2026-11-04", setBy: "role-avec", setByRole: "author" });
    assert.equal(await compter(), avant + 1);
    const lignes = await client.query("SELECT set_by, set_by_role FROM mothra.threshold_history WHERE set_by IN ('role-sans', 'role-avec') ORDER BY set_by");
    assert.deepEqual(
      lignes.rows.map((l) => [l.set_by, l.set_by_role]),
      [["role-avec", "author"]],
    );
  } finally {
    await client.end();
    await acces.fermer();
  }
});

// R-20261116-52: only the write without a role is refused; a row already at `not_recorded` (value admitted by the constraint of the table) stays readable.
test("a row of the threshold history already at not_recorded stays readable", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const acces = creerAccesStockage(base.configuration());
  const client = new pg.Client(parametresStockage(base.configuration()));
  await client.connect();
  try {
    await client.query("INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by, set_by_role) VALUES ('h5_band', 0.6, '2026-11-05', 'role-ancien', 'not_recorded')");
    const lus = await acces.seuils();
    assert.ok(lus.some((s) => s.setBy === "role-ancien" && s.value === 0.6 && s.setOn === "2026-11-05"), "the old row is read");
  } finally {
    await client.end();
    await acces.fermer();
  }
});

test("a code the table refuses fails without detail", { skip: saut }, async () => {
  assert.ok(base !== null, "the throwaway database was not created");
  const acces = creerAccesStockage(base.configuration());
  try {
    await assert.rejects(acces.ajouterSeuil({ code: "Not A Code", value: 1, setOn: "2026-10-30", setBy: "author-1", setByRole: "author" }), (e: Error) => e.name === "BaseIndisponible");
  } finally {
    await acces.fermer();
  }
});
