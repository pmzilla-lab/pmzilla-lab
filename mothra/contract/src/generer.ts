// Generator of the JSON Schema files of contrats/schemas/ from the TypeBox schemas (mothra-slices D5), and their freshness check.
// Author's command, in mothra/contract: `npm run generer` (writes the tracked files). The freshness test never writes.
// Published form: internal TypeBox markers (keys starting with "~") dropped, object keys sorted, two-space indent, final newline.
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { SchemaCellule } from "./cellule.ts";
import { SchemaChangementRoles, SchemaCompte, SchemaCompteSupprime, SchemaCreationCompte, SchemaListeComptes } from "./comptes.ts";
import { SchemaReponseVue } from "./reponse.ts";
import { SchemaVues } from "./vues.ts";
import { SchemaVuesRefusees } from "./vues-refusees.ts";

const RACINE = new URL("../../../", import.meta.url);

function normaliser(valeur: unknown): unknown {
  if (Array.isArray(valeur)) {
    return valeur.map(normaliser);
  }
  if (valeur !== null && typeof valeur === "object") {
    const sortie: Record<string, unknown> = {};
    for (const cle of Object.keys(valeur).sort()) {
      if (!cle.startsWith("~")) {
        sortie[cle] = normaliser((valeur as Record<string, unknown>)[cle]);
      }
    }
    return sortie;
  }
  return valeur;
}

function publier(schema: unknown): string {
  return `${JSON.stringify(normaliser(schema), null, 2)}\n`;
}

// File path (from the root of the workspace) to its expected content.
export function genererSchemas(): Record<string, string> {
  return {
    "contrats/schemas/cellule.schema.json": publier(SchemaCellule),
    // The account bodies and answers of design L8 (task 9.1), one published file: a map from the name of the schema to the schema.
    "contrats/schemas/comptes.schema.json": publier({
      changementRoles: SchemaChangementRoles,
      compte: SchemaCompte,
      compteSupprime: SchemaCompteSupprime,
      creationCompte: SchemaCreationCompte,
      listeComptes: SchemaListeComptes,
    }),
    "contrats/schemas/reponse-vue.schema.json": publier(SchemaReponseVue),
    "contrats/schemas/vues.schema.json": publier(SchemaVues),
  };
}

// The schema of the list of the closed views (task 15.4a), kept apart from `genererSchemas` so that the closed list of the schemas above is unchanged.
export function genererSchemasDesListes(): Record<string, string> {
  return { "contrats/schemas/vues-refusees.schema.json": publier(SchemaVuesRefusees) };
}

// `lire` returns the tracked content of a file, or undefined when it is missing. A stale or missing file is named, in French,
// the runner's language.
export function verifierFraicheur(attendus: Record<string, string>, lire: (chemin: string) => string | undefined): string[] {
  const refus: string[] = [];
  for (const [chemin, contenu] of Object.entries(attendus)) {
    if (lire(chemin) !== contenu) {
      refus.push(`schéma JSON périmé : ${chemin} (régénérer)`);
    }
  }
  return refus;
}

if (process.argv[1] !== undefined && fileURLToPath(import.meta.url) === process.argv[1]) {
  for (const [chemin, contenu] of Object.entries({ ...genererSchemas(), ...genererSchemasDesListes() })) {
    writeFileSync(new URL(chemin, RACINE), contenu);
    console.log(`écrit : ${chemin}`);
  }
}
