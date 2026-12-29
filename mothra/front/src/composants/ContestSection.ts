// The contests of one published sheet (mothra-slice-2, design D7): the list, the form to contest the version, the withdrawal and the correction.
// The server checks who may do what; a refusal is told in the catalogue's words. A correction is a new draft: the screen goes to it.
import { createElement as h, useState } from "react";
import type { FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";

import { CONTEST_REASONS, CONTEST_TEXT_MAX_LENGTH } from "@mothra/contract/listes-fiche";
import type { ContestReason } from "@mothra/contract/listes-fiche";

import { adresseFiche } from "../api/adresse.ts";
import type { SourceCycleFiche } from "../api/cycleFiche.ts";
import type { ReponseFiche, ResultatAction } from "../api/fiche.ts";
import { cleErreur } from "../api/vue.ts";
import { longDate } from "../i18n/dates.ts";

const REASON_KEYS: Record<ContestReason, string> = {
  data_error: "fiche.contest.reason.data_error",
  method_error: "fiche.contest.reason.method_error",
  scope_error: "fiche.contest.reason.scope_error",
  other: "fiche.contest.reason.other",
};

// The codes only the contest routes answer: their messages are here, the shared codes keep those of the application.
const CONTEST_ERROR_KEYS: Record<string, string> = {
  NOT_PUBLISHED: "fiche.contest.error.NOT_PUBLISHED",
  VERSION_REPLACED: "fiche.contest.error.VERSION_REPLACED",
  NOT_CONTESTER: "fiche.contest.error.NOT_CONTESTER",
  CONTEST_CLOSED: "fiche.contest.error.CONTEST_CLOSED",
  NOT_CONTESTED: "fiche.contest.error.NOT_CONTESTED",
  TEXT_REFUSED: "error.INVALID_REQUEST",
};

interface Props {
  id: string;
  sheet: ReponseFiche;
  cycle: SourceCycleFiche;
  after: (action: Promise<ResultatAction>) => Promise<ResultatAction>;
}

export function ContestSection({ id, sheet, cycle, after }: Props): ReactElement | null {
  const intl = useIntl();
  const [reason, setReason] = useState<ContestReason>(CONTEST_REASONS[0]);
  const [text, setText] = useState("");
  const [refusal, setRefusal] = useState<string | undefined>(undefined);
  const state: string = sheet.state;
  const contests = sheet.contests ?? [];
  const open = state === "published" || state === "contested";
  if (!open && contests.length === 0) return null;
  const run = (action: Promise<ResultatAction>): void => {
    void after(action).then((result) => setRefusal(result.ok ? undefined : result.code));
  };
  const correct = (): void => {
    run(
      cycle.correct!(id).then((result) => {
        if (result.ok && result.id !== undefined) window.location.hash = adresseFiche(result.id);
        return result;
      }),
    );
  };
  const submit = (event: FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    if (cycle.contest !== undefined && text.trim() !== "") run(cycle.contest(id, sheet.method.version, reason, text));
  };
  return h(
    "section",
    { className: "fiche-contests" },
    h("h3", null, intl.formatMessage({ id: "fiche.contest.title" })),
    sheet.replaces === undefined ? null : h("p", null, intl.formatMessage({ id: "fiche.contest.correctionOf" }, { id: sheet.replaces })),
    h(
      "ul",
      null,
      contests.map((contest) =>
        h(
          "li",
          { key: contest.id },
          intl.formatMessage(
            { id: "fiche.contest.line" },
            { reason: intl.formatMessage({ id: REASON_KEYS[contest.reason] }), contester: contest.contester, date: longDate(intl, contest.date), text: contest.text },
          ),
          contest.closedCause === undefined
            ? cycle.withdraw === undefined
              ? null
              : h("button", { type: "button", className: "fiche-bouton button-quiet", onClick: () => run(cycle.withdraw!(id, contest.id)) }, intl.formatMessage({ id: "fiche.contest.withdraw" }))
            : h("span", null, intl.formatMessage({ id: contest.closedCause === "corrected" ? "fiche.contest.closed.corrected" : "fiche.contest.closed.withdrawn" })),
        ),
      ),
    ),
    state === "contested" && cycle.correct !== undefined
      ? h("button", { type: "button", className: "fiche-bouton", onClick: correct }, intl.formatMessage({ id: "fiche.contest.correct" }))
      : null,
    open && cycle.contest !== undefined
      ? h(
          "form",
          { onSubmit: submit },
          h(
            "label",
            null,
            intl.formatMessage({ id: "fiche.contest.reasonLabel" }),
            h(
              "select",
              { name: "reason", value: reason, onChange: (e: { target: { value: string } }) => setReason(e.target.value as ContestReason) },
              CONTEST_REASONS.map((code) => h("option", { key: code, value: code }, intl.formatMessage({ id: REASON_KEYS[code] }))),
            ),
          ),
          h(
            "label",
            null,
            intl.formatMessage({ id: "fiche.contest.textLabel" }),
            h("textarea", { name: "text", maxLength: CONTEST_TEXT_MAX_LENGTH, value: text, onChange: (e: { target: { value: string } }) => setText(e.target.value) }),
          ),
          h("button", { type: "submit", className: "fiche-bouton" }, intl.formatMessage({ id: "fiche.contest.submit" })),
        )
      : null,
    refusal === undefined ? null : h("p", { role: "alert", className: "fiche-refus" }, intl.formatMessage({ id: CONTEST_ERROR_KEYS[refusal] ?? cleErreur(refusal) })),
  );
}
