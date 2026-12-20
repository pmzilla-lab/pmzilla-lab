// The favicon and the icon of the identity (mothra-pmzilla-identity I13, R-20261205-32): two SVG files written into public/logos/ from the geometry
// module of the silhouette and the colours of the role tokens `text` (the body; the whole favicon, one colour) and `mark-bars` (the five bars of the icon), resolved from tokens.json: no
// colour and no path is written here. Square, transparent background; the eye and the dot of the full drawing are left out at these sizes.
// Run by the npm script `generate-icons`; the freshness test of the front regenerates in memory with `genererIcones` and compares with the files.
// The generated files carry no C2PA block (the exemption lives in the filter of the logos test, by exact name).
// Replaces: the two Mothra files mothra-favicon.svg and mothra-icone-clair.svg. Removal: permanent while the identity ships a favicon and an icon.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

import { BARRES, BOITE, CORPS } from "../src/composants/silhouetteGeometrie.ts";
import { valeurJeton } from "./generer-jetons.ts";
import type { Jetons } from "./generer-jetons.ts";

// The side, in pixels, of the icon file (the favicon has none: it scales to its slot).
const COTE_ICONE = 192;

// `unicolore`: every fill is the `text` token (the favicon, I13); otherwise the bars take `mark-bars` (the icon).
function dessin(source: Jetons, attributsTaille: string, unicolore: boolean): string {
  const encre = valeurJeton(source, "text");
  const barres = unicolore ? encre : valeurJeton(source, "mark-bars");
  if (encre === undefined || barres === undefined) throw new Error("jeton sans valeur : text ou mark-bars");
  const cote = Math.max(BOITE.largeur, BOITE.hauteur);
  const x = BOITE.x - (cote - BOITE.largeur) / 2;
  const y = BOITE.y - (cote - BOITE.hauteur) / 2;
  const rects = BARRES.map((b) => `<rect x="${b.x}" y="${b.y}" width="${b.largeur}" height="${b.hauteur}" rx="${b.rayon}"/>`).join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${x} ${y} ${cote} ${cote}"${attributsTaille}><g fill="${barres}">${rects}</g><path d="${CORPS}" fill="${encre}"/></svg>\n`;
}

// The two files by name, from the token source.
export function genererIcones(source: Jetons): Record<string, string> {
  return {
    "pmzilla-favicon.svg": dessin(source, "", true),
    "pmzilla-icone.svg": dessin(source, ` width="${COTE_ICONE}" height="${COTE_ICONE}"`, false),
  };
}

// The files that differ from a fresh generation (or are missing), one message each.
export function iconesPerimees(attendus: Record<string, string>, lus: Record<string, string>): string[] {
  return Object.entries(attendus)
    .filter(([nom, contenu]) => lus[nom] !== contenu)
    .map(([nom]) => `icônes périmées : ${nom} (régénérer)`);
}

if (import.meta.main) {
  const source = JSON.parse(readFileSync(new URL("../src/styles/tokens.json", import.meta.url), "utf8")) as Jetons;
  const dossier = new URL("../public/logos/", import.meta.url);
  mkdirSync(dossier, { recursive: true });
  for (const [nom, contenu] of Object.entries(genererIcones(source))) writeFileSync(new URL(nom, dossier), contenu);
}
