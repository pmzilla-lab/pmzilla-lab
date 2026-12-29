// The page "Small numbers" of the designated administrator (masking-optional D7): the explanation of masking and its limit, then the setting (off or
// on, and the number). The page decides no right: the application mounts it for the administrator only, the server's answer stays the authority.
// The bounds are the server's alone: a value it refuses is told under the field. After a save, what was read before is dropped: it was served under the former setting.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createElement as h, Fragment, useId, useState } from "react";
import type { FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";

import { dropReadData, smallNumbersOptions } from "../api/smallNumbers.ts";
import type { SmallNumbersSource } from "../api/smallNumbers.ts";
import { cleErreur, ErreurApi } from "../api/vue.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";

export function PageSmallNumbers({ source }: { source: SmallNumbersSource }): ReactElement {
  const intl = useIntl();
  const client = useQueryClient();
  const query = useQuery(smallNumbersOptions(source.lire));
  const errorId = useId();
  // What the user changed and has not saved; until then the form shows the stored setting.
  const [draft, setDraft] = useState<{ enabled: boolean; threshold: string } | undefined>(undefined);
  const [outOfRange, setOutOfRange] = useState(false);
  const [refusal, setRefusal] = useState<string | undefined>(undefined);
  const [saved, setSaved] = useState(false);
  const stored = query.data;
  const form = draft ?? (stored === undefined ? undefined : { enabled: stored.enabled, threshold: String(stored.threshold) });

  const change = (next: { enabled: boolean; threshold: string }): void => {
    setDraft(next);
    setSaved(false);
  };
  const submit = async (event: FormEvent<HTMLFormElement>): Promise<void> => {
    event.preventDefault();
    if (form === undefined || stored === undefined) return;
    // While off the number is greyed: the stored one is kept.
    const threshold = form.enabled ? Number(form.threshold) : stored.threshold;
    setSaved(false);
    setRefusal(undefined);
    setOutOfRange(false);
    const result = await source.enregistrer({ enabled: form.enabled, threshold });
    if (!result.ok) {
      if (result.code === "INVALID_REQUEST") setOutOfRange(true);
      else setRefusal(result.code);
      return;
    }
    const dropped = dropReadData(client);
    setSaved(true);
    await dropped;
    setDraft(undefined);
  };

  const control =
    form === undefined
      ? query.isError
        ? h(ErreurAvecReessai, { code: query.error instanceof ErreurApi ? query.error.code : "INTERNAL", reessayer: () => void query.refetch() })
        : h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }))
      : h(
          "form",
          { className: "big-room-formulaire", noValidate: true, onSubmit: (event: FormEvent<HTMLFormElement>) => void submit(event) },
          h(
            "label",
            { className: "checkbox-label" },
            h("input", { type: "checkbox", checked: form.enabled, onChange: (c: { target: { checked: boolean } }) => change({ ...form, enabled: c.target.checked }) }),
            intl.formatMessage({ id: "admin.smallNumbers.enable" }),
          ),
          h(
            "label",
            { className: "big-room-champ" },
            intl.formatMessage({ id: "admin.smallNumbers.threshold" }),
            h("input", {
              type: "number",
              step: 1,
              value: form.threshold,
              disabled: !form.enabled,
              "aria-invalid": outOfRange || undefined,
              "aria-describedby": outOfRange ? errorId : undefined,
              onChange: (c: { target: { value: string } }) => change({ ...form, threshold: c.target.value }),
            }),
          ),
          outOfRange ? h("p", { id: errorId, role: "alert", className: "page-erreur" }, intl.formatMessage({ id: "admin.smallNumbers.range" })) : null,
          h("button", { type: "submit", className: "bouton" }, intl.formatMessage({ id: "app.identity.save" })),
        );

  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: "admin.smallNumbers.title" }), famille: "display", taille: "petit" }),
    h(
      "section",
      { className: "page" },
      h("p", null, intl.formatMessage({ id: "admin.smallNumbers.intro" })),
      h("p", null, intl.formatMessage({ id: "admin.smallNumbers.limits" })),
      h("p", null, intl.formatMessage({ id: "admin.smallNumbers.publishedVerdicts" })),
      refusal === undefined ? null : h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: cleErreur(refusal as never) })),
      saved ? h("p", { role: "status" }, intl.formatMessage({ id: "admin.smallNumbers.saved" })) : null,
      control,
    ),
  );
}
