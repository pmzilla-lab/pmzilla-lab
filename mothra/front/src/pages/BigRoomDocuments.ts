// The documents of the event of a release (mothra-bigroom-event-documents, task 5.5; design BR30 to BR34): the agenda, the invitations, the annual calendar, the
// guide of a role and the group checklist, composed here from the data of the documents route and the catalogue of the interface language, then offered as a
// browser download (a Blob and an object URL). Nothing is sent: no address, no outbound request. The times of the agenda are computed by the route with
// the contract (BR30); this page composes the texts only, by the pure functions of the contract, and calculates nothing itself.
import { CODE_FUSEAU_INCONNU, ErreurFuseauInconnu, agendaEnHtml, agendaEnMarkdown, calendrierAnnuelEnMarkdown, composerGuide, composerIcs, composerListeDeControle, guideEnMarkdown, listeEnMarkdown } from "@mothra/contract/big-room";
import type { CatalogueDocument, DonneesDocuments } from "@mothra/contract/big-room";
import { useQuery } from "@tanstack/react-query";
import { createElement as h, useState } from "react";
import type { ChangeEvent, ReactElement } from "react";
import { useIntl } from "react-intl";

import type { NomDocument, ReleaseLue, SourceEvenement } from "../api/bigRoom.ts";
import { ErreurAvecReessai } from "../composants/ErreurAvecReessai.ts";
import { cleEtiquette, messageDuRefus } from "../i18n/bigRoom.ts";

export interface PropsDocuments {
  source: SourceEvenement;
  release: ReleaseLue;
}

// A file to offer: its name, its media type and the function of the contract that writes it.
interface Fichier {
  nom: string;
  type: string;
  composer: (donnees: DonneesDocuments, catalogue: CatalogueDocument, role: string) => string;
}
interface Telechargement {
  document: NomDocument;
  cle: string;
  fichiers: readonly Fichier[];
}

const MARKDOWN = "text/markdown;charset=utf-8";
const CALENDRIER = "text/calendar;charset=utf-8";
const PAGE = "text/html;charset=utf-8";

const TELECHARGEMENTS: readonly Telechargement[] = [
  { document: "agenda", cle: "bigRoom.doc.download.agenda", fichiers: [{ nom: "agenda.md", type: MARKDOWN, composer: (d, c) => agendaEnMarkdown(d.agenda, c) }] },
  { document: "agenda", cle: "bigRoom.doc.download.agendaPrint", fichiers: [{ nom: "agenda.html", type: PAGE, composer: (d, c) => agendaEnHtml(d.agenda, c) }] },
  { document: "invitations", cle: "bigRoom.doc.download.invitations", fichiers: [{ nom: "invitations.ics", type: CALENDRIER, composer: (d, c) => composerIcs(d, c, "invitations") }] },
  { document: "annual-calendar", cle: "bigRoom.doc.download.annualMd", fichiers: [{ nom: "annual-calendar.md", type: MARKDOWN, composer: (d, c) => calendrierAnnuelEnMarkdown(d, c) }] },
  { document: "annual-calendar", cle: "bigRoom.doc.download.annualIcs", fichiers: [{ nom: "annual-calendar.ics", type: CALENDRIER, composer: (d, c) => composerIcs(d, c, "annual-calendar") }] },
  { document: "guide", cle: "bigRoom.doc.download.guide", fichiers: [{ nom: "guide.md", type: MARKDOWN, composer: (d, c, role) => guideEnMarkdown(composerGuide(d, role), c) }] },
  { document: "checklist", cle: "bigRoom.doc.download.checklist", fichiers: [{ nom: "checklist.md", type: MARKDOWN, composer: (d, c) => listeEnMarkdown(composerListeDeControle(d), c) }] },
];

