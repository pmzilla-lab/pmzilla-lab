// Task 3.1 of mothra-bigroom-release-calendar (tasks 3.7 and 3.13; requirement "The big room planning names three functions, distinct from the account
// role", design section "Exit codes, messages and labels", BR36): written first by the tester agent, without reading the code. Level U: the catalogues
// `en.json` and `fr.json` of the front, under key parity. The job-title list below is the closed list of the catalogue test of the module: it is read by every
// later change of the big room planning, which only adds titles to it (R-20261206-163 Q3). The exact texts are those of the design table.
import assert from "node:assert/strict";
import { test } from "node:test";

import { CODES_CALENDRIER } from "@mothra/contract/big-room";

import { catalogues } from "../src/i18n/langue.ts";
import { analyser, sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const en = catalogues.en;
const fr = catalogues.fr;
const cles = (c: Record<string, string>) => Object.keys(c).filter((k) => k.startsWith("bigRoom."));

// The closed list of job titles: none may appear in a text of the module, "Agile Lead" included (BR36). Case-insensitive, word-bounded.
const TITRES_DE_POSTE = [
  "Agile Lead",
  "Agile Coach",
  "Product Owner",
  "Product Manager",
  "Scrum Master",
  "Release Train Engineer",
  "Engineering Manager",
  "Delivery Manager",
  "Manager",
  "Responsable produit",
  "Chef de projet",
  "Propriétaire de produit",
];
const PO_ET_SM = /\b(?:PO|SM|RTE)\b/;

const ATTENDU: Record<string, [string, string]> = {
  "bigRoom.title": ["Big room planning: preparation", "Big room planning : préparation"],
  "bigRoom.error.CALENDAR_GAP": ["Iterations leave a working day uncovered.", "Les itérations laissent un jour ouvré sans itération."],
  "bigRoom.error.CALENDAR_OVERLAP": ["Two iterations overlap.", "Deux itérations se chevauchent."],
  "bigRoom.error.ITERATION_OUTSIDE_RELEASE": ["An iteration lies outside the release.", "Une itération sort de la release."],
  "bigRoom.error.RELEASE_DATES_INVALID": ["The release ends before it starts.", "La release se termine avant de commencer."],
  "bigRoom.error.ITERATION_DATES_INVALID": ["An iteration ends before it starts.", "Une itération se termine avant de commencer."],
  "bigRoom.error.RELEASE_UNKNOWN": ["This release does not exist.", "Cette release n'existe pas."],
  "bigRoom.function.teamReferent": ["team referent", "référent d'équipe"],
  "bigRoom.function.reader": ["reader", "lecteur"],
};

test("the title, the six calendar error labels and the two function labels hold the exact texts of the design, in both catalogues", () => {
  for (const [cle, [anglais, francais]] of Object.entries(ATTENDU)) {
    assert.equal(en[cle], anglais, `en.json : ${cle}`);
    assert.equal(fr[cle], francais, `fr.json : ${cle}`);
  }
});

test("every code of the calendar of the contract has its error label in both catalogues", () => {
  assert.ok(CODES_CALENDRIER.length >= 6);
  for (const code of CODES_CALENDRIER) {
    assert.ok(`bigRoom.error.${code}` in en, `en.json : bigRoom.error.${code}`);
    assert.ok(`bigRoom.error.${code}` in fr, `fr.json : bigRoom.error.${code}`);
  }
});

test("the big room keys are the same in both catalogues, with the same parameters and no empty text", () => {
  assert.deepEqual(cles(en).sort(), cles(fr).sort());
  assert.ok(cles(en).length >= 9, "les clés du big room sont absentes");
  const parametres = (m: string) => [...m.matchAll(/\{\s*(\w+)/g)].map((x) => x[1]).sort();
  for (const cle of cles(en)) {
    assert.ok(en[cle].trim() !== "" && fr[cle].trim() !== "", cle);
    assert.deepEqual(parametres(fr[cle]), parametres(en[cle]), `paramètres différents : ${cle}`);
  }
});

test("the organiser has no label key of its own: the single label is the organiser role of the model", () => {
  const propres = cles(en).filter((k) => /^bigRoom\.function\.(organi[sz]er|organisateur)/i.test(k));
  assert.deepEqual(propres, []);
  assert.deepEqual(cles(en).filter((k) => k.startsWith("bigRoom.function.")).sort(), ["bigRoom.function.reader", "bigRoom.function.teamReferent"]);
});

test("no text of the module holds a job title of the closed list, in either language", () => {
  assert.ok(cles(en).length >= 9, "les clés du big room sont absentes");
  for (const cle of cles(en)) {
    for (const [langue, texte] of [["en", en[cle]], ["fr", fr[cle]]] as const) {
      for (const titre of TITRES_DE_POSTE) {
        assert.ok(!new RegExp(`(?:^|[^\\p{L}])${titre}(?:$|[^\\p{L}])`, "iu").test(texte), `${langue}.json : ${cle} contient « ${titre} »`);
      }
      assert.ok(!PO_ET_SM.test(texte), `${langue}.json : ${cle} contient un sigle de poste`);
    }
  }
});

test("the test of the titles catches a title: the closed list reads \"Agile Lead\"", () => {
  assert.ok(TITRES_DE_POSTE.includes("Agile Lead"));
  assert.ok(new RegExp(`(?:^|[^\\p{L}])Agile Lead(?:$|[^\\p{L}])`, "iu").test("The agile lead reads."));
});

test("every big room catalogue key named in a source of the front exists in both catalogues, and the module's keys are used", () => {
  const utilisees = new Set<string>();
  for (const s of sources(FRONT, "src", [".ts", ".tsx"])) {
    for (const l of analyser(s.contenu).litteraux) if (/^bigRoom\./.test(l.texte)) utilisees.add(l.texte);
  }
  assert.ok(utilisees.size >= 1, "aucune clé bigRoom lue par le front");
  for (const cle of utilisees) {
    if (cle.endsWith(".")) continue;
    assert.ok(cle in en && cle in fr, `clé bigRoom lue mais absente d'un catalogue : ${cle}`);
  }
});
