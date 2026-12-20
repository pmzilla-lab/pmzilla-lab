// Task 4.2 (design I1): the tokens of the PMZilla Lab identity come from the author's answers of 2026-12-04, section 2.1, and live in the token source only.
// Every new text and background couple is a declared pair over its threshold; blue never gives a text pair; sage is never a text pair (R-20261207-53, I1 of 2026-12-13).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { genererCss, valeurJeton } from "../scripts/generer-jetons.ts";
import type { Jetons } from "../scripts/generer-jetons.ts";
import { controlerContrastes, controlerFraicheur, controlerPairesCss, mesures } from "./jetons.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const REEL = JSON.parse(readFileSync(`${FRONT}src/styles/tokens.json`, "utf8")) as Jetons;

const LUMIERE_NOUVEAUX: Record<string, string> = {
  "surface-tint": "#EEF3FA",
  "line-subtle": "#E3E8EF",
  "on-accent": "white",
  "nav-current-mark": "blue",
  hatch: "white",
  "hero-bg": "blue-strong",
  "hero-text": "white",
  "hero-muted": "#D6E4F7",
  "mark-bars-on-hero": "#9CC3F5",
  "focus-on-hero": "white",
  "hero-action-bg": "paper",
  "hero-action-text": "ink",
  "load-under": "verdict-confirmed",
  "load-over-threshold": "amber-strong",
  "load-over-capacity": "state-error",
  "load-track": "line-subtle",
  "mark-bars": "blue",
};

const ECHELLE_NOUVELLE: Record<string, string> = {
  "space-5": "2rem",
  "space-6": "3rem",
  "space-7": "4rem",
  "section-gap": "4.5rem",
  "target-min": "2.75rem",
  "radius-card": "0.75rem",
  "motion-duration": "150ms",
  "nav-mark-width": "0.375rem",
  "nav-width": "17rem",
  "nav-width-collapsed": "4.5rem",
  "content-max-width-wide": "88rem",
  "icon-stroke": "1.75",
  "font-family-display": '"Outfit", system-ui, sans-serif',
  "font-weight-display": "800",
  "font-size-display": "3.5rem",
  "hero-figure-size": "22rem",
  "hero-figure-size-small": "10rem",
};

const CHANGEES: Record<string, string> = {
  bg: "white",
  surface: "#FBFCFE",
  "accent-bg": "blue-strong",
  "accent-text": "blue-strong",
  "nav-bg": "white",
  "nav-text": "ink",
  "nav-text-muted": "ink-muted",
  "nav-heading": "ink-muted",
  "nav-current-bg": "paper",
  "nav-current-text": "ink",
  "nav-line": "card-line",
  "nav-mark-confirmed": "verdict-confirmed",
  "nav-mark-refuted": "verdict-refuted",
  "nav-mark-neutral": "#0E1511", // R-20261213-65 (Q6): D2 revoked, lightness gap of the markers restored
};

test("every new token and every changed value of the answers is in the token source, nowhere else", () => {
  assert.equal(REEL.raw.white, "#FFFFFF");
  for (const [nom, valeur] of Object.entries({ ...LUMIERE_NOUVEAUX, ...CHANGEES })) assert.equal(valeur.startsWith("#") ? valeurJeton(REEL, nom) : REEL.light[nom], valeur, nom);
  for (const [nom, valeur] of Object.entries(ECHELLE_NOUVELLE)) assert.equal(REEL.scale[nom], valeur, nom);
  const css = readFileSync(`${FRONT}src/styles/tokens.css`, "utf8");
  for (const nom of Object.keys(LUMIERE_NOUVEAUX)) assert.ok(css.includes(`--color-${nom}:`), nom);
  for (const nom of Object.keys(ECHELLE_NOUVELLE)) assert.ok(css.includes(`--${nom}:`), nom);
});

test("the generated CSS is fresh", () => {
  assert.deepEqual(controlerFraicheur(REEL, readFileSync(`${FRONT}src/styles/tokens.css`, "utf8"), "src/styles/tokens.css"), []);
  assert.ok(genererCss(REEL).includes("--color-hero-bg: #1F5FB8;"));
});

function paire(fg: string, bg: string): { kind: string } | undefined {
  return REEL.pairs.find((p) => p.foreground === fg && p.background === bg);
}

test("every new couple of the identity is a declared pair of the right kind, and all of them meet their threshold", () => {
  const attendues: Array<[string, string, string]> = [
    ["on-accent", "accent-bg", "text"],
    ["hero-text", "hero-bg", "text"],
    ["hero-muted", "hero-bg", "text"],
    ["text", "surface-tint", "text"],
    ["text-muted", "surface-tint", "text"],
    ["nav-current-mark", "nav-current-bg", "interface"],
    ["nav-text", "nav-bg", "text"],
    ["nav-text-muted", "nav-bg", "text"],
    ["nav-heading", "nav-bg", "text"],
    ["nav-current-text", "nav-current-bg", "text"],
    ["focus-on-hero", "hero-bg", "interface"],
    ["focus", "nav-current-bg", "interface"],
    ["focus", "surface-tint", "interface"],
    ["accent-text", "surface-tint", "text"],
    ["mark-bars-on-hero", "hero-bg", "interface"],
    ["mark-bars", "nav-bg", "interface"],
  ];
  for (const [fg, bg, kind] of attendues) assert.equal(paire(fg, bg)?.kind, kind, `${fg} sur ${bg}`);
  assert.deepEqual(controlerContrastes(REEL), []);
  assert.ok(mesures(REEL).every((m) => m.ratio !== undefined));
});

test("the main action is on-accent on accent-bg, and ink on accent-bg is no longer a pair", () => {
  assert.equal(paire("on-accent", "accent-bg")?.kind, "text");
  assert.equal(paire("text", "accent-bg"), undefined);
  // I1 of 2026-12-13: the logo blue on the band is refused (1.5:1), the focus ring of the band is its own role.
  assert.equal(paire("mark-bars", "hero-bg"), undefined);
  assert.equal(paire("focus", "hero-bg"), undefined);
  assert.equal(REEL.pairs.some((p) => p.foreground === "text" && p.background === "accent-bg"), false);
});

test("blue is never a text pair and sage is never a text pair", () => {
  for (const p of REEL.pairs.filter((q) => q.kind === "text")) {
    const avant = valeurJeton(REEL, p.foreground);
    assert.notEqual(avant, valeurJeton(REEL, "blue"), `texte bleu : ${p.foreground} sur ${p.background}`);
    assert.notEqual(avant, valeurJeton(REEL, "sage"), `sauge en texte : ${p.foreground} sur ${p.background}`);
  }
  const faux: Jetons = { ...REEL, pairs: [...REEL.pairs, { foreground: "sage", background: "bg", kind: "text", usage: "fake" }] };
  assert.deepEqual(controlerContrastes(faux), ["contraste insuffisant : sage sur bg (2.84 < 4.5)"]);
});

test("no style rule of the front uses an undeclared pair once the identity tokens are in", () => {
  assert.deepEqual(controlerPairesCss(REEL, sources(FRONT, "src", [".css"])), []);
});
