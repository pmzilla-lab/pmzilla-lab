// The published sheets of one conviction (R-1112): one line per sheet (team, data date, verdict, link), in the order of the service (data date,
// then publication). No sort, no filter, no number of lines, no rank and no total: the list does not compare teams. A team is shown by the name the
// service sends, else by its number; never by its identifier, never by a name taken from another answer in memory.
import { useQuery } from "@tanstack/react-query";
import { createElement as h, Fragment } from "react";
import type { ReactElement } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import { porteeDeScope } from "@mothra/contract/equipe";
import type { SheetChart } from "@mothra/contract/listes-fiche";

import { adresseFiche } from "../api/adresse.ts";
import { optionsListeFiches } from "../api/cycleFiche.ts";
import type { ListeurFiches, ResumeFiche } from "../api/cycleFiche.ts";
import { ErreurApi } from "../api/vue.ts";
import { BadgeVerdict, ETATS_BADGE, TokenBadge } from "../composants/BadgeVerdict.ts";
import type { EtatBadge } from "../composants/BadgeVerdict.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { EtatVide } from "../composants/EtatVide.ts";
import { shortDate } from "../i18n/dates.ts";
import { VERDICTS as WIP_AGE_VERDICTS } from "../composants/FicheAgeTravail.ts";
import { VERDICTS as WIP_CYCLE_TIME_VERDICTS } from "../composants/FicheWipCycleTime.ts";

// The product-level conviction kinds have their own verdict words: the badge of the list is the one of the sheet's page.
const VERDICTS_BY_KIND: Partial<Record<SheetChart, typeof WIP_AGE_VERDICTS>> = { wip_age: WIP_AGE_VERDICTS, wip_cycle_time: WIP_CYCLE_TIME_VERDICTS };

function badge(intl: IntlShape, genre: SheetChart, verdict: string | undefined): ReactElement {
  const own = VERDICTS_BY_KIND[genre];
  if (own !== undefined && verdict !== undefined && Object.hasOwn(own, verdict)) {
    const { key, className, token } = own[verdict];
    return h(TokenBadge, { className, state: verdict, token, label: intl.formatMessage({ id: key }) });
  }
  const known = (ETATS_BADGE as readonly string[]).includes(verdict ?? "");
  return h(BadgeVerdict, { etat: known ? (verdict as EtatBadge) : "unknown" });
}

function teamLabel(intl: IntlShape, sheet: ResumeFiche): string {
  if (sheet.team !== undefined) return sheet.team;
  if (sheet.teamNumber !== undefined) return intl.formatMessage({ id: "team.label.numbered" }, { number: sheet.teamNumber });
  const scope = porteeDeScope(sheet.scope);
  return intl.formatMessage({ id: scope?.kind === "product" ? "fiche.scope.product" : "fiche.scope.unknown" });
}

export function PagePublishedSheets({ genre, lister }: { genre: SheetChart; lister: ListeurFiches }): ReactElement {
  const intl = useIntl();
  const request = useQuery(optionsListeFiches(lister, "published", genre));
  let body: ReactElement;
  if (request.isError) {
    const code = request.error instanceof ErreurApi ? request.error.code : "INTERNAL";
    body = h(ErreurAvecReessai, { code, reessayer: () => void request.refetch() });
  } else if (request.data === undefined) {
    body = h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }));
  } else if (request.data.length === 0) {
    body = h(EtatVide, { phrase: "conviction.emptyNoSheet" });
  } else {
    body = h(
      Fragment,
      null,
      h(
        "ul",
        { className: "liste-fiches" },
        request.data.map((sheet) =>
          h(
            "li",
            { key: sheet.id },
            h(
              "a",
              { className: "lien", href: adresseFiche(sheet.id) },
              teamLabel(intl, sheet),
              " ",
              h("time", { dateTime: sheet.dataDate }, shortDate(intl, sheet.dataDate)),
            ),
            " ",
            badge(intl, genre, sheet.verdict),
          ),
        ),
      ),
      request.data.more === true ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "sheets.published.older" })) : null,
      request.data.some((sheet) => sheet.teamNumber !== undefined) ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "sheets.published.namesHidden" })) : null,
    );
  }
  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: "sheets.published.title" }), famille: "display", taille: "petit", idTitre: "page-titre" }),
    h("section", { className: "page", "aria-labelledby": "page-titre" }, h("p", { className: "tableau-date" }, intl.formatMessage({ id: "sheets.published.intro" })), body),
  );
}
