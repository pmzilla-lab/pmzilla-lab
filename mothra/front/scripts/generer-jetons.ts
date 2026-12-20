// Design tokens as data (design D32, I15): `DESIGN.md` is the single source; this script parses it and writes `tokens.json` and the CSS
// variables of the light theme (`tokens.css`), both marked "généré, ne pas modifier".
// Run by the npm script `generate-tokens` of the front package. No package, no network. The freshness tests of the front
// parse DESIGN.md in memory (`analyserDesign`), regenerate with `genererJson` and `genererCss`, and compare with the tracked files.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export type Nature = "text" | "large-text" | "interface";

export interface Paire {
  foreground: string;
  background: string;
  kind: Nature;
  usage: string;
}

export interface Etat {
  label: string; // catalogue key
  icon: string;
  outline?: string; // border pattern (solid, dashed, dotted, double, hatched, none): with the icon, the look of the state
}

export interface Jetons {
  raw: Record<string, string>;
  derived: Record<string, string>;
  light: Record<string, string>; // semantic colour tokens: a hexadecimal value or the name of another token
  scale: Record<string, string>; // spacing, size, font, radius; a value written `{token}` becomes a reference to that light token
  pairs: Paire[];
  states: Record<string, Etat>;
}

export const MARQUE_GENERE = "généré depuis DESIGN.md par npm run generate-tokens, ne pas modifier";

export const EN_TETE = `/* ${MARQUE_GENERE}. Design tokens (design D32): the only CSS file that holds a colour, size or spacing literal. */`;

export const HEXADECIMAL = /^#[0-9A-F]{6}$/;

export class ErreurValeurJeton extends Error {
  jeton: string;
  constructor(jeton: string) {
    super(`valeur de jeton invalide : ${jeton}`);
    this.jeton = jeton;
  }
}

function brut(source: Jetons, nom: string): string | undefined {
  for (const section of [source.light, source.derived, source.raw]) if (Object.hasOwn(section, nom)) return section[nom];
  return undefined;
}

// The value of a token (raw, derived or semantic), followed through the names it references; undefined when unknown.
// A colour literal that is not #RRGGBB in capitals throws an ErreurValeurJeton naming the token that holds it.
export function valeurJeton(source: Jetons, nom: string, profondeur = 0): string | undefined {
  if (profondeur > 10) return undefined;
  const v = brut(source, nom);
  if (v === undefined) return undefined;
  if (v.startsWith("#")) {
    if (!HEXADECIMAL.test(v)) throw new ErreurValeurJeton(nom);
    return v;
  }
  return valeurJeton(source, v, profondeur + 1);
}

export function genererCss(source: Jetons): string {
  for (const section of [source.raw, source.derived, source.light]) {
    for (const [nom, v] of Object.entries(section)) if (v.startsWith("#") && !HEXADECIMAL.test(v)) throw new ErreurValeurJeton(nom);
  }
  const lignes = [EN_TETE, ":root {"];
  for (const nom of Object.keys(source.light)) {
    const valeur = valeurJeton(source, nom);
    if (valeur === undefined) throw new Error(`jeton sans valeur : ${nom}`);
    lignes.push(`  --color-${nom}: ${valeur};`);
  }
  lignes.push("");
  for (const [nom, valeur] of Object.entries(source.scale)) {
    const reference = /^\{([^{}]+)\}$/.exec(valeur);
    if (reference && !Object.hasOwn(source.light, reference[1])) throw new Error(`jeton inconnu dans l'échelle : ${reference[1]} (${nom})`);
    lignes.push(`  --${nom}: ${reference ? `var(--color-${reference[1]})` : valeur};`);
  }
  lignes.push("}", "");
  return lignes.join("\n");
}

// ---- DESIGN.md (I15) ----------------------------------------------------------------------------------------------------------------
// Sections, in this order: Raw, Derived, Light, Scale (Name | Value | Rule), Pairs (Foreground | Background | Kind | Usage),
// States (State | Label | Icon | Outline), Components (prose, one `### <component>` subsection per rule holder). A value cell is written
// between backticks, which are stripped. Every error is an ErreurDesignMd whose message is the one of I11.

