// The release page of the big room planning, need 1a (mothra-bigroom-release-calendar, task 3.7; design BR2, BR3, BR36): the organiser gives the start and
// the end of a release, asks for the proposed iterations, edits any proposed date and saves; the number of iterations is deduced from the list, never
// typed. The proposal is the contract's pure function `proposerIterations`; every check of the calendar is the server's (`verifierCalendrier`): the page
// shows the code of a refusal through the catalogue and decides nothing, no date arithmetic here. Built from catalogue text only; the refusal is announced
// (role alert) and named in words. The application mounts the page for the account role `agile_lead` only; the server's answer stays the authority.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createElement as h, useRef, useState } from "react";
import type { ChangeEvent, FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";

import { LONGUEUR_ITERATION_NEUTRE, proposerIterations } from "@mothra/contract/big-room";

import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { BandeauMarque } from "../composants/BandeauMarque.ts";
import { CLE_RELEASES, optionsProduits, optionsReleases } from "../api/bigRoom.ts";
import type { IterationDeRelease, ReleaseLue, SourceBigRoom } from "../api/bigRoom.ts";
import { ErreurApi } from "../api/vue.ts";
import { CODES_ITERATIONS, messageDuRefus } from "../i18n/bigRoom.ts";
import { longDate } from "../i18n/dates.ts";
import { PlanEvenement } from "./PlanEvenement.ts";

export interface PropsPageBigRoom {
  source: SourceBigRoom;
}

const ID_ERREUR = "big-room-erreur";

function ChampDate({ libelle, valeur, surChangement, decritPar }: { libelle: string; valeur: string; surChangement: (valeur: string) => void; decritPar?: string }): ReactElement {
  return h(
    "label",
    { className: "big-room-champ" },
    libelle,
    h("input", { type: "date", value: valeur, "aria-invalid": decritPar === undefined ? undefined : true, "aria-describedby": decritPar, onChange: (e: ChangeEvent<HTMLInputElement>) => surChangement(e.target.value) }),
  );
}

export function PageBigRoom({ source }: PropsPageBigRoom): ReactElement {
  const intl = useIntl();
  const client = useQueryClient();
  const requete = useQuery(optionsReleases(source.lister));
  // The products the organiser may choose (need 1b); a source without them offers none.
  const requeteProduits = useQuery({ ...optionsProduits(source.produits ?? (() => Promise.resolve([]))), enabled: source.produits !== undefined });
  const produits = requeteProduits.data ?? [];
  const [debut, changerDebut] = useState("");
  const [fin, changerFin] = useState("");
  const [iterations, changerIterations] = useState<readonly IterationDeRelease[]>([]);
  const [idEnEdition, changerIdEnEdition] = useState<string | undefined>(undefined);
  const [refus, changerRefus] = useState<string | undefined>(undefined);
  // The detail of a refused free name (the reason, and the count and the limit of a length): the text itself is never kept.
  const [detail, changerDetail] = useState<{ reason?: string; count?: number; limit?: number }>({});
  // Need 1b: the display name, the product and the value streams of the release (none checked: every active value stream of the product).
  const [nom, changerNom] = useState("");
  const [produit, changerProduit] = useState("");
  const [flux, changerFlux] = useState<readonly string[]>([]);
  // A release that kept its product keeps its value streams: the choice is shown, not editable.
  const [produitFige, changerProduitFige] = useState(false);
  const [enregistree, changerEnregistree] = useState(false);
  // The release whose event plan is open (mothra-bigroom-event-plan); none until the organiser opens one.
  const [idPlan, changerIdPlan] = useState<string | undefined>(undefined);
  // One write at a time: the ref guards a second click before the next render, the state disables the buttons (and the changes of release).
  const [enCours, changerEnCours] = useState(false);
  const garde = useRef(false);

  const proposer = (): void => {
    changerEnregistree(false);
    if (debut === "" || fin === "") {
      changerRefus("RELEASE_DATES_MISSING");
      return;
    }
    try {
      const proposees = proposerIterations({ debut, fin, longueur: LONGUEUR_ITERATION_NEUTRE });
      changerIterations(proposees);
      changerRefus(proposees.length === 0 ? "PROPOSAL_EMPTY" : undefined);
    } catch (erreur) {
      // The pure function names the code of a release date it cannot read; nothing else is shown of it.
      changerRefus(erreur instanceof Error && (erreur.message === "RELEASE_DATES_INVALID" || erreur.message === "RELEASE_START_NO_FRIDAY") ? erreur.message : "INTERNAL");
    }
  };
  const changerIteration = (rang: number, champ: "debut" | "fin", valeur: string): void => {
    changerEnregistree(false);
    changerIterations(iterations.map((i, k) => (k === rang ? { ...i, [champ]: valeur } : i)));
  };
  const enregistrer = async (evenement: FormEvent<HTMLFormElement>): Promise<void> => {
    evenement.preventDefault();
    if (garde.current) return;
    if (debut === "" || fin === "") {
      changerEnregistree(false);
      changerRefus("RELEASE_DATES_MISSING");
      return;
    }
    garde.current = true;
    changerEnCours(true);
    try {
      // The write is bound to the release open at the click: the changes of release are off while it runs, so the answer lands on the same form.
      const issue = await source.enregistrer({ debut, fin, iterations, name: nom, productId: produit, ...(flux.length === 0 ? {} : { valueStreamIds: flux }) }, idEnEdition);
      if (issue.ok) {
        changerRefus(undefined);
        changerDetail({});
        changerProduitFige(issue.release.productId !== undefined);
        changerEnregistree(true);
        changerIdEnEdition(issue.release.id);
        await client.invalidateQueries({ queryKey: [...CLE_RELEASES] });
      } else {
        changerEnregistree(false);
        changerRefus(issue.code);
        changerDetail({ ...(issue.reason === undefined ? {} : { reason: issue.reason }), ...(issue.count === undefined ? {} : { count: issue.count }), ...(issue.limit === undefined ? {} : { limit: issue.limit }) });
      }
    } finally {
      garde.current = false;
      changerEnCours(false);
    }
  };
  const ouvrir = (release: ReleaseLue): void => {
    if (garde.current) return;
    changerDebut(release.debut);
    changerFin(release.fin);
    changerIterations(release.iterations);
    changerIdEnEdition(release.id);
    changerNom(release.name ?? "");
    changerProduit(release.productId ?? "");
    changerFlux(release.valueStreamIds ?? []);
    changerProduitFige(release.productId !== undefined);
    changerRefus(undefined);
    changerDetail({});
    changerEnregistree(false);
  };
  const nouvelle = (): void => {
    if (garde.current) return;
    changerDebut("");
    changerFin("");
    changerIterations([]);
    changerIdEnEdition(undefined);
    changerNom("");
    changerProduit("");
    changerFlux([]);
    changerProduitFige(false);
    changerRefus(undefined);
    changerDetail({});
    changerEnregistree(false);
  };

  const planOuvert = requete.data?.find((release) => release.id === idPlan);
  const codeListe = requete.isError ? (requete.error instanceof ErreurApi ? requete.error.code : "INTERNAL") : undefined;
  const code = refus ?? codeListe;
  // The contract gives a code, not the iteration at fault: a refusal about the iterations is tied to every iteration field.
  const decritIterations = code !== undefined && CODES_ITERATIONS.includes(code) ? ID_ERREUR : undefined;
  let liste: ReactElement;
  if (requete.data === undefined) {
    liste = requete.isError ? h("span") : h("p", { role: "status" }, intl.formatMessage({ id: "page.loading" }));
  } else if (requete.data.length === 0) {
    liste = h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.releases.empty" }));
  } else {
    liste = h(
      "ul",
      { className: "liste-fiches" },
      requete.data.map((release) =>
        h(
          "li",
          { key: release.id, className: "big-room-release" },
          // A release of need 1a has no display name yet: it is shown to be completed.
          h("p", { className: "tableau-date" }, release.name ?? intl.formatMessage({ id: "bigRoom.release.toComplete" })),
          h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.releases.line" }, { start: longDate(intl, release.debut), end: longDate(intl, release.fin), count: release.iterations.length })),
          h("button", { type: "button", className: "bouton button-quiet", disabled: enCours, onClick: () => ouvrir(release) }, intl.formatMessage({ id: "bigRoom.action.edit" })),
          source.evenement === undefined
            ? null
            : h("button", { type: "button", className: "bouton button-quiet", onClick: () => changerIdPlan(release.id) }, intl.formatMessage({ id: "bigRoom.event.open" })),
        ),
      ),
    );
  }

  return h(
    "section",
    { className: "page" },
    h(BandeauMarque, { titre: intl.formatMessage({ id: "bigRoom.title" }), famille: "display", taille: "petit" }),
    code === undefined
      ? null
      : refus === undefined
        ? h(ErreurAvecReessai, { id: ID_ERREUR, code, reessayer: () => void requete.refetch() })
        : h("p", { id: ID_ERREUR, role: "alert", className: "page-erreur" }, messageDuRefus(intl, { code, ...detail })),
    enregistree ? h("p", { role: "status" }, intl.formatMessage({ id: "bigRoom.saved" })) : null,
    h(
      "form",
      { className: "big-room-formulaire", onSubmit: enregistrer },
      h(
        "div",
        { className: "big-room-champs" },
        h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.release.name" }),
          h("input", { type: "text", value: nom, onChange: (e: ChangeEvent<HTMLInputElement>) => changerNom(e.target.value) }),
        ),
        h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.release.product" }),
          h(
            "select",
            { value: produit, disabled: produitFige, onChange: (e: ChangeEvent<HTMLSelectElement>) => { changerProduit(e.target.value); changerFlux([]); } },
            h("option", { value: "", label: intl.formatMessage({ id: "bigRoom.release.product.none" }) }),
            produits.map((p) => h("option", { key: p.id, value: p.id, label: p.name })),
          ),
        ),
        produits.find((p) => p.id === produit)?.valueStreams.length
          ? h(
              "fieldset",
              null,
              h("legend", null, intl.formatMessage({ id: "bigRoom.release.valueStreams" })),
              produits
                .find((p) => p.id === produit)!
                .valueStreams.map((f) =>
                  h(
                    "label",
                    { key: f.id, className: "checkbox-label" },
                    h("input", {
                      type: "checkbox",
                      checked: flux.includes(f.id),
                      disabled: produitFige,
                      onChange: (e: ChangeEvent<HTMLInputElement>) => changerFlux(e.target.checked ? [...flux, f.id] : flux.filter((x) => x !== f.id)),
                    }),
                    f.name,
                  ),
                ),
            )
          : null,
      ),
      h(
        "div",
        { className: "big-room-champs" },
        h(ChampDate, { libelle: intl.formatMessage({ id: "bigRoom.release.start" }), valeur: debut, surChangement: changerDebut }),
        h(ChampDate, { libelle: intl.formatMessage({ id: "bigRoom.release.end" }), valeur: fin, surChangement: changerFin }),
        h("button", { type: "button", className: "bouton button-quiet", disabled: enCours, onClick: proposer }, intl.formatMessage({ id: "bigRoom.action.propose" })),
      ),
      iterations.length === 0
        ? null
        : h(
            "fieldset",
            null,
            h("legend", null, intl.formatMessage({ id: "bigRoom.iterations.heading" })),
            h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.iterations.count" }, { count: iterations.length })),
            iterations.map((iteration, rang) =>
              h(
                "div",
                { key: rang, className: "big-room-champs" },
                h(ChampDate, {
                  libelle: intl.formatMessage({ id: "bigRoom.iteration.start" }, { number: rang + 1 }),
                  valeur: iteration.debut,
                  decritPar: decritIterations,
                  surChangement: (valeur: string) => changerIteration(rang, "debut", valeur),
                }),
                h(ChampDate, {
                  libelle: intl.formatMessage({ id: "bigRoom.iteration.end" }, { number: rang + 1 }),
                  valeur: iteration.fin,
                  decritPar: decritIterations,
                  surChangement: (valeur: string) => changerIteration(rang, "fin", valeur),
                }),
              ),
            ),
          ),
      h("button", { type: "submit", className: "bouton", disabled: enCours }, intl.formatMessage({ id: "bigRoom.action.save" })),
      idEnEdition === undefined ? null : h("button", { type: "button", className: "bouton button-quiet", disabled: enCours, onClick: nouvelle }, intl.formatMessage({ id: "bigRoom.action.new" })),
    ),
    h("h2", null, intl.formatMessage({ id: "bigRoom.releases.heading" })),
    liste,
    planOuvert === undefined || source.evenement === undefined ? null : h(PlanEvenement, { key: planOuvert.id, source: source.evenement, release: planOuvert }),
  );
}
