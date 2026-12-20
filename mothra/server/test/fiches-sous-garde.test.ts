// Static check (mothra-local-accounts, remark of the review 7.1 for 7.2): the routes of the sheets and thresholds never reach a server without
// the role guard. `enregistrerFiches` is called by the construction of the server only, and only after `garderRoutes`, in the same block; a
// route registered elsewhere under /api/sheets or /api/thresholds would escape the guard and is refused. Pure functions over file contents first.
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

interface Source {
  chemin: string; // relative to server/src, "/" separators
  contenu: string;
}

const APPEL_ENREGISTREMENT = /\benregistrerFiches\s*\(/g;
// A call, not the definition `export function garderRoutes(`: the definition alone must not satisfy the check.
const APPEL_GARDE = /(?<!\bfunction\s+)\bgarderRoutes\s*\(/g;
const ROUTE_DE_FICHES = /\.(?:get|post|put|patch|delete|route)\s*\(\s*(?:\{\s*(?:method:[^,]+,\s*)?url:\s*)?["'`]\/api\/(?:sheets|thresholds)/;

// The modules, other than the definition (routes/fiches.ts), that call `enregistrerFiches` or register a sheet or threshold route.
export function appelantsHorsGarde(sources: Source[]): string[] {
  return sources
    .filter((s) => s.chemin !== "routes/fiches.ts")
    .filter((s) => s.chemin !== "routes/serveur.ts" && (/\benregistrerFiches\s*\(/.test(s.contenu) || ROUTE_DE_FICHES.test(s.contenu)))
    .map((s) => s.chemin);
}

// In the construction of the server: every call of `enregistrerFiches` is preceded by a call of `garderRoutes`, and there is exactly one.
export function enregistrementSansGarde(source: string): boolean {
  // Comments are not code: a commented-out call must not satisfy the check.
  const contenu = source.replace(/\/\*[\s\S]*?\*\//g, (m) => " ".repeat(m.length)).replace(/\/\/[^\n]*/g, (m) => " ".repeat(m.length));
  const enregistrements = [...contenu.matchAll(APPEL_ENREGISTREMENT)].map((m) => m.index ?? 0);
  const gardes = [...contenu.matchAll(APPEL_GARDE)].map((m) => m.index ?? 0);
  if (enregistrements.length !== 1 || gardes.length < 1) return true;
  return gardes[0] > enregistrements[0];
}

function collecter(dossier: string, relatif = ""): Source[] {
  const sources: Source[] = [];
  for (const nom of readdirSync(dossier)) {
    const complet = `${dossier}/${nom}`;
    const rel = relatif === "" ? nom : `${relatif}/${nom}`;
    if (statSync(complet).isDirectory()) {
      sources.push(...collecter(complet, rel));
    } else if (/\.(?:ts|js|mjs)$/.test(nom)) {
      sources.push({ chemin: rel, contenu: readFileSync(complet, "utf8") });
    }
  }
  return sources;
}

const sourcesReelles = collecter(fileURLToPath(new URL("../src", import.meta.url)));

test("the detector names a module that registers the sheet routes outside the construction of the server", () => {
  assert.deepEqual(
    appelantsHorsGarde([
      { chemin: "routes/serveur.ts", contenu: "enregistrerFiches(instance, o);" },
      { chemin: "routes/fiches.ts", contenu: 'instance.post("/api/sheets", {}, f);' },
      { chemin: "a.ts", contenu: "enregistrerFiches(app, o);" },
      { chemin: "b.ts", contenu: 'app.get("/api/thresholds", {}, f);' },
      { chemin: "c.ts", contenu: 'app.get("/api/views/x", {}, f);' },
    ]),
    ["a.ts", "b.ts"],
  );
});

test("the detector names a construction that registers the sheets before the guard, twice, or without a guard", () => {
  assert.equal(enregistrementSansGarde("garderRoutes(i, m, d);\nenregistrerFiches(i, o);"), false);
  assert.equal(enregistrementSansGarde("enregistrerFiches(i, o);\ngarderRoutes(i, m, d);"), true);
  assert.equal(enregistrementSansGarde("enregistrerFiches(i, o);"), true);
  assert.equal(enregistrementSansGarde("garderRoutes(i, m, d);\nenregistrerFiches(i, o);\nenregistrerFiches(i, p);"), true);
  assert.equal(enregistrementSansGarde("garderRoutes(i, m, d);"), true);
  // The definition of the guard is not a call: with the definition only, before the registration, the construction is still without guard.
  assert.equal(enregistrementSansGarde("export function garderRoutes(a, m, u): void {}\nenregistrerFiches(i, o);"), true);
  assert.equal(enregistrementSansGarde("// garderRoutes(i, m, d);\nenregistrerFiches(i, o);"), true);
  assert.equal(enregistrementSansGarde("export function garderRoutes(a, m, u): void {}\ngarderRoutes(i, m, d);\nenregistrerFiches(i, o);"), false);
});

test("the sheet and threshold routes are registered by the construction of the server only, after the guard", () => {
  const serveur = sourcesReelles.find((s) => s.chemin === "routes/serveur.ts");
  assert.ok(serveur !== undefined);
  assert.ok(sourcesReelles.some((s) => s.chemin === "routes/fiches.ts"));
  assert.deepEqual(appelantsHorsGarde(sourcesReelles), []);
  assert.equal(enregistrementSansGarde(serveur.contenu), false);
});