export class ErreurDesignMd extends Error {}

export const SECTIONS_DESIGN = ["Raw", "Derived", "Light", "Scale", "Pairs", "States", "Components"] as const;
const SECTIONS_JETONS = ["Raw", "Derived", "Light", "Scale"] as const;
const CLE_SECTION: Record<string, "raw" | "derived" | "light" | "scale"> = { Raw: "raw", Derived: "derived", Light: "light", Scale: "scale" };
const NATURES: readonly string[] = ["text", "large-text", "interface"];
const BARRE_ECHAPPEE = "\x00";

interface Section {
  debut: number; // 1-based line of the heading
  lignes: { numero: number; texte: string }[];
}

function decouperSections(markdown: string): Map<string, Section> {
  const sections = new Map<string, Section>();
  let courante: Section | undefined;
  markdown.split(/\r?\n/).forEach((texte, i) => {
    const titre = /^##\s+(.+?)\s*$/.exec(texte);
    if (titre) {
      courante = { debut: i + 1, lignes: [] };
      if (sections.has(titre[1])) throw new ErreurDesignMd(`DESIGN.md:${i + 1} : section en double ${titre[1]}`);
      sections.set(titre[1], courante);
      return;
    }
    courante?.lignes.push({ numero: i + 1, texte });
  });
  return sections;
}

function cellules(texte: string): string[] {
  const interne = texte.trim().replace(/^\|/, "").replace(/\|$/, "");
  return interne
    .replaceAll("\\|", BARRE_ECHAPPEE)
    .split("|")
    .map((c) => c.replaceAll(BARRE_ECHAPPEE, "|").trim());
}

function sansApostrophes(c: string): string {
  const m = /^`([^`]*)`$/.exec(c);
  return m ? m[1].trim() : c;
}

// The data rows of the table of a section; the header row and the separator row are skipped.
function lignesTable(section: Section, colonnes: number): { numero: number; cellules: string[] }[] {
  const rangees = section.lignes.filter((l) => l.texte.trim().startsWith("|"));
  const donnees: { numero: number; cellules: string[] }[] = [];
  rangees.forEach((l, i) => {
    const c = cellules(l.texte);
    const invalide = new ErreurDesignMd(`DESIGN.md:${l.numero} : ligne de tableau invalide`);
    if (c.length !== colonnes) throw invalide;
    if (i === 0) return;
    if (i === 1) {
      if (!c.every((x) => /^:?-{3,}:?$/.test(x))) throw invalide;
      return;
    }
    if (c[0] === "") throw invalide;
    donnees.push({ numero: l.numero, cellules: c });
  });
  return donnees;
}

export function analyserDesign(markdown: string): Jetons {
  const sections = decouperSections(markdown);
  for (const nom of SECTIONS_DESIGN) if (!sections.has(nom)) throw new ErreurDesignMd(`section manquante dans DESIGN.md : ${nom}`);
  const source: Jetons = { raw: {}, derived: {}, light: {}, scale: {}, pairs: [], states: {} };
  const vus = new Set<string>();
  for (const nom of SECTIONS_JETONS) {
    for (const rangee of lignesTable(sections.get(nom) as Section, 3)) {
      const jeton = sansApostrophes(rangee.cellules[0]);
      if (vus.has(jeton)) throw new ErreurDesignMd(`DESIGN.md:${rangee.numero} : jeton en double ${jeton}`);
      vus.add(jeton);
      if (rangee.cellules[2] === "") throw new ErreurDesignMd(`DESIGN.md:${rangee.numero} : règle manquante pour ${jeton}`);
      const valeur = sansApostrophes(rangee.cellules[1]);
      if (valeur === "") throw new ErreurDesignMd(`DESIGN.md:${rangee.numero} : ligne de tableau invalide`);
      source[CLE_SECTION[nom]][jeton] = valeur;
    }
  }
  for (const rangee of lignesTable(sections.get("Pairs") as Section, 4)) {
    const [foreground, background, kind] = rangee.cellules.slice(0, 3).map(sansApostrophes);
    if (!NATURES.includes(kind) || foreground === "" || background === "") throw new ErreurDesignMd(`DESIGN.md:${rangee.numero} : ligne de tableau invalide`);
    source.pairs.push({ foreground, background, kind: kind as Nature, usage: rangee.cellules[3] });
  }
  for (const rangee of lignesTable(sections.get("States") as Section, 4)) {
    const [etat, label, icon, outline] = rangee.cellules.map(sansApostrophes);
    if (label === "" || icon === "" || Object.hasOwn(source.states, etat)) throw new ErreurDesignMd(`DESIGN.md:${rangee.numero} : ligne de tableau invalide`);
    source.states[etat] = outline === "" ? { label, icon } : { label, icon, outline };
  }
  return source;
}

// The prose of each `### <component>` subsection of the Components section, by component name.
export function lireComposants(markdown: string): Record<string, string> {
  const section = decouperSections(markdown).get("Components");
  const composants: Record<string, string> = {};
  let courant: string | undefined;
  for (const l of section?.lignes ?? []) {
    const titre = /^###\s+(.+?)\s*$/.exec(l.texte);
    if (titre) {
      courant = sansApostrophes(titre[1]);
      composants[courant] = "";
    } else if (courant !== undefined) composants[courant] += `${l.texte}\n`;
  }
  for (const nom of Object.keys(composants)) composants[nom] = composants[nom].trim();
  return composants;
}

