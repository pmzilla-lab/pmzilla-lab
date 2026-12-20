// Calendrier du big room planning : fonctions pures (BR3). Dates "YYYY-MM-DD", calcul en UTC, aucune lecture de l'horloge.
// Le modèle de big room et le calendrier annuel (BR25 à BR33, mothra-bigroom-event-plan) vivent dans les fichiers voisins, réexportés ici.
export { CODE_MODELE_INVALIDE, validerModele } from "./modele.ts";
export type { CataloguesModele, VerdictModele } from "./modele.ts";
export { AVERTISSEMENTS_EVENEMENT, avertissementsDateEvenement, proposerDateEvenement } from "./evenement.ts";
export type { AvertissementEvenement } from "./evenement.ts";
export { JALON_NON_PLACABLE, placerJalons } from "./jalons.ts";
export type { JalonAPlacer, JalonPlace } from "./jalons.ts";
export { placerSynchros } from "./synchros.ts";
export type { OccurrenceSynchro, SynchroConfiguree } from "./synchros.ts";
export { composerCalendrierAnnuel } from "./calendrier-annuel.ts";
export type { CycleDuCalendrier, JalonDuCalendrier, ReleaseDuCalendrier } from "./calendrier-annuel.ts";
export { AVERTISSEMENT_DEPASSEMENT, composerAgenda } from "./agenda.ts";
export type { EntreeAgenda, JourAgenda, SessionModele, SessionPlacee } from "./agenda.ts";
export { composerDonneesDocuments } from "./donnees-documents.ts";
export { agendaEnHtml, agendaEnMarkdown, calendrierAnnuelEnMarkdown, composerGuide, composerListeDeControle, guideEnMarkdown, listeEnMarkdown } from "./documents.ts";
export type { AgendaDocument, DonneesDocuments, GuideRole, JalonDocument, ListeDeControle, SynchroDocument } from "./documents.ts";
export { CODE_FUSEAU_INCONNU, ErreurFuseauInconnu, FICHIERS_ICS, composerIcs } from "./ics.ts";
export type { FichierIcs } from "./ics.ts";
export type { CatalogueDocument } from "./catalogue-documents.ts";
export { estDateValide } from "./dates.ts";
export const CODES_CALENDRIER = [
  "RELEASE_DATES_INVALID",
  "ITERATION_DATES_INVALID",
  "ITERATION_OUTSIDE_RELEASE",
  "CALENDAR_OVERLAP",
  "CALENDAR_GAP",
  "RELEASE_UNKNOWN",
  "RELEASE_START_NO_FRIDAY",
  "RELEASE_COVERAGE_FIXED",
] as const;

export type CodeCalendrier = (typeof CODES_CALENDRIER)[number];
export type Iteration = { debut: string; fin: string };
export type VerdictCalendrier = { ok: true } | { ok: false; reason: CodeCalendrier };

// Les valeurs neutres de l'échelle de tailles et du seuil de charge (BR4, R-40, R-41), copiées dans une release tant que les réglages de l'organisation
// n'en portent aucune : valeur de calcul de S, M et L (médiane de leur tranche, en jours-personne) et seuil de charge par défaut (en pour cent).
export const REGLAGES_NEUTRES = Object.freeze({ tailleS: 5, tailleM: 20, tailleL: 45, seuilDeCharge: 80 });

// Le choix des quatre valeurs d'une release : la valeur des réglages là où il y en a une (zéro compris), la valeur neutre ailleurs, colonne par colonne ;
// sans ligne de réglages, les quatre valeurs neutres.
export function reglagesDeRelease(ligne?: { s: number | null; m: number | null; l: number | null; seuil: number | null }): {
  tailleS: number;
  tailleM: number;
  tailleL: number;
  seuilDeCharge: number;
} {
  return {
    tailleS: ligne?.s ?? REGLAGES_NEUTRES.tailleS,
    tailleM: ligne?.m ?? REGLAGES_NEUTRES.tailleM,
    tailleL: ligne?.l ?? REGLAGES_NEUTRES.tailleL,
    seuilDeCharge: ligne?.seuil ?? REGLAGES_NEUTRES.seuilDeCharge,
  };
}

// Le choix du produit et des value streams d'une release (BR46, mothra-bigroom-release-calendar, besoin 1b) : fonction pure. Les value streams demandés
// (tous les actifs du produit quand la liste manque) sont vérifiés dans l'ordre PRODUCT_UNKNOWN (produit ou value stream inconnu ou retiré),
// RELEASE_PRODUCTS_MIXED (deux produits), RELEASE_OUTSIDE_SCOPE (aucune équipe du périmètre) ; les équipes de la release sont celles de ces value
// streams qui sont dans le périmètre, triées. Aucun accès à une base ni à l'horloge.
export const CODES_RELEASE = ["PRODUCT_UNKNOWN", "RELEASE_PRODUCTS_MIXED", "RELEASE_OUTSIDE_SCOPE"] as const;
export type CodeRelease = (typeof CODES_RELEASE)[number];
export type VerdictEquipes = { ok: true; valueStreams: string[]; equipes: string[] } | { ok: false; reason: CodeRelease };

