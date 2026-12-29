// The argument sheet screen (design D20 to D22, D29, D33; task 19.3). Management face: effect, cause, the verdict as the service computed
// it (never typed) with its reasons and the signal of tasks without a team next to it, the three competing explanations with their state
// and reason, and the throughput part. Method face: one click away. A draft that cannot be reviewed yet offers no review and names what is missing.
// The screen shows what it receives: it computes no verdict, no state of an explanation, no share and no signal, calls no network and
// holds no field to type in. A published sheet is frozen: nothing editable remains.
import { Children, createElement as h, Fragment, useId, useState } from "react";
import type { ReactElement, ReactNode } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import type { EtatExplication, ReadState, ExplicationFiche, ExplicationGouvernanceFiche, ModificationFiche, Part, RaisonVerdict, RefusTexte, ReponseFiche, ResultatAction, ResultatCompletion, TexteLibre } from "../api/fiche.ts";
import type { CodeExplicationGouvernance, EXPLICATIONS_DE_FICHE, MotifDeFiche, POSITIONS_DEBIT, QuestionDeDirection } from "@mothra/contract/listes-fiche";
import type { Droits } from "../api/comptes.ts";
import { cleErreur } from "../api/vue.ts";
import { longDate } from "../i18n/dates.ts";
import { Effectif } from "./Cellule.ts";
import { ChampsFiche, champsDeValeurs, CLES_QUESTION, valeursDeFiche } from "./ChampsFiche.ts";
import type { ValeursChamps } from "./ChampsFiche.ts";
import { isHeldBackByMasking, MaskedSettingNote, MaskedVerdictNote } from "./MaskedVerdictNote.ts";
import { FicheMethode } from "./FicheMethode.ts";
import { BacklogFigures } from "./BacklogFigures.ts";
import { Mentions, MENTIONS_CYCLE_TIME, MENTIONS_PART_BLOQUEE } from "./FicheMentions.ts";
import { ECHANTILLON_INSUFFISANT, Icone, presentationVerdict } from "./FicheEtats.ts";

export const CLES_ETAT_FICHE: Record<ReadState, string> = {
  draft: "fiche.state.draft",
  reviewed: "fiche.state.reviewed",
  published: "fiche.state.published",
  contested: "fiche.state.contested",
  replaced: "fiche.state.replaced",
};

// The catalogue key of each explanation the service names, the attachment signal included; an unknown name has a fallback key.
const CLES_EXPLICATION_CONTRAT: Record<(typeof EXPLICATIONS_DE_FICHE)[number], string> = {
  unplanned_work: "fiche.explanation.unplanned_work",
  capacity: "fiche.explanation.capacity",
  dependencies: "fiche.explanation.dependencies",
};

export const CLES_EXPLICATION: Record<string, string> = {
  ...CLES_EXPLICATION_CONTRAT,
  tasks_attachment: "fiche.explanation.tasks_attachment",
};

export const PRESENTATION_ETAT_EXPLICATION: Record<EtatExplication, { cle: string; classes: string }> = {
  ruled_out: { cle: "fiche.explanationState.ruled_out", classes: "fiche-explication fiche-explication-ecartee" },
  not_ruled_out: { cle: "fiche.explanationState.not_ruled_out", classes: "fiche-explication fiche-explication-non-ecartee" },
  not_measurable: { cle: "fiche.explanationState.not_measurable", classes: "fiche-explication fiche-explication-non-mesurable" },
};

// The catalogue key of each reason code of the service (explanations, hypothesis 1, hypothesis 5, signal); an unknown code has a fallback key.
export const CLES_MOTIF: Record<MotifDeFiche, string> = {
  defects_without_team: "fiche.reason.defects_without_team",
  defects_team_coverage_insufficient: "fiche.reason.defects_team_coverage_insufficient",
  no_adopted_threshold: "fiche.reason.no_adopted_threshold",
  at_or_above_threshold: "fiche.reason.at_or_above_threshold",
  masked: "fiche.reason.masked",
  no_data: "fiche.reason.no_data",
  median_masked: "fiche.reason.median_masked",
  median_insufficient_sample: "fiche.reason.median_insufficient_sample",
  p85_masked: "fiche.reason.p85_masked",
  p85_insufficient_sample: "fiche.reason.p85_insufficient_sample",
  throughput_masked: "fiche.reason.throughput_masked",
  tasks_without_team_share_masked: "fiche.reason.tasks_without_team_share_masked",
  // Conviction 2 (design D7, D7b, D11).
  mapping_changed_in_window: "fiche.reason.mapping_changed_in_window",
  mapping_not_validated: "fiche.reason.mapping_not_validated",
  no_measure_available: "fiche.reason.no_measure_available",
};

