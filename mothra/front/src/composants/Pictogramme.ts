// The pictogram of the identity (mothra-identity-navigation N2): a line drawing on a 24 px grid taken from the source folder of the pictograms, of a closed
// list of names (only those the navigation uses). Decorative: `aria-hidden`, no text, no title, never focusable, always beside a written label. The ink stroke
// is `currentColor`; the detail takes its colour from the stylesheet (role token whose value is `brand-lab`); the size and the stroke come from the tokens
// `icon-size` and `icon-stroke` in the stylesheet. The paths carry no colour and no unit. A name outside the list is refused.
// Replaces: nothing. Removal: permanent while the navigation draws pictograms.
import { createElement as h } from "react";
import type { ReactElement } from "react";

interface Trace {
  encre: readonly (readonly [string, Record<string, string | number>])[];
  detail: readonly (readonly [string, Record<string, string | number>])[];
}

const TRACES = {
  accueil: {
    encre: [["path", { d: "M3 11l9-7 9 7" }], ["path", { d: "M5 10v10h14V10" }]],
    detail: [["path", { d: "M10 20v-6h4v6" }]],
  },
  convictions: {
    encre: [["circle", { cx: 12, cy: 12, r: 9 }], ["circle", { cx: 12, cy: 12, r: 5 }]],
    detail: [["circle", { cx: 12, cy: 12, r: 1 }]],
  },
  mesures: {
    encre: [["path", { d: "M5 20v-5M10 20v-8M15 20v-11" }]],
    detail: [["path", { d: "M20 20V4" }]],
  },
  fiches: {
    encre: [["path", { d: "M14 3H6v18h12V7z" }], ["path", { d: "M14 3v4h4" }]],
    detail: [["path", { d: "M9 14l2 2 4-4" }]],
  },
  "big-room": {
    encre: [["path", { d: "M3 8l9-4 9 4" }], ["path", { d: "M5 10v9M10 10v9M14 10v9M19 10v9M3 20h18" }]],
    detail: [["circle", { cx: 12, cy: 15, r: 1 }]],
  },
  reglages: {
    encre: [
      ["circle", { cx: 12, cy: 12, r: 3 }],
      ["path", { d: "M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1" }],
    ],
    detail: [["circle", { cx: 12, cy: 12, r: 7 }]],
  },
  langue: {
    encre: [["circle", { cx: 12, cy: 12, r: 9 }], ["path", { d: "M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18" }]],
    detail: [["path", { d: "M3 12h18" }]],
  },
  compte: {
    encre: [["path", { d: "M4 21c0-4 4-6 8-6s8 2 8 6" }]],
    detail: [["circle", { cx: 12, cy: 8, r: 4 }]],
  },
  replier: {
    encre: [["path", { d: "M16 6l-6 6 6 6" }]],
    detail: [["path", { d: "M5 5v14" }]],
  },
  deplier: {
    encre: [["path", { d: "M10 6l6 6-6 6" }]],
    detail: [["path", { d: "M5 5v14" }]],
  },
} as const satisfies Record<string, Trace>;

export type NomPictogramme = keyof typeof TRACES;
export const NOMS_PICTOGRAMMES = Object.keys(TRACES) as readonly NomPictogramme[];

export function Pictogramme({ nom }: { nom: string }): ReactElement {
  if (!(NOMS_PICTOGRAMMES as readonly string[]).includes(nom)) throw new Error(`PICTOGRAMME_NOM_HORS_LISTE:${nom}`);
  const trace: Trace = TRACES[nom as NomPictogramme];
  const formes = (liste: Trace["encre"]): ReactElement[] => liste.map(([balise, attributs], rang) => h(balise, { key: rang, ...attributs }));
  return h(
    "svg",
    { viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false", className: "pictogramme", strokeLinecap: "round", strokeLinejoin: "round" },
    h("g", { stroke: "currentColor" }, formes(trace.encre)),
    h("g", { className: "pictogramme-detail" }, formes(trace.detail)),
  );
}
