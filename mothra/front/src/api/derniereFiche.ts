// The value an earlier version of the front kept in the browser (the last sheet of each conviction, mothra-demo-habillage D11). The list of the
// published sheets replaces that memory (mothra-conviction-published-sheets, R-1112): the value is erased, never read and never written.
// The storage is injected, so that the tests touch no browser.
// Replaces: the reading and the writing of the memory. Removal: when no browser can still hold the value (a release after the one that ships it).
import type { StockageIdentifiant } from "./identifiant.ts";

const KEY = "mothra-derniere-fiche";

function browserStorage(): StockageIdentifiant | undefined {
  try {
    return window.localStorage;
  } catch {
    return undefined;
  }
}

export function eraseRememberedSheets(storage: StockageIdentifiant | undefined = browserStorage()): void {
  try {
    storage?.removeItem(KEY);
  } catch {
    // The browser refuses: nothing to erase.
  }
}
