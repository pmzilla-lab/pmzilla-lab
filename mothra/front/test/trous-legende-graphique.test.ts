// Change mothra-curve-gaps-review-points, rows F6 and F7 of "Tests" (design D1, option D of H-1: a measure, never a viewport threshold). Written before the code by the tester,
// without reading the code of the change. Scenarios: mothra-front "A band label stays inside its band" (Every word fits, One word too wide, Legend in French) and
// "The gap legend appears only when a label left its band". The data are synthetic.
// Hypotheses of the tester, to confirm and never to weaken (the design names the rule, the key and the legend position, not the identifiers):
//   - optionsGraphique.ts exports `tousLesMotsTiennent(bandes, mesurerMot)`: bandes is an array of { texte, largeur } (the text drawn in a band, the band width in pixels),
//     mesurerMot gives the width of one word; the words are the pieces of the text split on spaces, the ellipsis glyph included; true when every word is <= its band width;
//   - `construireOptions(points, libelles, palette, style, reglage)` takes an optional fifth argument { mesurerMot, largeurCategorie }: without it nothing changes (F4 stays as is);
//     with it, the rule is evaluated on the band labels drawn alone and, when it fails, no band draws a text (the rectangles stay);
//   - the component `Graphique` takes the same object as its optional prop `reglageTrous` (in the browser it is measured with the canvas and again on resize; here it is injected so
//     that the server rendering can evaluate the rule); when the rule fails it renders, right after the chart container, `<ul class="legende-trous">` with one `<li>` per band quarter,
//     in the order of the categories, with no aria-hidden; when it holds, no element of that class;
//   - the line of a quarter is the catalogue key tableau.chart.gapLegend.item with {quarter} (the label of the quarter) and {state} (the band text as the marks carry it, `texte`).
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";

import { Graphique } from "../src/composants/Graphique.ts";
import { GLYPHES_ICONES } from "../src/composants/glyphes.ts";
import * as optionsGraphique from "../src/composants/optionsGraphique.ts";
import { construireOptions, marquesDe } from "../src/composants/optionsGraphique.ts";
// Namespace access: a missing export makes each F6 test fail on its own, not the whole file.
const tousLesMotsTiennent = (...a: unknown[]): boolean => ((optionsGraphique as unknown as Record<string, (...x: unknown[]) => boolean>).tousLesMotsTiennent)(...a);
import type { Libelles, Palette, Style } from "../src/composants/optionsGraphique.ts";
import { libelleTrimestre } from "../src/composants/trimestre.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Langue } from "../src/i18n/langue.ts";
import { rendre, texte } from "./rendu.ts";

type Points = Parameters<typeof construireOptions>[0];
type Objet = Record<string, unknown>;

const PALETTE: Palette = {
  text: "PAL-text",
  textMuted: "PAL-textMuted",
  border: "PAL-border",
  surface: "PAL-surface",
  leadSeries: "PAL-lead",
  cycleSeries: "PAL-cycle",
  maskedText: "PAL-maskedText",
  maskedBackground: "PAL-maskedBg",
  maskedBorder: "PAL-maskedBorder",
  insufficientBorder: "PAL-insufficientBorder",
  insufficientText: "PAL-insufficientText",
};
const STYLE: Style = {
  maskedBorderStyle: "STY-maskedBorder",
  insufficientBorderStyle: "STY-insufficientBorder",
  maskedFontStyle: "STY-maskedFont",
  insufficientFontStyle: "STY-insufficientFont",
  insufficientBackground: "STY-insufficientBackground",
  borderWidth: 7,
  seriesWidth: 5,
  fontFamily: "STY-family",
  fontSize: 13,
};

const valeur = (x: number) => ({ state: "value" as const, value: x });
const masquee = { state: "masked" as const, threshold: 5 };
const insuffisante = { state: "insufficient_sample" as const };

