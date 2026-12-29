// The Settings page of the designated administrator (mothra-bigroom-release-calendar, task 3.25; BR48): the entry under which the accounts page of
// mothra-local-accounts stays, unchanged, and under which the organisation page of task 3.17 will be listed. The page holds links only and a reminder
// that a secret, the Jira scope and a protection are not editable here. It decides no right: the application mounts it for the administrator only,
// the server's answer stays the authority. Built from catalogue text only.
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { ADRESSE_COMPTES, ADRESSE_ORGANISATION, ADRESSE_SMALL_NUMBERS } from "../api/adresse.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";

export interface LienReglages {
  adresse: string;
  cle: string;
}

// The pages the Settings entry holds, in order: the organisation page (task 3.17), the accounts page, the page "Small numbers".
export const LIENS_REGLAGES: readonly LienReglages[] = Object.freeze([
  { adresse: ADRESSE_ORGANISATION, cle: "admin.settings.organisation" },
  { adresse: ADRESSE_COMPTES, cle: "accounts.title" },
  { adresse: ADRESSE_SMALL_NUMBERS, cle: "admin.smallNumbers.title" },
]);

export function PageReglages({ liens = LIENS_REGLAGES }: { liens?: readonly LienReglages[] }): ReactElement {
  const intl = useIntl();
  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: "admin.settings.title" }), famille: "display", taille: "petit" }),
    h(
      "section",
      { className: "page" },
      h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.admin.reminder" })),
      h("ul", { className: "liste-fiches" }, liens.map((l) => h("li", { key: l.adresse }, h("a", { href: l.adresse, className: "nav-entree" }, intl.formatMessage({ id: l.cle }))))),
    ),
  );
}
