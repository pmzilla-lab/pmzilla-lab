// mothra-local-accounts, final review P3 (revues/fin.md, R-20261220-01): five class names were used with no rule in mothra/front/src/styles/ (dead names).
// What this test keeps: each class of the list either has a rule in src/styles/ or is no longer used (as a literal className) by the accounts sources.
// Four are removed from the sources (the page borrows no class); mon-compte stays and has its rule. It fails while a class with no rule stays in a source.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const FRONT = new URL("..", import.meta.url).pathname;
const SOURCES = ["src/pages/PageComptes.ts", "src/composants/MonCompte.ts"];
const CLASSES_MORTES = ["comptes-roles", "comptes-role", "comptes-creation", "compte", "mon-compte"];

for (const classe of CLASSES_MORTES) {
  test(`the class "${classe}" has a rule in src/styles/ or is not used by the accounts sources`, () => {
    const styles = ["src/styles/styles.css", "src/styles/tokens.css"].map((f) => readFileSync(`${FRONT}${f}`, "utf8")).join("\n");
    const regle = new RegExp(`\\.${classe}(?![\\w-])`).test(styles);
    for (const source of SOURCES) {
      const texte = readFileSync(`${FRONT}${source}`, "utf8");
      const utilisee = new RegExp(`className:\\s*"${classe}"`).test(texte);
      assert.ok(!utilisee || regle, `${source} : classe sans règle : ${classe}`);
    }
  });
}
