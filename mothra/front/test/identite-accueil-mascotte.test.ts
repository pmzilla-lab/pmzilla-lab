// Task 4.4 and 5.5 (mothra-pmzilla-identity I1, I5, I14, specs "Blue band", "Mascot on the home", "No text in the Mascot"): the blue band
// (hero-bg is blue-strong #1F5FB8, title white, secondary text pale blue, focus white inside the band), contrast of the band over WCAG 2.2 AA,
// and the Mascot on the home in place of the large silhouette. Static render, no browser. Masking: the Mascot and the band show no data
// (decoration and catalogue texts only), so there is no masked-cell case under 5 to add.
//
// CONVENTION with the component (Amelia): `src/composants/Mascotte.ts` exports `Mascotte`; its svg has class "mascotte" plus the size class
// "mascotte-grande"; its parts carry the classes "mascotte-corps" (body), "mascotte-barres" (bars), "mascotte-point" (dot), coloured in styles.css by
// the role tokens hero-text, mark-bars-on-hero and hero-bg. No colour and no unit in the markup.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { valeurJeton } from "../scripts/generer-jetons.ts";
import type { Jetons } from "../scripts/generer-jetons.ts";
import { Application } from "../src/Application.ts";
import { Mascotte } from "../src/composants/Mascotte.ts";
import { OEIL } from "../src/composants/silhouetteGeometrie.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { SOURCE_SIMULEE } from "../src/simule/leadCycle.ts";
import { ratio } from "./jetons.ts";
import { rendre } from "./rendu.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const REEL = JSON.parse(readFileSync(`${FRONT}src/styles/tokens.json`, "utf8")) as Jetons;
const STYLES = readFileSync(`${FRONT}src/styles/styles.css`, "utf8");
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const accueil = () => rendre(h(QueryClientProvider, { client: client() }, h(Application, { ecranInitial: "squelette" })), "en");
const tableau = () => rendre(h(QueryClientProvider, { client: client() }, h(Application, { tableau: SOURCE_SIMULEE, ecranInitial: "tableau" })), "en");
const nombre = (html: string, motif: RegExp) => (html.match(motif) ?? []).length;
const paire = (fg: string, bg: string) => REEL.pairs.filter((p) => p.foreground === fg && p.background === bg);
const valeur = (nom: string): string => valeurJeton(REEL, nom) ?? "";

// The band: from its opening tag to the end of its mark (the first closing svg after it).
function bandeau(html: string): string {
  const debut = html.search(/<div class="bandeau-marque /);
  assert.ok(debut >= 0, "bandeau absent");
  return html.slice(debut, html.indexOf("</svg>", debut) + 6);
}

test("Blue band: hero-bg is blue-strong (#1F5FB8), hero-text white, hero-muted the pale blue #D6E4F7", () => {
  assert.equal(REEL.light["hero-bg"], "blue-strong");
  assert.equal(valeur("hero-bg"), "#1F5FB8");
  assert.equal(REEL.light["hero-text"], "white");
  assert.equal(valeur("hero-text"), "#FFFFFF");
  assert.equal(valeur("hero-muted"), "#D6E4F7");
});

test("Blue band: the title and the secondary text reach 4.5:1 on the band (WCAG 2.2 AA, 1.4.3), and both pairs are declared as text", () => {
  assert.ok(ratio(valeur("hero-text"), valeur("hero-bg")) >= 4.5, "titre blanc sur le bandeau");
  assert.ok(ratio(valeur("hero-muted"), valeur("hero-bg")) >= 4.5, "texte secondaire sur le bandeau");
  assert.deepEqual(paire("hero-text", "hero-bg").map((p) => p.kind), ["text"]);
  assert.deepEqual(paire("hero-muted", "hero-bg").map((p) => p.kind), ["text"]);
});

test("Blue band: the focus ring inside the band is white, an interface pair over 3:1 (WCAG 2.2 AA, 1.4.11 and 2.4.7)", () => {
  assert.equal(valeur("focus-on-hero"), "#FFFFFF");
  assert.deepEqual(paire("focus-on-hero", "hero-bg").map((p) => p.kind), ["interface"]);
  assert.ok(ratio(valeur("focus-on-hero"), valeur("hero-bg")) >= 3);
  assert.deepEqual(paire("focus", "hero-bg"), [], "l'ancien anneau de focus sur le bandeau est remplacé");
});

test("Blue band: the bars of the mark read mark-bars-on-hero (over 3:1 on the band); the logo blue mark-bars on the band is refused", () => {
  assert.ok(ratio(valeur("mark-bars-on-hero"), valeur("hero-bg")) >= 3);
  assert.deepEqual(paire("mark-bars-on-hero", "hero-bg").map((p) => p.kind), ["interface"]);
  assert.deepEqual(paire("mark-bars", "hero-bg"), []);
  assert.ok(ratio(valeur("mark-bars"), valeur("hero-bg")) < 3, "le bleu du logo échoue sur le bandeau : c'est la raison du retrait");
});

test("Blue band: a rule of the stylesheet draws the focus ring of the band with focus-on-hero, and the band itself holds no focusable element", () => {
  assert.match(STYLES, /\.bandeau-marque[^{]*:focus-visible[^{]*\{[^}]*var\(--color-focus-on-hero\)/);
  assert.doesNotMatch(bandeau(accueil()), /<(a|button|input|select|textarea)\b|tabindex=/);
});

test("Mascot on the home: the band holds one Mascot, aria-hidden, and neither the large nor the small silhouette", () => {
  const html = accueil();
  const bande = bandeau(html);
  assert.equal(nombre(bande, /<svg\b[^>]*class="[^"]*\bmascotte(?![-\w])/g), 1);
  assert.match(bande, /<svg\b[^>]*aria-hidden="true"[^>]*class="[^"]*\bmascotte\b|<svg\b[^>]*class="[^"]*\bmascotte\b[^>]*aria-hidden="true"/);
  assert.equal(nombre(html, /class="silhouette silhouette-grande/g), 0, "la grande silhouette est remplacée par la mascotte");
  assert.equal(nombre(html, /class="silhouette silhouette-petite[^"]*silhouette-bandeau/g), 0, "pas de petite silhouette dans le bandeau de l'accueil");
  assert.equal(nombre(html, /class="[^"]*\bmascotte(?![-\w])/g), 1, "une seule mascotte sur l'écran");
});

