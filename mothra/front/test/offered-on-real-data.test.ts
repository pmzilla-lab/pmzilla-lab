import assert from "node:assert/strict";
import { test } from "node:test";

import { REAL_DATA_SHEET_KINDS } from "@mothra/contract";

import { graphiquesOfferts, OFFERED_ON_REAL_DATA } from "../src/pages/PageTableau.ts";

test("the kinds offered on real data are the contract's closed list", () => {
  assert.deepEqual([...OFFERED_ON_REAL_DATA], [...REAL_DATA_SHEET_KINDS]);
  assert.deepEqual([...graphiquesOfferts(true)], [...REAL_DATA_SHEET_KINDS]);
});
