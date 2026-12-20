// Change mothra-curve-gaps, slice 2, task 4.1 (row F3 of "Tests"; design D4): the dashboard table shows a row for a gap quarter, in French and in English, in the empty cell
// style and never as masked. Written before the code by the tester, without reading the code. The data are synthetic.
// Hypotheses of the tester, to confirm and never to weaken: `TableauLeadCycle` takes the gap point `{ quarter, state: "no_data" }` among its points; the cells of the gap
// row are plain `<td class="cellule">` cells (the empty cell of the component), holding the text of `tableau.noData`.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { TableauLeadCycle } from "../src/composants/TableauLeadCycle.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { rendre, texte } from "./rendu.ts";

type Points = Parameters<typeof TableauLeadCycle>[0]["points"];

const v = (x: number) => ({ state: "value" as const, value: x });

const AVEC_EFFECTIFS: Points = [
  { quarter: "2026-Q3", lead: v(40), cycle: v(10), items: v(25) },
  { quarter: "2026-Q4", state: "no_data" },
  { quarter: "2027-Q1", lead: v(36), cycle: v(12), items: v(27) },
];
const SANS_EFFECTIFS: Points = [
  { quarter: "2026-Q3", lead: v(40), cycle: v(10) },
  { quarter: "2026-Q4", state: "no_data" },
  { quarter: "2027-Q1", lead: v(36), cycle: v(12) },
];

const ATTENDU: Record<Langue, { libelle: string; trimestre: string }> = {
  fr: { libelle: "Aucune donnée pour ce trimestre", trimestre: "T4 2026" },
  en: { libelle: "No data for this quarter", trimestre: "Q4 2026" },
};

function lignes(html: string): string[] {
  const corps = /<tbody>([\s\S]*?)<\/tbody>/.exec(html)?.[1] ?? "";
  return [...corps.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)].map((m) => m[1]);
}
function cellules(ligne: string): string[] {
  return [...ligne.matchAll(/<td[^>]*>[\s\S]*?<\/td>/g)].map((m) => m[0]);
}

for (const langue of ["fr", "en"] as const) {
  test(`F3 the table holds one row per point received, the gap row shows the label in each measure cell (${langue})`, () => {
    const html = rendre(h(TableauLeadCycle, { points: SANS_EFFECTIFS, seuil: 5 }), langue);
    const rows = lignes(html);
    assert.equal(rows.length, 3);
    const cells = cellules(rows[1]);
    assert.deepEqual(cells.map(texte), [ATTENDU[langue].trimestre, ATTENDU[langue].libelle, ATTENDU[langue].libelle]);
  });

  test(`F3 the label is also in the items cell when that column is shown (${langue})`, () => {
    const html = rendre(h(TableauLeadCycle, { points: AVEC_EFFECTIFS, seuil: 5 }), langue);
    const rows = lignes(html);
    assert.equal(rows.length, 3);
    assert.deepEqual(cellules(rows[1]).map(texte), [ATTENDU[langue].trimestre, ATTENDU[langue].libelle, ATTENDU[langue].libelle, ATTENDU[langue].libelle]);
  });

  test(`F3 the gap row is in the empty cell style, never the masked or insufficient one, and holds no number (${langue})`, () => {
    const html = rendre(h(TableauLeadCycle, { points: AVEC_EFFECTIFS, seuil: 5 }), langue);
    const ligne = lignes(html)[1];
    assert.doesNotMatch(ligne, /cellule-masquee|cellule-insuffisante|data-state|icone-etat/);
    assert.doesNotMatch(ligne, /masked|masqué|insufficient|insuffisant/);
    for (const cellule of cellules(ligne).slice(1)) assert.match(cellule, /^<td class="cellule">/, "the plain cell of the component");
    assert.doesNotMatch(texte(ligne).replace(ATTENDU[langue].trimestre, ""), /\d/, "no figure, no zero");
  });

  test(`F3 the rows around the gap are the ones of the points, unchanged (${langue})`, () => {
    const rows = lignes(rendre(h(TableauLeadCycle, { points: AVEC_EFFECTIFS, seuil: 5 }), langue));
    assert.match(texte(rows[0]), /40/);
    assert.match(texte(rows[2]), /36/);
  });
}

test("F3 both catalogues hold the key tableau.noData, with the same parameters", () => {
  assert.equal(typeof catalogues.en["tableau.noData"], "string");
  assert.equal(typeof catalogues.fr["tableau.noData"], "string");
  assert.equal(catalogues.en["tableau.noData"], ATTENDU.en.libelle);
  assert.equal(catalogues.fr["tableau.noData"], ATTENDU.fr.libelle);
  const parametres = (s: string): string[] => [...s.matchAll(/\{(\w+)/g)].map((m) => m[1]).sort();
  assert.deepEqual(parametres(catalogues.en["tableau.noData"]), parametres(catalogues.fr["tableau.noData"]));
});
