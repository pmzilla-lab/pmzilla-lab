// The table of the lead time / cycle time dashboard: one scope (the product or one team), one row per quarter, in the order received.
// The masking threshold is stated once, from the catalogue, and only while masking is on. Each measure is a value, a masked cell, an
// insufficient sample or "no data", told apart as in the chart; no total, no ratio and no comparison is computed here.
import { createElement as h, Fragment, useId } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { estPointSansDonnees } from "@mothra/contract/reponse";
import type { Mesure, PointDeFiche, PointSansDonnees } from "@mothra/contract";

import type { Effectif } from "../api/leadCycle.ts";
import { CelluleInsuffisante, CelluleMasquee, CelluleSansDonnees, CelluleSimple, Effectif as EffectifDeMesure } from "./Cellule.ts";
import { TableRegion } from "./TableRegion.ts";
import { libelleTrimestre } from "./trimestre.ts";

const COLONNES = ["tableau.column.quarter", "tableau.column.lead", "tableau.column.cycle"] as const;
const COLONNE_EFFECTIFS = "tableau.column.items";

function ValeurEtEffectif({ valeur, items }: { valeur: number; items: number }): ReactElement {
  const intl = useIntl();
  return h(Fragment, null, intl.formatNumber(valeur), h(EffectifDeMesure, { items }));
}

function CelluleMesure({ mesure }: { mesure: Mesure | Effectif }): ReactElement {
  if (mesure.state === "masked") return h(CelluleMasquee);
  if (mesure.state === "insufficient_sample") return h(CelluleInsuffisante, { items: "items" in mesure ? mesure.items : undefined });
  if (mesure.state === "no_data") return h(CelluleSansDonnees);
  const items = "items" in mesure ? mesure.items : undefined;
  if (items === undefined) return h(CelluleSimple, { valeur: mesure.value });
  return h("td", { className: "cellule cellule-valeur", "data-state": "value" }, h(ValeurEtEffectif, { valeur: mesure.value, items }));
}

interface PropsTableau {
  // The Items column is shown only when a point carries one.
  // A gap point (a quarter without a row of the view) is one row with the label `tableau.noData` in each measure cell.
  points: readonly (PointDeFiche | PointSansDonnees)[];
  // `null` while masking is off: no sentence about it.
  seuil: number | null;
  // The ids shared with the chart (aria-describedby): the table, and the sentence that states the masking threshold.
  id?: string;
  idSeuil?: string;
}

export function TableauLeadCycle({ points, seuil, id, idSeuil: idSeuilDonne }: PropsTableau): ReactElement {
  const intl = useIntl();
  const idPropre = useId();
  const idSeuilPropre = useId();
  const idSeuil = idSeuilDonne ?? idSeuilPropre;
  const formater = (cle: string, valeurs: { year: string; quarter: string }): string => intl.formatMessage({ id: cle }, valeurs);
  const avecEffectifs = points.some((point) => !estPointSansDonnees(point) && point.items !== undefined);
  const colonnes: readonly string[] = avecEffectifs ? [...COLONNES, COLONNE_EFFECTIFS] : COLONNES;
  const entete = h("tr", null, colonnes.map((cle) => h("th", { key: cle, scope: "col" }, intl.formatMessage({ id: cle }))));
  const sansDonnees = intl.formatMessage({ id: "tableau.noData" });
  const corps = points.map((point) =>
    estPointSansDonnees(point)
      ? h(
          "tr",
          { key: point.quarter },
          h("td", { className: "cellule" }, libelleTrimestre(point.quarter, formater)),
          h("td", { className: "cellule" }, sansDonnees),
          h("td", { className: "cellule" }, sansDonnees),
          avecEffectifs ? h("td", { className: "cellule" }, sansDonnees) : null,
        )
      : h(
      "tr",
      { key: point.quarter },
      h("td", { className: "cellule" }, libelleTrimestre(point.quarter, formater)),
      h(CelluleMesure, { mesure: point.lead }),
      h(CelluleMesure, { mesure: point.cycle }),
      avecEffectifs && point.items !== undefined ? h(CelluleMesure, { mesure: point.items }) : avecEffectifs ? h("td", { className: "cellule" }) : null,
    ),
  );
  return h(
    TableRegion,
    { label: intl.formatMessage({ id: "table.region" }) },
    seuil === null ? null : h("p", { className: "tableau-seuil", id: idSeuil }, intl.formatMessage({ id: "tableau.threshold" }, { threshold: seuil })),
    h("table", { className: "tableau", id: id ?? idPropre, "aria-describedby": seuil === null ? undefined : idSeuil }, h("thead", null, entete), h("tbody", null, corps)),
  );
}
