// The collapse button of the side navigation (mothra-identity-navigation N1, U3): a real `button`, `aria-controls` the column, `aria-expanded` true when the
// column is expanded, the name of its state (`nav.collapse` or `nav.expand`) and a pictogram of that state (`replier` or `deplier`, two distinct drawings, no
// rotation). The label is visible expanded and visually hidden collapsed (never `display: none`). The state belongs to the caller (the shell); this component
// keeps none and touches no browser storage.
// Replaces: nothing. Removal: permanent while the side navigation collapses.
import { createElement as h } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { Pictogramme } from "./Pictogramme.ts";

export interface PropsBoutonRepli {
  replie: boolean;
  controle: string;
  surBascule: () => void;
}

export function BoutonRepli({ replie, controle, surBascule }: PropsBoutonRepli): ReactElement {
  const intl = useIntl();
  return h(
    "button",
    { type: "button", className: "nav-repli", "aria-controls": controle, "aria-expanded": !replie, onClick: surBascule },
    h(Pictogramme, { nom: replie ? "deplier" : "replier" }),
    h("span", { className: replie ? "nav-etiquette visuellement-cache" : "nav-etiquette" }, intl.formatMessage({ id: replie ? "nav.expand" : "nav.collapse" })),
  );
}