// Three gap quarters drawn alone (a value quarter between them), then the pooled year.
const POINTS: Points = [
  { quarter: "2026-Q3", lead: masquee, cycle: masquee },
  { quarter: "2026-Q4", lead: valeur(40), cycle: valeur(10) },
  { quarter: "2027-Q1", lead: insuffisante, cycle: insuffisante },
  { quarter: "2027-Q2", state: "no_data" },
  { quarter: "pooled_year", lead: valeur(38), cycle: valeur(11) },
];

function libellesDe(langue: Langue): Libelles {
  const c = catalogues[langue];
  return {
    lead: c["tableau.series.lead"],
    cycle: c["tableau.series.cycle"],
    axis: c["tableau.axis.days"],
    masked: c["cellState.masked"],
    insufficient: c["state.insufficient_sample"],
    noData: c["tableau.noData"],
    quarter: (brut) => libelleTrimestre(brut, (id, v) => c[id].replace("{quarter}", v.quarter).replace("{year}", v.year)),
  };
}

// ---- F6: the rule "every word fits" ---------------------------------------------------------------------------------------------

const QUARANTE = (): number => 40;

test("F6 every word narrower than its band: the rule holds, whatever the width of the whole label", () => {
  const bandes = [
    { texte: "masked", largeur: 60 },
    { texte: `${GLYPHES_ICONES.ellipsis} insufficient sample`, largeur: 60 },
    { texte: "No data for this quarter", largeur: 60 },
  ];
  assert.equal(tousLesMotsTiennent(bandes, QUARANTE), true);
});

test("F6 a word as wide as its band still fits (narrower than or as wide as)", () => {
  assert.equal(tousLesMotsTiennent([{ texte: "insufficient sample", largeur: 40 }], QUARANTE), true);
});

test("F6 one word wider than its band fails the rule, even when every other label fits", () => {
  const mesurer = (mot: string): number => (mot === "insufficient" ? 70 : 40);
  const bandes = [
    { texte: "masked", largeur: 45 },
    { texte: `${GLYPHES_ICONES.ellipsis} insufficient sample`, largeur: 45 },
    { texte: "No data for this quarter", largeur: 45 },
  ];
  assert.equal(tousLesMotsTiennent(bandes, mesurer), false);
});

test("F6 the ellipsis glyph counts as a word: it fails the rule when it alone is too wide", () => {
  const mesurer = (mot: string): number => (mot === GLYPHES_ICONES.ellipsis ? 70 : 10);
  assert.equal(tousLesMotsTiennent([{ texte: `${GLYPHES_ICONES.ellipsis} insufficient sample`, largeur: 60 }], mesurer), false);
});

test("F6 the rule is a measure: the same labels hold at one band width and fail at a narrower one, with no other input", () => {
  const bandes = (largeur: number) => [{ texte: "No data for this quarter", largeur }];
  assert.equal(tousLesMotsTiennent(bandes(60), QUARANTE), true);
  assert.equal(tousLesMotsTiennent(bandes(30), QUARANTE), false);
});

test("F6 the rule reads every band, the last one included", () => {
  const mesurer = (mot: string): number => (mot === "quarter" ? 90 : 20);
  const bandes = [
    { texte: "masked", largeur: 60 },
    { texte: "No data for this quarter", largeur: 60 },
  ];
  assert.equal(tousLesMotsTiennent(bandes, mesurer), false);
});

// ---- F6/F7: the options, rule holding then failing -------------------------------------------------------------------------------

function textesDesBandes(options: Objet, largeurCategorie: number): Array<string | undefined> {
  const serie = (options.series as Objet[]).find((s) => s.type === "custom") as { data: number[][]; renderItem: (p: unknown, a: unknown) => { children: Objet[] } };
  return serie.data.map(([rang, rangMarque]) => {
    const api = {
      value: (dimension: number) => [rang, rangMarque][dimension],
      coord: ([x]: [number, number]) => [x * largeurCategorie + largeurCategorie / 2, 0],
      size: () => [largeurCategorie, 0],
    };
    const { children } = serie.renderItem({ coordSys: { x: 40, y: 10, width: 400, height: 200 } }, api);
    return children[1] === undefined ? undefined : String((children[1].style as Objet).text);
  });
}
const QUARANTE_REGLAGE = (largeurCategorie: number) => ({ mesurerMot: QUARANTE, largeurCategorie });

