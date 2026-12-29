// The reading face of a sheet of hypothesis 2 (mothra-slice-2, D5): the statement, the verdict badge, the status, the figures the service
// sends, the three insets, the competing explanations and the method face. It computes no verdict and no share. Under the badge it says why
// "confirmed" cannot be given while a threshold is missing (R-1048, R-1109), and says when the size and the share over a year are both above their upper threshold.
import { createElement as h, Fragment, useId, useState } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { ETATS_AFFICHAGE } from "@mothra/contract/composition";
import type { EtatAffichage } from "@mothra/contract/composition";

import type { Droits } from "../api/comptes.ts";
import { cycleLinkKey } from "../api/cycleFiche.ts";
import type { ReponseFiche, TexteLibre } from "../api/fiche.ts";
import { CLES_CONVICTION } from "../convictions.ts";
import { GabaritFiche } from "../gabarits/GabaritFiche.ts";
import { longDate } from "../i18n/dates.ts";
import { BacklogFigures } from "./BacklogFigures.ts";
import { BadgeVerdict } from "./BadgeVerdict.ts";
import { CLES_QUESTION } from "./ChampsFiche.ts";
import { ExplicationsConcurrentes } from "./ExplicationsConcurrentes.ts";
import { message, scopeLabel, trimestre } from "./FicheConviction.ts";
import { FicheMethode } from "./FicheMethode.ts";
import type { TableauEnMemoire } from "./libelleEquipe.ts";
import { MaskedVerdictNote } from "./MaskedVerdictNote.ts";
import { StatutFiche } from "./StatutFiche.ts";
import { TitreSection } from "./TitreSection.ts";

// True when the served figures are both above their upper threshold: the states of a reduced sheet, else the values against the sheet's thresholds.
function isAboveBothThresholds(fiche: ReponseFiche): boolean {
  const figures = fiche.backlog;
  if (figures === undefined) return false;
  const isAbove = (cell: typeof figures.items | typeof figures.sharePercent, code: string): boolean => {
    const threshold = fiche.method.thresholds?.find((entry) => entry.code === code);
    return cell?.state === "value" && threshold !== undefined && cell.value > threshold.value;
  };
  const isSizeAbove = figures.sizeState === undefined ? isAbove(figures.items, "h2_size") : figures.sizeState === "backlog_size_above_threshold";
  const isShareAbove = figures.shareState === undefined ? isAbove(figures.sharePercent, "h2_age") : figures.shareState === "share_over_year_above_age_threshold";
  return isSizeAbove && isShareAbove;
}

export function BacklogConviction({ fiche, adresseCycle, droits, tableau }: { fiche: ReponseFiche; adresseCycle?: string; droits?: Droits; tableau?: TableauEnMemoire }): ReactElement {
  const intl = useIntl();
  const idMethode = useId();
  const [ouverte, setOuverte] = useState(false);
  const methode = fiche.method;
  const etat: EtatAffichage | undefined = (ETATS_AFFICHAGE as readonly string[]).includes(fiche.verdict) ? (fiche.verdict as EtatAffichage) : undefined;
  const scope = scopeLabel(intl, methode, tableau);
  const question = fiche.managementQuestion;
  const text = (value: TexteLibre | undefined): ReactElement =>
    value === undefined
      ? h("span", { className: "fiche-champ-absent" }, intl.formatMessage({ id: "fiche.text.missing" }))
      : h("span", { lang: value.lang === intl.locale ? undefined : value.lang }, value.text);
  const inset = (code: string, title: string, content: ReactElement | string): ReactElement =>
    h("section", { className: "carte encart", "data-encart": code }, h(TitreSection, { classe: "encart-titre" }, title), h("p", { className: "encart-texte" }, content));
  return h(GabaritFiche, {
    enonce: CLES_CONVICTION.backlog_h2.enonce,
    badge: h(Fragment, null, h(BadgeVerdict, { etat: etat ?? "unknown" }), h("span", { className: "verdict-calcule" }, intl.formatMessage({ id: "fiche.verdict.computed" })),
      isAboveBothThresholds(fiche) ? h("p", { className: "fiche-raison", "data-note": "above_both_thresholds" }, intl.formatMessage({ id: "fiche.backlog.above_both_thresholds" })) : null,
      // R-1109: only while an explanation was read without a recorded threshold.
      fiche.explanations.some((e) => e.reason === "no_adopted_threshold")
        ? h("p", { className: "fiche-raison", "data-note": "confirmation_unavailable" }, intl.formatMessage({ id: "fiche.backlog.confirmation_unavailable" }))
        : null,
      etat === "masked" ? h(MaskedVerdictNote, { droits }) : null),
    statut: h(StatutFiche, { etat: fiche.state, publieLe: fiche.publishedOn, version: methode.version }),
    contexte: message(intl, "conviction.context", {
      scope,
      from: trimestre(intl, methode.period.quarters[0]),
      to: trimestre(intl, methode.period.quarters[methode.period.quarters.length - 1]),
      date: longDate(intl, methode.dataDate),
    }),
    etat,
    preuve: fiche.backlog === undefined ? undefined : h(BacklogFigures, { figures: fiche.backlog }),
    encarts: h(
      Fragment,
      null,
      inset(
        "question",
        intl.formatMessage({ id: "conviction.inset.managementQuestion" }),
        intl.formatMessage({ id: question !== undefined && Object.hasOwn(CLES_QUESTION, question) ? CLES_QUESTION[question] : "fiche.form.question.none" }),
      ),
      inset("effet", intl.formatMessage({ id: "conviction.inset.effect" }), text(fiche.effect)),
      inset("cause", intl.formatMessage({ id: "conviction.inset.cause" }), text(fiche.cause)),
    ),
    explications: h(
      Fragment,
      null,
      h(ExplicationsConcurrentes, { explications: fiche.explanations, signalMontre: fiche.attachmentSignalShown, motifsSignal: fiche.attachmentSignalReasons, avecSignal: false }),
      adresseCycle === undefined ? null : h("a", { className: "lien", href: adresseCycle }, intl.formatMessage({ id: cycleLinkKey(fiche.state) })),
      h(
        "button",
        { type: "button", className: "fiche-bouton", "aria-expanded": ouverte, "aria-controls": ouverte ? idMethode : undefined, onClick: () => setOuverte(!ouverte) },
        intl.formatMessage({ id: ouverte ? "fiche.method.hide" : "fiche.method.show" }),
      ),
      ouverte ? h(FicheMethode, { methode, id: idMethode, graphique: fiche.chart, tableau }) : null,
    ),
    pied: fiche.fingerprintKept === true ? h("p", null, intl.formatMessage({ id: "fiche.fingerprintKept" })) : null,
  });
}