function inline(o: Record<string, string | undefined>): string {
  const champs = Object.entries(o)
    .filter(([, v]) => v !== undefined)
    .map(([k, v]) => `${JSON.stringify(k)}: ${JSON.stringify(v)}`);
  return `{ ${champs.join(", ")} }`;
}

function objetJson(section: Record<string, string>): string {
  const lignes = Object.entries(section).map(([k, v]) => `    ${JSON.stringify(k)}: ${JSON.stringify(v)}`);
  return `{\n${lignes.join(",\n")}\n  }`;
}

// The text of tokens.json: two-space indentation, final newline, the mark in the first key "$comment", pairs and states one per line.
export function genererJson(source: Jetons): string {
  const paires = source.pairs.map((p) => `    ${inline({ foreground: p.foreground, background: p.background, kind: p.kind, usage: p.usage })}`);
  const etats = Object.entries(source.states).map(([k, e]) => `    ${JSON.stringify(k)}: ${inline({ ...e })}`);
  return [
    "{",
    `  "$comment": ${JSON.stringify(MARQUE_GENERE)},`,
    `  "raw": ${objetJson(source.raw)},`,
    `  "derived": ${objetJson(source.derived)},`,
    `  "light": ${objetJson(source.light)},`,
    `  "scale": ${objetJson(source.scale)},`,
    `  "pairs": [\n${paires.join(",\n")}\n  ],`,
    `  "states": {\n${etats.join(",\n")}\n  }`,
    "}",
    "",
  ].join("\n");
}

if (import.meta.main) {
  // Options: --design <file> (default DESIGN.md of the front package) and --sortie <folder> (default src/styles/).
  const args = process.argv.slice(2);
  // A flag without a value is a usage error: nothing is written.
  const option = (nom: string): string | undefined => {
    if (!args.includes(nom)) return undefined;
    const valeur = args[args.indexOf(nom) + 1];
    if (valeur === undefined || valeur.startsWith("--")) throw new Error(`usage : ${nom} demande une valeur`);
    return valeur;
  };
  try {
    const design = option("--design") ?? fileURLToPath(new URL("../DESIGN.md", import.meta.url));
    const dossier = option("--sortie") ?? fileURLToPath(new URL("../src/styles/", import.meta.url));
    // Both texts are built before any write: an error of DESIGN.md writes neither file.
    const source = analyserDesign(readFileSync(design, "utf8"));
    const css = genererCss(source);
    const json = genererJson(source);
    writeFileSync(join(dossier, "tokens.json"), json);
    writeFileSync(join(dossier, "tokens.css"), css);
  } catch (e) {
    console.error(e instanceof ErreurDesignMd || e instanceof ErreurValeurJeton ? e.message : e);
    process.exitCode = 1;
  }
}
