// Contrast of the secondary text of the evidence card, per state of the card (WCAG 2.2 AA, 1.4.3, threshold 4.5:1): found red by axe (color-contrast) on the sheet
// of a masked team in the demonstration path (muted text colour on the masked background, 4.25:1). The pairs are read from the style sheet and the tokens, never copied.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { ratio } from "./jetons.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const css = readFileSync(FRONT + "src/styles/styles.css", "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const jetons = new Map<string, string>([...readFileSync(FRONT + "src/styles/tokens.css", "utf8").matchAll(/(--[a-z0-9-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));

function valeur(nom: string): string {
  const v = jetons.get(nom);
  assert.ok(v !== undefined, "token absent: " + nom);
  const renvoi = /^var\((--[a-z0-9-]+)\)$/.exec(v);
  return renvoi === null ? v : valeur(renvoi[1]);
}

interface Regle { selecteurs: string[]; corps: string }
const regles: Regle[] = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selecteurs: m[1].split(",").map((s) => s.trim()), corps: m[2] }));

function couleurDe(corps: string): string | undefined {
  const m = /(?:^|[;\s])color:\s*var\((--[a-z0-9-]+)\)/.exec(corps);
  return m === null ? undefined : m[1];
}
function dernier(selecteur: string): string | undefined {
  const trouvees = regles.filter((r) => r.selecteurs.includes(selecteur)).map((r) => couleurDe(r.corps)).filter((c) => c !== undefined);
  return trouvees.at(-1);
}

// The secondary lines drawn inside the evidence card; the states of the card and the token of its background (insufficient sample: transparent, the page shows through).
const LIGNES = [".fiche-note", ".preuve-periode", ".preuve-seuil", ".repere", ".barre-hors-echelle", ".tableau-seuil", ".chiffre-libelle"];
const ETATS: Array<{ etat: string | null; fond: string }> = [
  { etat: null, fond: "--color-surface" },
  { etat: "insufficient_sample", fond: "--color-bg" },
  { etat: "masked", fond: "--color-state-masked-bg" },
];

for (const { etat, fond } of ETATS) {
  test("the secondary lines of the evidence card keep 4.5:1 on its background, state " + (etat ?? "default"), () => {
    const sousThreshold: string[] = [];
    for (const ligne of LIGNES) {
      const surcharge = etat === null ? undefined : dernier('.carte-preuve[data-etat="' + etat + '"] ' + ligne);
      const jeton = surcharge ?? dernier(ligne) ?? (etat === null ? "--color-text" : couleurDe(regles.find((r) => r.selecteurs.includes('.carte-preuve[data-etat="' + etat + '"]'))?.corps ?? ""));
      assert.ok(jeton !== undefined, "no text colour found for " + ligne);
      const r = Math.floor(ratio(valeur(jeton), valeur(fond)) * 100) / 100;
      if (r < 4.5) sousThreshold.push(ligne + " (" + jeton + " on " + fond + ": " + r.toFixed(2) + " < 4.5)");
    }
    assert.deepEqual(sousThreshold, []);
  });
}
