// The silhouette of the identity (mothra-pmzilla-identity I6): an inline SVG, decorative (`aria-hidden`, no text), whose geometry is the one of the
// geometry module. Fills come from role tokens by class (the body `hero-text` on the band and `text` in the side column, the bars `mark-bars`);
// two sizes by tokens (the large one on the home only). Never carries information: a label always sits next to it.
// Replaces: nothing. Removal: permanent while the identity shows the mark.
import { createElement as h } from "react";
import type { ReactElement } from "react";

import { BARRES, BOITE, CORPS, OEIL, POINT } from "./silhouetteGeometrie.ts";

export type TailleSilhouette = "grande" | "petite";
export type LieuSilhouette = "bandeau" | "colonne";

// The class of each size and place, written in full so that the stylesheet check finds it.
const CLASSE_TAILLE: Record<TailleSilhouette, string> = { grande: "silhouette-grande", petite: "silhouette-petite" };
const CLASSE_LIEU: Record<LieuSilhouette, string> = { bandeau: "silhouette-bandeau", colonne: "silhouette-colonne" };

export function Silhouette({ taille, lieu }: { taille: TailleSilhouette; lieu: LieuSilhouette }): ReactElement {
  return h(
    "svg",
    { viewBox: [BOITE.x, BOITE.y, BOITE.largeur, BOITE.hauteur].join(" "), "aria-hidden": "true", focusable: "false", className: ["silhouette", CLASSE_TAILLE[taille], CLASSE_LIEU[lieu]].join(" ") },
    h(
      "g",
      { className: "silhouette-barres" },
      BARRES.map((b) => h("rect", { key: b.x, x: b.x, y: b.y, width: b.largeur, height: b.hauteur, rx: b.rayon })),
    ),
    h("path", { className: "silhouette-corps", d: CORPS }),
    h("path", { className: "silhouette-corps", d: OEIL }),
    h("circle", { className: "silhouette-point", cx: POINT.cx, cy: POINT.cy, r: POINT.r }),
  );
}