// The keys of the catalogue that the contract functions read to write a document (the keys of the variable parts, such as a session, a rule, a criterion, an
// audience or a mode, are named here in full): the catalogue handed to them is the whole one of the interface language, and this list is where the sources
// of the front name them, so that a key the documents need is never taken for an unused one.
export const CLES_TEXTES_DOCUMENTS: readonly string[] = [
  "bigRoom.doc.agenda.mode",
  "bigRoom.doc.agenda.title",
  "bigRoom.doc.audience.all",
  "bigRoom.doc.audience.level2",
  "bigRoom.doc.audience.level3",
  "bigRoom.doc.calendar.title",
  "bigRoom.doc.checklist.date",
  "bigRoom.doc.checklist.hint",
  "bigRoom.doc.checklist.title",
  "bigRoom.doc.criterion.cutLineSet",
  "bigRoom.doc.criterion.dependenciesLinked",
  "bigRoom.doc.criterion.lowerItemsCreated",
  "bigRoom.doc.criterion.netCapacityEntered",
  "bigRoom.doc.criterion.rankedListFrozen",
  "bigRoom.doc.criterion.solutionEpicsAssumptionTests",
  "bigRoom.doc.criterion.solutionEpicsChecked",
  "bigRoom.doc.criterion.solutionEpicsRiskiestAssumptions",
  "bigRoom.doc.criterion.solutionEpicsStoryMap",
  "bigRoom.doc.day",
  "bigRoom.doc.event.date",
  "bigRoom.doc.guide.milestones",
  "bigRoom.doc.guide.noMilestone",
  "bigRoom.doc.guide.sessions",
  "bigRoom.doc.guide.title",
  "bigRoom.doc.level",
  "bigRoom.doc.mode.hybrid",
  "bigRoom.doc.mode.onSite",
  "bigRoom.doc.mode.remote",
  "bigRoom.doc.purpose.day",
  "bigRoom.doc.recipients",
  "bigRoom.doc.rule.escalation",
  "bigRoom.doc.rule.netCapacity",
  "bigRoom.doc.rule.refusedDependency",
  "bigRoom.doc.rule.roam",
  "bigRoom.doc.rule.voteOfConfidence",
  "bigRoom.doc.rules.title",
  "bigRoom.doc.session.break",
  "bigRoom.doc.session.breakout",
  "bigRoom.doc.session.closing",
  "bigRoom.doc.session.dependencies",
  "bigRoom.doc.session.lunch",
  "bigRoom.doc.session.opening",
  "bigRoom.doc.session.planReview",
  "bigRoom.doc.session.risks",
  "bigRoom.doc.session.vote",
  "bigRoom.doc.syncs.heading",
  "bigRoom.doc.warning.agenda_overrun",
];

// The result of the composition of the files of a click: every text, or the code of the refusal. Every file is composed before any download, so a failure on
// one of them leaves nothing downloaded. A zone the browser does not know is TIME_ZONE_UNSUPPORTED; any other failure is INTERNAL, never a raw message.
export type ResultatComposition = { ok: true; textes: { nom: string; type: string; contenu: string }[] } | { ok: false; code: typeof CODE_FUSEAU_INCONNU | "INTERNAL" };

export function composerFichiersDuClic(fichiers: readonly Fichier[], donnees: DonneesDocuments, catalogue: CatalogueDocument, role: string): ResultatComposition {
  try {
    return { ok: true, textes: fichiers.map((f) => ({ nom: f.nom, type: f.type, contenu: f.composer(donnees, catalogue, role) })) };
  } catch (erreur) {
    return { ok: false, code: erreur instanceof ErreurFuseauInconnu ? CODE_FUSEAU_INCONNU : "INTERNAL" };
  }
}

// The browser download of a text: a Blob, an object URL, a click on a link that points to it, then the URL is released.
function telecharger(nom: string, contenu: string, type: string): void {
  const adresse = URL.createObjectURL(new Blob([contenu], { type }));
  const lien = document.createElement("a");
  lien.href = adresse;
  lien.download = nom;
  document.body.appendChild(lien);
  lien.click();
  lien.remove();
  URL.revokeObjectURL(adresse);
}

// The effects of the click step, passed as parameters so that the step is exercised without a rendering tool (design D3).
export type EffetsClic = {
  changerRefus: (code: string | undefined) => void;
  telecharger: (nom: string, contenu: string, type: string) => void;
};