// The three competing explanations of conviction 2 (design D7b, D11), a table of their own: the three of the lead time sheets stay as they are.
export const CLES_EXPLICATION_GOUVERNANCE: Record<CodeExplicationGouvernance, string> = {
  external_wait: "fiche.explanation.external_wait",
  parking_status: "fiche.explanation.parking_status",
  downstream_capacity: "fiche.explanation.downstream_capacity",
};

// The key of the label of any explanation the service names (the lead time ones, the attachment signal, the governance ones); an unknown name has the fallback key.
export function cleExplication(nom: string): string {
  if (Object.hasOwn(CLES_EXPLICATION, nom)) return CLES_EXPLICATION[nom];
  if (Object.hasOwn(CLES_EXPLICATION_GOUVERNANCE, nom)) return CLES_EXPLICATION_GOUVERNANCE[nom as CodeExplicationGouvernance];
  return "fiche.explanation.unknown";
}

// A message with elements among its values, as one node: one ICU message per line, never pieces glued together.
function message(intl: IntlShape, id: string, valeurs: Record<string, ReactNode>): ReactElement {
  return h(Fragment, null, Children.toArray(intl.formatMessage({ id }, valeurs)));
}

function libelleExplication(intl: IntlShape, nom: string): string {
  return intl.formatMessage({ id: cleExplication(nom) });
}

// The reason `masked` of the unplanned work also covers a zero or full team share: it is told by the neutral text of `share_not_shown`.
export function reasonKey(explanation: string | undefined, code: string): string {
  if (explanation === "unplanned_work" && code === "masked") return "cellState.shareNotShown";
  return Object.hasOwn(CLES_MOTIF, code) ? CLES_MOTIF[code as MotifDeFiche] : "fiche.reason.unknown";
}

function motif(intl: IntlShape, code: string): string {
  return intl.formatMessage({ id: Object.hasOwn(CLES_MOTIF, code) ? CLES_MOTIF[code as MotifDeFiche] : "fiche.reason.unknown" });
}

// The key of the state of an explanation on every sheet (R-1108): an explanation whose measure is not built yet reads "not computed yet", apart from one
// that cannot be measured at all; an unknown state has the fallback key.
export function explanationStateKey(state: string, reason: string | undefined): string {
  if (state === "not_measurable" && reason === "no_measure_available") return "fiche.explanationState.not_computed";
  return Object.hasOwn(PRESENTATION_ETAT_EXPLICATION, state) ? PRESENTATION_ETAT_EXPLICATION[state as EtatExplication].cle : "fiche.reason.unknown";
}

function etatExplication(intl: IntlShape, etat: EtatExplication, reason: string | undefined): string {
  return intl.formatMessage({ id: explanationStateKey(etat, reason) });
}

// Free text with its own language: marked with `lang` when it is not the language of the screen.
function TexteLangue({ texte }: { texte: TexteLibre | undefined }): ReactElement {
  const intl = useIntl();
  if (texte === undefined) return h("span", { className: "fiche-champ-absent" }, intl.formatMessage({ id: "fiche.text.missing" }));
  return h("span", { lang: texte.lang === intl.locale ? undefined : texte.lang }, texte.text);
}

// An absent question has the missing-field label.
function libelleQuestion(intl: IntlShape, question: QuestionDeDirection | undefined): string {
  return intl.formatMessage({ id: question !== undefined && Object.hasOwn(CLES_QUESTION, question) ? CLES_QUESTION[question] : "fiche.text.missing" });
}

