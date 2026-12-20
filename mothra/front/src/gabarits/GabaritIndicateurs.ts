// The indicators page template (mothra-demo-habillage D7, D17): the brand band (the serif title and the introduction as its lead text), the
// context line, a grid of cards, then the footer. It serves the home; it holds no `section`. The band comes first, so that it is the first child
// of `main` (mothra-pmzilla-identity I5).
import { createElement as h, Fragment } from "react";
import type { ReactElement, ReactNode } from "react";
import { useIntl } from "react-intl";

import { BandeauMarque } from "../composants/BandeauMarque.ts";

export interface PropsGabaritIndicateurs {
  // The catalogue keys of the title and of the introduction.
  titre: string;
  introduction: string;
  contexte?: ReactNode;
  cartes: ReactNode;
  pied?: ReactNode;
}

export function GabaritIndicateurs({ titre, introduction, contexte, cartes, pied }: PropsGabaritIndicateurs): ReactElement {
  const intl = useIntl();
  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: titre }), famille: "heading", taille: "accueil", texteSecondaire: intl.formatMessage({ id: introduction }) }),
    h(
      "div",
      { className: "gabarit-indicateurs" },
      contexte === undefined ? null : h("div", { className: "indicateurs-tete" }, h("p", { className: "fiche-contexte" }, contexte)),
      h("div", { className: "grille-cartes" }, cartes),
      pied === undefined ? null : h("footer", { className: "pied-de-fiche" }, pied),
    ),
  );
}
