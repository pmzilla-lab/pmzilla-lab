// Static check of the single masked read (change mothra-single-masked-read-guard, ADR 0006 guard 2, ADR 0008). It reads the sources of the
// server and of the contract as text, comments removed, and returns one finding per fault, with the message of design G6 (paths relative to
// `mothra/`, with `/`, and the line where it applies). No package, no database. Declared limits: a name built at run time, `eval`,
// `new Function`, an escape inside an identifier, a regular expression literal holding a quote, and the nested strings of a template.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";

const MOTHRA = "mothra";
const DOSSIERS = ["server/src", "contract/src"];
const BASE = "server/src/db/base.ts";
const STOCKAGE = "server/src/db/stockage.ts";
const SERVICE = "server/src/service.ts";
const DEMARRAGE = "server/src/demarrage.ts";
const ACCES = "server/src/db/acces.ts";

// The closed list of exceptions (G3), one entry per row of the design. Any new entry is a decision of the author (R-20261117-23, question 4):
// the test asserts that this list equals exactly its entries.
interface Exception {
  garanties: string[];
  fichier: string;
  permis: string;
  identifiant?: string;
}
export const LISTE_FERMEE: Exception[] = [
  { garanties: ["a"], fichier: BASE, permis: "the driver import, used by creerAccesPostgres and marqueurPostgres" },
  { garanties: ["a"], fichier: STOCKAGE, permis: "the driver import of the storage access" },
  { garanties: ["b"], fichier: SERVICE, permis: "the calls to lireVue inside lireVueMasquee" },
  { garanties: ["b"], fichier: ACCES, permis: "the declaration of lireVue in AccesVues" },
  { garanties: ["b"], fichier: BASE, permis: "the implementation of lireVue in creerAccesPostgres" },
  { garanties: ["c", "d"], fichier: DEMARRAGE, permis: "the import of db/base.ts, and of both access modules" },
  { garanties: ["catalogue"], fichier: BASE, permis: "REQUETE_MARQUEUR, queried by marqueurPostgres" },
  {
    garanties: ["marqueur"],
    fichier: BASE,
    permis: "the exact identifier named in REQUETE_MARQUEUR (R-20261117-24, question B)",
    identifiant: "flow.synthetic_dataset_marker",
  },
];

const fichiersDe = (garantie: string): Set<string> =>
  new Set(LISTE_FERMEE.filter((entree) => entree.garanties.includes(garantie)).map((entree) => entree.fichier));
const MODULES_PILOTE = fichiersDe("a"); // the two access modules: the only importers of the driver
const MODULES_LIRE_VUE = fichiersDe("b"); // the service calls it; the interface and its implementation name it
const MODULES_BASE_IMPORT = fichiersDe("c"); // the composition root: the only importer of the views access
const MODULES_DEUX_ACCES = fichiersDe("d"); // ... and the only module that holds both accesses
const MODULES_CATALOGUE = fichiersDe("catalogue"); // the only module that holds a catalogue lookup (the marker)

// The one qualified identifier the marker lookup may name: an exact identifier, not a pattern or a prefix (R-20261117-24, question B).
const IDENTIFIANT_MARQUEUR = LISTE_FERMEE.find((entree) => entree.garanties.includes("marqueur"))?.identifiant ?? "";
const IDENTIFIANT_MARQUEUR_EXACT = new RegExp(`(?<![\\w$.])${IDENTIFIANT_MARQUEUR.replace(/\./g, "\\.")}(?![\\w$.])`, "g");

const PILOTE = /^(?:pg|pg-[\w.-]+|postgres)(?:\/.*)?$/;
const CATALOGUE = /\b(?:to_reg\w+|pg_\w+|information_schema)\b/gi;
const MOTIFS_DE_VUE: Array<[string, RegExp]> = [
  ["v_", /\bv_/i],
  ["flow.", /\bflow\./i],
  ["quality.", /\bquality\./i],
];
const EXTENSION = /\.[cm]?[jt]s$/;

// Removes the comments, keeps the strings, and keeps the line breaks so that the lines stay those of the file.
function sansCommentaires(texte: string): string {
  let sortie = "";
  let i = 0;
  let guillemet = "";
  while (i < texte.length) {
    const c = texte[i];
    const suivant = texte[i + 1];
    if (guillemet === "") {
      if (c === "/" && suivant === "/") {
        while (i < texte.length && texte[i] !== "\n") {
          i++;
        }
        continue;
      }
      if (c === "/" && suivant === "*") {
        i += 2;
        while (i < texte.length && !(texte[i] === "*" && texte[i + 1] === "/")) {
          if (texte[i] === "\n") {
            sortie += "\n";
          }
          i++;
        }
        i += 2;
        sortie += " ";
        continue;
      }
      if (c === "'" || c === '"' || c === "`") {
        guillemet = c;
      }
      sortie += c;
      i++;
      continue;
    }
    if (c === "\\") {
      sortie += c + (suivant ?? "");
      i += 2;
      continue;
    }
    if (c === guillemet || (guillemet !== "`" && c === "\n")) {
      guillemet = "";
    }
    sortie += c;
    i++;
  }
  return sortie;
}

