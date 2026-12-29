// The access key of real data (masking-optional D5): the server shows it on its terminal as `#key=…` in the address. The front reads it first,
// replaces the address by `#/` so that the key does not stay in the address bar, keeps it in `sessionStorage` and sends it in one header with
// every request. Nothing else of it is written anywhere.
export const EN_TETE_CLE = "x-mothra-key";
export const NOM_STOCKAGE_CLE = "mothra.accessKey";
const MOTIF_ADRESSE = /^#key=([A-Za-z0-9_-]+)$/;

// Kept in memory too, for a browser that refuses its storage.
let enMemoire: string | undefined;

// The header of a request: none without a key (the synthetic dataset draws none).
export function enTeteCle(): Record<string, string> {
  let gardee: string | null | undefined;
  try {
    gardee = globalThis.sessionStorage?.getItem(NOM_STOCKAGE_CLE);
  } catch {
    gardee = undefined;
  }
  const cle = gardee ?? enMemoire;
  return cle ? { [EN_TETE_CLE]: cle } : {};
}

export interface LieuCle {
  hash: string;
  pathname: string;
  search: string;
}

// Takes the key from the address when it holds one, and says whether it did.
export function retenirCle(lieu: LieuCle, remplacerAdresse: (adresse: string) => void, ranger: (nom: string, valeur: string) => void): boolean {
  const cle = MOTIF_ADRESSE.exec(lieu.hash)?.[1];
  if (cle === undefined) return false;
  remplacerAdresse(lieu.pathname + lieu.search + "#/");
  enMemoire = cle;
  try {
    ranger(NOM_STOCKAGE_CLE, cle);
  } catch {
    // The memory above keeps it until the page is closed.
  }
  return true;
}
