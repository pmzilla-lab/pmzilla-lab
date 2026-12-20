// The shell template (mothra-demo-habillage D1, D17): the side navigation on the left, then the one information banner of the screen (when the
// caller gives the dataset code of the answer the screen reads), then the main column. Every screen is drawn inside it.
import { createElement as h } from "react";
import type { ReactElement, ReactNode } from "react";

import { Banniere } from "../composants/Banniere.ts";
import type { JeuDeDonnees } from "../composants/Banniere.ts";
import { LienEvitement } from "../composants/LienEvitement.ts";

// The id of the main content, target of the skip link (mothra-identity-navigation N3).
export const ID_PRINCIPAL = "contenu-principal";

export interface PropsCoquille {
  navigation: ReactElement;
  // The dataset code of the answer the screen reads; absent while it is not known: no banner then.
  jeu?: JeuDeDonnees;
  // Collapsed side navigation: the main column then reads the wide content width (N1). The state itself lives in the application, in memory only.
  repliee?: boolean;
  // The id of the main content and target of the skip link; one per specimen on the catalogue page.
  idPrincipal?: string;
  children?: ReactNode;
}

export function Coquille({ navigation, jeu, repliee = false, idPrincipal = ID_PRINCIPAL, children }: PropsCoquille): ReactElement {
  return h(
    "div",
    { className: "coquille" },
    h(LienEvitement, { cible: idPrincipal }),
    navigation,
    h("div", { className: "coquille-colonne" }, jeu === undefined ? null : h("header", null, h(Banniere, { jeu })), h("main", { id: idPrincipal, tabIndex: -1, className: repliee ? "coquille-principal coquille-principal-large" : "coquille-principal" }, children)),
  );
}