test("Mascot on the home only: the band of the dashboard holds no Mascot and keeps its small silhouette", () => {
  const html = tableau();
  assert.equal(nombre(html, /\bmascotte\b/g), 0);
  assert.equal(nombre(html, /class="silhouette silhouette-petite/g), 1);
});

test("No text in the Mascot: no text node, no title, no aria-label, no focusable element, no colour, no unit", () => {
  const svg = rendre(h(Mascotte), "en");
  assert.match(svg, /^<svg\b/);
  assert.match(svg, /aria-hidden="true"/);
  assert.doesNotMatch(svg, /<(title|desc|text|tspan|a|button|foreignObject|style|script)\b/);
  assert.doesNotMatch(svg, /aria-label|aria-labelledby|role=|tabindex|focusable="true"/);
  assert.equal(svg.replace(/<[^>]*>/g, "").trim(), "", "aucun noeud texte");
  assert.doesNotMatch(svg, /#[0-9A-Fa-f]{3,8}\b|\b(fill|stroke)="(?!none|currentColor)/, "aucune couleur dans le dessin");
  assert.doesNotMatch(svg, /\d(px|rem|em|pt)\b/, "aucune unité dans le dessin");
});

test("The Mascot is coloured by the role tokens of the band: body hero-text, bars mark-bars-on-hero, dot hero-bg", () => {
  const svg = rendre(h(Mascotte), "en");
  for (const classe of ["mascotte-corps", "mascotte-barres", "mascotte-point"]) assert.match(svg, new RegExp(`class="[^"]*\\b${classe}\\b`), classe);
  const regle = (classe: string): string => new RegExp(`\\.mascotte[^{]*\\.${classe}[^{]*\\{([^}]*)\\}|\\.${classe}[^{]*\\{([^}]*)\\}`).exec(STYLES)?.slice(1).join("") ?? "";
  assert.match(regle("mascotte-corps"), /var\(--color-hero-text\)/);
  assert.match(regle("mascotte-barres"), /var\(--color-mark-bars-on-hero\)/);
  assert.match(regle("mascotte-point"), /var\(--color-hero-bg\)/);
});

test("The Mascot eye shape (path OEIL) reads the body colour, and only the circle reads the dot (R-20261213-55)", () => {
  const svg = rendre(h(Mascotte), "en");
  const chemins = [...svg.matchAll(/<path\b[^>]*>/g)].map((m) => m[0]);
  assert.equal(chemins.length, 2, "corps et oeil");
  for (const c of chemins) assert.match(c, /class="mascotte-corps"/, c);
  assert.ok(chemins.some((c) => c.includes(`d="${OEIL}"`)), "le chemin de l'oeil est dessiné");
  assert.equal(nombre(svg, /\bmascotte-point\b/g), 1, "une seule pièce en couleur du bandeau");
  assert.match(svg, /<circle\b[^>]*class="mascotte-point"/);
});

test("The Mascot is never named and the screen texts carry no new key for it", () => {
  const composant = readFileSync(`${FRONT}src/composants/Mascotte.ts`, "utf8");
  assert.match(composant, /\bthe Mascot\b/, "la documentation dit « the Mascot »");
  const cles = Object.keys(catalogues.en).filter((c) => /mascot/i.test(c));
  assert.deepEqual(cles, []);
  const trouves = sources(FRONT, "src", [".ts", ".tsx"]).filter((s) => s.nom !== "src/composants/Mascotte.ts" && /<Mascotte|h\(Mascotte/.test(s.contenu)).map((s) => s.nom);
  assert.deepEqual(trouves.sort(), ["src/composants/BandeauMarque.ts"], "la mascotte n'est posée que par le bandeau");
});
