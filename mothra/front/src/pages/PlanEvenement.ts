// The event plan of a release (mothra-bigroom-event-plan, task 4.7; design BR27, BR29, BR33): the event date and its warnings, the milestones, and the annual
// calendar with the syncs and their reasons. The page shows what the server answers (dates, ranks and codes) through the catalogues and computes nothing: the
// placement of every date is the contract's, run by the server. Built from catalogue text only; a refusal is announced (role alert) and named in words.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createElement as h, useState } from "react";
import type { ChangeEvent, FormEvent, ReactElement } from "react";
import { useIntl } from "react-intl";
import type { IntlShape } from "react-intl";

import type { CycleLu, ReleaseProposeeLue, JalonLu, ReleaseLue, SourceEvenement, SynchroLue } from "../api/bigRoom.ts";
import { cleErreur } from "../api/vue.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { DocumentsEvenement } from "./BigRoomDocuments.ts";
import { CLES_AVERTISSEMENT, CLES_ERREUR_CALENDRIER, CLES_NECESSITE, CLES_RAISON, CLES_SYNCHRO, cleEtiquette } from "../i18n/bigRoom.ts";
import { longDate, shortDate } from "../i18n/dates.ts";

export interface PropsPlanEvenement {
  source: SourceEvenement;
  release: ReleaseLue;
}

const ID_JALONS = "big-room-jalons";
const ID_ANNUEL = "big-room-annuel";
const ID_PROPOSITION = "big-room-annuel-propose";

const cleDuRefus = (code: string): string => (Object.hasOwn(CLES_ERREUR_CALENDRIER, code) ? CLES_ERREUR_CALENDRIER[code]! : cleErreur(code));
const texteDeCode = (intl: IntlShape, cles: Readonly<Record<string, string>>, code: string): string =>
  intl.formatMessage({ id: Object.hasOwn(cles, code) ? cles[code]! : cleErreur("INTERNAL") });

// A milestone as one line: its label variant, its date (or the reason it has none) and whether it is mandatory.
function ligneJalon(intl: IntlShape, jalon: JalonLu): string {
  const libelle = intl.formatMessage({ id: cleEtiquette("milestone", jalon.label) ?? cleErreur("INTERNAL") });
  if (jalon.date === null) return libelle + " : " + (jalon.code === null ? "" : texteDeCode(intl, CLES_RAISON, jalon.code));
  return intl.formatMessage({ id: "bigRoom.milestone.line" }, { label: libelle, date: shortDate(intl, jalon.date), necessity: texteDeCode(intl, CLES_NECESSITE, jalon.necessity) });
}

function ligneSynchro(intl: IntlShape, synchro: SynchroLue): string {
  const niveau = synchro.level === undefined || synchro.level === null ? "" : " (" + intl.formatMessage({ id: "bigRoom.sync.level" }, { level: synchro.level }) + ")";
  const ligne = intl.formatMessage({ id: "bigRoom.sync.line" }, { type: texteDeCode(intl, CLES_SYNCHRO, synchro.type) + niveau, rank: synchro.rank, date: shortDate(intl, synchro.date) });
  return synchro.code === null ? ligne : ligne + " (" + texteDeCode(intl, CLES_RAISON, synchro.code) + ")";
}

function Jalons({ jalons }: { jalons: readonly JalonLu[] }): ReactElement {
  const intl = useIntl();
  return h(
    "div",
    null,
    h("h3", { id: ID_JALONS }, intl.formatMessage({ id: "bigRoom.milestones.heading" })),
    jalons.length === 0
      ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.milestones.empty" }))
      : h("ul", { className: "liste-fiches", "aria-labelledby": ID_JALONS }, jalons.map((jalon, rang) => h("li", { key: rang }, ligneJalon(intl, jalon)))),
  );
}

function CalendrierAnnuel({ cycles }: { cycles: readonly CycleLu[] }): ReactElement {
  const intl = useIntl();
  return h(
    "div",
    null,
    h("h2", { id: ID_ANNUEL }, intl.formatMessage({ id: "bigRoom.annual.heading" })),
    cycles.length === 0
      ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.annual.empty" }))
      : h(
          "ul",
          { className: "liste-fiches", "aria-labelledby": ID_ANNUEL },
          cycles.map((cycle) =>
            h(
              "li",
              { key: cycle.id },
              h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.annual.line" }, { start: longDate(intl, cycle.debut), end: longDate(intl, cycle.fin) })),
              h(
                "p",
                { className: "tableau-date" },
                cycle.dateEvenement === null ? intl.formatMessage({ id: "bigRoom.annual.noEvent" }) : intl.formatMessage({ id: "bigRoom.annual.event" }, { date: longDate(intl, cycle.dateEvenement) }),
              ),
              cycle.avertissements.map((code) => h("p", { key: code, className: "tableau-date" }, texteDeCode(intl, CLES_AVERTISSEMENT, code))),
              cycle.jalons.length === 0 ? null : h("ul", null, cycle.jalons.map((jalon, rang) => h("li", { key: rang }, ligneJalon(intl, jalon)))),
              cycle.synchros.length === 0 ? null : h("ul", null, cycle.synchros.map((synchro, rang) => h("li", { key: rang }, ligneSynchro(intl, synchro)))),
            ),
          ),
        ),
  );
}

