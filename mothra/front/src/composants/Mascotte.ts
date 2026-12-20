// The Mascot (mothra-pmzilla-identity I14): one neutral pose, an inline SVG, decorative (`aria-hidden`, no text node, no `title`, no `aria-label`,
// never focusable, never alone: the `h1` of the band is its visible text). Shown in the brand band of the home only, in place of the large
// silhouette. The drawing is the neutral pose of the Mascot (paths of the geometry module, no colour and no unit): the body reads `hero-text`,
// the bars `mark-bars-on-hero`, the eye shape `hero-text` (as the body), the dot `hero-bg`, by the classes of the stylesheet. Size by token (`hero-figure-size`).
// The Mascot has no name in any text, key, prop or identifier.
// Replaces: the large silhouette of the home band. Removal: permanent while the home shows the Mascot.
import { createElement as h } from "react";
import type { ReactElement } from "react";

import { BARRES, CORPS, OEIL, POINT } from "./silhouetteGeometrie.ts";

export function Mascotte(): ReactElement {
  return h(
    "svg",
    { viewBox: "0 0 130 130", "aria-hidden": "true", focusable: "false", className: "mascotte mascotte-grande" },
    h(
      "g",
      { className: "mascotte-barres" },
      BARRES.map((b) => h("rect", { key: b.x, x: b.x, y: b.y, width: b.largeur, height: b.hauteur, rx: b.rayon })),
    ),
    h("path", { className: "mascotte-corps", d: CORPS }),
    h("path", { className: "mascotte-corps", d: OEIL }),
    h("circle", { className: "mascotte-point", cx: POINT.cx, cy: POINT.cy, r: POINT.r }),
  );
}
