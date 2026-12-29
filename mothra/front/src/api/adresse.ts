// The addresses of the conviction pages (mothra-demo-habillage D2): `#/conviction/<kind>` and `#/conviction/<kind>/<id>`. The kind is one of
// the contract's closed list; the identifier is an opaque sheet identifier. Anything else is not a conviction address (the home is shown).
// A pure reading of the fragment: no I/O, no storage.
import { SHEET_CHARTS } from "@mothra/contract/listes-fiche";
import type { SheetChart } from "@mothra/contract/listes-fiche";

export const PREFIXE_CONVICTION = "#/conviction/";

// An opaque sheet identifier: letters, digits, underscores and hyphens, 64 characters at most.
const MOTIF_FICHE = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;

export function identifiantFicheValide(valeur: string): boolean {
  return MOTIF_FICHE.test(valeur);
}

export interface AdresseConviction {
  genre: SheetChart;
  id?: string;
}

export function adresseConviction(genre: SheetChart, id?: string): string {
  return id === undefined ? PREFIXE_CONVICTION + genre : [PREFIXE_CONVICTION, genre, "/", id].join("");
}

// The published sheets of a conviction (R-1112): `#/conviction-sheets/<kind>`, a kind of the contract's list; anything else is the home.
export const PREFIXE_PUBLISHED_SHEETS = "#/conviction-sheets/";

export function publishedSheetsAddress(genre: SheetChart): string {
  return PREFIXE_PUBLISHED_SHEETS + genre;
}

// The life cycle of a sheet (audit #629, A-04): the list of the sheets in progress, `#/fiches`, and the screen of one sheet, `#/fiche/<id>`,
// where it is reviewed and published. The identifier is the opaque one of the conviction addresses; anything else is not a sheet address.
export const ADRESSE_FICHES = "#/fiches";
export const PREFIXE_FICHE = "#/fiche/";

// The accounts page of the administrator (mothra-local-accounts, task 11.1): one screen, no parameter.
export const ADRESSE_COMPTES = "#/comptes";

// The Settings page of the administrator (mothra-bigroom-release-calendar, task 3.25, BR48): it holds the accounts page and, from task 3.17, the organisation page.
export const ADRESSE_REGLAGES = "#/reglages";

// The organisation page of the administrator (products, value streams, teams; task 3.17, BR45), under the Settings entry.
export const ADRESSE_ORGANISATION = "#/reglages/organisation";

// The page "Small numbers" of the administrator (masking-optional D7), under the Settings entry.
export const ADRESSE_SMALL_NUMBERS = "#/reglages/petits-nombres";

// The release page of the big room planning (mothra-bigroom-release-calendar, task 3.7): one screen, no parameter.
export const ADRESSE_BIG_ROOM = "#/big-room";

// The reach of the work by release (mothra-reach-by-release): one screen, no parameter.
export const ADRESSE_REACH = "#/reach";

export function adresseFiche(id: string): string {
  return PREFIXE_FICHE + id;
}

// The path of a fragment, without its query string.
function cheminDuHash(hash: string): string {
  const debut = hash.indexOf("?");
  return debut < 0 ? hash : hash.slice(0, debut);
}

export function publishedSheetsOfHash(hash: string): SheetChart | undefined {
  const chemin = cheminDuHash(hash);
  if (!chemin.startsWith(PREFIXE_PUBLISHED_SHEETS)) return undefined;
  const genre = chemin.slice(PREFIXE_PUBLISHED_SHEETS.length);
  return SHEET_CHARTS.find((g) => g === genre);
}

export function ficheDuHash(hash: string): string | undefined {
  const chemin = cheminDuHash(hash);
  if (!chemin.startsWith(PREFIXE_FICHE)) return undefined;
  const id = chemin.slice(PREFIXE_FICHE.length);
  return identifiantFicheValide(id) ? id : undefined;
}

export function convictionDuHash(hash: string): AdresseConviction | undefined {
  const chemin = cheminDuHash(hash);
  if (!chemin.startsWith(PREFIXE_CONVICTION)) return undefined;
  const morceaux = chemin.slice(PREFIXE_CONVICTION.length).split("/");
  if (morceaux.length > 2) return undefined;
  const [genre, id] = morceaux;
  if (!(SHEET_CHARTS as readonly string[]).includes(genre)) return undefined;
  if (id === undefined) return { genre: genre as SheetChart };
  return identifiantFicheValide(id) ? { genre: genre as SheetChart, id } : undefined;
}
