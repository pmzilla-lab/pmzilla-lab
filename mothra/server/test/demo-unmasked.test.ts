// R-819 (decision of the author, 26/12): the demo dataset is shown without masking. The screens are walked by tests/e2e/demo-all-pages.spec.ts and
// demo-parcours.spec.ts (no masked cell). Here, without a database, what that rests on: masking is off while no setting is stored, neither the
// migration nor the demo seed stores one, and a small count then comes out as a number. Invented values only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { composerReponse, createReadThreshold } from "../src/service.ts";

const source = (path: string): string => readFileSync(new URL("../../../" + path, import.meta.url), "utf8");

test("an installation with no stored small numbers setting reads no threshold", async () => {
  const read = createReadThreshold({ readSmallNumbers: async () => null } as unknown as Parameters<typeof createReadThreshold>[0]);
  assert.equal(await read(), null);
});

test("nothing on the demo path stores the setting: not its migration, not the seed, not the demo script", () => {
  assert.doesNotMatch(source("db/migrations/0068_mothra_small_numbers.sql"), /INSERT\s+INTO/i);
  for (const path of ["mothra/outils/graine.ts", "tools/ci_local.sh", "tests/mothra_donnees/jeu_synthetique.py"]) {
    assert.doesNotMatch(source(path), /small[-_]numbers|smallNumbers|petits-nombres/i, path);
  }
});

test("with no threshold, a count from 1 to 4 comes out as a number, never as a masked cell", () => {
  const view = { name: "v_invented", schema: "flow_app", plainColumns: ["team"], countColumns: ["items"] } as unknown as Parameters<typeof composerReponse>[0];
  const rows = [1, 2, 3, 4].map((items) => ({ team: "Demo team", items }));
  const answer = composerReponse(view, rows, null);
  assert.equal(answer.threshold, null);
  assert.deepEqual(answer.rows.map((row) => row.items), [1, 2, 3, 4].map((value) => ({ state: "value", value })));
});
