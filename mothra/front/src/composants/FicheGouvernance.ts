// The reading face of a conviction 2 sheet, the governance wait (the convictions Jira of Mothra, #695, slice 0, task 5.1; design D1, D7, D7b, D9, D11):
// the statement, the verdict badge in its five display states, the mark `product_level`, the evidence (the median and the P85 of the days and of the
// shares of the governance path, as the contract served them), the three competing explanations with their state and reason next to the verdict,
// the limits and the method face. It shows what the sheet answer holds: it computes no verdict, no share and no sum, and it
// holds no status name (the answer holds none). The display state is the verdict of the service (`masked` is a verdict of this conviction).
// Replaces: nothing. Removal: with the merge of the sheet faces into one screen (design D6 of mothra-demo-habillage).
import { createElement as h, Fragment, useId, useState } from "react";
import type { ReactElement, ReactNode } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import { ETATS_AFFICHAGE } from "@mothra/contract/composition";
import type { EtatAffichage } from "@mothra/contract/composition";
import type { MotifDeFiche } from "@mothra/contract/listes-fiche";
import type { Cellule } from "@mothra/contract";

import type { Droits } from "../api/comptes.ts";
import { cycleLinkKey } from "../api/cycleFiche.ts";
import type { ReponseFiche } from "../api/fiche.ts";
import { CLES_CONVICTION } from "../convictions.ts";
import { GabaritFiche } from "../gabarits/GabaritFiche.ts";
import { longDate } from "../i18n/dates.ts";
import { BadgeVerdict } from "./BadgeVerdict.ts";
import { Chiffre, jours, ValeurMesure } from "./ChiffreCle.ts";
import { TitreSection } from "./TitreSection.ts";
import { ExplicationsConcurrentes } from "./ExplicationsConcurrentes.ts";
import { CLES_MOTIF } from "./Fiche.ts";
import { FicheMethode, CLES_LIMITE, CLES_PERIMETRE } from "./FicheMethode.ts";
import { BlocHypothese, message, trimestre } from "./FicheConviction.ts";
import { isHeldBackByMasking, MaskedSettingNote, MaskedVerdictNote } from "./MaskedVerdictNote.ts";
import { StatutFiche } from "./StatutFiche.ts";

export interface PropsFicheGouvernance {
  fiche: ReponseFiche;
  // The method face starts closed; the argument is for tests and for a screen that opens it directly.
  methodeOuverte?: boolean;
  // The address of the life cycle screen of this sheet, given by the page for a sheet in progress or contested; absent: no link.
  adresseCycle?: string;
  // The right function of the caller: it decides the link to the masking setting.
  droits?: Droits;
}

function estEtatAffichage(verdict: string): verdict is EtatAffichage {
  return (ETATS_AFFICHAGE as readonly string[]).includes(verdict);
}

// A share in percent, written by the catalogue's own sentence (the number is the one the contract served).
function enPourcent(intl: IntlShape): (valeur: number) => string {
  return (valeur) => intl.formatMessage({ id: "conviction.governance.percent" }, { value: intl.formatNumber(valeur, { maximumFractionDigits: 1 }) });
}

// A count of the answer: its value, the masked word or "no data"; nothing is estimated.
function valeurDeCompte(intl: IntlShape, cellule: Cellule): ReactNode {
  if (cellule.state === "no_data") return h("span", { className: "mesure-non-comparable", "data-state": "no_data" }, intl.formatMessage({ id: "cellState.noData" }));
  return cellule.state === "value"
    ? h("span", { className: "mesure-valeur", "data-state": "value" }, intl.formatNumber(cellule.value))
    : h("span", { className: "mesure-masquee", "data-state": "masked" }, intl.formatMessage({ id: "cellState.masked" }));
}

// The share of the committed epics left out for a truncated history, next to its limit: a value, or the masked word with its reason. Absent: the
// limit is shown alone.
function PartDeLimite({ part }: { part: NonNullable<NonNullable<ReponseFiche["governance"]>["truncatedShare"]> }): ReactElement {
  const intl = useIntl();
  if (part.state === "value") {
    return h("span", { className: "mesure-valeur", "data-part": "value" }, enPourcent(intl)(part.value));
  }
  if (part.state === "no_data") return h("span", { className: "mesure-non-comparable", "data-part": "no_data" }, intl.formatMessage({ id: "cellState.noData" }));
  return h(
    "span",
    { className: "mesure-masquee", "data-part": "masked" },
    intl.formatMessage({ id: "cellState.masked" }),
    " ",
    intl.formatMessage({ id: "fiche.reason.line" }, { reason: intl.formatMessage({ id: CLES_MOTIF[part.reason as MotifDeFiche] }) }),
  );
}

