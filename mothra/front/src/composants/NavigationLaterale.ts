// The side navigation (mothra-demo-habillage D1, D17): the mark and the name at the top, the home, one entry per served conviction, the
// dashboard, and at the bottom what the shell puts there (identifier field, language selector). The current entry is lighter and carries
// `aria-current="page"`. The convictions are the contract's closed list, given by the caller after its filter; none is written here. For the
// demonstration the entries show the statements and the links only: no verdict, no state marker, nothing read from the browser memory
// (author's answer Q158 (b), R-20261101-42).
import { createElement as h, useState } from "react";
import type { KeyboardEvent, ReactElement, ReactNode } from "react";
import { useIntl } from "react-intl";

import type { GraphiqueDeFiche } from "@mothra/contract/listes-fiche";

import { ADRESSE_BIG_ROOM, ADRESSE_FICHES, ADRESSE_REGLAGES, adresseConviction } from "../api/adresse.ts";
import { CLES_CONVICTION } from "../convictions.ts";
import { MARQUE } from "../marque.ts";
import { BoutonRepli } from "./BoutonRepli.ts";
import { Pictogramme } from "./Pictogramme.ts";
import { Silhouette } from "./Silhouette.ts";

export interface EntreeConviction {
  genre: GraphiqueDeFiche;
  courante: boolean;
}

export interface PropsNavigationLaterale {
  accueilCourant: boolean;
  convictions: readonly EntreeConviction[];
  // Present when the dashboard source is given; absent otherwise (the entry is not offered).
  tableau?: { courant: boolean };
  // Present when the source of the life cycle of the sheets is given (audit #629, A-04); absent otherwise (the entry is not offered). It is
  // current on the list and on the screen of a sheet.
  fiches?: { courant: boolean };
  // Present when the caller is the administrator (the application decides it from the contract's right function); absent otherwise: the Settings
  // entry, which holds the accounts page, is not offered. It is current on the Settings page and on the pages it holds.
  reglages?: { courant: boolean };
  // Present when the caller may manage the release calendar of the big room planning (the application decides it from the contract's right
  // function); absent otherwise: the entry is not offered.
  bigRoom?: { courant: boolean };
  bas?: ReactNode;
  // Collapsed column (icons only, labels in the accessible tree) and the toggle of the shell, which keeps the state in memory only (N1). Expanded by default.
  replie?: boolean;
  // The id of the column (the target of the collapse button's aria-controls); one per specimen on the catalogue page, where several columns share a page.
  id?: string;
  surBascule?: () => void;
}

export const ADRESSE_ACCUEIL = "#/";
export const ADRESSE_TABLEAU_NAV = "#/tableau";

export const ID_NAVIGATION = "navigation-laterale";

// The label of an entry: visible expanded; collapsed it stays in the accessible tree (visually hidden, never `display: none`) and the stylesheet shows it as a
// tooltip beside the entry on hover and on keyboard focus (U1).
function Etiquette({ replie, children }: { replie: boolean; children?: ReactNode }): ReactElement {
  return h("span", { className: replie ? "nav-etiquette visuellement-cache" : "nav-etiquette" }, children);
}

function Entree({ adresse, courante, pictogramme, replie, children }: { adresse: string; courante: boolean; pictogramme: string; replie: boolean; children?: ReactNode }): ReactElement {
  return h(
    "a",
    { href: adresse, className: courante ? "nav-entree nav-entree-courante" : "nav-entree", "aria-current": courante ? "page" : undefined },
    h(Pictogramme, { nom: pictogramme }),
    h(Etiquette, { replie }, children),
  );
}

export function NavigationLaterale({ accueilCourant, convictions, tableau, fiches, reglages, bigRoom, bas, replie = false, surBascule = () => undefined, id = ID_NAVIGATION }: PropsNavigationLaterale): ReactElement {
  const intl = useIntl();
  // The tooltips close on Escape without moving the focus (WCAG 1.4.13) and open again at the next focus or pointer move onto an entry.
  const [fermees, changerFermees] = useState(false);
  const classe = ["nav-laterale", replie ? "nav-laterale-repliee" : "", fermees ? "nav-bulles-fermees" : ""].filter((c) => c !== "").join(" ");
  const logo = intl.formatMessage({ id: "logo.pmzilla.alt" });
  return h(
    "aside",
    {
      id,
      className: classe,
      onKeyDown: (evenement: KeyboardEvent<HTMLElement>) => { if (evenement.key === "Escape") changerFermees(true); },
      onFocus: () => changerFermees(false),
      onMouseOver: () => changerFermees(false),
    },
    h(
      "header",
      { className: "nav-marque" },
      replie
        ? h("a", { href: ADRESSE_ACCUEIL, className: "nav-logo" }, h(Silhouette, { taille: "petite", lieu: "colonne" }), h("span", { className: "visuellement-cache" }, logo))
        : h("a", { href: ADRESSE_ACCUEIL, className: "nav-logo" }, h("img", { className: "logo", src: MARQUE.logo, alt: logo })),
    ),
    h(BoutonRepli, { replie, controle: id, surBascule }),
    h(
      "nav",
      { className: "nav-liste", "aria-label": intl.formatMessage({ id: "nav.label" }) },
      h(Entree, { adresse: ADRESSE_ACCUEIL, courante: accueilCourant, pictogramme: "accueil", replie }, intl.formatMessage({ id: "nav.home" })),
      convictions.length === 0 ? null : h("p", { className: "nav-titre" }, intl.formatMessage({ id: "nav.convictions" })),
      convictions.map((c) => h(Entree, { key: c.genre, adresse: adresseConviction(c.genre), courante: c.courante, pictogramme: "convictions", replie }, intl.formatMessage({ id: CLES_CONVICTION[c.genre].nav }))),
      tableau === undefined && fiches === undefined && bigRoom === undefined ? null : h("p", { className: "nav-titre" }, intl.formatMessage({ id: "nav.tools" })),
      tableau === undefined ? null : h(Entree, { adresse: ADRESSE_TABLEAU_NAV, courante: tableau.courant, pictogramme: "mesures", replie }, intl.formatMessage({ id: "nav.dashboard" })),
      fiches === undefined ? null : h(Entree, { adresse: ADRESSE_FICHES, courante: fiches.courant, pictogramme: "fiches", replie }, intl.formatMessage({ id: "nav.sheets" })),
      bigRoom === undefined ? null : h(Entree, { adresse: ADRESSE_BIG_ROOM, courante: bigRoom.courant, pictogramme: "big-room", replie }, intl.formatMessage({ id: "bigRoom.title" })),
      reglages === undefined ? null : h(Entree, { adresse: ADRESSE_REGLAGES, courante: reglages.courant, pictogramme: "reglages", replie }, intl.formatMessage({ id: "admin.settings.title" })),
    ),
    bas === undefined ? null : h("div", { className: "nav-bas" }, bas),
  );
}