test("F6 rule holding: each band draws its own label, as without a rule", () => {
  const libelles = libellesDe("en");
  const options = construireOptions(POINTS, libelles, PALETTE, STYLE, QUARANTE_REGLAGE(60) as never) as Objet;
  const textes = textesDesBandes(options, 60);
  assert.equal(textes.length, 3);
  assert.equal(textes[0], libelles.masked);
  assert.ok(textes[1]?.endsWith(libelles.insufficient));
  assert.equal(textes[2], libelles.noData);
});

test("F7 rule failing (one word wider than the 45 px bands): no band of the chart has a text element, the rectangles stay", () => {
  const libelles = libellesDe("en");
  const mesurer = (mot: string): number => (mot === "insufficient" ? 70 : 40);
  const options = construireOptions(POINTS, libelles, PALETTE, STYLE, { mesurerMot: mesurer, largeurCategorie: 45 } as never) as Objet;
  assert.deepEqual(textesDesBandes(options, 45), [undefined, undefined, undefined], "no text in any band, not only in the band with the long word");
  const serie = (options.series as Objet[]).find((s) => s.type === "custom") as { data: number[][]; renderItem: (p: unknown, a: unknown) => { children: Objet[] } };
  assert.equal(serie.data.length, 3, "the three bands are still drawn");
});

// ---- F7: the legend ---------------------------------------------------------------------------------------------------------------

test("F7 the catalogue holds the key of the legend line, in English and in French", () => {
  assert.equal(catalogues.en["tableau.chart.gapLegend.item"], "{quarter}: {state}");
  assert.equal(catalogues.fr["tableau.chart.gapLegend.item"], "{quarter} : {state}");
});

// The word that is too wide, in each language (the double measures the word of the label, so the rule fails in both).
const LARGE = (mot: string): number => (mot === "insufficient" || mot === "insuffisant" ? 70 : 40);

function legende(html: string): string | undefined {
  return /<ul class="legende-trous"[^>]*>.*?<\/ul>/s.exec(html)?.[0];
}
function lignes(html: string): string[] {
  return [...(legende(html) ?? "").matchAll(/<li\b[^>]*>(.*?)<\/li>/gs)].map((m) => texte(m[1]).replace(/\s+/g, " ").trim());
}

for (const langue of ["en", "fr"] as const) {
  test(`F7 (${langue}) rule failing: the legend follows the chart, one line per band quarter in the order of the categories, label unchanged`, () => {
    const libelles = libellesDe(langue);
    const html = rendre(h(Graphique, { points: POINTS, reglageTrous: { mesurerMot: LARGE, largeurCategorie: 45 } } as never), langue);
    assert.match(html, /<div class="graphique"[^>]*><\/div><ul class="legende-trous"/, "the legend is the next element after the chart container");
    assert.doesNotMatch(legende(html) ?? "", /aria-hidden/, "not hidden from assistive technologies");
    const marques = marquesDe(POINTS, libelles, PALETTE, STYLE);
    const modele = catalogues[langue]["tableau.chart.gapLegend.item"];
    const attendues = marques.map((m) => modele.replace("{quarter}", libelles.quarter(POINTS[m.rang].quarter)).replace("{state}", m.texte));
    assert.equal(attendues.length, 3);
    assert.deepEqual(lignes(html), attendues);
  });
}

test("F7 rule holding (every word fits): no gap legend after the chart", () => {
  const html = rendre(h(Graphique, { points: POINTS, reglageTrous: { mesurerMot: QUARANTE, largeurCategorie: 60 } } as never), "en");
  assert.doesNotMatch(html, /legende-trous/);
  assert.match(html, /<div class="graphique"/);
});

test("F7 without any measure injected (server rendering, no browser): no gap legend and the container is unchanged", () => {
  const html = rendre(h(Graphique, { points: POINTS }), "en");
  assert.doesNotMatch(html, /legende-trous/);
});
