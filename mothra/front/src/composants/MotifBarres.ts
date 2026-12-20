// The section motif of the identity (mothra-pmzilla-identity I6): five mini bars before a section title, decorative (`aria-hidden`), never carrying
// information. Drawn on its own small grid; the colour is the one of the stylesheet.
// Replaces: nothing. Removal: permanent while section titles carry the motif.
import { createElement as h } from "react";
import type { ReactElement } from "react";

const HAUTEURS = [4, 7, 10, 13, 16] as const;

export function MotifBarres(): ReactElement {
  return h(
    "svg",
    { viewBox: "0 0 29 16", "aria-hidden": "true", focusable: "false", className: "motif-barres" },
    HAUTEURS.map((hauteur, rang) => h("rect", { key: hauteur, x: rang * 6, y: 16 - hauteur, width: 4, height: hauteur, rx: 1 })),
  );
}
