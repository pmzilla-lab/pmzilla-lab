// "My account" (mothra-local-accounts task 11.1, L10; UX framing R-20261203-13): the caller's identifier field, kept as it was (the identity stays
// declared, never verified), and under it the labels of the roles the server read for it. It replaces the free identifier field of the side column.
// The identifier is shown in its field only; the roles are labels of the catalogue, never codes. The roles read are not kept: they come from the
// query cache of the screen. A refusal of the reading (an unknown identifier) is shown translated, once an identifier has been typed.
import { createElement as h } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { IssueEnregistrement } from "../api/identifiant.ts";
import type { Moi } from "../api/comptes.ts";
import { CLES_ROLES } from "../i18n/roles.ts";
import { cleErreur } from "../api/vue.ts";
import { ChampIdentifiant } from "./ChampIdentifiant.ts";

export interface PropsMonCompte {
  lire: () => string | undefined;
  ecrire: (valeur: string) => IssueEnregistrement;
  // The caller as the server reads it; absent while it is not known.
  moi?: Moi;
  // The code of the refusal of that reading, if any.
  refus?: string;
}

export function MonCompte({ lire, ecrire, moi, refus }: PropsMonCompte): ReactElement {
  const intl = useIntl();
  const etiquettes = moi?.roles.map((role) => intl.formatMessage({ id: CLES_ROLES[role] }));
  return h(
    "section",
    { className: "mon-compte" },
    h("p", { className: "nav-titre" }, intl.formatMessage({ id: "account.me.title" })),
    h(ChampIdentifiant, { lire, ecrire }),
    etiquettes === undefined
      ? null
      : h(
          "p",
          { className: "tableau-date" },
          intl.formatMessage({ id: "account.me.roles" }),
          " ",
          etiquettes.length === 0 ? intl.formatMessage({ id: "accounts.noRole" }) : etiquettes.join(", "),
        ),
    refus !== undefined && lire() !== undefined ? h("p", { role: "alert", className: "tableau-date" }, intl.formatMessage({ id: cleErreur(refus) })) : null,
    h("p", { className: "tableau-date" }, intl.formatMessage({ id: "account.me.declared" })),
  );
}
