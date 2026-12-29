// The organisation page of the designated administrator (mothra-bigroom-release-calendar, need 1b, task 3.17; BR45, BR48): the products, their value streams and the
// attachment of the teams seen in the import to a value stream (one value stream at most; a team is shown by its name when the server gave it, else by its number, never by its identifier). The page decides
// no right and no rule: the application mounts it for the administrator only, and every check of a name, a role or a team is the server's; the page shows the code of
// a refusal through the catalogue (role alert). Built from catalogue text only. The names of the products and value streams are values of the database, shown as stored.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createElement as h, Fragment, useRef, useState } from "react";
import type { FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import { CLE_ORGANISATION, optionsOrganisation } from "../api/organisation.ts";
import type { OrganisationLue, ProduitLu, ResultatOrganisation, SourceOrganisation } from "../api/organisation.ts";
import { ErreurApi, cleErreur } from "../api/vue.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { messageDuRefus } from "../i18n/bigRoom.ts";

export interface PropsPageOrganisation {
  source: SourceOrganisation;
}

type Refus = Exclude<ResultatOrganisation, { ok: true }>;

const actifs = (produits: readonly ProduitLu[]): ProduitLu[] => produits.filter((p) => !p.retired);

export function PageOrganisation({ source }: PropsPageOrganisation): ReactElement {
  const intl: IntlShape = useIntl();
  const client = useQueryClient();
  const requete = useQuery(optionsOrganisation(source.lire));
  const [nomProduit, changerNomProduit] = useState("");
  const [nomFlux, changerNomFlux] = useState("");
  const [produitChoisi, changerProduitChoisi] = useState<string | undefined>(undefined);
  // The value stream chosen for each team, until it is attached: a team without a choice shows the one it holds.
  const [choix, changerChoix] = useState<Readonly<Record<string, string>>>({});
  const [refus, changerRefus] = useState<Refus | undefined>(undefined);
  const [enregistre, changerEnregistre] = useState(false);
  // One write at a time: the ref guards a second click before the next render.
  const garde = useRef(false);

  const ecrire = async (action: () => Promise<ResultatOrganisation>, apres?: () => void): Promise<void> => {
    if (garde.current) return;
    garde.current = true;
    try {
      const issue = await action();
      if (issue.ok) {
        changerRefus(undefined);
        changerEnregistre(true);
        apres?.();
        await client.invalidateQueries({ queryKey: [...CLE_ORGANISATION] });
      } else {
        changerEnregistre(false);
        changerRefus(issue);
      }
    } finally {
      garde.current = false;
    }
  };

  const donnees: OrganisationLue | undefined = requete.data;
  const produits = donnees === undefined ? [] : actifs(donnees.products);
  // By default the value stream form is for the newest active product (the last created).
  const produitDuFormulaire = produitChoisi !== undefined && produits.some((p) => p.id === produitChoisi) ? produitChoisi : produits[produits.length - 1]?.id;

  const ajouterProduit = (evenement: FormEvent<HTMLFormElement>): void => {
    evenement.preventDefault();
    void ecrire(() => source.creerProduit(nomProduit), () => changerNomProduit(""));
  };
  const ajouterFlux = (evenement: FormEvent<HTMLFormElement>): void => {
    evenement.preventDefault();
    if (produitDuFormulaire === undefined) return;
    void ecrire(() => source.creerValueStream(produitDuFormulaire, nomFlux), () => changerNomFlux(""));
  };

  const codeLecture = requete.isError ? (requete.error instanceof ErreurApi ? requete.error.code : "INTERNAL") : undefined;
  const alerte = refus !== undefined ? messageDuRefus(intl, refus) : codeLecture !== undefined ? intl.formatMessage({ id: cleErreur(codeLecture) }) : undefined;

  const listeProduits =
    donnees === undefined
      ? requete.isError
        ? h("span")
        : h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }))
      : donnees.products.length === 0
        ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.admin.products.empty" }))
        : h(
            "ul",
            { className: "liste-fiches" },
            donnees.products.map((p) =>
              h(
                "li",
                { key: p.id, className: "big-room-release" },
                h("p", null, p.name, p.retired ? " " + intl.formatMessage({ id: "bigRoom.admin.retired" }) : null),
                p.retired
                  ? null
                  : h("button", { type: "button", className: "bouton button-quiet", "aria-label": intl.formatMessage({ id: "bigRoom.admin.retire.label" }, { name: p.name }), onClick: () => void ecrire(() => source.retirerProduit(p.id)) }, intl.formatMessage({ id: "bigRoom.admin.retire" })),
                p.valueStreams.length === 0
                  ? null
                  : h(
                      "ul",
                      null,
                      p.valueStreams.map((f) =>
                        h(
                          "li",
                          { key: f.id },
                          h("span", null, f.name, f.retired ? " " + intl.formatMessage({ id: "bigRoom.admin.retired" }) : null),
                          f.retired
                            ? null
                            : h("button", { type: "button", className: "bouton button-quiet", "aria-label": intl.formatMessage({ id: "bigRoom.admin.retire.label" }, { name: f.name }), onClick: () => void ecrire(() => source.retirerValueStream(f.id)) }, intl.formatMessage({ id: "bigRoom.admin.retire" })),
                        ),
                      ),
                    ),
              ),
            ),
          );

  const equipes =
    donnees === undefined
      ? null
      : donnees.teams.length === 0
        ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.admin.teams.empty" }))
        : h(
            "ul",
            { className: "liste-fiches" },
            donnees.teams.map((e) => {
              const nom = e.name ?? intl.formatMessage({ id: "team.label.numbered" }, { number: e.teamNumber });
              const valeur = choix[e.id] ?? e.valueStreamId ?? "";
              return h(
                "li",
                { key: e.id, className: "big-room-release" },
                h(
                  "label",
                  { className: "big-room-champ" },
                  intl.formatMessage({ id: "bigRoom.admin.team.valueStream" }, { team: nom }),
                  h(
                    "select",
                    { value: valeur, onChange: (c: { target: { value: string } }) => changerChoix({ ...choix, [e.id]: c.target.value }) },
                    h("option", { value: "", label: intl.formatMessage({ id: "bigRoom.admin.team.none" }) }),
                    produits.map((p) =>
                      h(
                        "optgroup",
                        { key: p.id, label: p.name },
                        p.valueStreams.filter((f) => !f.retired).map((f) => h("option", { key: f.id, value: f.id, label: f.name })),
                      ),
                    ),
                  ),
                ),
                h(
                  "button",
                  {
                    type: "button",
                    className: "bouton button-quiet",
                    disabled: valeur === "" || valeur === e.valueStreamId,
                    "aria-label": intl.formatMessage({ id: "bigRoom.admin.team.attach.label" }, { team: nom }),
                    onClick: () => void ecrire(() => source.rattacher(e.id, valeur), () => changerChoix(Object.fromEntries(Object.entries(choix).filter(([k]) => k !== e.id)))),
                  },
                  intl.formatMessage({ id: "bigRoom.admin.team.attach" }),
                ),
              );
            }),
          );

  return h(
    Fragment,
    null,
    h(BandeauMarque, { titre: intl.formatMessage({ id: "bigRoom.admin.products.title" }), famille: "display", taille: "petit" }),
    h(
      "section",
      { className: "page" },
      alerte === undefined
        ? null
        : refus === undefined && codeLecture !== undefined
          ? h(ErreurAvecReessai, { code: codeLecture, reessayer: () => void requete.refetch() })
          : h("p", { role: "alert", className: "page-erreur" }, alerte),
      enregistre ? h("p", { role: "status" }, intl.formatMessage({ id: "bigRoom.admin.saved" })) : null,
      h(
        "form",
        { className: "big-room-formulaire", onSubmit: ajouterProduit },
        h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.admin.product.name" }),
          h("input", { type: "text", value: nomProduit, onChange: (c: { target: { value: string } }) => changerNomProduit(c.target.value) }),
        ),
        h("button", { type: "submit", className: "bouton" }, intl.formatMessage({ id: "bigRoom.admin.product.add" })),
      ),
      h(
        "form",
        { className: "big-room-formulaire", onSubmit: ajouterFlux },
        h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.admin.valueStream.name" }),
          h("input", { type: "text", value: nomFlux, onChange: (c: { target: { value: string } }) => changerNomFlux(c.target.value) }),
        ),
        h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.admin.valueStream.product" }),
          h(
            "select",
            { value: produitDuFormulaire ?? "", onChange: (c: { target: { value: string } }) => changerProduitChoisi(c.target.value) },
            produits.map((p) => h("option", { key: p.id, value: p.id, label: p.name })),
          ),
        ),
        h("button", { type: "submit", className: "bouton", disabled: produitDuFormulaire === undefined }, intl.formatMessage({ id: "bigRoom.admin.valueStream.add" })),
      ),
      listeProduits,
      h("h2", null, intl.formatMessage({ id: "bigRoom.admin.teams.heading" })),
      donnees?.teams.some((e) => e.name === undefined) === true ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.admin.teams.namesHidden" })) : null,
      equipes,
    ),
  );
}
