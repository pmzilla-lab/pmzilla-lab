// Task 4.5 (mothra-pmzilla-identity I15, the author's decision of 2026-12-13 08:50): DESIGN.md is the single source of the tokens and of the
// component rules; tokens.json and tokens.css are generated from it and a hand edit of either fails here. Red until the generator reads DESIGN.md.
//
// CALL CONVENTION (to keep in step with the generator, scripts/generer-jetons.ts): it exports, besides `genererCss(source)` (kept),
//   analyserDesign(markdown: string): Jetons   parses DESIGN.md in memory; throws an Error whose message is one of the messages of I15, no file written;
//   genererJson(source: Jetons): string         the text of tokens.json (two-space indentation, final newline, first key "$comment").
// The command line: `node scripts/generer-jetons.ts [--design <fichier>] [--sortie <dossier>]` (defaults: DESIGN.md, src/styles/); the tests use both options.
// The command `npm run generate-tokens` writes both files from src/../DESIGN.md (mothra/front/DESIGN.md) and exits 1 on an error, neither file written.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { analyserDesign, genererCss, genererJson } from "../scripts/generer-jetons.ts";
import type { Jetons } from "../scripts/generer-jetons.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const lire = (chemin: string): string => readFileSync(`${FRONT}${chemin}`, "utf8");
const DESIGN = lire("DESIGN.md");
const MARQUE_JSON = "généré depuis DESIGN.md par npm run generate-tokens, ne pas modifier";
const ENTETE_CSS = "/* généré depuis DESIGN.md par npm run generate-tokens, ne pas modifier. Design tokens (design D32): the only CSS file that holds a colour, size or spacing literal. */";
const COMPOSANTS = ["BandeauMarque", "Silhouette", "Mascotte", "MotifBarres", "Logo"];

// The freshness checks the tests share: the message is the one of the design, the file is compared byte for byte with the generation.
function controlerJson(design: string, jsonActuel: string): string[] {
  return genererJson(analyserDesign(design)) === jsonActuel ? [] : ["jetons JSON périmés : tokens.json (régénérer)"];
}
function controlerCss(design: string, cssActuel: string, fichier: string): string[] {
  return genererCss(analyserDesign(design)) === cssActuel ? [] : [`jetons CSS périmés : ${fichier} (régénérer)`];
}

// A minimal DESIGN.md the error cases start from; every section of I15 is there.
const MINIMAL = [
  "# Design", "", "## Raw", "| Name | Value | Rule |", "|---|---|---|", "| white | `#FFFFFF` | page background |", "",
  "## Derived", "| Name | Value | Rule |", "|---|---|---|", "| pale | `#D6E4F7` | decoration only |", "",
  "## Light", "| Name | Value | Rule |", "|---|---|---|", "| bg | `white` | page |", "",
  "## Scale", "| Name | Value | Rule |", "|---|---|---|", "| space-1 | `0.25rem` | gaps |", "",
  "## Pairs", "| Foreground | Background | Kind | Usage |", "|---|---|---|---|", "",
  "## States", "| State | Label | Icon | Outline |", "|---|---|---|---|", "",
  "## Components", "",
].join("\n");

test("the tracked tokens.json is the generation of DESIGN.md, byte for byte", () => {
  assert.deepEqual(controlerJson(DESIGN, lire("src/styles/tokens.json")), []);
});

test("the tracked tokens.css is the generation of DESIGN.md, byte for byte", () => {
  assert.deepEqual(controlerCss(DESIGN, lire("src/styles/tokens.css"), "src/styles/tokens.css"), []);
});

test("a hand edit of tokens.json (a value, a pair, a state) is refused with the freshness message", () => {
  const json = lire("src/styles/tokens.json");
  const modifie = json.replace('"#1F5FB8"', '"#1F5FB9"');
  assert.notEqual(modifie, json, "la valeur de blue-strong doit être dans tokens.json");
  assert.deepEqual(controlerJson(DESIGN, modifie), ["jetons JSON périmés : tokens.json (régénérer)"]);
  const source = JSON.parse(json) as Jetons;
  // The tracked text itself, one pair line removed: only the removed pair makes it stale (the same text with no removal is fresh).
  assert.ok(source.pairs.length > 0);
  assert.deepEqual(controlerJson(DESIGN, json), []);
  const lignes = json.split("\n");
  const rang = lignes.findIndex((l) => /"pairs"/.test(l));
  assert.ok(rang >= 0, "la liste des paires doit être dans tokens.json");
  const sansPaire = [...lignes.slice(0, rang + 2), ...lignes.slice(rang + 3)].join("\n");
  assert.notEqual(sansPaire, json);
  assert.deepEqual(controlerJson(DESIGN, sansPaire), ["jetons JSON périmés : tokens.json (régénérer)"]);
});

test("a hand edit of tokens.css is refused with the freshness message naming the file", () => {
  const css = lire("src/styles/tokens.css");
  const modifie = css.replace("--color-hero-bg:", "--color-hero-bg-x:");
  assert.notEqual(modifie, css);
  assert.deepEqual(controlerCss(DESIGN, modifie, "src/styles/tokens.css"), ["jetons CSS périmés : src/styles/tokens.css (régénérer)"]);
});

