// Change mothra-curve-gaps-review-points, rows F4 and F5 of "Tests" (design D1, D3, D5). Written before the code by the tester, without reading the code of the change.
// Scenarios: mothra-front "A band label stays inside its band" and "The value axis shows no scale without a value". The data are synthetic.
// Hypotheses of the tester, to confirm and never to weaken (H-2 of the design): the width of a category is read by `api.size([1, 0])`; the text of a band drawn alone
// gets that width and `overflow: "break"`; the shared label of A-06 keeps the width of its span. The value axis hides `axisLabel.show` and `splitLine.show` (false), keeps `name`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireOptions } from "../src/composants/optionsGraphique.ts";
import type { Libelles, Palette, Style } from "../src/composants/optionsGraphique.ts";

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

// A category 60 pixels wide, centred on rank * 60 + 30.
const LARGEUR = 60;

function serieMarques(options: Objet): { data: number[][]; renderItem: (p: unknown, a: unknown) => { children: Objet[] } } {
  const trouvee = (options.series as Objet[]).find((s) => s.type === "custom");
  assert.ok(trouvee, "a custom series draws the bands");
  return trouvee as never;
}
function dessin(options: Objet, indice: number): { rect: Objet; texte: Objet | undefined } {
  const serie = serieMarques(options);
  const [rang, rangMarque] = serie.data[indice];
  const api = {
    value: (dimension: number) => [rang, rangMarque][dimension],
    coord: ([x]: [number, number]) => [x * LARGEUR + LARGEUR / 2, 0],
    size: () => [LARGEUR, 0],
  };
  const { children } = serie.renderItem({ coordSys: { x: 40, y: 10, width: 400, height: 200 } }, api);
  return { rect: children[0], texte: children[1] };
}
const styleTexte = (d: { texte: Objet | undefined }): Objet => (d.texte?.style ?? {}) as Objet;

// ---- F4: a band label lives in its band -------------------------------------------------------------------------------------

test("F4 a masked, an insufficient and a no-data band drawn alone: text width is the category width, overflow is break, label unchanged", () => {
  const points: Points = [
    { quarter: "2026-Q3", lead: masquee, cycle: masquee },
    { quarter: "2026-Q4", lead: valeur(40), cycle: valeur(10) },
    { quarter: "2027-Q1", lead: insuffisante, cycle: insuffisante },
    { quarter: "2027-Q2", state: "no_data" },
    { quarter: "pooled_year", lead: valeur(38), cycle: valeur(11) },
  ];
  const options = construireOptions(points, LIBELLES, PALETTE, STYLE) as Objet;
  const rangs = serieMarques(options).data.map(([rang]) => rang);
  assert.deepEqual(rangs, [0, 2, 3], "three bands, each alone");
  const attendus: Array<[number, (t: string) => boolean]> = [
    [0, (t) => t === LIBELLES.masked],
    [1, (t) => t.endsWith(LIBELLES.insufficient)],
    [2, (t) => t === LIBELLES.noData],
  ];
  for (const [indice, estLeBon] of attendus) {
    const s = styleTexte(dessin(options, indice));
    assert.equal(s.width, LARGEUR, `band ${String(indice)}: the text is as wide as its category`);
    assert.equal(s.overflow, "break", `band ${String(indice)}: the text wraps, never truncated`);
    assert.ok(estLeBon(String(s.text)), `band ${String(indice)}: the label is unchanged: ${String(s.text)}`);
    assert.equal(s.fontSize, STYLE.fontSize, "font size unchanged");
    assert.equal(s.fontFamily, STYLE.fontFamily, "font family unchanged");
  }
});

test("F4 the shared label of three all-insufficient quarters keeps the width of the three bands together, with overflow break", () => {
  const points: Points = [
    { quarter: "2026-Q3", lead: insuffisante, cycle: insuffisante },
    { quarter: "2026-Q4", lead: insuffisante, cycle: insuffisante },
    { quarter: "2027-Q1", lead: insuffisante, cycle: insuffisante },
  ];
  const options = construireOptions(points, LIBELLES, PALETTE, STYLE) as Objet;
  const premier = dessin(options, 0);
  assert.equal(styleTexte(premier).width, 3 * LARGEUR, "the width of the span of the three bands");
  assert.equal(styleTexte(premier).overflow, "break");
  assert.equal(dessin(options, 1).texte, undefined, "the other bands draw their outline only");
  assert.equal(dessin(options, 2).texte, undefined);
});

// ---- F5: no value scale without a value --------------------------------------------------------------------------------------

function axeY(options: Objet): { axisLabel?: { show?: boolean }; splitLine?: { show?: boolean }; name?: string } {
  return options.yAxis as never;
}

test("F5 no value at any category: the value axis labels and split lines are hidden, the axis name is kept", () => {
  const points: Points = [
    { quarter: "2026-Q3", lead: masquee, cycle: masquee },
    { quarter: "2026-Q4", lead: insuffisante, cycle: insuffisante },
    { quarter: "2027-Q1", state: "no_data" },
    { quarter: "pooled_year", lead: masquee, cycle: masquee },
  ];
  const axe = axeY(construireOptions(points, LIBELLES, PALETTE, STYLE) as Objet);
  assert.equal(axe.axisLabel?.show, false, "no tick labels");
  assert.equal(axe.splitLine?.show, false, "no split lines");
  assert.equal(axe.name, LIBELLES.axis, "the name stays");
});

test("F5 one value at one category: the value axis shows its labels and its split lines", () => {
  const points: Points = [
    { quarter: "2026-Q3", state: "no_data" },
    { quarter: "2026-Q4", lead: valeur(40), cycle: valeur(10) },
    { quarter: "2027-Q1", state: "no_data" },
  ];
  const axe = axeY(construireOptions(points, LIBELLES, PALETTE, STYLE) as Objet);
  assert.notEqual(axe.axisLabel?.show, false, "tick labels shown");
  assert.notEqual(axe.splitLine?.show, false, "split lines shown");
  assert.equal(axe.name, LIBELLES.axis);
});

test("F5 a value only in the pooled year counts as a value: the scale stays", () => {
  const points: Points = [
    { quarter: "2026-Q3", lead: masquee, cycle: masquee },
    { quarter: "pooled_year", lead: valeur(38), cycle: valeur(11) },
  ];
  const axe = axeY(construireOptions(points, LIBELLES, PALETTE, STYLE) as Objet);
  assert.notEqual(axe.axisLabel?.show, false);
  assert.notEqual(axe.splitLine?.show, false);
});