export function equipesDeLaRelease(entree: {
  produitId: string;
  valueStreamIds?: readonly string[];
  produits: ReadonlyArray<{ id: string; retired: boolean }>;
  valueStreams: ReadonlyArray<{ id: string; produitId: string; retired: boolean; teams: readonly string[] }>;
  perimetre: readonly string[];
}): VerdictEquipes {
  const refus = (reason: CodeRelease): VerdictEquipes => ({ ok: false, reason });
  const demandes = entree.valueStreamIds ?? entree.valueStreams.filter((v) => v.produitId === entree.produitId && !v.retired).map((v) => v.id);
  const choisis = demandes.map((id) => entree.valueStreams.find((v) => v.id === id));
  if (choisis.some((v) => v === undefined || v.retired)) return refus("PRODUCT_UNKNOWN");
  const produit = entree.produits.find((p) => p.id === entree.produitId);
  if (produit === undefined || produit.retired) return refus("PRODUCT_UNKNOWN");
  if (choisis.some((v) => v!.produitId !== entree.produitId)) return refus("RELEASE_PRODUCTS_MIXED");
  const perimetre = new Set(entree.perimetre);
  const equipes = [...new Set(choisis.flatMap((v) => v!.teams).filter((t) => perimetre.has(t)))].sort();
  if (equipes.length === 0) return refus("RELEASE_OUTSIDE_SCOPE");
  return { ok: true, valueStreams: [...new Set(demandes)].sort(), equipes };
}

// La longueur neutre d'une itération, en jours (deux semaines), tant qu'aucun réglage ne la change (BR3).
export const LONGUEUR_ITERATION_NEUTRE = 14;

const JOUR_MS = 86_400_000;
const enMs = (d: string): number => Date.parse(`${d}T00:00:00Z`);
const enDate = (ms: number): string => new Date(ms).toISOString().slice(0, 10);
const jourSemaine = (ms: number): number => new Date(ms).getUTCDay();
const ouvre = (ms: number): boolean => jourSemaine(ms) !== 0 && jourSemaine(ms) !== 6;

// Une date valide est une chaîne "YYYY-MM-DD" d'un jour qui existe : tout le reste est refusé, jamais lu comme NaN.
function dateValide(d: unknown): d is string {
  return typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d) && enDate(enMs(d)) === d;
}

function aUnJourOuvre(deMs: number, aMs: number): boolean {
  for (let t = deMs; t <= aMs; t += JOUR_MS) if (ouvre(t)) return true;
  return false;
}

// La fin prévue d'une itération qui commence à `debut` (ms) : début + longueur - 3 jours ; un début un lundi finit à cette date, tout autre début au
// dernier vendredi au plus tard à cette date (le début compris). Absent (undefined) quand aucun vendredi ne tombe entre le début et la fin prévue
// (Q10) ; la borne du 31 décembre n'entre pas ici.
function finPrevue(debut: number, longueur: number): number | undefined {
  const naturelle = debut + (longueur - 3) * JOUR_MS;
  if (jourSemaine(debut) === 1) return naturelle;
  for (let t = naturelle; t >= debut; t -= JOUR_MS) if (jourSemaine(t) === 5) return t;
  return undefined;
}

// Vrai quand un début de release tient un vendredi avant la fin prévue de sa première itération (ou commence un lundi) : sinon la release est refusée
// avec RELEASE_START_NO_FRIDAY. Une date illisible n'est pas décidée ici (RELEASE_DATES_INVALID est celui de verifierCalendrier).
export function debutAvecVendredi(entree: { debut: string; longueur: number }): boolean {
  return !dateValide(entree.debut) || finPrevue(enMs(entree.debut), entree.longueur) !== undefined;
}

export function proposerIterations(entree: { debut: string; fin: string; longueur: number }): Iteration[] {
  if (!Number.isInteger(entree.longueur) || entree.longueur < 3) throw new Error("ITERATION_LENGTH_INVALID");
  if (!dateValide(entree.debut) || !dateValide(entree.fin)) throw new Error("RELEASE_DATES_INVALID");
  const finMs = enMs(entree.fin);
  const sortie: Iteration[] = [];
  let debut = enMs(entree.debut);
  while (debut <= finMs) {
    const prevue = finPrevue(debut, entree.longueur);
    if (prevue === undefined) {
      if (sortie.length === 0) throw new Error("RELEASE_START_NO_FRIDAY");
      break;
    }
    const finAnnee = Date.UTC(new Date(debut).getUTCFullYear(), 11, 31);
    const fin = Math.min(prevue, finAnnee);
    if (fin > finMs) break;
    sortie.push({ debut: enDate(debut), fin: enDate(fin) });
    let suivant = fin + JOUR_MS;
    while (!ouvre(suivant)) suivant += JOUR_MS;
    debut = suivant;
  }
  return sortie;
}