test("a change of DESIGN.md that is not generated leaves both tracked files stale", () => {
  const change = DESIGN.replace("`#1F5FB8`", "`#1F5FB9`");
  assert.notEqual(change, DESIGN, "DESIGN.md doit porter #1F5FB8 entre accents graves");
  assert.deepEqual(controlerJson(change, lire("src/styles/tokens.json")), ["jetons JSON périmés : tokens.json (régénérer)"]);
  assert.deepEqual(controlerCss(change, lire("src/styles/tokens.css"), "tokens.css"), ["jetons CSS périmés : tokens.css (régénérer)"]);
});

test("the generated files carry the mark \"généré, ne pas modifier\": the \"$comment\" key first in the JSON, the first line of the CSS", () => {
  const json = lire("src/styles/tokens.json");
  const objet = JSON.parse(json) as Record<string, unknown>;
  assert.equal(Object.keys(objet)[0], "$comment");
  assert.equal(objet["$comment"], MARQUE_JSON);
  assert.ok(json.endsWith("}\n") && json.startsWith('{\n  "$comment"'), "deux espaces, saut de ligne final");
  assert.equal(lire("src/styles/tokens.css").split("\n")[0], ENTETE_CSS);
  // The mark is produced by the generator, not typed: the in-memory generation carries it too.
  assert.equal(genererCss(analyserDesign(DESIGN)).split("\n")[0], ENTETE_CSS);
  assert.equal(Object.keys(JSON.parse(genererJson(analyserDesign(DESIGN))) as object)[0], "$comment");
});

test("the keys of tokens.json after the mark are the ones every reader already uses", () => {
  const cles = Object.keys(JSON.parse(lire("src/styles/tokens.json")) as object);
  assert.deepEqual(cles, ["$comment", "raw", "derived", "light", "scale", "pairs", "states"]);
});

test("the minimal DESIGN.md parses; its generation is stable", () => {
  const source = analyserDesign(MINIMAL);
  assert.equal(source.raw.white, "#FFFFFF");
  assert.equal(source.light.bg, "white");
  assert.equal(genererJson(source), genererJson(analyserDesign(MINIMAL)));
});

test("DESIGN.md errors stop the parse with the messages of the design: missing section, bad row, duplicate token, missing rule", () => {
  assert.throws(() => analyserDesign(MINIMAL.replace("## Pairs", "## Autre")), /section manquante dans DESIGN\.md : Pairs/);
  const ligne = (texte: string): number => MINIMAL.split("\n").findIndex((l) => l.startsWith(texte)) + 1;
  assert.throws(() => analyserDesign(MINIMAL.replace("| white | `#FFFFFF` | page background |", "| white | `#FFFFFF` |")), new RegExp(`DESIGN\\.md:${ligne("| white")} : ligne de tableau invalide`));
  assert.throws(() => analyserDesign(MINIMAL.replace("| bg | `white` | page |", "| white | `#000000` | page |")), /DESIGN\.md:\d+ : jeton en double white/);
  assert.throws(() => analyserDesign(MINIMAL.replace("| pale | `#D6E4F7` | decoration only |", "| pale | `#D6E4F7` |  |")), /DESIGN\.md:\d+ : règle manquante pour pale/);
});