// The step of a click that follows the read of the route: composes every file, then sets the refusal and downloads nothing, or clears the refusal and downloads every text.
export function appliquerClic(fichiers: readonly Fichier[], donnees: DonneesDocuments, catalogue: CatalogueDocument, role: string, effets: EffetsClic): void {
  const composition = composerFichiersDuClic(fichiers, donnees, catalogue, role);
  if (!composition.ok) {
    effets.changerRefus(composition.code);
    return;
  }
  effets.changerRefus(undefined);
  for (const t of composition.textes) effets.telecharger(t.nom, t.contenu, t.type);
}

export function DocumentsEvenement({ source, release }: PropsDocuments): ReactElement | null {
  const intl = useIntl();
  const lire = source.lireDocuments;
  const apercu = useQuery({
    queryKey: ["big-room", "documents", release.id],
    queryFn: () => lire!(release.id, "guide"),
    enabled: lire !== undefined,
    retry: false,
    retryOnMount: false,
    refetchOnWindowFocus: false,
  });
  const [role, changerRole] = useState("");
  const [refus, changerRefus] = useState<string | undefined>(undefined);
  const [enCours, changerEnCours] = useState(false);
  if (lire === undefined) return null;

  // The catalogue of the interface language, as a flat record of texts (the messages of the provider that are texts).
  const catalogue: Record<string, string> = Object.fromEntries(Object.entries(intl.messages).filter((entree): entree is [string, string] => typeof entree[1] === "string"));
  const donnees = apercu.data?.ok === true ? apercu.data.valeur : undefined;
  const sansDate = donnees !== undefined && donnees.eventDate === null;
  const roles = donnees?.roles ?? [];
  const roleChoisi = role !== "" ? role : (roles[0] ?? "");
  const readingCode = apercu.data?.ok === false ? apercu.data.code : undefined;
  const libelleRole = (r: string): string => {
    const cle = cleEtiquette(r, r);
    return cle === undefined ? r : intl.formatMessage({ id: cle });
  };

  const demander = async (telechargement: Telechargement): Promise<void> => {
    if (enCours) return;
    changerEnCours(true);
    try {
      const issue = await lire(release.id, telechargement.document);
      if (!issue.ok) {
        changerRefus(issue.code);
        return;
      }
      appliquerClic(telechargement.fichiers, issue.valeur, catalogue, roleChoisi, { changerRefus, telecharger });
    } finally {
      changerEnCours(false);
    }
  };

  return h(
    "div",
    { className: "big-room-documents" },
    h("h3", null, intl.formatMessage({ id: "bigRoom.doc.heading" })),
    h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.doc.local" })),
    // The reading that failed can be asked again; the refusal of a download is answered by its own button.
    refus !== undefined
      ? h("p", { role: "alert", className: "page-erreur" }, messageDuRefus(intl, { code: refus }))
      : readingCode !== undefined
        ? h(ErreurAvecReessai, { code: readingCode, message: messageDuRefus(intl, { code: readingCode }), reessayer: () => void apercu.refetch() })
        : null,
    sansDate ? h("p", { className: "tableau-date" }, intl.formatMessage({ id: "bigRoom.doc.noEvent" })) : null,
    roles.length === 0
      ? null
      : h(
          "label",
          { className: "big-room-champ" },
          intl.formatMessage({ id: "bigRoom.doc.role" }),
          h(
            "select",
            { value: roleChoisi, onChange: (e: ChangeEvent<HTMLSelectElement>) => changerRole(e.target.value) },
            roles.map((r) => h("option", { key: r, value: r, label: libelleRole(r) })),
          ),
        ),
    h(
      "ul",
      { className: "liste-fiches" },
      TELECHARGEMENTS.map((t) =>
        h(
          "li",
          { key: t.cle },
          h("button", { type: "button", className: "bouton button-quiet", disabled: enCours || donnees === undefined || sansDate, onClick: () => void demander(t) }, intl.formatMessage({ id: t.cle })),
        ),
      ),
    ),
  );
}
