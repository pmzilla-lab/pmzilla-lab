// Task 4.1 of mothra-bigroom-event-plan (tasks 4.2 and 4.7; requirements "The module uses no term of a named scaling framework" (scenario "Catalogue check"),
// "The big room model holds no person, address or free text" (scenario "Label variant shown in both languages"), the codes of design section "Exit codes,
// messages and labels"): written first by the tester agent, without reading the code. Level U on the catalogues `en.json` and `fr.json` under key parity,
// and a static check of the front (no calculation in a component). Red by construction: the keys do not exist yet.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: the warning codes of an event date are the keys
// `bigRoom.warning.event_on_holiday` and `bigRoom.warning.event_in_leave_period`; the reason codes of a placement are `bigRoom.reason.milestone_unplaceable`,
// `bigRoom.reason.sync_moved_holiday`, `bigRoom.reason.sync_cancelled_leave`, `bigRoom.reason.sync_cancelled_no_working_day`; the label variants follow the design
// (`bigRoom.label.<notion>.<variant>`, for instance the cycle as cycle, quarter or period). Exact texts of the two error keys are those of the design table.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

import { catalogues } from "../src/i18n/langue.ts";

const en = catalogues.en as Record<string, string>;
const fr = catalogues.fr as Record<string, string>;
const cles = (c: Record<string, string>) => Object.keys(c).filter((k) => k.startsWith("bigRoom."));

// The closed list of the terms of a named scaling framework (R-20261202-26). It also holds the two words withdrawn from the label variants, `increment` and
// `tribe` (task 4.2). Big Room Planning, value stream, Program Sync and ROAM are the module's only method terms and are NOT in this list. Later changes only add to it.
export const TERMES_DE_CADRE_NOMME = [
  "SAFe", "Scaled Agile", "PI Planning", "Program Increment", "Agile Release Train", "Release Train", "Solution Train", "Scrum of Scrums",
  "LeSS", "Nexus", "Spotify", "squad", "tribe", "guild", "chapter", "increment", "Disciplined Agile", "Scrum@Scale",
];
const motif = (terme: string) => new RegExp(`(^|[^\\p{L}\\p{N}])${terme.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^\\p{L}\\p{N}]|$)`, "iu");

const NOUVELLES_CLES = [
  "bigRoom.error.BIG_ROOM_MODEL_INVALID",
  "bigRoom.error.BIG_ROOM_RELEASE_WITHOUT_MODEL",
  "bigRoom.warning.event_on_holiday",
  "bigRoom.warning.event_in_leave_period",
  "bigRoom.reason.milestone_unplaceable",
  "bigRoom.reason.sync_moved_holiday",
  "bigRoom.reason.sync_cancelled_leave",
  "bigRoom.reason.sync_cancelled_no_working_day",
];
const VARIANTES = [
  "bigRoom.label.cycle.cycle", "bigRoom.label.cycle.quarter", "bigRoom.label.cycle.period",
  "bigRoom.label.iteration.iteration", "bigRoom.label.iteration.sprint",
  "bigRoom.label.level2.group", "bigRoom.label.level2.domain", "bigRoom.label.level2.valueStream",
];

test("the new keys exist in both catalogues, with a non-empty text, and the two error keys carry the exact texts of the design table", () => {
  for (const k of [...NOUVELLES_CLES, ...VARIANTES]) {
    assert.ok(typeof en[k] === "string" && en[k]!.trim() !== "", `missing in en.json: ${k}`);
    assert.ok(typeof fr[k] === "string" && fr[k]!.trim() !== "", `missing in fr.json: ${k}`);
  }
  assert.equal(en["bigRoom.error.BIG_ROOM_MODEL_INVALID"], "The big room model of this deployment is invalid.");
  assert.equal(fr["bigRoom.error.BIG_ROOM_MODEL_INVALID"], "Le modèle de big room de ce déploiement est invalide.");
  assert.equal(en["bigRoom.error.BIG_ROOM_RELEASE_WITHOUT_MODEL"], "This release has no big room model yet.");
  assert.equal(fr["bigRoom.error.BIG_ROOM_RELEASE_WITHOUT_MODEL"], "Cette release n'a pas encore de modèle de big room.");
});

test("Label variant shown in both languages: every variant has a text in each language and the two languages differ", () => {
  for (const k of VARIANTES) {
    assert.notEqual(en[k], fr[k], `${k} reads the same in both languages: a variant is translated, not copied`);
  }
  assert.notEqual(en["bigRoom.label.iteration.iteration"], en["bigRoom.label.iteration.sprint"], "two variants of a notion read differently");
});

test("key parity: the bigRoom keys of the two catalogues are the same set", () => {
  assert.deepEqual(cles(en).sort(), cles(fr).sort());
  assert.ok(cles(en).includes("bigRoom.warning.event_on_holiday"), "the catalogues of the event plan are there (the check is not vacuous)");
});

// Scenario "Catalogue check".
test("Catalogue check: no key and no text of the module holds a term of a named scaling framework", () => {
  assert.ok(cles(en).length >= 30, "the module's catalogue is read in full (not vacuous)");
  assert.ok(cles(en).includes("bigRoom.warning.event_on_holiday"), "the keys of this change are read too");
  for (const [langue, c] of [["en", en], ["fr", fr]] as const) {
    for (const k of cles(c)) {
      for (const terme of TERMES_DE_CADRE_NOMME) {
        assert.doesNotMatch(c[k]!, motif(terme), `${langue} text of ${k} holds "${terme}"`);
        assert.doesNotMatch(k.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[._]/g, " "), motif(terme), `key ${k} holds "${terme}"`);
      }
    }
  }
});

test("the method terms kept (Big Room Planning, Program Sync, value stream, ROAM) are not in the closed list of forbidden terms", () => {
  for (const permis of ["Big Room Planning", "value stream", "Program Sync", "ROAM"]) {
    assert.ok(!TERMES_DE_CADRE_NOMME.map((t) => t.toLowerCase()).includes(permis.toLowerCase()), permis);
  }
  for (const retire of ["increment", "tribe"]) assert.ok(TERMES_DE_CADRE_NOMME.includes(retire), retire);
});

function fichiers(dossier: string): string[] {
  return readdirSync(dossier).flatMap((nom) => {
    const chemin = join(dossier, nom);
    return statSync(chemin).isDirectory() ? fichiers(chemin) : [chemin];
  });
}
const SRC = new URL("../src/", import.meta.url).pathname;

// Requirement of the proposals: "SHALL NOT compute the proposal in the front or in the formatting of an answer"; task 4.7: "no calculation in a component".
test("no calculation in the front: no component imports a placement or proposal function of the big room contract", () => {
  const FONCTIONS = /\b(proposerAnnee|proposerDateEvenement|placerJalons|placerSynchros|composerCalendrierAnnuel|avertissementsDateEvenement|validerModele)\b/;
  for (const f of fichiers(SRC).filter((x) => /\.(ts|tsx)$/.test(x))) {
    assert.doesNotMatch(readFileSync(f, "utf8"), FONCTIONS, `${f} computes in the front`);
  }
});

test("the front reads the event date and the event plan through the server routes (the api module of the big room names them)", () => {
  const api = readFileSync(join(SRC, "api/bigRoom.ts"), "utf8");
  assert.match(api, /event-date/, "the write of the event date");
  assert.match(api, /event-plan/, "the read of the milestones and syncs");
  assert.match(api, /annual-calendar/, "the read of the annual calendar");
});
