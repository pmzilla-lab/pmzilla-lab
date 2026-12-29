// The conviction page (requirement "The conviction page opens on the conviction and its verdict"; mothra-demo-habillage D2, D6, D11): the statement of the kind and, under it, the sheet it reads. Which sheet: the
// identifier of the address, else the newest settled published sheet of that kind, else the newest published one (R-1112), else the explained empty state, with the link to the dashboard for a kind the dashboard can make. A sheet attached to another hypothesis than the kind of the address is not
// shown (the empty state). The page calls the existing route of the sheet only, through the reader the caller gives; it holds no field to
// type a verdict and no action of the life cycle (those stay on the workflow screen).
// Lot 3b: the kind hypothesis 1; lot 3c: the kind hypothesis 5 too (a sheet of the other hypothesis gets the empty state).
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { SheetChart } from "@mothra/contract/listes-fiche";

import { adresseFiche, publishedSheetsAddress } from "../api/adresse.ts";
import type { AdresseConviction } from "../api/adresse.ts";
import { ErreurApi } from "../api/vue.ts";
import { optionsListeFiches } from "../api/cycleFiche.ts";
import { eraseRememberedSheets } from "../api/derniereFiche.ts";
import type { ListeurFiches } from "../api/cycleFiche.ts";
import { optionsFiche } from "../api/ficheLecture.ts";
import type { LecteurFiche } from "../api/ficheLecture.ts";
import type { Droits } from "../api/comptes.ts";
import { ADRESSE_TABLEAU } from "../api/filtres.ts";
import { CLE_LEAD_CYCLE } from "../api/leadCycle.ts";
import type { TableauEnMemoire } from "../composants/libelleEquipe.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { EtatVide } from "../composants/EtatVide.ts";
import { BacklogConviction } from "../composants/BacklogConviction.ts";
import { FicheConviction } from "../composants/FicheConviction.ts";
import { FicheAgeTravail } from "../composants/FicheAgeTravail.ts";
import type { FicheAgeTravailServie } from "../composants/FicheAgeTravail.ts";
import { FicheGouvernance } from "../composants/FicheGouvernance.ts";
import { FicheWipCycleTime } from "../composants/FicheWipCycleTime.ts";
import type { ServedWipCycleTimeSheet } from "../composants/FicheWipCycleTime.ts";
import { CLES_CONVICTION, genreDeFiche } from "../convictions.ts";
import { GabaritFiche } from "../gabarits/GabaritFiche.ts";
import { GENRES_DE_PORTEE_PRODUIT, PUBLISHED_ONLY_ON_REAL_DATA } from "./PageTableau.ts";

// The kinds whose sheet this page reads: lot 3c adds the kind hypothesis 5 (R-20261103-14 Q1 (a)); on real data the application never opens it.
// Replaces: nothing. Removal: with the closing of the list of kinds (D1); `CONVICTIONS_LIVREES` is removed (R-20261103-24 Q4 (b)).
// The convictions Jira of Mothra (#695, slice 0, task 5.1) add the kind conviction 2, drawn by its own face (`FicheGouvernance`).
// The WIP-age conviction (change mothra-conviction-wip-age, task 7.2) adds the kind `wip_age`, drawn by its own face (`FicheAgeTravail`).
const GENRES_LUS: readonly SheetChart[] = ["lead_cycle_h1", "lead_cycle_h5", "epic_governance_wait", "wip_age", "backlog_h2", "wip_cycle_time"];

// A body of the WIP-age kind carries its reading 1 and no method face: the kind is read from that body, never from a method and a hypothesis.
function estCorpsAgeTravail(fiche: object): boolean {
  return "inflowOutflow" in fiche;
}

// A reader that is never called (the query is not enabled without a sheet to read and a reader).
const SANS_LECTEUR: LecteurFiche = () => Promise.reject(new ErreurApi("INTERNAL"));
const SANS_LISTEUR: ListeurFiches = () => Promise.reject(new ErreurApi("INTERNAL"));

export interface PropsPageConviction {
  conviction: AdresseConviction;
  // The reader of one sheet, injected by the entry of the bundle (`lireFicheHttp`); without it no sheet can be opened.
  lire?: LecteurFiche;
  // The lister of the sheets by state (the life cycle source): with no identifier in the address, the page opens the newest settled published
  // sheet of the kind, else the newest (requirement "The conviction page opens on the conviction and its verdict"); it also offers the list.
  listerFiches?: ListeurFiches;
  // The masking threshold of the dashboard answer, for the footer.
  seuilMasquage?: number | null;
  // Whether the dashboard is offered (its source is given): the empty state and the sheet link to it only then.
  avecTableau?: boolean;
  // Whether the life cycle screens are offered (their source is given): the page then links a sheet in progress to its screen (A-04).
  avecCycle?: boolean;
  // The right function of the caller: the sheet faces link to the masking setting for who may change it.
  droits?: Droits;
}

// `closed`: the kind is closed on real data and has no published sheet to read, so the page says so and invites to no creation (R-1117).
function SansFiche({ genre, avecTableau, closed = false }: { genre: SheetChart; avecTableau: boolean; closed?: boolean }): ReactElement {
  if (closed) return h(GabaritFiche, { enonce: CLES_CONVICTION[genre].enonce, preuve: h(EtatVide, { phrase: "tableau.backlog.unavailable" }) });
  // The dashboard makes no sheet of a product-level kind: no invitation and no link for those.
  const creatable = !GENRES_DE_PORTEE_PRODUIT.includes(genre);
  return h(GabaritFiche, {
    enonce: CLES_CONVICTION[genre].enonce,
    preuve: h(EtatVide, {
      phrase: creatable ? "conviction.empty" : "conviction.emptyNoSheet",
      action: creatable && avecTableau ? { cle: "nav.dashboard", adresse: ADRESSE_TABLEAU } : undefined,
    }),
  });
}