export interface CadenceAnnee {
  iterationsPerCycle: readonly number[];
  transitionIterations: number;
  eventWeekWithoutIteration: boolean;
}
export interface ReleaseProposeeAnnee {
  debut: string;
  fin: string;
  iterations: Iteration[];
}

// The cycles of a year (BR27), from the start of the first one: each holds its own number of iterations (proposerIterations), the next one starts at the
// next working day after the last iteration, plus the event week when the model leaves it without iteration, plus the transition iterations (outside any
// cycle). The number of cycles is the length of the list of iterations per cycle, never an input.
export function proposerAnnee(entree: { debut: string; longueur: number; cadence: CadenceAnnee }): ReleaseProposeeAnnee[] {
  const cycles: ReleaseProposeeAnnee[] = [];
  let debut = enMs(entree.debut);
  for (const nombre of entree.cadence.iterationsPerCycle) {
    if (!Number.isInteger(nombre) || nombre < 1) throw new Error("CYCLE_ITERATIONS_INVALID");
    const limite = enDate(debut + ((nombre + 2) * entree.longueur + 14) * JOUR_MS);
    const iterations = proposerIterations({ debut: enDate(debut), fin: limite, longueur: entree.longueur }).slice(0, nombre);
    if (iterations.length < nombre) throw new Error("CYCLE_ITERATIONS_INVALID");
    const fin = iterations[nombre - 1]!.fin;
    cycles.push({ debut: iterations[0]!.debut, fin, iterations });
    let suivant = enMs(fin) + JOUR_MS;
    while (!ouvre(suivant)) suivant += JOUR_MS;
    if (entree.cadence.eventWeekWithoutIteration) suivant += 7 * JOUR_MS;
    debut = suivant + entree.cadence.transitionIterations * entree.longueur * JOUR_MS;
  }
  return cycles;
}

// The first Monday of a civil year, as a date. The year is set with setUTCFullYear: Date.UTC(year, …) would read 0 to 99 as 1900 to 1999.
export function premierLundiDeLAnnee(annee: number): string {
  const premier = new Date(0);
  premier.setUTCFullYear(annee, 0, 1);
  premier.setUTCHours(0, 0, 0, 0);
  premier.setUTCDate(1 + ((8 - premier.getUTCDay()) % 7));
  return premier.toISOString().slice(0, 10);
}

export function verifierCalendrier(entree: { debut: string; fin: string; iterations: readonly Iteration[] }): VerdictCalendrier {
  const refus = (reason: CodeCalendrier): VerdictCalendrier => ({ ok: false, reason });
  if (!dateValide(entree.debut) || !dateValide(entree.fin)) return refus("RELEASE_DATES_INVALID");
  const debut = enMs(entree.debut);
  const fin = enMs(entree.fin);
  if (fin < debut) return refus("RELEASE_DATES_INVALID");
  if (entree.iterations.some((i) => !dateValide(i?.debut) || !dateValide(i?.fin))) return refus("ITERATION_DATES_INVALID");
  const iterations = entree.iterations
    .map((i) => ({ debut: enMs(i.debut), fin: enMs(i.fin) }))
    .sort((a, b) => a.debut - b.debut);
  if (iterations.some((i) => i.fin < i.debut)) return refus("ITERATION_DATES_INVALID");
  if (iterations.some((i) => i.debut < debut || i.fin > fin)) return refus("ITERATION_OUTSIDE_RELEASE");
  for (let k = 1; k < iterations.length; k++) {
    if (iterations[k]!.debut <= iterations[k - 1]!.fin) return refus("CALENDAR_OVERLAP");
  }
  if (iterations.length === 0) return refus("CALENDAR_GAP");
  if (aUnJourOuvre(debut, iterations[0]!.debut - JOUR_MS)) return refus("CALENDAR_GAP");
  for (let k = 1; k < iterations.length; k++) {
    if (aUnJourOuvre(iterations[k - 1]!.fin + JOUR_MS, iterations[k]!.debut - JOUR_MS)) return refus("CALENDAR_GAP");
  }
  if (aUnJourOuvre(iterations[iterations.length - 1]!.fin + JOUR_MS, fin)) return refus("CALENDAR_GAP");
  return { ok: true };
}