// A share is a percentage from 0 to 100, shown as received.
function Partie({ part }: { part: Part }): ReactElement {
  const intl = useIntl();
  if (part.state === "masked") return h("span", { className: "fiche-part-masquee", "data-state": "masked" }, intl.formatMessage({ id: "cellState.masked" }), h(Effectif, { items: part.items }));
  if (part.state === "no_data") return h("span", { className: "fiche-part-insuffisante", "data-state": "no_data" }, intl.formatMessage({ id: "cellState.noData" }));
  if (part.state === "insufficient_sample") {
    return h(
      "span",
      { className: "fiche-part-insuffisante", "data-state": "insufficient" },
      h(Icone, { nom: ECHANTILLON_INSUFFISANT.icone }),
      intl.formatMessage({ id: ECHANTILLON_INSUFFISANT.cle }),
    );
  }
  return h(
    "span",
    { className: "fiche-part-valeur", "data-state": "value" },
    intl.formatMessage({ id: "fiche.share.value" }, { value: part.value }),
    h(Effectif, { items: part.items, part: part.part }),
  );
}

function LigneExplication({ explication, partProduit }: { explication: ExplicationFiche | ExplicationGouvernanceFiche; partProduit?: Part }): ReactElement {
  const intl = useIntl();
  const presentation = PRESENTATION_ETAT_EXPLICATION[explication.state];
  return h(
    "li",
    { className: presentation.classes, "data-explication": explication.name, "data-etat-explication": explication.state },
    h(
      "p",
      null,
      message(intl, "fiche.explanation.line", {
        name: h("strong", null, libelleExplication(intl, explication.name)),
        state: h("span", { className: "fiche-etat-explication" }, etatExplication(intl, explication.state, explication.reason)),
      }),
    ),
    explication.reason === undefined ? null : h("p", { className: "fiche-motif" }, intl.formatMessage({ id: "fiche.reason.line" }, { reason: intl.formatMessage({ id: reasonKey(explication.name, explication.reason) }) })),
    partProduit === undefined ? null : h("p", { className: "fiche-part" }, message(intl, "fiche.unplannedShare.line", { share: h(Partie, { part: partProduit }) })),
    // The blocked share (D35): the explanation of the dependencies rests on it; it never appears without its two labels.
    explication.name === "dependencies"
      ? h(
          "p",
          { className: "fiche-part" },
          explication.measure === undefined
            ? null
            : message(intl, "fiche.explanation.measureLine", {
                measure: intl.formatMessage({ id: "fiche.measure.blocked_share" }),
                value: h(Partie, { part: explication.measure }),
              }),
          h(Mentions, { codes: MENTIONS_PART_BLOQUEE }),
        )
      : null,
  );
}

// A reason of the verdict as the service returns it: the explanation and its state, and the specific reason when it is not the
// explanation's own name (the service falls back on the name). The attachment signal has its own sentence, shown once.
function LigneRaison({ raison }: { raison: RaisonVerdict }): ReactElement {
  const intl = useIntl();
  const valeurs = { name: h("strong", null, libelleExplication(intl, raison.explanation)), state: h("span", null, etatExplication(intl, raison.state, raison.reason)) };
  // One ICU message per line, with or without the reason: the pieces are never glued together.
  return h(
    "li",
    { className: "fiche-raison", "data-raison": raison.explanation },
    raison.reason === raison.explanation
      ? message(intl, "fiche.explanation.line", valeurs)
      : message(intl, "fiche.explanation.lineWithReason", { ...valeurs, reason: h("span", { className: "fiche-motif" }, intl.formatMessage({ id: reasonKey(raison.explanation, raison.reason) })) }),
  );
}