export function FicheGouvernance({ fiche, methodeOuverte = false, adresseCycle, droits }: PropsFicheGouvernance): ReactElement {
  const intl = useIntl();
  const idMethode = useId();
  const [ouverte, setOuverte] = useState(methodeOuverte);
  const methode = fiche.method;
  const gouvernance = fiche.governance;
  const annee = gouvernance?.pooledYear;
  const connu = estEtatAffichage(fiche.verdict);
  const etat: EtatAffichage | undefined = connu ? (fiche.verdict as EtatAffichage) : undefined;
  const avecChiffres = etat === "confirmed" || etat === "refuted" || etat === "not_settled";
  const enJours = jours(intl);
  const enPart = enPourcent(intl);
  const debut = methode.period.quarters[0];
  const fin = methode.period.quarters[methode.period.quarters.length - 1];
  const perimetre = intl.formatMessage({ id: Object.hasOwn(CLES_PERIMETRE, methode.scope.level) ? CLES_PERIMETRE[methode.scope.level] : "fiche.scope.unknown" });
  // The reasons that are not an explanation: those of the median and of the P85 (the codes of hypothesis 1) and the mapping validated in the window.
  const motifs: readonly string[] = [...fiche.h1Reasons, ...(gouvernance?.reasons ?? [])];

  const preuve = h(
    Fragment,
    null,
    h("p", { className: "preuve-periode" }, intl.formatMessage({ id: "conviction.governance.path" })),
    annee === undefined
      ? etat === "masked"
        ? h(MaskedVerdictNote, { droits })
        : null
      : avecChiffres
        ? h(
            Fragment,
            null,
            h(
              "div",
              { className: "chiffres" },
              h(Chiffre, { code: "governance_median_days", valeur: h(ValeurMesure, { mesure: annee.medianDays, format: enJours }), libelle: intl.formatMessage({ id: "fiche.measure.governance_median_days" }) }),
              h(Chiffre, { code: "governance_p85_days", valeur: h(ValeurMesure, { mesure: annee.p85Days, format: enJours }), libelle: intl.formatMessage({ id: "fiche.measure.governance_p85_days" }) }),
              h(Chiffre, { code: "governance_median_share", valeur: h(ValeurMesure, { mesure: annee.medianShare, format: enPart }), libelle: intl.formatMessage({ id: "fiche.measure.governance_median_share" }) }),
              h(Chiffre, { code: "governance_p85_share", valeur: h(ValeurMesure, { mesure: annee.p85Share, format: enPart }), libelle: intl.formatMessage({ id: "fiche.measure.governance_p85_share" }) }),
            ),
            // The counts of the relation are context, never a figure of the verdict; the complete form only (design D9).
            annee.skipped === undefined
              ? null
              : h(
                  "p",
                  { className: "fiche-note", "data-compte": "skipped_governance" },
                  message(intl, "fiche.explanation.measureLine", { measure: intl.formatMessage({ id: "fiche.measure.skipped_governance" }), value: valeurDeCompte(intl, annee.skipped) }),
                ),
          )
        : etat === undefined
          ? null
          : etat === "masked"
            ? h(MaskedVerdictNote, { droits })
            : h("p", { className: "preuve-constat" }, intl.formatMessage({ id: "conviction.finding.insufficient_sample" })),
  );

  // The limits of the sheet: each by its catalogue label; the share of the truncated histories goes with its limit.
  const limites = h(
    "section",
    { className: "fiche-limites", "data-bloc": "limites" },
    h(TitreSection, { classe: "encart-titre" }, intl.formatMessage({ id: "fiche.method.limits" })),
    h(
      "ul",
      null,
      methode.limits.map((code) => {
        const libelle = intl.formatMessage({ id: Object.hasOwn(CLES_LIMITE, code) ? CLES_LIMITE[code as keyof typeof CLES_LIMITE] : "fiche.limit.unknown" });
        const part = code === "truncated_history_left_out" ? gouvernance?.truncatedShare : undefined;
        return h(
          "li",
          { key: code, "data-limite": code },
          part === undefined ? libelle : message(intl, "fiche.explanation.measureLine", { measure: libelle, value: h(PartDeLimite, { part }) }),
        );
      }),
    ),
  );

  const explications = h(
    Fragment,
    null,
    h(ExplicationsConcurrentes, { explications: fiche.explanations, signalMontre: false, motifsSignal: [], avecSignal: false }),
    limites,
    adresseCycle === undefined ? null : h("a", { className: "lien", href: adresseCycle }, intl.formatMessage({ id: cycleLinkKey(fiche.state) })),
    h(
      "button",
      { type: "button", className: "fiche-bouton", "aria-expanded": ouverte, "aria-controls": ouverte ? idMethode : undefined, onClick: () => setOuverte(!ouverte) },
      intl.formatMessage({ id: ouverte ? "fiche.method.hide" : "fiche.method.show" }),
    ),
    ouverte ? h(FicheMethode, { methode, id: idMethode }) : null,
  );

  return h(GabaritFiche, {
    enonce: CLES_CONVICTION.epic_governance_wait.enonce,
    badge: h(
      Fragment,
      null,
      h(BadgeVerdict, { etat: etat ?? "unknown" }),
      h("span", { className: "verdict-calcule" }, intl.formatMessage({ id: "fiche.verdict.computed" })),
      // The mark of the product level: this sheet is attributed to no team (design D2).
      h("span", { className: "fiche-niveau", "data-niveau": "product_level" }, intl.formatMessage({ id: "fiche.mention.product_level" })),
      motifs.map((motif) =>
        h("p", { key: motif, className: "fiche-raison", "data-raison": motif }, intl.formatMessage({ id: Object.hasOwn(CLES_MOTIF, motif) ? CLES_MOTIF[motif as MotifDeFiche] : "fiche.reason.unknown" })),
      ),
      etat !== "masked" && isHeldBackByMasking(motifs) ? h(MaskedSettingNote, { droits }) : null,
    ),
    statut: h(StatutFiche, { etat: fiche.state, publieLe: fiche.publishedOn, version: methode.version }),
    contexte: message(intl, "conviction.context", { scope: perimetre, from: trimestre(intl, debut), to: trimestre(intl, fin), date: longDate(intl, methode.dataDate) }),
    hypothese: h(BlocHypothese, { fiche, genre: "epic_governance_wait" }),
    etat,
    preuve,
    explications,
  });
}