test("component rules: one non-empty subsection for each component of the identity", () => {
  const sousSections = DESIGN.split(/^## /m).find((s) => s.startsWith("Components")) ?? "";
  for (const composant of COMPOSANTS) {
    const m = new RegExp(`^### ${composant}\\s*\\n([\\s\\S]*?)(?=^### |(?![\\s\\S]))`, "m").exec(sousSections);
    assert.ok(m !== null && m[1].trim() !== "", `règle de composant manquante dans DESIGN.md : ${composant}`);
  }
});

test("component rules: the Mascotte subsection says aria-hidden, the Logo subsection says NavigationLaterale", () => {
  const rubrique = (nom: string): string => new RegExp(`^### ${nom}\\s*\\n([\\s\\S]*?)(?=^### |^## |(?![\\s\\S]))`, "m").exec(DESIGN)?.[1] ?? "";
  assert.ok(rubrique("Mascotte").includes("aria-hidden"), "règle de composant manquante dans DESIGN.md : Mascotte");
  assert.ok(rubrique("Logo").includes("NavigationLaterale"), "règle de composant manquante dans DESIGN.md : Logo");
});

test("every row of the four token tables has a rule (the Rule cell is never empty in the tracked DESIGN.md)", () => {
  assert.doesNotThrow(() => analyserDesign(DESIGN));
});

const FICHE = [
  "# Design", "", "## Raw", "| Name | Value | Rule |", "|---|---|---|", "| white | `#FFFFFF` | page background |", "| ink | `#16231C` | text |", "",
  "## Derived", "| Name | Value | Rule |", "|---|---|---|", "| pale | `#D6E4F7` | decoration only |", "",
  "## Light", "| Name | Value | Rule |", "|---|---|---|", "| bg | `white` | page |", "| text | `ink` | running text |", "",
  "## Scale", "| Name | Value | Rule |", "|---|---|---|", "| space-1 | `0.25rem` | gaps |", "| accent | `{text}` | reference to a light token |", "",
  "## Pairs", "| Foreground | Background | Kind | Usage |", "|---|---|---|---|", "| text | bg | text | running text on the page |", "",
  "## States", "| State | Label | Icon | Outline |", "|---|---|---|---|", "| ok | state.ok | check | solid |", "| wait | state.wait | clock |  |", "",
  "## Components", "", "### Logo", "Side column only (NavigationLaterale).", "",
].join("\n");

test("parsing on a fake file: the seven sections, backticks stripped, pairs with their usage, an empty Outline cell leaves the field out", () => {
  const source = analyserDesign(FICHE);
  assert.deepEqual(source.raw, { white: "#FFFFFF", ink: "#16231C" });
  assert.deepEqual(source.derived, { pale: "#D6E4F7" });
  assert.deepEqual(source.light, { bg: "white", text: "ink" });
  assert.deepEqual(source.scale, { "space-1": "0.25rem", accent: "{text}" });
  assert.deepEqual(source.pairs, [{ foreground: "text", background: "bg", kind: "text", usage: "running text on the page" }]);
  assert.deepEqual(source.states, { ok: { label: "state.ok", icon: "check", outline: "solid" }, wait: { label: "state.wait", icon: "clock" } });
  assert.ok(!Object.hasOwn(source.states.wait, "outline"));
});

test("the generator writes both files from a fake DESIGN.md, marked, and writes nothing and exits 1 on an error of the file", () => {
  const crees: string[] = [];
  const nouveau = (): string => {
    const d = mkdtempSync(join(tmpdir(), "design-md-"));
    crees.push(d);
    return d;
  };
  try {
  const dossier = nouveau();
  const lancer = (design: string) => {
    writeFileSync(join(dossier, "DESIGN.md"), design);
    return spawnSync(process.execPath, [`${FRONT}scripts/generer-jetons.ts`, "--design", join(dossier, "DESIGN.md"), "--sortie", dossier], { encoding: "utf8" });
  };
  const bon = lancer(FICHE);
  assert.equal(bon.status, 0, bon.stderr);
  assert.equal(readFileSync(join(dossier, "tokens.json"), "utf8"), genererJson(analyserDesign(FICHE)));
  assert.equal(readFileSync(join(dossier, "tokens.css"), "utf8").split("\n")[0], ENTETE_CSS);
  const erreurs: Array<[string, RegExp]> = [
    [FICHE.replace("| white | `#FFFFFF` | page background |", "| white | `#FFFFFF` |"), /DESIGN\.md:\d+ : ligne de tableau invalide/],
    [FICHE.replace("| bg | `white` | page |", "| white | `#000000` | page |"), /DESIGN\.md:\d+ : jeton en double white/],
    [FICHE.replace("| pale | `#D6E4F7` | decoration only |", "| pale | `#D6E4F7` |  |"), /DESIGN\.md:\d+ : règle manquante pour pale/],
    [FICHE.replace("## States", "## Autre"), /section manquante dans DESIGN\.md : States/],
    // F4: a repeated section is refused with the line of the second title.
    [FICHE.replace("## States", "## Raw\n\n## States"), /DESIGN\.md:\d+ : section en double Raw/],
  ];
  for (const [design, message] of erreurs) {
    const vide = nouveau();
    writeFileSync(join(vide, "DESIGN.md"), design);
    const r = spawnSync(process.execPath, [`${FRONT}scripts/generer-jetons.ts`, "--design", join(vide, "DESIGN.md"), "--sortie", vide], { encoding: "utf8" });
    assert.equal(r.status, 1, message.source);
    assert.match(r.stderr, message);
    assert.ok(!existsSync(join(vide, "tokens.json")) && !existsSync(join(vide, "tokens.css")), "aucun fichier écrit");
  }
  // F5: a flag without a value (last argument, or followed by another flag) is a usage error: exit 1, nothing written.
  for (const args of [["--design", join(dossier, "DESIGN.md"), "--sortie"], ["--design", "--sortie", dossier], ["--sortie"]]) {
    const sans = nouveau();
    writeFileSync(join(sans, "DESIGN.md"), FICHE);
    const cible = args.map((a) => (a === dossier ? sans : a === join(dossier, "DESIGN.md") ? join(sans, "DESIGN.md") : a));
    const r = spawnSync(process.execPath, [`${FRONT}scripts/generer-jetons.ts`, ...cible], { encoding: "utf8", cwd: sans });
    assert.equal(r.status, 1, args.join(" "));
    assert.match(r.stderr, /usage : --(design|sortie) demande une valeur/);
    assert.ok(!existsSync(join(sans, "tokens.json")) && !existsSync(join(sans, "tokens.css")), "aucun fichier écrit");
  }
  } finally {
    for (const d of crees) rmSync(d, { recursive: true, force: true });
  }
});