// A verdict that says for or against; neither side is preferred, and no value is compared.
const SETTLED_VERDICTS: readonly string[] = ["confirmed", "refuted", "supported", "contradicted"];

// The page of a conviction, with the link to the list of its published sheets on every state of it, the empty one included.
export function PageConviction(props: PropsPageConviction): ReactElement {
  const intl = useIntl();
  return h(
    Fragment,
    null,
    h(ConvictionSheet, props),
    props.listerFiches === undefined
      ? null
      : h("p", { className: "published-sheets-link" }, h("a", { className: "lien", href: publishedSheetsAddress(props.conviction.genre) }, intl.formatMessage({ id: "sheets.published.link" }))),
  );
}

function ConvictionSheet({ conviction, lire, listerFiches, seuilMasquage, avecTableau = true, avecCycle = false, droits }: PropsPageConviction): ReactElement {
  // Done at render, not in an effect: the value of an earlier version is gone as soon as a conviction page is drawn.
  eraseRememberedSheets();
  const intl = useIntl();
  const tableau = useQueryClient().getQueryData<TableauEnMemoire & { dataset?: string }>(CLE_LEAD_CYCLE);
  const genre = conviction.genre;
  const publishedOnly = PUBLISHED_ONLY_ON_REAL_DATA.includes(genre);
  const closed = publishedOnly && tableau !== undefined && tableau.dataset !== "synthetic";
  const lisible = GENRES_LUS.includes(genre);
  const connu = lisible ? conviction.id : undefined;
  const cherche = lisible && connu === undefined && listerFiches !== undefined;
  const publiees = useQuery({ ...optionsListeFiches(listerFiches ?? SANS_LISTEUR, "published", genre), enabled: cherche });
  // The service gives the newest first: the first settled sheet of the kind, else its first sheet.
  const published = cherche ? (publiees.data?.filter((f) => f.chart === genre) ?? []) : [];
  const id = connu ?? (published.find((f) => f.verdict !== undefined && SETTLED_VERDICTS.includes(f.verdict)) ?? published[0])?.id;
  const requete = useQuery({ ...optionsFiche(lire ?? SANS_LECTEUR, id ?? ""), enabled: lire !== undefined && id !== undefined });
  // Every hook is called above, before any return (rules of hooks): the search in progress shows the loading state only here.
  if (cherche && publiees.isPending) {
    return h(GabaritFiche, { enonce: CLES_CONVICTION[genre].enonce, preuve: h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" })) });
  }
  if (id === undefined || lire === undefined) return h(SansFiche, { genre, avecTableau, closed });
  if (requete.isError) {
    const code = requete.error instanceof ErreurApi ? requete.error.code : "INTERNAL";
    // A-98 (author's decision of 2026-11-08, question 22): an unknown or vanished sheet is an empty state, not a failure; permanent (a real outage keeps its alert).
    if (code === "UNKNOWN_SHEET") return h(SansFiche, { genre, avecTableau, closed });
    // The service answers NOT_FOUND for a sheet in progress of a kind closed on real data (R-1117): a notice, never an error.
    if (code === "NOT_FOUND" && publishedOnly) return h(SansFiche, { genre, avecTableau, closed: true });
    return h(GabaritFiche, { enonce: CLES_CONVICTION[genre].enonce, preuve: h(ErreurAvecReessai, { code, reessayer: () => void requete.refetch() }) });
  }
  const fiche = requete.data;
  if (fiche === undefined) {
    return h(GabaritFiche, { enonce: CLES_CONVICTION[genre].enonce, preuve: h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" })) });
  }
  // A-04: a sheet in progress (draft or reviewed) links to its life cycle screen, where it is reviewed and published; a contested one links there
  // for its contest and its correction. A published or replaced one has no link.
  // Not the WIP-age and WIP-cycle-time sheets: that screen offers them neither review nor publication (no link without effect).
  const adresseCycle = avecCycle && (fiche.state === "draft" || fiche.state === "reviewed" || fiche.state === "contested") ? adresseFiche(fiche.id) : undefined;
  if (genre === "wip_age") {
    if (!estCorpsAgeTravail(fiche)) return h(SansFiche, { genre, avecTableau });
    return h(FicheAgeTravail, { key: fiche.id, fiche: fiche as unknown as FicheAgeTravailServie, droits });
  }
  if (genre === "wip_cycle_time") {
    // Its body holds month ends and no method face.
    if (!("months" in fiche)) return h(SansFiche, { genre, avecTableau });
    return h(FicheWipCycleTime, { key: fiche.id, fiche: fiche as unknown as ServedWipCycleTimeSheet, droits });
  }
  if (estCorpsAgeTravail(fiche) || genreDeFiche(fiche) !== genre) return h(SansFiche, { genre, avecTableau });
  // N2 (a): the dashboard answer in memory (the cache key of the application), if any; `libelleEquipe` takes the name from it, else shows the
  // opaque identifier. No request is made here.
  // One instance per sheet: the method face state must not carry over when the address changes to another sheet (same page, same component).
  // The sheet of hypothesis 2 has its own face (mothra-slice-2).
  if (genre === "backlog_h2") return h(BacklogConviction, { key: fiche.id, fiche, adresseCycle, droits, tableau });
  if (genre === "epic_governance_wait") return h(FicheGouvernance, { key: fiche.id, fiche, adresseCycle, droits });
  return h(FicheConviction, { key: fiche.id, fiche, seuilMasquage, avecTableau, tableau, adresseCycle, droits });
}
