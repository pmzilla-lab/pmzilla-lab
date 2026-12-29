// The error of a reading, shown from the catalogue, with a Retry button when trying again can succeed (R-1108): the server or the database did not
// answer, or the service failed. A refusal of a right or of an input is not cured by trying again and has no button. No automatic retry: the button
// calls `reessayer` once per click.
import { createElement as h } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { cleErreur } from "../api/vue.ts";

// The failures that a new reading can cure.
const RETRYABLE_CODES: readonly string[] = ["SERVER_UNREACHABLE", "DATABASE_UNAVAILABLE", "INTERNAL"];

interface Props {
  code: string;
  reessayer: () => void;
  // The id of the alert, for a field that points to it with aria-describedby.
  id?: string;
  // The text of the code, already formatted, when the screen has its own; the common text of the code otherwise.
  message?: string;
}

export function ErreurAvecReessai({ code, reessayer, id, message: ownMessage }: Props): ReactElement {
  const intl = useIntl();
  const attributs = { role: "alert", className: "page-erreur", ...(id === undefined ? {} : { id }) };
  const message = ownMessage ?? intl.formatMessage({ id: cleErreur(code) });
  if (!RETRYABLE_CODES.includes(code)) return h("p", attributs, message);
  return h(
    "div",
    attributs,
    h("p", null, message),
    h("button", { type: "button", className: "bouton", onClick: reessayer }, intl.formatMessage({ id: "page.retry" })),
  );
}
