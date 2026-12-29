// The brand band (mothra-pmzilla-identity I5): a `div` with no landmark role in `hero-bg`, holding the page `h1` in `hero-text` in the family of the
// screen (Plex Serif for the statement of a conviction, passed by GabaritFiche alone; Outfit for the title of every other screen: R-1108), the secondary text in `hero-muted` when there is one, and a decorative mark: the Mascot
// on the home (I14), the small silhouette elsewhere.
// No action: no screen carries one in its band, so the `hero-action-*` tokens are used by no rule. The band is the first child of `main`.
// Replaces: nothing. Removal: permanent while the screens open with the brand band.
import { createElement as h } from "react";
import type { ReactElement, ReactNode } from "react";

import { Mascotte } from "./Mascotte.ts";
import { Silhouette } from "./Silhouette.ts";

export type TailleBandeau = "accueil" | "petit";
export type FamilleTitre = "heading" | "display";

export interface PropsBandeauMarque {
  titre: ReactNode;
  famille: FamilleTitre;
  taille: TailleBandeau;
  texteSecondaire?: ReactNode;
  // The identifier of the `h1`, for the page section that is labelled by it.
  idTitre?: string;
}

// The class of each size and family, written in full so that the stylesheet check finds it.
const CLASSE_TAILLE: Record<TailleBandeau, string> = { accueil: "bandeau-accueil", petit: "bandeau-petit" };
const CLASSE_FAMILLE: Record<FamilleTitre, string> = { heading: "bandeau-titre-heading", display: "bandeau-titre-display" };

export function BandeauMarque({ titre, famille, taille, texteSecondaire, idTitre }: PropsBandeauMarque): ReactElement {
  return h(
    "div",
    { className: ["bandeau-marque", CLASSE_TAILLE[taille]].join(" ") },
    h(
      "div",
      { className: "bandeau-texte" },
      h("h1", { id: idTitre, className: ["bandeau-titre", CLASSE_FAMILLE[famille]].join(" ") }, titre),
      texteSecondaire === undefined ? null : h("p", { className: "bandeau-secondaire" }, texteSecondaire),
    ),
    taille === "accueil" ? h(Mascotte) : h(Silhouette, { taille: "petite", lieu: "bandeau" }),
  );
}
