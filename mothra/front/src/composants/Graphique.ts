// The lead time / cycle time chart (design D19, D22). The chart is drawn by ECharts in the browser from options built by a pure
// function; the table beside it shows the same points, so the chart is never the only way to read a figure. Labels come from the
// catalogue, colours and styles from the design tokens. ECharts is loaded on demand (its own chunk): the page shows its table first.
import { createElement as h, Fragment, useEffect, useRef, useState } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { cleErreur } from "../api/vue.ts";
import { construireOptions, gapLegendLines, JETONS_PALETTE, JETONS_STYLE, lirePalette, lireStyle } from "./optionsGraphique.ts";
import type { Libelles, Palette, PointDeGraphique, ReglageTrous, Style } from "./optionsGraphique.ts";
import { libelleTrimestre } from "./trimestre.ts";

type Instance = ReturnType<typeof import("./echarts.ts").creerGraphique>;

interface PropsGraphique {
  points: readonly PointDeGraphique[];
  // The ids of the equivalent table and, while masking is on, of the sentence that states the threshold (aria-describedby).
  idTableau?: string;
  idSeuil?: string;
  // The measure of the gap rule. In the browser the component takes it itself from the canvas and the drawn chart; given here, it replaces it.
  reglageTrous?: ReglageTrous;
}

// The width of a word in the font of the band text; none without a canvas, and the rule is then not evaluated.
function wordMeasurer(aspect: Style): ReglageTrous["mesurerMot"] | undefined {
  const context = document.createElement("canvas").getContext("2d");
  if (context === null) return undefined;
  return (mot, styleTexte) => {
    // The CSS font shorthand of the canvas, not a text shown.
    context.font = [styleTexte ?? "normal", `${aspect.fontSize}px`, aspect.fontFamily].join(" ");
    return context.measureText(mot).width;
  };
}

// The width of a category of the drawn chart: the distance between two neighbouring ones, the whole chart when there is only one.
function categoryWidth(chart: Instance, points: readonly PointDeGraphique[]): number {
  if (points.length < 2) return chart.getWidth();
  return chart.convertToPixel({ xAxisIndex: 0 }, 1) - chart.convertToPixel({ xAxisIndex: 0 }, 0);
}

// The legend reads only the texts of the marks: palette and style, which give their colours, are not needed for it.
const NO_PALETTE = Object.fromEntries(Object.keys(JETONS_PALETTE).map((k) => [k, ""])) as unknown as Palette;
const NO_STYLE = Object.fromEntries(Object.keys(JETONS_STYLE).map((k) => [k, ""])) as unknown as Style;

export function Graphique({ points, idTableau, idSeuil, reglageTrous }: PropsGraphique): ReactElement {
  const intl = useIntl();
  const conteneur = useRef<HTMLDivElement>(null);
  const [echec, setEchec] = useState(false);
  const [measured, setMeasured] = useState<ReglageTrous | undefined>(undefined);
  const libelles: Libelles = {
    lead: intl.formatMessage({ id: "tableau.series.lead" }),
    cycle: intl.formatMessage({ id: "tableau.series.cycle" }),
    axis: intl.formatMessage({ id: "tableau.axis.days" }),
    masked: intl.formatMessage({ id: "cellState.masked" }),
    insufficient: intl.formatMessage({ id: "state.insufficient_sample" }),
    noData: intl.formatMessage({ id: "tableau.noData" }),
    quarter: (brut) => libelleTrimestre(brut, (id, valeurs) => intl.formatMessage({ id }, valeurs)),
  };
  const etiquette = [
    libelles.lead,
    libelles.cycle,
    libelles.axis,
    libelles.masked,
    libelles.insufficient,
    libelles.noData,
    intl.locale,
  ].join("|");
  useEffect(() => {
    const element = conteneur.current;
    if (element === null) return undefined;
    let annule = false;
    let graphique: Instance | null = null;
    // Draws, reads the width of a category on the drawing, then draws again under the gap rule (design D1).
    const draw = (): void => {
      if (graphique === null) return;
      const palette = lirePalette(document.documentElement);
      const aspect = lireStyle(document.documentElement);
      graphique.setOption(construireOptions(points, libelles, palette, aspect), true);
      const mesurerMot = wordMeasurer(aspect);
      if (mesurerMot === undefined) return;
      const reglage = { mesurerMot, largeurCategorie: categoryWidth(graphique, points) };
      graphique.setOption(construireOptions(points, libelles, palette, aspect, reglage), true);
      setMeasured(reglage);
    };
    // The band width follows the chart width: the rule is evaluated again at each resize.
    const adapter = (): void => {
      graphique?.resize();
      draw();
    };
    // The drawing follows the width of its container, not only the window: a change of the viewport or of the column resizes it (WCAG 1.4.10).
    const observateur = typeof ResizeObserver === "undefined" ? undefined : new ResizeObserver(adapter);
    observateur?.observe(element);
    setEchec(false);
    // A failed load (or a failed drawing) is shown as the internal error beside the table, never a silent empty zone (A-84).
    void import("./echarts.ts")
      .then(({ creerGraphique }) => {
        if (annule) return;
        graphique = creerGraphique(element);
        draw();
        // A font that arrives after the first drawing changes the width of the words.
        void document.fonts?.ready.then(() => {
          if (!annule) draw();
        });
        // Fallback only: with a ResizeObserver the window listener would resize twice.
        if (observateur === undefined) window.addEventListener("resize", adapter);
      })
      .catch(() => {
        if (!annule) setEchec(true);
      });
    return () => {
      annule = true;
      observateur?.disconnect();
      window.removeEventListener("resize", adapter);
      graphique?.dispose();
    };
    // The labels are rebuilt on every render; their joined text changes only with the language.
  }, [points, etiquette]);
  const decritPar = [idTableau, idSeuil].filter((i): i is string => i !== undefined).join(" ");
  const reglage = reglageTrous ?? measured;
  const lines = reglage === undefined ? [] : gapLegendLines(points, libelles, NO_PALETTE, NO_STYLE, reglage);
  // Nothing to draw: a sentence, never an empty frame (R-1108).
  if (points.length === 0) return h("p", { className: "chart-empty" }, intl.formatMessage({ id: "tableau.chart.empty" }));
  return h(
    Fragment,
    null,
    h("div", {
      className: "graphique",
      role: "img",
      "aria-label": intl.formatMessage({ id: "tableau.chart.label" }),
      "aria-describedby": decritPar === "" ? undefined : decritPar,
      ref: conteneur,
    }),
    lines.length === 0
      ? null
      : h(
          "ul",
          { className: "legende-trous" },
          lines.map((line) => h("li", { key: line.quarter }, intl.formatMessage({ id: "tableau.chart.gapLegend.item" }, line))),
        ),
    echec ? h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: cleErreur("INTERNAL") })) : null,
  );
}
