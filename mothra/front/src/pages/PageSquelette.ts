// The home (mothra-demo-habillage D7), named `squelette` by the address chain: the indicators template with one card per served conviction.
// The status by team section of slice 0 is no longer mounted (Q145 (c), R-20261101-28): it returns, in the form of one scope, with the
// dashboard of the next release. The cards show the statements and the links only (Q158 (b), R-20261101-42). No count of verdicts, no ranking.
// The error messages of the API codes stay here: other screens use `cleErreur`.
import { useQuery } from "@tanstack/react-query";
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";

import type { SheetChart } from "@mothra/contract/listes-fiche";

import { adresseFiche } from "../api/adresse.ts";
import { CLES_ERREUR, cleErreur } from "../api/vue.ts";
import type { ReponseVue } from "../api/vue.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { CarteConviction } from "../composants/CarteConviction.ts";
import { Tableau } from "../composants/Tableau.ts";
import { GabaritIndicateurs } from "../gabarits/GabaritIndicateurs.ts";

// The catalogue keys of the API error codes live in api/vue.ts (shared by every screen); they are re-exported here for the tests that
// import them from the home.
export { CLES_ERREUR, cleErreur };

export type EtatVue =
  | { genre: "chargement" }
  | { genre: "erreur"; code: string }
  | { genre: "donnees"; reponse: ReponseVue };

// `reessayer`: the new read of the view asked by the Retry button (shown when trying again can succeed); without it the button reloads the page.
export function ContenuVue({ etat, reessayer }: { etat: EtatVue; reessayer?: () => void }): ReactElement {
  const intl = useIntl();
  if (etat.genre === "chargement") {
    return h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }));
  }
  if (etat.genre === "erreur") {
    return h(ErreurAvecReessai, { code: etat.code, reessayer: reessayer ?? (() => globalThis.location?.reload()) });
  }
  return h(Tableau, { colonnes: etat.reponse.columns, lignes: etat.reponse.rows, seuil: etat.reponse.threshold });
}

// The "to review" box (mothra-slice-2, D8): the published sheets the server lists, each opening its sheet. It changes nothing on them; with no
// source, no answer or an empty list there is no box.
function ToReview({ read }: { read: () => Promise<Array<{ id: string }>> }): ReactElement | null {
  const intl = useIntl();
  const query = useQuery({ queryKey: ["sheets", "to_review"], queryFn: read, retry: false, refetchOnWindowFocus: false });
  if (query.data === undefined || query.data.length === 0) return null;
  return h(
    "section",
    { className: "to-review" },
    h("h2", null, intl.formatMessage({ id: "home.toReview.title" })),
    h(
      "ul",
      null,
      query.data.map((sheet) => h("li", { key: sheet.id }, h("a", { className: "lien", href: adresseFiche(sheet.id) }, intl.formatMessage({ id: "home.toReview.line" }, { id: sheet.id })))),
    ),
  );
}

export function PageSquelette({ convictions = [], toReview }: { convictions?: readonly SheetChart[]; toReview?: () => Promise<Array<{ id: string }>> }): ReactElement {
  const intl = useIntl();
  const home = h(GabaritIndicateurs, {
    titre: "home.title",
    introduction: "home.intro",
    cartes: convictions.map((genre) => h(CarteConviction, { key: genre, genre })),
    pied: h("p", null, intl.formatMessage({ id: "home.footer.thresholds" })),
  });
  return toReview === undefined ? home : h(Fragment, null, home, h(ToReview, { read: toReview }));
}