function ZoneVerdict({ fiche, droits }: { fiche: ReponseFiche; droits?: Droits }): ReactElement {
  const intl = useIntl();
  const presentation = presentationVerdict(fiche.verdict);
  const raisons = fiche.verdictReasons.filter((raison) => raison.explanation !== "tasks_attachment");
  const motifs: string[] = [...fiche.h1Reasons, ...fiche.h5Reasons, ...fiche.attachmentSignalReasons];
  return h(
    "section",
    { className: "fiche-verdict-zone" },
    h("h3", null, intl.formatMessage({ id: "fiche.verdict.label" })),
    h(
      "p",
      { className: presentation.classes, "data-verdict": fiche.verdict, "data-contour": presentation.contour },
      h(Icone, { nom: presentation.icone }),
      h("span", null, intl.formatMessage({ id: presentation.cle })),
    ),
    h("p", { className: "fiche-note" }, intl.formatMessage({ id: "fiche.verdict.computed" })),
    fiche.verdict === "masked" ? h(MaskedVerdictNote, { droits }) : null,
    raisons.length === 0 && motifs.length === 0
      ? null
      : h(
          "div",
          { className: "fiche-raisons" },
          h("h4", null, intl.formatMessage({ id: "fiche.reasons.title" })),
          h(
            "ul",
            null,
            raisons.map((raison) => h(LigneRaison, { key: `${raison.explanation}:${raison.reason}`, raison })),
            motifs.map((code) => h("li", { key: code, className: "fiche-raison", "data-motif-code": code }, intl.formatMessage({ id: "fiche.reason.line" }, { reason: motif(intl, code) }))),
          ),
        ),
    fiche.verdict !== "masked" && isHeldBackByMasking(motifs) ? h(MaskedSettingNote, { droits }) : null,
    fiche.attachmentSignalShown ? h("p", { role: "note", className: "fiche-signal" }, intl.formatMessage({ id: "fiche.attachmentSignal" })) : null,
    fiche.dataset === "synthetic"
      ? h("p", { role: "note", className: "fiche-jeu-synthetique", "data-jeu": "synthetic" }, intl.formatMessage({ id: "fiche.syntheticNotice" }))
      : null,
  );
}

// The catalogue key of each throughput position the service sends (D29, D34); a position the table does not know has a fallback key.
const CLES_POSITION: Record<(typeof POSITIONS_DEBIT)[number], string> = {
  throughput_within_band: "fiche.position.throughput_within_band",
  throughput_under_floor: "fiche.position.throughput_under_floor",
  throughput_under_low_floor: "fiche.position.throughput_under_low_floor",
  masked: "fiche.position.masked",
};

function Positions({ positions }: { positions: NonNullable<ReponseFiche["throughputPositions"]> }): ReactElement | null {
  const intl = useIntl();
  if (positions.length === 0) return null;
  return h(
    "div",
    { className: "fiche-positions" },
    h("h4", null, intl.formatMessage({ id: "fiche.positions.title" })),
    h(
      "ul",
      null,
      positions.map((p) =>
        h(
          "li",
          { key: p.quarter, "data-position": p.position },
          message(intl, "fiche.positions.line", {
            quarter: h("data", { value: p.quarter }, p.quarter),
            position: intl.formatMessage({ id: Object.hasOwn(CLES_POSITION, p.position) ? CLES_POSITION[p.position] : "fiche.position.unknown" }),
          }),
        ),
      ),
    ),
  );
}

// The refusal of a review or a publication: the translated message of its code, never the code.
export function RefusAction({ code }: { code: string }): ReactElement {
  const intl = useIntl();
  return h("p", { role: "alert", className: "fiche-refus" }, intl.formatMessage({ id: cleErreur(code) }));
}

// Runs the review or publication action wired by the caller and hands the refusal code, if any, to the screen; a success clears it.
// A rejection (or a throw) of the action is shown as the internal error, never left unhandled.
export async function lancerAction(action: () => ResultatAction | Promise<ResultatAction>, definirRefus: (code: string | undefined) => void): Promise<void> {
  try {
    const resultat = await action();
    definirRefus(resultat.ok ? undefined : resultat.code);
  } catch {
    definirRefus("INTERNAL");
  }
}

// The refusal of a completion: the code of the answer and, for `TEXT_REFUSED`, the field and the reason (never the refused value).
export interface RefusCompletion {
  code: string;
  texte?: RefusTexte;
}

// Runs the completion wired by the caller (PATCH /api/sheets/:id) and hands the refusal, if any, to the panel; a success clears it. A
// rejection of the action is shown as the internal error.
export async function lancerCompletion(
  action: () => ResultatCompletion | Promise<ResultatCompletion>,
  definirRefus: (refus: RefusCompletion | undefined) => void,
): Promise<void> {
  try {
    const resultat = await action();
    if (resultat.ok) definirRefus(undefined);
    else definirRefus(resultat.texte === undefined ? { code: resultat.code } : { code: resultat.code, texte: resultat.texte });
  } catch {
    definirRefus({ code: "INTERNAL" });
  }
}

