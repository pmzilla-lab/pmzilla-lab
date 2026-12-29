// Task 3.1 of mothra-bigroom-readiness-checkpoint (requirements of its spec; design RC1 to RC3, H-13): written first by the tester agent, without reading the code.
// Level C, synthetic models only. Texts are those of design RC2, word for word.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { validerModele } from "../src/big-room/pur.ts";
import { donnees, fonction } from "./big-room-documents-aide.ts";
import { avec, cataloguesSynthetiques, modeleUnNiveau } from "./modele-synthetique.ts";

const CODES = ["solutionEpicsChecked", "solutionEpicsStoryMap", "solutionEpicsRiskiestAssumptions", "solutionEpicsAssumptionTests"];
const TEXTES = {
  en: [
    'Readiness Checkpoint: each epic of the group has been checked for arriving as a solution ("build X") with no need or expected result stated.',
    "Each epic that arrived as a solution has a story map.",
    "For each epic that arrived as a solution, its three riskiest assumptions are named.",
    "Each of these assumptions has a test planned before the planning.",
  ],
  fr: [
    "Readiness Checkpoint : chaque epic du groupe a été examinée pour savoir si elle est arrivée comme une solution (« construire X »), sans besoin ni résultat visé.",
    "Chaque epic arrivée comme une solution a une story map.",
    "Pour chaque epic arrivée comme une solution, ses trois hypothèses les plus risquées sont nommées.",
    "Chacune de ces hypothèses a un test prévu avant la planification.",
  ],
};
const lire = (langue: "en" | "fr"): Record<string, string> =>
  JSON.parse(readFileSync(fileURLToPath(new URL(`../../front/src/i18n/${langue}.json`, import.meta.url)), "utf8"));
const reels = { en: lire("en"), fr: lire("fr") };
const cle = (code: string) => `bigRoom.doc.criterion.${code}`;
const liste = (criteres: string[], langue: "en" | "fr"): string[] => {
  const d = donnees({ readiness: { date: "2027-03-01", criteria: criteres } });
  const md = fonction("listeEnMarkdown")(fonction("composerListeDeControle")(d), reels[langue]) as string;
  return md.split("\n");
};

test("Checkpoint listed by the model: each of the four keys is in both catalogues, non empty, with the text of RC2", () => {
  for (const langue of ["en", "fr"] as const) {
    CODES.forEach((code, i) => assert.equal(reels[langue][cle(code)], TEXTES[langue][i], `${langue} ${cle(code)}`));
  }
});

test("Checkpoint listed by the model: a model listing the four codes is valid with both catalogues of the front", () => {
  const synth = cataloguesSynthetiques();
  const cat = { en: { ...synth.en, ...reels.en }, fr: { ...synth.fr, ...reels.fr } };
  const m = avec(modeleUnNiveau(), (x) => { x.readiness = { criteria: ["rankedListFrozen", ...CODES] }; });
  assert.deepEqual(validerModele(m, cat), { ok: true });
});

test("Checkpoint listed by the model: the checklist in English has the four lines '- [ ] <text>' in the order of the model, and no checked box", () => {
  const lignes = liste(CODES, "en");
  const cases = lignes.filter((l) => /^- \[.\] /.test(l));
  assert.deepEqual(cases, TEXTES.en.map((t) => `- [ ] ${t}`));
  assert.ok(!lignes.some((l) => /^- \[[^ ]\]/.test(l)));
});

test("Order of the model: the same codes listed in another order come out in that order", () => {
  const inverse = [...CODES].reverse();
  const cases = liste(inverse, "en").filter((l) => /^- \[ \] /.test(l));
  assert.deepEqual(cases, [...TEXTES.en].reverse().map((t) => `- [ ] ${t}`));
});

test("Checkpoint in French: the four French texts in the same order, none of the English texts", () => {
  const lignes = liste(CODES, "fr");
  assert.deepEqual(lignes.filter((l) => /^- \[ \] /.test(l)), TEXTES.fr.map((t) => `- [ ] ${t}`));
  const corps = lignes.join("\n");
  for (const t of TEXTES.en) assert.ok(!corps.includes(t), "an English text in the French file");
});

test("Checkpoint not listed: criteria that hold none of the four codes give a checklist without their texts (the offer exists in both catalogues)", () => {
  for (const langue of ["en", "fr"] as const) {
    CODES.forEach((code) => assert.ok(reels[langue][cle(code)], `precondition: ${langue} ${cle(code)} exists`));
    const corps = liste(["rankedListFrozen", "cutLineSet"], langue).join("\n");
    assert.ok(corps.includes(reels[langue][cle("cutLineSet")]!), "the listed criterion is there");
    for (const t of TEXTES[langue]) assert.ok(!corps.includes(t), `${langue}: a checkpoint text without being listed`);
  }
});

test("Model without readiness: the checklist holds none of the four texts, and the model without the key stays valid (H-13)", () => {
  for (const langue of ["en", "fr"] as const) {
    CODES.forEach((code) => assert.ok(reels[langue][cle(code)], `precondition: ${langue} ${cle(code)} exists`));
    const d = donnees();
    delete (d as Record<string, unknown>).readiness;
    d.readiness = { date: null, criteria: [] };
    const md = fonction("listeEnMarkdown")(fonction("composerListeDeControle")(d), reels[langue]) as string;
    for (const t of TEXTES[langue]) assert.ok(!md.includes(t));
  }
  const synth = cataloguesSynthetiques();
  const m = avec(modeleUnNiveau(), (x) => { delete x.readiness; });
  assert.deepEqual(validerModele(m, { en: { ...synth.en, ...reels.en }, fr: { ...synth.fr, ...reels.fr } }), { ok: true });
});

test("Nothing computed for the checkpoint: the composed checklist holds the four codes with empty boxes and no count, share or status", () => {
  const d = donnees({ readiness: { date: "2027-03-01", criteria: CODES } });
  const l = fonction("composerListeDeControle")(d);
  assert.deepEqual(l.criteria.map((c: any) => [c.criterion, c.checked]), CODES.map((c) => [c, false]));
  assert.ok(!/status|share|count|percent|ratio/i.test(JSON.stringify(l)));
  const md = fonction("listeEnMarkdown")(l, reels.en) as string;
  assert.ok(!/\d+\s*%/.test(md) && !/\[x\]/i.test(md));
});
