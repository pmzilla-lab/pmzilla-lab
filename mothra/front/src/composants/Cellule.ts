// Cells of a table (design D3): a masked cell shows the catalogue label of the masked state with the masked-cell token, distinct from an
// empty cell and from a zero. Nothing is computed from a cell: a value is shown as received, a masked cell carries no value at all, and a
// measure that does not exist is "no data".
import { createElement as h } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { Cellule } from "@mothra/contract";

import type { Valeur } from "../api/vue.ts";
import { shortDate } from "../i18n/dates.ts";
import { GLYPHES_ICONES } from "./glyphes.ts";

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

// The catalogue key of each state of a count cell (the API sends the state code, the front translates it).
export const CLES_ETAT: Record<Cellule["state"], string> = {
  value: "cellState.value",
  masked: "cellState.masked",
  no_data: "cellState.noData",
};

export function estCellule(valeur: Valeur): valeur is Cellule {
  return typeof valeur === "object" && valeur !== null && "state" in valeur;
}

export function CelluleMasquee(): ReactElement {
  const intl = useIntl();
  return h("td", { className: "cellule cellule-masquee", "data-state": "masked" }, intl.formatMessage({ id: CLES_ETAT.masked }));
}

export function CelluleSansDonnees(): ReactElement {
  const intl = useIntl();
  return h("td", { className: "cellule cellule-vide", "data-state": "no_data" }, intl.formatMessage({ id: CLES_ETAT.no_data }));
}

// The number of items a statistic or a share rests on, next to it (masking-optional D7): `part` is the numerator of a share. Nothing when
// the answer holds no count.
export function Effectif({ items, part }: { items?: number; part?: number }): ReactElement | null {
  const intl = useIntl();
  if (items === undefined) return null;
  return h(
    "span",
    { className: "mesure-effectif", "data-effectif": items },
    " ",
    part === undefined ? intl.formatMessage({ id: "cellState.items" }, { items }) : intl.formatMessage({ id: "cellState.partOfItems" }, { part, items }),
  );
}

// An insufficient sample (design D22) is not a masked cell: its own dotted outline with no fill, its own icon and its own label. It
// carries no value at all.
export function CelluleInsuffisante({ items }: { items?: number }): ReactElement {
  const intl = useIntl();
  return h(
    "td",
    { className: "cellule cellule-insuffisante", "data-state": "insufficient_sample" },
    // The icon has its own shape (a dotted outline) and spacing, so it does not read as a truncation of the label (A-13).
    h("span", { className: "icone-etat", "aria-hidden": "true" }, GLYPHES_ICONES.ellipsis),
    " ",
    intl.formatMessage({ id: "state.insufficient_sample" }),
    h(Effectif, { items }),
  );
}

export function CelluleSimple({ valeur }: { valeur: Valeur }): ReactElement {
  const intl = useIntl();
  if (valeur === null) return h("td", { className: "cellule cellule-vide", "data-state": "empty" });
  if (typeof valeur === "number") {
    return h("td", { className: "cellule cellule-valeur", "data-state": "value" }, intl.formatNumber(valeur));
  }
  // A day of a view (a month end, the start of a quarter) reads the short form of the screen's language, never the form of the service.
  return h("td", { className: "cellule" }, ISO_DAY.test(String(valeur)) ? shortDate(intl, String(valeur)) : String(valeur));
}

export function CelluleDeTableau({ valeur }: { valeur: Valeur }): ReactElement {
  if (!estCellule(valeur)) return h(CelluleSimple, { valeur });
  if (valeur.state === "masked") return h(CelluleMasquee);
  if (valeur.state === "no_data") return h(CelluleSansDonnees);
  return h(CelluleSimple, { valeur: valeur.value });
}
