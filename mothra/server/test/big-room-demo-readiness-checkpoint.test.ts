// Task 3.1 of mothra-bigroom-readiness-checkpoint (requirements of its spec; design RC1 to RC3, H-13): written first by the tester agent, without reading the code.
// Level U, synthetic models only. Texts are those of design RC2, word for word.
// Assumption of the tester, to confirm and never to weaken: the five criteria already in the catalogues come in the order of their keys in en.json (design H-9);
// the file is read as the server reads it at start (as in big-room-modele-demo.test.ts, which is not edited). New file with an English name (design H-12).
import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { cataloguesDuFront, lireFichierModele } from "../src/big-room/modele.ts";

const DEMO = fileURLToPath(new URL("../exemples/big-room-modele-demo.json", import.meta.url));
const EXISTANTS = ["rankedListFrozen", "lowerItemsCreated", "netCapacityEntered", "dependenciesLinked", "cutLineSet"];
const CODES = ["solutionEpicsChecked", "solutionEpicsStoryMap", "solutionEpicsRiskiestAssumptions", "solutionEpicsAssumptionTests"];

test("Demo shows the checkpoint: the demo model is valid and lists the five existing criteria then the four codes in the order of RC1", () => {
  const lecture = lireFichierModele(DEMO, cataloguesDuFront()) as { ok: boolean; modele?: Record<string, any> };
  assert.equal(lecture.ok, true, JSON.stringify(lecture));
  assert.deepEqual(lecture.modele!.readiness?.criteria, [...EXISTANTS, ...CODES]);
});
