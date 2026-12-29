// The mention under a threshold set or modified after reading, as the server sends it (R-1109). Nothing is decided here.
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { Seuil } from "../api/fiche.ts";
import { shortDate } from "../i18n/dates.ts";
import { valeurSeuil } from "./valeurSeuil.ts";

export function ThresholdMention({ threshold }: { threshold: Seuil }): ReactElement {
  const intl = useIntl();
  const { code, modifiedAfterReading: modified, firstSetAfterReading: first } = threshold;
  const line = (text: string): ReactElement => h("p", { className: "fiche-seuil-modifie" }, text);
  return h(
    Fragment,
    null,
    modified === undefined ? null : line(intl.formatMessage({ id: "fiche.thresholdModifiedLine" }, { value: valeurSeuil(intl, code, modified.formerValue), date: shortDate(intl, modified.formerDate) })),
    first === undefined ? null : line(intl.formatMessage({ id: "fiche.thresholdFirstSetAfterReadingLine" }, { date: shortDate(intl, first.firstSetOn) })),
  );
}
