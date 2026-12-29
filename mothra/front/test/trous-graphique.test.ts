// Change mothra-curve-gaps, slice 2, task 4.1 (rows F1 and F2 of "Tests"; design D3): a gap quarter keeps its place on the chart and cuts the line, and the no-data band is
// told apart from the masked and the insufficient ones without a new colour. Written before the code by the tester, without reading the code. The data are synthetic.
// Hypotheses of the tester, to confirm and never to weaken (the design names the mark kind and the catalogue key, not the rest):
//   - the label of the chart gets a key `noData` (the text of `tableau.noData`), next to `masked` and `insufficient`;
//   - `construireOptions`, `marquesDe` and `etatDuTrimestre` accept the gap point `{ quarter, state: "no_data" }` among the points; the state is `"no_data"`;
//   - the mark of a gap has etat `no_data`, the text of the label alone (no icon), the chart's text colour, and is drawn with a line width of zero and no fill.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { creerGraphique } from "../src/composants/echarts.ts";
import { GLYPHES_ICONES } from "../src/composants/glyphes.ts";
import { construireOptions, etatDuTrimestre, marquesDe } from "../src/composants/optionsGraphique.ts";
import type { Libelles, Palette, Style } from "../src/composants/optionsGraphique.ts";
import { libelleTrimestre } from "../src/composants/trimestre.ts";
import { catalogues } from "../src/i18n/langue.ts";
import type { Jetons } from "../scripts/generer-jetons.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const REEL = JSON.parse(readFileSync(`${FRONT}src/styles/tokens.json`, "utf8")) as Jetons;

type Points = Parameters<typeof construireOptions>[0];
type Objet = Record<string, unknown>;

// Sentinels: every colour, pattern and font of the options must be one of these, so none is written in the builder.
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

const LIBELLES: Libelles = {
  lead: "LEAD-LABEL",
  cycle: "CYCLE-LABEL",
  axis: "AXIS-LABEL",
  masked: "MASKED-LABEL",
  insufficient: "INSUFFICIENT-LABEL",
  noData: "NODATA-LABEL",
  quarter: (brut) => `Q<${brut}>`,
};

const valeur = (x: number) => ({ state: "value" as const, value: x });
const masquee = { state: "masked" as const, threshold: 5 };
const insuffisante = { state: "insufficient_sample" as const };

// F1: a value point, a gap point, a value point and the pooled year.
const AVEC_TROU: Points = [
  { quarter: "2026-Q3", lead: valeur(40), cycle: valeur(10) },
  { quarter: "2026-Q4", state: "no_data" },
  { quarter: "2027-Q1", lead: valeur(36), cycle: valeur(12) },
  { quarter: "pooled_year", lead: valeur(38), cycle: valeur(11) },
];

// F2: the three causes on one chart, then the pooled year.
const TROIS_CAUSES: Points = [
  { quarter: "2026-Q3", lead: masquee, cycle: masquee },
  { quarter: "2026-Q4", lead: insuffisante, cycle: insuffisante },
  { quarter: "2027-Q1", state: "no_data" },
  { quarter: "pooled_year", lead: valeur(38), cycle: valeur(11) },
];

function series(options: Objet): Objet[] {
  return options.series as Objet[];
}
function lignes(options: Objet): Objet[] {
  return series(options).filter((s) => s.type === "line");
}
function serieMarques(options: Objet): Objet | undefined {
  return series(options).find((s) => s.type === "custom");
}
function rangsMarques(options: Objet): number[] {
  return ((serieMarques(options)?.data ?? []) as number[][]).map(([rang]) => rang);
}

// What the custom series draws for one mark, with a fake chart API of one band of width 100 centred on the rank (rank * 100 + 50).
function dessin(options: Objet, indice: number): { rect: Objet; texte: Objet | undefined } {
  const serie = serieMarques(options) as { data: number[][]; renderItem: (p: unknown, a: unknown) => { children: Objet[] } };
  const [rang, rangMarque] = serie.data[indice];
  const api = {
    value: (dimension: number) => [rang, rangMarque][dimension],
    coord: ([x]: [number, number]) => [x * 100 + 50, 0],
    size: () => [100, 0],
  };
  const { children } = serie.renderItem({ coordSys: { x: 40, y: 10, width: 400, height: 200 } }, api);
  return { rect: children[0], texte: children[1] };
}

// ---- F1: the middle quarter without data ------------------------------------------------------------------------------------

test("F1 the state of a gap point is no_data, never a value, masked or insufficient", () => {
  assert.equal(etatDuTrimestre(AVEC_TROU[1]), "no_data");
  assert.equal(etatDuTrimestre(AVEC_TROU[0]), "value");
});

