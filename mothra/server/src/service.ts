// Service layer: turns the rows of a view into the answer of the API (design D7 points 3 and 4): count columns become structured cells
// (masked only when the application masks and the count is under the number chosen, masking-optional D3), the other columns stay plain values. Only the columns of the
// contract are copied: anything else a row holds is dropped here, and a second time by the response schema.
import { SEUIL_MAX, SEUIL_MIN, appliquerRegle, partsDAttente } from "@mothra/contract";
import type { ReglagePetitsNombres, EntreePartsDAttente, LigneDeVue, LireSeuil, PartsDAttente, ReponseVue, ValeurSimple, Vue } from "@mothra/contract";

import { BaseIndisponible } from "./db/acces.ts";
import type { AccesVues, LigneBase } from "./db/acces.ts";
import type { SmallNumbersStorage } from "./small-numbers/storage.ts";

// A count read from the driver: a number, a bigint or a digit string (PostgreSQL bigint), or NULL.
function compte(valeur: unknown): number | null {
  if (valeur === null || valeur === undefined) {
    return null;
  }
  if (typeof valeur === "number") {
    return valeur;
  }
  if (typeof valeur === "bigint") {
    return Number(valeur);
  }
  if (typeof valeur === "string" && /^[0-9]{1,15}$/.test(valeur)) {
    return Number(valeur);
  }
  throw new TypeError("compte : entier ou NULL attendu");
}

// A measure read from the driver (a statistic or a share): a number, a bigint, a numeric string (PostgreSQL numeric), or NULL.
function mesure(valeur: unknown): number | null {
  if (valeur === null || valeur === undefined) {
    return null;
  }
  if (typeof valeur === "number") {
    return valeur;
  }
  if (typeof valeur === "bigint") {
    return Number(valeur);
  }
  if (typeof valeur === "string" && /^-?[0-9]{1,15}(\.[0-9]{1,15})?$/.test(valeur)) {
    return Number(valeur);
  }
  throw new TypeError("mesure : nombre ou NULL attendu");
}

function simple(valeur: unknown): ValeurSimple {
  if (valeur === null || valeur === undefined) {
    return null;
  }
  if (typeof valeur === "number" || typeof valeur === "string") {
    return valeur;
  }
  return String(valeur);
}

// The driver gives a `date` column as a Date at local midnight; the masking and the contract read the ISO text of a date. (The numeric
// strings of the statistics and shares are read by `mesure` below.)
function normaliser(ligne: LigneBase): LigneBase {
  const sortie: LigneBase = {};
  for (const [colonne, valeur] of Object.entries(ligne)) {
    sortie[colonne] =
      valeur instanceof Date
        ? `${String(valeur.getFullYear()).padStart(4, "0")}-${String(valeur.getMonth() + 1).padStart(2, "0")}-${String(valeur.getDate()).padStart(2, "0")}`
        : valeur;
  }
  return sortie;
}

// The threshold of a server with no storage of the setting (the routes of the views alone): masking is off.
export const readNoThreshold: LireSeuil = async () => null;

// The threshold in force, from the stored setting (masking-optional D6): no row, or a setting off, gives `null`. A setting that cannot be read, or
// that holds a number out of bounds, is BaseIndisponible: no number is ever served unmasked because of a fault.
export function createReadThreshold(storage: SmallNumbersStorage): LireSeuil {
  return async () => {
    let setting: ReglagePetitsNombres | null;
    try {
      setting = await storage.readSmallNumbers();
    } catch {
      throw new BaseIndisponible();
    }
    if (setting === null || setting.enabled === false) return null;
    const { enabled, threshold } = setting;
    if (enabled !== true || !Number.isInteger(threshold) || threshold < SEUIL_MIN || threshold > SEUIL_MAX) throw new BaseIndisponible();
    return threshold;
  };
}

// The setting is read once per request: the first call reads, the others of the same request get the same answer.
export function oncePerRequest(read: LireSeuil): LireSeuil {
  let pending: Promise<number | null> | undefined;
  return () => (pending ??= read());
}

// The one path of a view to an answer, for the route of the views and for the body of the sheets (task 18.4): the rows read from the
// access, then the rule of the application. Any failure of the access is BaseIndisponible, whatever its form; a fault of the rule
// itself is not (it stays an internal error). The sheets never read a view any other way.
// `seuil` is the threshold read once for the request by the caller (`LireSeuil`); `null`: nothing is masked.
export async function lireVueMasquee(acces: AccesVues, vue: Vue, seuil: number | null): Promise<ReponseVue> {
  let lignes: LigneBase[];
  try {
    lignes = await acces.lireVue(vue);
  } catch {
    throw new BaseIndisponible();
  }
  const rows = lignes.map(normaliser);
  const answer = composerReponse(vue, rows, seuil);
  if (seuil !== null) unmaskedViews.set(answer, () => composerReponse(vue, rows, null));
  return answer;
}

// The same rows before masking, for the second run of the verdict (masking-optional D16). Never serve or store what it gives.
const unmaskedViews = new WeakMap<ReponseVue, () => ReponseVue>();
export function unmaskedView(masked: ReponseVue): ReponseVue {
  return unmaskedViews.get(masked)?.() ?? masked;
}

// The single point where the rows of a served view become the answer: the masking rule is applied by `appliquerRegle` of the contract
// package, never here.
export function composerReponse(vue: Vue, lignes: LigneBase[], seuil: number | null): ReponseVue {
  const colonnes = [...vue.plainColumns, ...(vue.maskableColumns ?? []), ...vue.countColumns];
  const brutes: LigneDeVue[] = lignes.map((ligne) => {
    const sortie: LigneDeVue = {};
    for (const colonne of vue.plainColumns) {
      sortie[colonne] = simple(ligne[colonne]);
    }
    for (const colonne of vue.maskableColumns ?? []) {
      sortie[colonne] = mesure(ligne[colonne]);
    }
    for (const colonne of vue.countColumns) {
      sortie[colonne] = compte(ligne[colonne]);
    }
    return sortie;
  });
  const rows = appliquerRegle(vue, brutes, seuil);
  return { view: vue.name, threshold: seuil, columns: colonnes, rows, sources: [vue.schema] };
}

// ---- The one point of service of the answers (dataset code, team names) --------------------------------------------------------
// The functions and ModeDonnees live in the contract (they depend on nothing of the server, so the tests of the front call the same ones).
export { servirCorps, servirPanneau, servirTableau, servirVue } from "@mothra/contract";
export type { ModeDonnees } from "@mothra/contract";

// The bars of the share of waiting (mothra-demo-habillage D3b, R-20261101-20): the one place where `partsDAttente` of the contract is called.
// Applied at each reading of a sheet, on the body as the storage or the service gave it, a frozen version included. The result is never stored: the freeze takes the body
// before this call (Q151, R-20261101-32). Any `waitShares` the body held is replaced; a hypothesis 5 body (or one without ratios) gets none.
// Replaces: nothing. Removal: permanent while the bar in parts measures hypothesis 1.
export function avecPartsDAttente<T extends EntreePartsDAttente & { waitShares?: PartsDAttente }>(corps: T): T {
  const copie: Record<string, unknown> = { ...corps };
  delete copie.waitShares;
  const parts = partsDAttente(corps);
  if (parts !== undefined) copie.waitShares = parts;
  return copie as unknown as T;
}
