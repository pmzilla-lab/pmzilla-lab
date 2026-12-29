// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Tasks 28.2, 29, 64.2 (design D4, D5, D9): offered charts, labels of the two catalogues. The screens themselves are walked by tests/e2e.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";

import { catalogues } from "../src/i18n/langue.ts";
import { graphiquesOfferts } from "../src/pages/PageTableau.ts";

test("Charts with a served sheet: backlog_h2 is served, offered on the synthetic dataset, not on real data until R-1123 (author, 27/12)", () => {
  assert.ok((SHEET_CHARTS as readonly string[]).includes("backlog_h2"));
  assert.ok((graphiquesOfferts(false) as readonly string[]).includes("backlog_h2"));
  assert.ok(!(graphiquesOfferts(true) as readonly string[]).includes("backlog_h2"));
});

const D9: Array<[string, string]> = [
  ["Backlog size and age", "Taille et âge du backlog"],
  ["unplanned work not measurable per team: the defects' team field is not filled often enough", "travail non planifié non mesurable par équipe : le champ équipe des défauts n'est pas assez renseigné"],
  ["data error", "erreur de données"],
  ["method error", "erreur de méthode"],
  ["scope error", "erreur de périmètre"],
  ["share over a year above the age threshold", "part de plus d'un an au-dessus du seuil d'âge"],
  ["share over a year not above the age threshold", "part de plus d'un an pas au-dessus du seuil d'âge"],
  ["backlog size above the threshold", "taille du backlog au-dessus du seuil"],
  ["backlog size not above the threshold", "taille du backlog pas au-dessus du seuil"],
  ["backlog size masked", "taille du backlog masquée"],
  ["Only a published version can be contested.", "Seule une version publiée peut être contestée."],
  ["This version was replaced.", "Cette version a été remplacée."],
  ["Only the contester can withdraw.", "Seul l'auteur de la contestation peut la retirer."],
  ["This contest is closed.", "Cette contestation est close."],
  ["This version is not contested.", "Cette version n'est pas contestée."],
];

test("design D9: every label is in both catalogues under the same key", () => {
  const entries = Object.entries(catalogues.en as Record<string, string>);
  for (const [en, fr] of D9) {
    const found = entries.filter(([, v]) => v === en).map(([k]) => k);
    assert.ok(found.some((k) => (catalogues.fr as Record<string, string>)[k] === fr), en);
  }
});

test("fingerprint kept and replaced have their labels in both catalogues", () => {
  for (const [lang, expected] of [["en", "fingerprint kept, recomputation impossible after the purge"], ["en", "replaced"], ["fr", "empreinte gardée, recalcul impossible après la purge"], ["fr", "remplacée"]] as const) {
    assert.ok(Object.values(catalogues[lang] as Record<string, string>).some((v) => v.toLowerCase().includes(expected)), expected);
  }
});
