// An error code shown from the catalogue, with a Retry button for SERVER_UNREACHABLE only (chimera#18): a refusal of the service is not cured
// by trying again. No automatic retry: the button calls `reessayer` once per click.
import { createElement as h } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { cleErreur } from "../api/vue.ts";

interface Props {
  code: string;
  reessayer: () => void;
  // The id of the alert, for a field that points to it with aria-describedby.
  id?: string;
}

export function ErreurAvecReessai({ code, reessayer, id }: Props): ReactElement {
  const intl = useIntl();
  const attributs = { role: "alert", className: "page-erreur", ...(id === undefined ? {} : { id }) };
  const message = intl.formatMessage({ id: cleErreur(code) });
  if (code !== "SERVER_UNREACHABLE") return h("p", attributs, message);
  return h(
    "div",
    attributs,
    h("p", null, message),
    h("button", { type: "button", className: "bouton", onClick: reessayer }, intl.formatMessage({ id: "page.retry" })),
  );
}