test("F1 the lead and cycle series hold null at the gap category, and no series connects its line", () => {
  const options = construireOptions(AVEC_TROU, LIBELLES, PALETTE, STYLE) as Objet;
  const deux = lignes(options);
  assert.equal(deux.length, 2);
  for (const serie of deux) {
    const donnees = serie.data as Array<number | null>;
    assert.equal(donnees[1], null, "no value at the gap category");
    assert.ok(donnees[0] !== null && donnees[2] !== null, "the quarters around the gap keep their values");
  }
  for (const serie of series(options)) {
    assert.notEqual(serie.connectNulls, true, "no series sets connectNulls to true");
  }
});

test("F1 the axis keeps the three quarter labels and the pooled year, the gap category included", () => {
  const options = construireOptions(AVEC_TROU, LIBELLES, PALETTE, STYLE) as Objet;
  const categories = (options.xAxis as { data: string[] }).data;
  for (const etiquette of ["Q<2026-Q3>", "Q<2026-Q4>", "Q<2027-Q1>", "Q<pooled_year>"]) assert.ok(categories.includes(etiquette), etiquette);
  assert.equal(categories[1], "Q<2026-Q4>", "the gap quarter keeps its place on the axis");
});

test("F1 one mark of kind no_data at the second category carries the label of the catalogue, and nothing else is marked", () => {
  const marques = marquesDe(AVEC_TROU, LIBELLES, PALETTE, STYLE);
  assert.equal(marques.length, 1);
  assert.equal(marques[0].rang, 1);
  assert.equal(marques[0].etat, "no_data");
  assert.equal(marques[0].texte, LIBELLES.noData);
  assert.deepEqual(rangsMarques(construireOptions(AVEC_TROU, LIBELLES, PALETTE, STYLE) as Objet), [1]);
});

test("F1 the catalogue text of the label, in each language, is the one of the scenario", () => {
  assert.equal(catalogues.en["tableau.noData"], "No data for this quarter");
  assert.equal(catalogues.fr["tableau.noData"], "Aucune donnée pour ce trimestre");
});

// The chart as ECharts renders it (server-side SVG, no browser), with the real catalogue and the real tokens.
const REEL_STYLE: Style = {
  maskedBorderStyle: REEL.scale["cell-masked-border-style"],
  insufficientBorderStyle: REEL.scale["cell-insufficient-border-style"],
  maskedFontStyle: REEL.scale["cell-masked-font-style"],
  insufficientFontStyle: REEL.scale["cell-insufficient-font-style"],
  insufficientBackground: REEL.scale["cell-insufficient-background"],
  borderWidth: 1,
  seriesWidth: 2,
  fontFamily: REEL.scale["font-family"],
  fontSize: 14,
};
const PALETTE_SVG: Palette = Object.fromEntries(
  Object.keys(PALETTE).map((cle, rang) => [cle, `#${String(rang + 1).padStart(2, "0").repeat(3)}`]),
) as unknown as Palette;

function svg(langue: "en" | "fr", points: Points): string {
  const c = catalogues[langue];
  const libelles: Libelles = {
    lead: c["tableau.series.lead"],
    cycle: c["tableau.series.cycle"],
    axis: c["tableau.axis.days"],
    masked: c["cellState.masked"],
    insufficient: c["state.insufficient_sample"],
    noData: c["tableau.noData"],
    quarter: (brut) => libelleTrimestre(brut, (id, v) => c[id].replace("{quarter}", v.quarter).replace("{year}", v.year)),
  };
  const graphique = creerGraphique(null, 640, 320);
  graphique.setOption(construireOptions(points, libelles, PALETTE_SVG, REEL_STYLE));
  const sortie = graphique.renderToSVGString();
  graphique.dispose();
  return sortie;
}

test("F1 the rendered chart shows the no-data label in English and in French, and the three quarters on the axis", () => {
// Assertion modifiée sous mothra-curve-gaps-review-points (D1, spec « A band label stays inside its band ») : avant, le libellé était un seul <text> contenant la phrase entière (trous-graphique.test.ts) ; après, le libellé peut passer sur plusieurs <text>/<tspan> : on concatène les morceaux et on vérifie la phrase complète.
  // A label is one <text> element, or a contiguous run of <text> elements (wrapped lines, tspans inside) whose joined content is exactly the label: never a substring.
  const libelleExact = (s: string, libelle: string): boolean => {
    const textes = [...s.matchAll(/<text[^>]*>(.*?)<\/text>/gs)].map((m) => m[1].replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim());
    for (let i = 0; i < textes.length; i++) {
      let joint = "";
      for (let j = i; j < Math.min(textes.length, i + 8); j++) {
        joint = (joint + " " + textes[j]).trim();
        if (joint === libelle) return true;
      }
    }
    return false;
  };
  assert.ok(libelleExact(svg("en", AVEC_TROU), "No data for this quarter"), "the no-data label is exact");
  assert.ok(libelleExact(svg("fr", AVEC_TROU), "Aucune donnée pour ce trimestre"), "le libellé sans donnée est exact");
  const axe = [...svg("en", AVEC_TROU).matchAll(/<text[^>]*>([^<]*)<\/text>/g)].map((m) => m[1]);
  for (const etiquette of ["Q3 2026", "Q4 2026", "Q1 2027"]) assert.ok(axe.includes(etiquette), `${etiquette} on the axis: ${axe.join(" | ")}`);
});

