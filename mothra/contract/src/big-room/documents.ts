// The documents of the event of a release (BR32, BR34), composed in the browser from the data of the documents route and one catalogue (the interface
// language): the guide of a role, the group checklist template, and the Markdown and print renderings. Pure functions: the same input gives the same
// answer, nothing is read from a clock, a file or a global. Nothing here reads a flow, an epic, a team, a capacity or a load (BR32); the readiness review
// computes no status, no count and no share (BR34).
import type { JourAgenda } from "./agenda.ts";
import { lire, libelleAudience, libelleJalon, libelleNecessite, libelleRaison, libelleRegle, libelleRole, libelleSession, libelleSynchro } from "./catalogue-documents.ts";
import type { CatalogueDocument } from "./catalogue-documents.ts";

export interface JalonDocument {
  milestone: string;
  role: string;
  date: string | null;
  necessity: string;
  code?: string | null;
}
export interface SynchroDocument {
  kind: string;
  level: number | null;
  date: string | null;
  start: string | null;
  minutes: number | null;
  code?: string | null;
}
export interface AgendaDocument {
  mode?: string | null;
  rules?: readonly string[];
  days: readonly JourAgenda[];
}
export interface DonneesDocuments {
  release: { id: string };
  eventDate: string | null;
  sequence: number;
  timeZone: string;
  agenda: AgendaDocument;
  milestones: readonly JalonDocument[];
  syncs: readonly SynchroDocument[];
  readiness: { date: string | null; criteria: readonly string[] };
  roles: readonly string[];
}

export interface GuideRole {
  role: string;
  milestones: Array<{ milestone: string; date: string | null; necessity: string; code: string | null }>;
  sessions: Array<{ date: string | null; session: string; start: string; end: string }>;
  rules: string[];
}
export interface ListeDeControle {
  date: string | null;
  criteria: Array<{ criterion: string; checked: false }>;
}

// The guide of one active role: the milestones it carries (what, by when, mandatory or recommended) and the sessions of the agenda it facilitates or is
// invited to. A role the model does not hold active is refused as unknown.
export function composerGuide(donnees: DonneesDocuments, role: string): GuideRole {
  if (!donnees.roles.includes(role)) throw new Error("ROLE_UNKNOWN");
  const sessions: GuideRole["sessions"] = [];
  for (const jour of donnees.agenda.days) {
    for (const s of jour.sessions) {
      if (s.role === role || s.audience.includes(role) || s.audience.includes("all")) sessions.push({ date: jour.date ?? null, session: s.session, start: s.start, end: s.end });
    }
  }
  return {
    role,
    milestones: donnees.milestones.filter((m) => m.role === role).map((m) => ({ milestone: m.milestone, date: m.date, necessity: m.necessity, code: m.code ?? null })),
    sessions,
    rules: [...(donnees.agenda.rules ?? [])],
  };
}

// The group checklist template: the readiness criteria of the model with empty boxes, filled outside Mothra (BR34).
export function composerListeDeControle(donnees: DonneesDocuments): ListeDeControle {
  return { date: donnees.readiness.date, criteria: donnees.readiness.criteria.map((criterion) => ({ criterion, checked: false as const })) };
}

const critere = (catalogue: CatalogueDocument, code: string): string => lire(catalogue, `bigRoom.doc.criterion.${code}`, code);
const ligneJalon = (catalogue: CatalogueDocument, m: { milestone: string; date: string | null; necessity: string; code?: string | null }): string =>
  m.date === null
    ? libelleJalon(catalogue, m.milestone) + ": " + (m.code === undefined || m.code === null ? "" : libelleRaison(catalogue, m.code))
    : m.date + " " + libelleJalon(catalogue, m.milestone) + " (" + libelleNecessite(catalogue, m.necessity) + ")";
const ligneSession = (catalogue: CatalogueDocument, s: { session: string; start: string; end: string; role?: string; audience?: readonly string[] }): string => {
  const details = [s.role === undefined ? "" : libelleRole(catalogue, s.role), s.audience === undefined ? "" : s.audience.map((a) => libelleAudience(catalogue, a)).join(", ")].filter((x) => x !== "");
  return s.start + "-" + s.end + " " + libelleSession(catalogue, s.session) + (details.length === 0 ? "" : " (" + details.join("; ") + ")");
};
const blocRegles = (catalogue: CatalogueDocument, regles: readonly string[]): string[] =>
  regles.length === 0 ? [] : ["", "## " + lire(catalogue, "bigRoom.doc.rules.title"), ...regles.map((r) => "- " + libelleRegle(catalogue, r))];

export function agendaEnMarkdown(agenda: AgendaDocument, catalogue: CatalogueDocument): string {
  const lignes = ["# " + lire(catalogue, "bigRoom.doc.agenda.title")];
  if (agenda.mode !== undefined && agenda.mode !== null) lignes.push("", lire(catalogue, "bigRoom.doc.agenda.mode") + ": " + lire(catalogue, `bigRoom.doc.mode.${agenda.mode}`, agenda.mode));
  agenda.days.forEach((jour, rang) => {
    lignes.push("", "## " + lire(catalogue, "bigRoom.doc.day") + " " + String(rang + 1) + (jour.date === undefined ? "" : ": " + jour.date), "");
    for (const s of jour.sessions) lignes.push("- " + ligneSession(catalogue, s));
    for (const w of jour.warnings) lignes.push("", "> " + lire(catalogue, `bigRoom.doc.warning.${w}`, w));
  });
  lignes.push(...blocRegles(catalogue, agenda.rules ?? []));
  return lignes.join("\n") + "\n";
}

