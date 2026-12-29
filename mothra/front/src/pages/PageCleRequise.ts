// The screen of an application on real data opened without the key of this start (masking-optional D5): the label and no data.
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { MARQUE } from "../marque.ts";

export function PageCleRequise(): ReactElement {
  const intl = useIntl();
  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: MARQUE.nom }), famille: "display", taille: "petit" }),
    h("section", { className: "page" }, h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: "access.keyRequired" }))),
  );
}