// ---- F2: three causes on one chart ------------------------------------------------------------------------------------------

test("F2 the masked, the insufficient and the no-data quarters are three marks, in this order", () => {
  const marques = marquesDe(TROIS_CAUSES, LIBELLES, PALETTE, STYLE);
  assert.deepEqual(marques.map((m) => [m.rang, m.etat]), [[0, "masked"], [1, "insufficient_sample"], [2, "no_data"]]);
});

test("F2 the three marks have three different outline patterns and three different texts", () => {
  const marques = marquesDe(TROIS_CAUSES, LIBELLES, PALETTE, STYLE);
  assert.equal(new Set(marques.map((m) => m.motif)).size, 3, "three outline patterns");
  assert.equal(new Set(marques.map((m) => m.texte)).size, 3, "three texts");
  const [masque, insuffisant, sansDonnees] = marques;
  assert.equal(masque.motif, STYLE.maskedBorderStyle);
  assert.equal(insuffisant.motif, STYLE.insufficientBorderStyle);
  assert.equal(masque.texte, LIBELLES.masked);
  assert.equal(sansDonnees.texte, LIBELLES.noData, "no icon: the text is the label alone");
  const glyphe = GLYPHES_ICONES[REEL.states["state-insufficient"].icon];
  assert.equal(insuffisant.texte, `${glyphe} ${LIBELLES.insufficient}`, "the insufficient mark keeps its ellipsis icon");
});

test("F2 the no-data mark is drawn with a line width of zero, no fill, and the text colour and font of the chart", () => {
  const options = construireOptions(TROIS_CAUSES, LIBELLES, PALETTE, STYLE) as Objet;
  const marques = marquesDe(TROIS_CAUSES, LIBELLES, PALETTE, STYLE);
  assert.equal(marques[2].couleurTexte, PALETTE.text, "the chart's text colour, not the masked or insufficient one");
  const masque = dessin(options, 0);
  const sansDonnees = dessin(options, 2);
  assert.equal((masque.rect.style as Objet).lineWidth, STYLE.borderWidth, "the masked band keeps its outline");
  assert.equal((sansDonnees.rect.style as Objet).lineWidth, 0, "no outline on the no-data band");
  const remplissage = (sansDonnees.rect.style as Objet).fill;
  assert.notEqual(remplissage, PALETTE.maskedBackground, "not the masked fill");
  assert.ok(remplissage === undefined || remplissage === "none" || remplissage === "transparent", `no fill (not even the insufficient background): ${String(remplissage)}`);
  const texte = sansDonnees.texte?.style as Objet;
  assert.equal(texte.text, LIBELLES.noData);
  assert.equal(texte.fill, PALETTE.text);
  assert.equal(texte.fontFamily, STYLE.fontFamily);
  assert.equal(texte.fontSize, STYLE.fontSize);
});

test("F2 the lead and cycle series hold null at the three categories, no series value exists there, and no series connects", () => {
  const options = construireOptions(TROIS_CAUSES, LIBELLES, PALETTE, STYLE) as Objet;
  for (const serie of lignes(options)) {
    const donnees = serie.data as Array<number | null>;
    assert.deepEqual(donnees.slice(0, 3), [null, null, null]);
  }
  for (const serie of series(options)) assert.notEqual(serie.connectNulls, true);
});

test("F2 a series with one no-data quarter keeps one label per band, never the shared label of the insufficient quarters", () => {
  const points: Points = [
    { quarter: "2026-Q3", lead: insuffisante, cycle: insuffisante },
    { quarter: "2026-Q4", state: "no_data" },
    { quarter: "2027-Q1", lead: insuffisante, cycle: insuffisante },
  ];
  const options = construireOptions(points, LIBELLES, PALETTE, STYLE) as Objet;
  assert.deepEqual(rangsMarques(options), [0, 1, 2]);
  for (const indice of [0, 1, 2]) assert.ok(dessin(options, indice).texte !== undefined, `band ${String(indice)} draws its own label`);
});

test("F2 no colour token and no contrast pair is added for the no-data band", () => {
  assert.equal(REEL.pairs.length, 55 + 11, "the count of declared pairs is the one before the change");
  assert.doesNotMatch(JSON.stringify(REEL), /no[-_]?data/i);
});