const echapperHtml = (t: string): string => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

// The print page of the agenda: one self-contained HTML text, opened or saved by the browser and printed from there. No script, no outside resource.
export function agendaEnHtml(agenda: AgendaDocument, catalogue: CatalogueDocument): string {
  const titre = lire(catalogue, "bigRoom.doc.agenda.title");
  const corps: string[] = ["<h1>" + echapperHtml(titre) + "</h1>"];
  if (agenda.mode !== undefined && agenda.mode !== null) corps.push("<p>" + echapperHtml(lire(catalogue, "bigRoom.doc.agenda.mode") + ": " + lire(catalogue, `bigRoom.doc.mode.${agenda.mode}`, agenda.mode)) + "</p>");
  agenda.days.forEach((jour, rang) => {
    corps.push("<h2>" + echapperHtml(lire(catalogue, "bigRoom.doc.day") + " " + String(rang + 1) + (jour.date === undefined ? "" : ": " + jour.date)) + "</h2>", "<ul>");
    for (const s of jour.sessions) corps.push("<li>" + echapperHtml(ligneSession(catalogue, s)) + "</li>");
    corps.push("</ul>");
    for (const w of jour.warnings) corps.push("<p>" + echapperHtml(lire(catalogue, `bigRoom.doc.warning.${w}`, w)) + "</p>");
  });
  if ((agenda.rules ?? []).length > 0) corps.push("<h2>" + echapperHtml(lire(catalogue, "bigRoom.doc.rules.title")) + "</h2>", "<ul>", ...(agenda.rules ?? []).map((r) => "<li>" + echapperHtml(libelleRegle(catalogue, r)) + "</li>"), "</ul>");
  return ["<!doctype html>", "<html>", "<head>", '<meta charset="utf-8">', "<title>" + echapperHtml(titre) + "</title>", "</head>", "<body>", ...corps, "</body>", "</html>", ""].join("\n");
}

export function guideEnMarkdown(guide: GuideRole, catalogue: CatalogueDocument): string {
  const lignes = ["# " + lire(catalogue, "bigRoom.doc.guide.title") + ": " + libelleRole(catalogue, guide.role), "", "## " + lire(catalogue, "bigRoom.doc.guide.milestones"), ""];
  if (guide.milestones.length === 0) lignes.push(lire(catalogue, "bigRoom.doc.guide.noMilestone"));
  for (const m of guide.milestones) lignes.push("- " + ligneJalon(catalogue, m));
  if (guide.sessions.length > 0) {
    lignes.push("", "## " + lire(catalogue, "bigRoom.doc.guide.sessions"), "");
    for (const s of guide.sessions) lignes.push("- " + (s.date === null ? "" : s.date + " ") + ligneSession(catalogue, s));
  }
  lignes.push(...blocRegles(catalogue, guide.rules));
  return lignes.join("\n") + "\n";
}

export function listeEnMarkdown(liste: ListeDeControle, catalogue: CatalogueDocument): string {
  const lignes = ["# " + lire(catalogue, "bigRoom.doc.checklist.title"), ""];
  if (liste.date !== null) lignes.push(lire(catalogue, "bigRoom.doc.checklist.date") + ": " + liste.date, "");
  lignes.push(lire(catalogue, "bigRoom.doc.checklist.hint"), "");
  for (const c of liste.criteria) lignes.push("- [ ] " + critere(catalogue, c.criterion));
  return lignes.join("\n") + "\n";
}

// The annual calendar of the release as a Markdown document: its event date, the milestones with their dates and roles, and the sync occurrences with the
// reason of a move or a cancellation.
export function calendrierAnnuelEnMarkdown(donnees: DonneesDocuments, catalogue: CatalogueDocument): string {
  const lignes = ["# " + lire(catalogue, "bigRoom.doc.calendar.title"), "", lire(catalogue, "bigRoom.doc.event.date") + ": " + (donnees.eventDate ?? lire(catalogue, "bigRoom.annual.noEvent")), ""];
  lignes.push("## " + lire(catalogue, "bigRoom.milestones.heading"), "");
  for (const m of donnees.milestones) lignes.push("- " + ligneJalon(catalogue, m) + " [" + libelleRole(catalogue, m.role) + "]");
  const synchros = donnees.syncs;
  if (synchros.length > 0) {
    lignes.push("", "## " + lire(catalogue, "bigRoom.doc.syncs.heading"), "");
    for (const s of synchros) {
      lignes.push("- " + (s.date === null ? "" : s.date + " ") + libelleSynchro(catalogue, s.kind, s.level) + (s.code === undefined || s.code === null ? "" : " (" + libelleRaison(catalogue, s.code) + ")"));
    }
  }
  return lignes.join("\n") + "\n";
}