// What the button of the completion does: the values of the form become the request fields, handed to the route wired by the caller.
export function envoyerCompletion(
  valeurs: ValeursChamps,
  onCompleter: (modification: ModificationFiche) => ResultatCompletion | Promise<ResultatCompletion>,
  definirRefus: (refus: RefusCompletion | undefined) => void,
): Promise<void> {
  return lancerCompletion(() => onCompleter(champsDeValeurs(valeurs)), definirRefus);
}

// The completion of a draft: the three fields of the creation form, started from what the draft holds, then sent to the route.
function CompletionBrouillon({
  fiche,
  onCompleter,
  refusInitial,
}: {
  fiche: ReponseFiche;
  onCompleter: (modification: ModificationFiche) => ResultatCompletion | Promise<ResultatCompletion>;
  refusInitial: RefusCompletion | undefined;
}): ReactElement {
  const intl = useIntl();
  const [valeurs, setValeurs] = useState<ValeursChamps>(() => valeursDeFiche(fiche, intl.locale));
  const [refus, setRefus] = useState<RefusCompletion | undefined>(refusInitial);
  return h(
    "section",
    { className: "fiche-completion", "data-completion": "brouillon" },
    h("h3", null, intl.formatMessage({ id: "fiche.complete.title" })),
    h(ChampsFiche, { valeurs, surChangement: setValeurs, refus: refus?.texte }),
    h(
      "button",
      {
        type: "button",
        className: "fiche-bouton",
        onClick: () => {
          void envoyerCompletion(valeurs, onCompleter, setRefus);
        },
      },
      intl.formatMessage({ id: "fiche.action.complete" }),
    ),
    // A refused text is shown beside its field; any other refusal by the translated label of its code.
    refus === undefined || refus.texte !== undefined ? null : h(RefusAction, { code: refus.code }),
  );
}

export interface PropsFiche {
  fiche: ReponseFiche;
  // The completion of a draft, wired by the caller (PATCH /api/sheets/:id); offered to the author of the draft only (`estAuteur`) and
  // never on a reviewed or a published sheet.
  estAuteur?: boolean;
  onCompleter?: (modification: ModificationFiche) => ResultatCompletion | Promise<ResultatCompletion>;
  // A completion refusal already received, for tests and for a screen that reopens on one.
  refusCompletionInitial?: RefusCompletion;
  // The method face starts closed; the argument is for tests and for a screen that opens it directly.
  methodeOuverte?: boolean;
  // Wired by the caller (group 18) when the signed-in Agile Lead may review or publish; never offered on a published sheet. They give
  // back the result of the route: success, or the refusal code the screen shows translated.
  onRelire?: () => ResultatAction | Promise<ResultatAction>;
  onPublier?: () => ResultatAction | Promise<ResultatAction>;
  // A refusal already received, for tests and for a screen that reopens on one.
  refusInitial?: string;
  // The right function of the caller: it decides the link to the masking setting.
  droits?: Droits;
}

// The fields a draft must hold before it can be reviewed, with the label of each; a blank text is a missing one.
function missingDraftFields(fiche: ReponseFiche): string[] {
  const missing: string[] = [];
  if (fiche.managementQuestion === undefined) missing.push("fiche.form.question");
  if ((fiche.effect?.text.trim() ?? "") === "") missing.push("fiche.form.effect");
  if ((fiche.cause?.text.trim() ?? "") === "") missing.push("fiche.form.cause");
  return missing;
}

