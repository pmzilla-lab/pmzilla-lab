// The document title of each screen (mothra-pmzilla-identity I4, WCAG 2.4.2, RGAA 8.6): the screen title, the separator and the displayed name, all
// from the catalogues (`app.documentTitle` holds the separator, so no text is assembled here). The screen title is the existing key of the screen's
// `h1`; the start screen has its two states (the probe, the failure). Pure over a key; the shell and the start screen write `document.title`.
// Replaces: the constant title `app.title`. Removal: permanent while screens exist.
import type { IntlShape } from "react-intl";

import type { SheetChart } from "@mothra/contract/listes-fiche";

import { CLES_CONVICTION } from "./convictions.ts";
import { MARQUE } from "./marque.ts";

export type EcranTitre = "squelette" | "tableau" | "conviction" | "publishedSheets" | "fiches" | "fiche" | "comptes" | "bigRoom" | "reglages" | "organisation" | "petitsNombres" | "reach";

const CLES_ECRAN: Record<Exclude<EcranTitre, "conviction">, string> = {
  squelette: "home.title",
  tableau: "tableau.title",
  publishedSheets: "sheets.published.title",
  fiches: "fiche.list.title",
  fiche: "fiche.title",
  comptes: "accounts.title",
  reglages: "admin.settings.title",
  organisation: "bigRoom.admin.products.title",
  bigRoom: "bigRoom.title",
  petitsNombres: "admin.smallNumbers.title",
  reach: "reach.title",
};

// The catalogue key of the title of a screen of the shell; a conviction page reads its statement key.
export function cleTitreEcran(ecran: EcranTitre, genre?: SheetChart): string {
  if (ecran !== "conviction") return CLES_ECRAN[ecran];
  return genre === undefined ? CLES_ECRAN.squelette : CLES_CONVICTION[genre].enonce;
}

// The catalogue key of the title of the start screen, by its state.
export function cleTitreDemarrage(etat: "sonde" | "echec"): string {
  return etat === "sonde" ? "page.loading" : "page.serverUnreachable";
}

export function titreDocument(intl: IntlShape, cleTitre: string): string {
  return intl.formatMessage({ id: "app.documentTitle" }, { screen: intl.formatMessage({ id: cleTitre }), app: intl.formatMessage({ id: MARQUE.nom }) });
}