// The text with every escape inside a string literal replaced by its value (B1), so that the checks see what the loader sees. An escape whose
// value is a quote, a backslash, `$`, a line break or nothing stays as written: the text keeps its lines and its string boundaries, and
// lireMarqueur resolves these itself.
function decoderLitteraux(texte: string): string {
  let sortie = "";
  let i = 0;
  let guillemet = "";
  while (i < texte.length) {
    const c = texte[i] ?? "";
    if (guillemet === "") {
      if (c === "'" || c === '"' || c === "`") {
        guillemet = c;
      }
      sortie += c;
      i++;
      continue;
    }
    if (c === "\\") {
      const e = echappement(texte, i);
      if (e && e.valeur !== "" && !/["'`\\$\n\r]/.test(e.valeur)) {
        sortie += e.valeur;
        i = e.suite;
      } else {
        sortie += c + (texte[i + 1] ?? "");
        i += 2;
      }
      continue;
    }
    if (c === guillemet || (guillemet !== "`" && c === "\n")) {
      guillemet = "";
    }
    sortie += c;
    i++;
  }
  return sortie;
}

function fichiersSource(dossier: string): string[] {
  let noms: string[];
  try {
    noms = readdirSync(dossier).sort();
  } catch {
    return [];
  }
  const fichiers: string[] = [];
  for (const nom of noms) {
    const chemin = join(dossier, nom);
    if (statSync(chemin).isDirectory()) {
      fichiers.push(...fichiersSource(chemin));
    } else if (EXTENSION.test(nom)) {
      fichiers.push(chemin);
    }
  }
  return fichiers;
}

const ligneDe = (texte: string, indice: number): number => texte.slice(0, indice).split("\n").length;

interface Specifieur {
  valeur: string;
  ligne: number;
}

// The module specifiers of the import forms: `from "x"`, `import "x"`, `import("x")`, `require("x")`.
function specifieurs(texte: string): Specifieur[] {
  const trouves: Specifieur[] = [];
  const forme = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)(["'`])([^"'`\n]+)\1/g;
  for (const m of texte.matchAll(forme)) {
    trouves.push({ valeur: m[2] ?? "", ligne: ligneDe(texte, m.index ?? 0) });
  }
  return trouves;
}

function litteraux(texte: string): Specifieur[] {
  const trouves: Specifieur[] = [];
  for (const m of texte.matchAll(/(["'`])([^"'`\n]*)\1/g)) {
    trouves.push({ valeur: m[2] ?? "", ligne: ligneDe(texte, m.index ?? 0) });
  }
  return trouves;
}

// The file a specifier designates, without its extension, or null for a package. A query (`?x`) or a fragment (`#y`) is dropped and a
// percent-encoding is decoded, as the module loader does; `@mothra/server/...` and `@mothra/contract/...` reach the workspace packages.
function cible(racine: string, fichier: string, specifieur: string): string | null {
  let chemin = specifieur.replace(/[?#].*$/, "");
  try {
    chemin = decodeURIComponent(chemin);
  } catch {
    // an invalid encoding stays as written
  }
  let absolu: string;
  if (chemin.startsWith(".")) {
    absolu = resolve(dirname(join(racine, MOTHRA, fichier)), chemin);
  } else if (chemin.startsWith("@mothra/server/") || chemin.startsWith("@mothra/contract/")) {
    absolu = join(racine, MOTHRA, chemin.slice("@mothra/".length));
  } else {
    return null;
  }
  return absolu.replace(EXTENSION, "");
}

// The index of the closer matching the opener at `ouvert`, strings skipped, or -1.
function fermant(texte: string, ouvert: number, o: string, f: string): number {
  let profondeur = 0;
  for (let i = ouvert; i < texte.length; i++) {
    const c = texte[i] ?? "";
    if (c === '"' || c === "'" || c === "`") {
      i++;
      while (i < texte.length && texte[i] !== c) {
        i += texte[i] === "\\" ? 2 : 1;
      }
    } else if (c === o) {
      profondeur++;
    } else if (c === f) {
      profondeur--;
      if (profondeur === 0) {
        return i;
      }
    }
  }
  return -1;
}

// The body (from `{` to `}`) of the function `nom`, or null.
function corpsDe(texte: string, nom: string): string | null {
  const m = new RegExp(`\\bfunction\\s+${nom}\\b|\\b${nom}\\s*=`).exec(texte);
  if (!m) {
    return null;
  }
  const parenthese = texte.indexOf("(", m.index);
  const fin = parenthese < 0 ? -1 : fermant(texte, parenthese, "(", ")");
  const accolade = fin < 0 ? -1 : texte.indexOf("{", fin);
  const fermee = accolade < 0 ? -1 : fermant(texte, accolade, "{", "}");
  return fermee < 0 ? null : texte.slice(accolade, fermee + 1);
}

// The end of the instruction that starts at `depart`: just after the first `;` outside a string, or the end of the text.
function finInstruction(texte: string, depart: number): number {
  for (let i = depart; i < texte.length; i++) {
    const c = texte[i] ?? "";
    if (c === '"' || c === "'" || c === "`") {
      i++;
      while (i < texte.length && texte[i] !== c) {
        i += texte[i] === "\\" ? 2 : 1;
      }
    } else if (c === ";") {
      return i + 1;
    }
  }
  return texte.length;
}

// The value of the escape that starts at `texte[i]` (a backslash): its text and the index after it, or null when it is malformed.
function echappement(texte: string, i: number): { valeur: string; suite: number } | null {
  const n = texte[i + 1];
  if (n === undefined) {
    return null;
  }
  const simples: Record<string, string> = { n: "\n", t: "\t", r: "\r", b: "\b", f: "\f", v: "\v", "0": "\0" };
  if (n in simples) {
    return { valeur: simples[n] ?? "", suite: i + 2 };
  }
  if (n === "\n") {
    return { valeur: "", suite: i + 2 };
  }
  if (n === "x") {
    const hex = /^[0-9a-fA-F]{2}/.exec(texte.slice(i + 2, i + 4));
    return hex ? { valeur: String.fromCharCode(parseInt(hex[0], 16)), suite: i + 4 } : null;
  }
  if (n === "u") {
    const accolade = /^\{([0-9a-fA-F]+)\}/.exec(texte.slice(i + 2));
    if (accolade) {
      const point = parseInt(accolade[1] ?? "", 16);
      return point > 0x10ffff ? null : { valeur: String.fromCodePoint(point), suite: i + 2 + accolade[0].length };
    }
    const hex = /^[0-9a-fA-F]{4}/.exec(texte.slice(i + 2, i + 6));
    return hex ? { valeur: String.fromCharCode(parseInt(hex[0], 16)), suite: i + 6 } : null;
  }
  return { valeur: n, suite: i + 2 };
}

interface Marqueur {
  debut: number;
  fin: number;
  valeur: string | null; // the resolved text, or null when the declaration is not a simple literal
}

// `export const REQUETE_MARQUEUR = <literal> [+ <literal>]...`: the text is the concatenation of the literals, escapes resolved. Any other
// form (variable, call, template substitution, malformed escape) gives a null value.
function lireMarqueur(texte: string): Marqueur | null {
  const m = /\bexport\s+const\s+REQUETE_MARQUEUR\b\s*(?::[^=]+)?=\s*/.exec(texte);
  if (!m) {
    return null;
  }
  const debut = m.index;
  const depart = m.index + m[0].length;
  const refus = (): Marqueur => ({ debut, fin: finInstruction(texte, depart), valeur: null });
  let valeur = "";
  let i = depart;
  for (;;) {
    const guillemet = texte[i];
    if (guillemet !== '"' && guillemet !== "'" && guillemet !== "`") {
      return refus();
    }
    i++;
    let fermee = false;
    while (i < texte.length) {
      const c = texte[i] ?? "";
      if (c === "\\") {
        const e = echappement(texte, i);
        if (!e) {
          return refus();
        }
        valeur += e.valeur;
        i = e.suite;
      } else if (c === guillemet) {
        i++;
        fermee = true;
        break;
      } else if ((guillemet === "`" && c === "$" && texte[i + 1] === "{") || (guillemet !== "`" && c === "\n")) {
        return refus();
      } else {
        valeur += c;
        i++;
      }
    }
    if (!fermee) {
      return refus();
    }
    let j = i;
    while (j < texte.length && /\s/.test(texte[j] ?? "")) {
      j++;
    }
    const suivant = texte[j];
    if (suivant === "+") {
      i = j + 1;
      while (i < texte.length && /\s/.test(texte[i] ?? "")) {
        i++;
      }
      continue;
    }
    if (suivant === ";") {
      return { debut, fin: j + 1, valeur };
    }
    if (suivant === undefined || /[A-Za-z_$}]/.test(suivant)) {
      return { debut, fin: i, valeur };
    }
    return refus();
  }
}

// The local names that an `import` of the module of the views binds: default, namespace and named (with or without `as`, `type` dropped).
function liaisonsDeBase(racine: string, fichier: string, texte: string, base: string): Set<string> {
  const noms = new Set<string>();
  for (const m of texte.matchAll(/\bimport\s+(?:type\s+)?([^"'`;]*?)\s*\bfrom\s*(["'`])([^"'`\n]+)\2/g)) {
    if (cible(racine, fichier, m[3] ?? "") !== base) {
      continue;
    }
    const clause = m[1] ?? "";
    const accolades = /\{([^}]*)\}/.exec(clause);
    const sansAccolades = clause.replace(/\{[^}]*\}/, "");
    for (const m2 of sansAccolades.matchAll(/(?:\*\s*as\s+)?([\w$]+)/g)) {
      noms.add(m2[1] ?? "");
    }
    for (const part of (accolades?.[1] ?? "").split(",")) {
      const nom = part.trim().replace(/^type\s+/, "").split(/\s+as\s+/).pop()?.trim();
      if (nom) {
        noms.add(nom);
      }
    }
  }
  return noms;
}

// The indexes of the exports of a name in `liees`: `export { x [as y] }` (no `from`), `export const y = x`, `export default x`.
function exportsDeLiaisons(texte: string, liees: Set<string>): number[] {
  const trouves: number[] = [];
  for (const m of texte.matchAll(/\bexport\s+(?:type\s+)?\{([^}]*)\}(?!\s*from\b)/g)) {
    const noms = m[1]?.split(",").map((part) => part.trim().replace(/^type\s+/, "").split(/\s+as\s+/)[0]?.trim() ?? "") ?? [];
    if (noms.some((nom) => liees.has(nom))) {
      trouves.push(m.index ?? 0);
    }
  }
  const valeurs = [
    /\bexport\s+(?:const|let|var)\s+[\w$]+\s*(?::[^=]+)?=\s*([\w$]+)(?:\.[\w$]+)*\s*(?:;|\n|$)/g,
    /\bexport\s+default\s+([\w$]+)(?:\.[\w$]+)*\s*(?:;|\n|$)/g,
  ];
  for (const forme of valeurs) {
    for (const m of texte.matchAll(forme)) {
      if (liees.has(m[1] ?? "")) {
        trouves.push(m.index ?? 0);
      }
    }
  }
  return trouves;
}

// The text of the marker as the database reads it: quotes around identifiers dropped, spaces around a dot dropped.
const normaliserSql = (sql: string): string => sql.replace(/"/g, "").replace(/\s*\.\s*/g, ".");

export function controlerLectureMasquee(racine: string): string[] {
  const constats: string[] = [];
  const base = join(racine, MOTHRA, BASE.replace(EXTENSION, ""));
  const stockage = join(racine, MOTHRA, STOCKAGE.replace(EXTENSION, ""));
  const vus = new Set<string>();
  for (const dossier of DOSSIERS) {
    for (const chemin of fichiersSource(join(racine, MOTHRA, dossier))) {
      const fichier = relative(join(racine, MOTHRA), chemin).split("\\").join("/");
      vus.add(fichier);
      const texte = decoderLitteraux(sansCommentaires(readFileSync(chemin, "utf8")));
      const liste = specifieurs(texte);
      // Every specifier, and under createRequire every string literal (a call through a require function names no import form); (a), (c), (d).
      const candidats = [...liste];
      if (/\bcreateRequire\b/.test(texte)) {
        candidats.push(...litteraux(texte));
      }

      // (a) the driver, in every import form, outside the two access modules.
      if (!MODULES_PILOTE.has(fichier)) {
        const dejaVus = new Set<string>();
        for (const candidat of candidats) {
          const cle = `${candidat.ligne}:${candidat.valeur}`;
          if (PILOTE.test(candidat.valeur) && !dejaVus.has(cle)) {
            dejaVus.add(cle);
            constats.push(`pilote de base hors des modules d'accès : ${fichier}:${candidat.ligne} (${candidat.valeur})`);
          }
        }
      }

      // (b) lireVue outside the service (and the interface and the implementation that define it).
      if (!MODULES_LIRE_VUE.has(fichier)) {
        const m = /\blireVue\b/.exec(texte);
        if (m) {
          constats.push(`lecture de vue hors du service : ${fichier}:${ligneDe(texte, m.index)}`);
        }
      }

      // (c) the views access imported outside the composition root.
      let importeBase = false;
      let importeStockage = false;
      const vusC = new Set<string>();
      for (const s of candidats) {
        const resolu = cible(racine, fichier, s.valeur);
        if (resolu === base) {
          importeBase = true;
          const cle = `${s.ligne}:${s.valeur}`;
          if (!MODULES_BASE_IMPORT.has(fichier) && !vusC.has(cle)) {
            vusC.add(cle);
            constats.push(`module des vues importé hors du démarrage : ${fichier}:${s.ligne}`);
          }
        } else if (resolu === stockage) {
          importeStockage = true;
        }
      }
      // The composition root may import the views access, never re-export it: a module importing the root would reach it.
      if (MODULES_BASE_IMPORT.has(fichier)) {
        const reexport = /\bexport\s+(?:type\s+)?(?:\*(?:\s+as\s+[\w$]+)?|\{[^}]*\})\s*from\s*(["'`])([^"'`\n]+)\1/g;
        for (const m of texte.matchAll(reexport)) {
          if (cible(racine, fichier, m[2] ?? "") === base) {
            constats.push(`module des vues importé hors du démarrage : ${fichier}:${ligneDe(texte, m.index ?? 0)}`);
          }
        }
        // ... nor export a binding it imported from the module of the views (B3): a named export, a constant, a default, a namespace.
        const liees = liaisonsDeBase(racine, fichier, texte, base);
        if (liees.size > 0) {
          for (const index of exportsDeLiaisons(texte, liees)) {
            constats.push(`module des vues importé hors du démarrage : ${fichier}:${ligneDe(texte, index)}`);
          }
        }
      }

      // (d) both accesses, or two pools, in one module outside the composition root.
      const pools = [...texte.matchAll(/\bnew\s+(?:[\w$]+\.)*Pool\s*\(/g)].length;
      if (!MODULES_DEUX_ACCES.has(fichier) && ((importeBase && importeStockage) || pools >= 2)) {
        constats.push(`deux pools dans un module : ${fichier}`);
      }

      // The marker lookup (G4): a catalogue lookup is expected only in REQUETE_MARQUEUR of the module of the views.
      const clients = [...texte.matchAll(/\bnew\s+(?:[\w$]+\.)*Client\s*\(/g)].length;
      let inconnue = clients > (MODULES_CATALOGUE.has(fichier) ? 1 : 0);
      let hors = texte;
      if (MODULES_CATALOGUE.has(fichier)) {
        const marqueur = lireMarqueur(texte);
        if (!marqueur || marqueur.valeur === null) {
          inconnue = true;
        } else {
          const nomme = normaliserSql(marqueur.valeur).replace(IDENTIFIANT_MARQUEUR_EXACT, "");
          for (const [motif, forme] of MOTIFS_DE_VUE) {
            if (forme.test(nomme)) {
              constats.push(`requête du marqueur qui nomme une vue : ${motif}`);
            }
          }
        }
        if (marqueur) {
          // The declaration is blanked, its line breaks kept, so that what is left is "the rest of the module" with its own lines.
          hors = texte.slice(0, marqueur.debut) + texte.slice(marqueur.debut, marqueur.fin).replace(/[^\n]/g, " ") + texte.slice(marqueur.fin);
        }
        // marqueurPostgres queries REQUETE_MARQUEUR and nothing else.
        const corps = corpsDe(texte, "marqueurPostgres");
        const requetes = corps === null ? [] : [...corps.matchAll(/\bquery\s*\(/g)];
        if (corps === null || requetes.length !== 1 || !/\bquery\s*\(\s*REQUETE_MARQUEUR\s*[,)]/.test(corps)) {
          inconnue = true;
        }
      }
      for (const m of hors.matchAll(CATALOGUE)) {
        constats.push(`recherche de catalogue hors du marqueur : ${fichier}:${ligneDe(hors, m.index ?? 0)}`);
      }
      if (inconnue) {
        constats.push(`exception inconnue : ${fichier}`);
      }
    }
  }
  // An entry of the closed list with no file is a dead entry (G3).
  for (const entree of LISTE_FERMEE) {
    if (!vus.has(entree.fichier)) {
      const message = `exception inconnue : ${entree.fichier}`;
      if (!constats.includes(message)) {
        constats.push(message);
      }
    }
  }
  return constats;
}