export function Fiche({ fiche, methodeOuverte = false, onRelire, onPublier, refusInitial, estAuteur = false, onCompleter, refusCompletionInitial, droits }: PropsFiche): ReactElement {
  const intl = useIntl();
  const idMethode = useId();
  const [ouverte, setOuverte] = useState(methodeOuverte);
  const [refus, setRefus] = useState<string | undefined>(refusInitial);
  const figee = fiche.state === "published";
  const bouton = (cle: string, action: () => ResultatAction | Promise<ResultatAction>): ReactElement =>
    h(
      "button",
      {
        type: "button",
        className: "fiche-bouton",
        onClick: () => {
          void lancerAction(action, setRefus);
        },
      },
      intl.formatMessage({ id: cle }),
    );
  const missing = fiche.state === "draft" ? missingDraftFields(fiche) : [];
  const action =
    fiche.state === "draft" && missing.length === 0 && onRelire !== undefined
      ? bouton("fiche.action.review", onRelire)
      : fiche.state === "reviewed" && onPublier !== undefined
        ? bouton("fiche.action.publish", onPublier)
        : null;
  return h(
    "article",
    { className: "fiche", "data-figee": figee ? "true" : undefined },
    h(
      "header",
      { className: "fiche-entete" },
      h(
        "p",
        { className: "fiche-etat-ligne" },
        message(intl, "fiche.state.line", {
          state: h("span", { className: "fiche-etat", "data-etat-fiche": fiche.state }, intl.formatMessage({ id: CLES_ETAT_FICHE[fiche.state] })),
        }),
      ),
      figee && fiche.publishedOn !== undefined
        ? h("p", { className: "fiche-publiee-le" }, intl.formatMessage({ id: "fiche.publishedOn" }, { date: longDate(intl, fiche.publishedOn) }))
        : null,
      figee ? h("p", { className: "fiche-figee-note" }, intl.formatMessage({ id: "fiche.frozen" })) : null,
    ),
    h(
      "div",
      { className: "fiche-direction" },
      h("p", null, message(intl, "fiche.effect.line", { text: h(TexteLangue, { texte: fiche.effect }) })),
      h("p", null, message(intl, "fiche.cause.line", { text: h(TexteLangue, { texte: fiche.cause }) })),
      h("p", null, intl.formatMessage({ id: "fiche.question.line" }, { text: libelleQuestion(intl, fiche.managementQuestion) })),
      // The sheet reads the lead time and the cycle time: the mention is on this face, not only on the method face (D35).
      h("p", { className: "fiche-note" }, h(Mentions, { codes: MENTIONS_CYCLE_TIME })),
      h(ZoneVerdict, { fiche, droits }),
      fiche.backlog === undefined ? null : h(BacklogFigures, { figures: fiche.backlog }),
      fiche.fingerprintKept === true ? h("p", { role: "note", className: "fiche-note" }, intl.formatMessage({ id: "fiche.fingerprintKept" })) : null,
      h(
        "section",
        { className: "fiche-explications" },
        h("h3", null, intl.formatMessage({ id: "fiche.explanations.title" })),
        h(
          "ul",
          null,
          fiche.explanations.map((explication) =>
            h(LigneExplication, {
              key: explication.name,
              explication,
              partProduit: explication.name === "unplanned_work" ? fiche.unplannedProductShare : undefined,
            }),
          ),
        ),
      ),
      h(
        "section",
        { className: "fiche-debit" },
        fiche.tasksWithoutTeamShare === undefined
          ? null
          : h("p", null, message(intl, "fiche.tasksWithoutTeamShare.line", { share: h(Partie, { part: fiche.tasksWithoutTeamShare }) })),
        fiche.throughputPositions === undefined ? null : h(Positions, { positions: fiche.throughputPositions }),
        h("p", null, intl.formatMessage({ id: "fiche.throughputOwnPastOnly" })),
      ),
    ),
    h(
      "button",
      { type: "button", className: "fiche-bouton", "aria-expanded": ouverte, "aria-controls": ouverte ? idMethode : undefined, onClick: () => setOuverte(!ouverte) },
      intl.formatMessage({ id: ouverte ? "fiche.method.hide" : "fiche.method.show" }),
    ),
    ouverte ? h(FicheMethode, { methode: fiche.method, id: idMethode, jeu: fiche.dataset, graphique: fiche.chart }) : null,
    fiche.state === "draft" && estAuteur && onCompleter !== undefined
      ? h(CompletionBrouillon, { fiche, onCompleter, refusInitial: refusCompletionInitial })
      : null,
    missing.length === 0
      ? null
      : h(
          "p",
          { role: "note", className: "fiche-note", "data-brouillon-manque": true },
          intl.formatMessage({ id: "fiche.draft.missing" }, { fields: intl.formatList(missing.map((id) => intl.formatMessage({ id })), { type: "conjunction" }) as string }),
        ),
    action,
    refus === undefined ? null : h(RefusAction, { code: refus }),
  );
}
