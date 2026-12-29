// What a sheet page says when masking keeps a verdict from being given or holds it back (masking-optional D7, D16): the finding, when the page does
// not already tell it, then where masking is set, the name of the setting being a link for who may change it.
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import { ADRESSE_SMALL_NUMBERS } from "../api/adresse.ts";
import type { Droits } from "../api/comptes.ts";

// The reasons of a given verdict that masking alone causes.
const MASKING_REASONS: readonly string[] = ["throughput_masked", "p85_masked"];

export const isHeldBackByMasking = (reasons: readonly string[]): boolean => reasons.some((reason) => MASKING_REASONS.includes(reason));

export function MaskedSettingNote({ droits }: { droits?: Droits }): ReactElement {
  const intl = useIntl();
  const name = intl.formatMessage({ id: "admin.smallNumbers.title" });
  const page = droits?.("manage_small_numbers") ? h("a", { key: "page", className: "lien", href: ADRESSE_SMALL_NUMBERS }, name) : name;
  return h("p", { className: "fiche-note", "data-note": "masking-setting" }, intl.formatMessage({ id: "conviction.masked.setting" }, { page }));
}

export function MaskedVerdictNote({ droits }: { droits?: Droits }): ReactElement {
  const intl = useIntl();
  return h(
    Fragment,
    null,
    h("p", { className: "preuve-constat" }, intl.formatMessage({ id: "conviction.finding.masked" })),
    h(MaskedSettingNote, { droits }),
  );
}
