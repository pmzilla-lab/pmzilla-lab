// The start of the bundle (task 19.7, Q69): the loading state while the server is looked for, then the application; in production, a failed
// probe shows its error from the catalogue and a button that starts the probe again. The probe and the application are injected.
import { createElement as h, Fragment, useEffect, useState } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { SourceLeadCycle } from "../api/leadCycle.ts";
import { ID_PRINCIPAL } from "../gabarits/Coquille.ts";
import { cleTitreDemarrage, titreDocument } from "../titreDocument.ts";
import { PageChargement } from "./PageChargement.ts";

export type EtatDemarrage = { genre: "sonde" } | { genre: "echec" } | { genre: "pret"; source: SourceLeadCycle };

export function VueDemarrage({ etat, reessayer }: { etat: EtatDemarrage; reessayer: () => void }): ReactElement {
  const intl = useIntl();
  const titre = titreDocument(intl, cleTitreDemarrage(etat.genre === "sonde" ? "sonde" : "echec"));
  useEffect(() => {
    document.title = titre;
    // The page language is set from the first state (WCAG 3.1.1), not only once the application has taken over.
    document.documentElement.lang = intl.locale;
  }, [titre, intl.locale]);
  // No skip link here: the screen holds at most one control, and a link that the shell then replaces moved the starting point of the first Tab (reading UX of 14/12, point A);
  // the shell's link is the first focusable element of the loaded page and is never replaced.
  if (etat.genre === "sonde") return h("main", { id: ID_PRINCIPAL, tabIndex: -1, className: "demarrage" }, h(PageChargement));
  return h(
    Fragment,
    null,
    h(
      "main",
      { id: ID_PRINCIPAL, tabIndex: -1, className: "demarrage" },
      h(
        "div",
        { role: "alert", className: "page-erreur" },
        h("p", null, intl.formatMessage({ id: "page.serverUnreachable" })),
        h("button", { type: "button", className: "bouton", onClick: reessayer }, intl.formatMessage({ id: "page.retry" })),
      ),
    ),
  );
}

interface Props {
  // The probe: the source to use, or none when the server is absent and no simulated source is allowed.
  sonder: () => Promise<SourceLeadCycle | undefined>;
  application: (source: SourceLeadCycle) => ReactElement;
}

export function PageDemarrage({ sonder, application }: Props): ReactElement {
  const [etat, changerEtat] = useState<EtatDemarrage>({ genre: "sonde" });
  const lancer = (): void => {
    changerEtat({ genre: "sonde" });
    void sonder().then((source) => changerEtat(source === undefined ? { genre: "echec" } : { genre: "pret", source }));
  };
  useEffect(lancer, []);
  return etat.genre === "pret" ? application(etat.source) : h(VueDemarrage, { etat, reessayer: lancer });
}