// The cycles proposed for the year, from the cadence of the model: dates only, no number of cycles to type.
function AnneeProposee({ releases }: { releases: readonly ReleaseProposeeLue[] }): ReactElement | null {
  const intl = useIntl();
  if (releases.length === 0) return null;
  return h(
    "div",
    null,
    h("h3", { id: ID_PROPOSITION }, intl.formatMessage({ id: "bigRoom.annual.proposal" })),
    h("ul", { className: "liste-fiches", "aria-labelledby": ID_PROPOSITION }, releases.map((release) => h("li", { key: release.debut }, intl.formatMessage({ id: "bigRoom.annual.line" }, { start: shortDate(intl, release.debut), end: shortDate(intl, release.fin) })))),
  );
}

export function PlanEvenement({ source, release }: PropsPlanEvenement): ReactElement {
  const intl = useIntl();
  const client = useQueryClient();
  const clePlan = ["big-room", "plan", release.id] as const;
  const annee = release.debut.slice(0, 4);
  const cleAnnee = ["big-room", "annee", annee] as const;
  const options = { retry: false, retryOnMount: false, refetchOnWindowFocus: false };
  const plan = useQuery({ queryKey: clePlan, queryFn: () => source.lirePlan(release.id), ...options });
  const calendrier = useQuery({ queryKey: cleAnnee, queryFn: () => source.lireAnnee(annee), ...options });
  const propositionDate = useQuery({
    queryKey: ["big-room", "proposition-date", release.id],
    queryFn: () => source.lirePropositionDate!(release.id),
    enabled: source.lirePropositionDate !== undefined,
    ...options,
  });
  const propositionAnnee = useQuery({
    queryKey: ["big-room", "proposition-annee", annee],
    queryFn: () => source.lirePropositionAnnee!(annee),
    enabled: source.lirePropositionAnnee !== undefined,
    ...options,
  });
  // The field follows the date in force until the organiser types one.
  const [saisie, changerSaisie] = useState<string | undefined>(undefined);
  const [refus, changerRefus] = useState<string | undefined>(undefined);
  const [avertissements, changerAvertissements] = useState<readonly string[]>([]);
  const [enregistree, changerEnregistree] = useState(false);
  const [enCours, changerEnCours] = useState(false);

  const lu = plan.data?.ok === true ? plan.data.valeur : undefined;
  const codeLecture = plan.data?.ok === false ? plan.data.code : undefined;
  // While no date is set, the field holds the proposal; it writes nothing until the organiser saves.
  const proposee = propositionDate.data?.ok === true ? propositionDate.data.valeur : null;
  const date = saisie ?? lu?.dateEvenement ?? proposee ?? "";

  const enregistrer = async (evenement: FormEvent<HTMLFormElement>): Promise<void> => {
    evenement.preventDefault();
    if (enCours) return;
    changerEnCours(true);
    try {
      const issue = await source.ecrireDate(release.id, date);
      if (issue.ok) {
        changerRefus(undefined);
        changerEnregistree(true);
        changerAvertissements(issue.valeur.avertissements);
        changerSaisie(undefined);
        await Promise.all([
          client.invalidateQueries({ queryKey: [...clePlan] }),
          client.invalidateQueries({ queryKey: [...cleAnnee] }),
          client.invalidateQueries({ queryKey: ["big-room", "documents", release.id] }),
        ]);
      } else {
        changerEnregistree(false);
        changerAvertissements([]);
        changerRefus(issue.code);
      }
    } finally {
      changerEnCours(false);
    }
  };

  return h(
    "div",
    { className: "big-room-evenement" },
    h("h2", null, intl.formatMessage({ id: "bigRoom.event.heading" })),
    // A reading that failed can be asked again; the refusal of a date just written cannot.
    refus !== undefined
      ? h("p", { role: "alert", className: "page-erreur" }, intl.formatMessage({ id: cleDuRefus(refus) }))
      : codeLecture !== undefined
        ? h(ErreurAvecReessai, { code: codeLecture, message: intl.formatMessage({ id: cleDuRefus(codeLecture) }), reessayer: () => void plan.refetch() })
        : null,
    enregistree ? h("p", { role: "status" }, intl.formatMessage({ id: "bigRoom.event.saved" })) : null,
    // The warnings of the plan read and those of the date just written, each shown once.
    Array.from(new Set([...avertissements, ...(lu?.avertissements ?? [])])).map((a) => h("p", { key: a, role: "status" }, texteDeCode(intl, CLES_AVERTISSEMENT, a))),
    h(
      "form",
      { className: "big-room-formulaire", onSubmit: enregistrer },
      h(
        "div",
        { className: "big-room-champs" },
        h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.event.field" }),
          h("input", { type: "date", value: date, onChange: (e: ChangeEvent<HTMLInputElement>) => { changerEnregistree(false); changerSaisie(e.target.value); } }),
        ),
        h("button", { type: "submit", className: "bouton", disabled: enCours }, intl.formatMessage({ id: "bigRoom.event.save" })),
      ),
    ),
    lu === undefined ? null : h(Jalons, { jalons: lu.jalons }),
    lu === undefined || lu.synchros.length === 0 ? null : h("ul", null, lu.synchros.map((synchro, rang) => h("li", { key: rang }, ligneSynchro(intl, synchro)))),
    propositionAnnee.data?.ok === true ? h(AnneeProposee, { releases: propositionAnnee.data.valeur }) : null,
    calendrier.data?.ok === true ? h(CalendrierAnnuel, { cycles: calendrier.data.valeur }) : null,
    h(DocumentsEvenement, { source, release }),
  );
}
