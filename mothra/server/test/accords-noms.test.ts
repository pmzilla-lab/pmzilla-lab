// Tasks 16.3 and 16.5 of the local accounts of Mothra (#714, design L14, "Agreement test of the written texts", "Agreement of the three judges", "Tests of the
// three states of the extract"; R-20261115-87 S1, R-20261115-89 (1)): the server built through the REAL producer on fictitious folders. (16.3) each text of
// cas-texte.json posted as the `effect` of a sheet creation by lead-a is refused 422 TEXT_REFUSED with the reason sensitive_name exactly when its field
// `matches` is true; a distinctive name of the extract is refused, a name of the extract listed in the generic names is not; no answer and no log holds the
// text or a name. (16.5) the three states of the extract at the start of the server; every case of cas-identifiants.json posted to POST /api/accounts by admin-a
// answered with the verdict of the folder, with the extract and without, and, for the cases of reason none, list_name, extract_name and generic_name, the
// identifier posted as the `effect` of a sheet creation refused exactly when that verdict is `refused`. No code is expected: a red test here goes back to
// the task whose code it contradicts. Invented names only.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";

import { chargerConfiguration } from "../src/config/index.ts";
import { preparer } from "../src/demarrage.ts";
import { RefusDemarrage } from "../src/refus.ts";
import { AccesFictif, CHEMIN_CONTRAT, envMinimal, journalCapture } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const LISTES = fileURLToPath(new URL("./listes/", import.meta.url));
const lireJson = <T>(chemin: string): T => JSON.parse(readFileSync(new URL(chemin, import.meta.url), "utf8")) as T;
const CAS_TEXTE = lireJson<{ names: string[]; cases: Array<{ name: string; text: string; matches: boolean }> }>("../../contract/test-data/cas-texte.json");
interface CasIdentifiant {
  name: string;
  identifier: string;
  reason: string;
  verdict: "accepted" | "refused";
  verdict_without_extract: "accepted" | "refused";
}
const CAS_IDENTIFIANTS = lireJson<{ cases: CasIdentifiant[] }>("../../contract/test-data/cas-identifiants.json").cases;

// A storage whose accounts never collide, so that an accepted identifier answers 200 whatever the dataset holds.
class DepotSansConflit extends DepotMemoire {
  override async creerCompte(id: string, roles: readonly string[]) {
    return { id, roles: [...roles].sort(), admin: false };
  }
}

const temporaires: string[] = [];
after(() => {
  for (const d of temporaires) rmSync(d, { recursive: true, force: true });
});

// The server built on a folder of fictitious lists, through the real producer; `avecEquipes` says whether MOTHRA_TEAM_NAMES_FILE designates the extract.
function monter(dossier: string, avecEquipes: boolean) {
  const depot = new DepotSansConflit();
  for (const [id, roles] of [["lead-a", ["agile_lead", "author"]], ["admin-a", ["admin"]]] as const) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, [...roles]);
  }
  const journal = journalCapture();
  const env = envMinimal({ MOTHRA_SENSITIVE_NAMES_FILE: `${dossier}noms-sensibles.txt`, MOTHRA_ADMIN_USER: "admin-a" });
  if (avecEquipes) env.MOTHRA_TEAM_NAMES_FILE = `${dossier}equipes-lisibles.yaml`;
  else delete env.MOTHRA_TEAM_NAMES_FILE;
  const serveur = preparer(env, {
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => new AccesFictif([]),
    creerStockage: () => Object.assign(depot, { roleCourant: async () => "x", fermer: async () => {} }),
    journal: { level: "info", stream: journal.stream },
    avertir: () => {},
    aujourdhui: () => "2026-11-12",
  });
  return { serveur, journal };
}

async function creerFiche(app: ReturnType<typeof monter>["serveur"]["app"], texte: string) {
  const r = await app.inject({
    method: "POST",
    url: "/api/sheets",
    headers: { "x-mothra-user": "lead-a" },
    payload: { chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01", effect: { text: texte, lang: "en" } },
  });
  return { statut: r.statusCode, corps: r.json() as { error?: string; reason?: string }, brut: r.body };
}
const refuseParUnNom = (r: { statut: number; corps: { error?: string; reason?: string } }): boolean =>
  r.statut === 422 && r.corps.error === "TEXT_REFUSED" && r.corps.reason === "sensitive_name";

test("16.3: the list of the folder cas-texte/ is the field names of cas-texte.json, and the extract holds one invented name that no case text holds", () => {
  const liste = readFileSync(`${LISTES}cas-texte/noms-sensibles.txt`, "utf8")
    .split("\n")
    .filter((l) => l.trim() !== "" && !l.startsWith("#"));
  assert.deepEqual(liste, CAS_TEXTE.names);
  for (const cas of CAS_TEXTE.cases) assert.ok(!cas.text.toLowerCase().includes("zyxwood"), cas.name);
});

test("16.3: each text of cas-texte.json posted as the effect of a sheet creation is refused sensitive_name exactly when `matches` is true, nothing echoed", async () => {
  const { serveur, journal } = monter(`${LISTES}cas-texte/`, true);
  for (const cas of CAS_TEXTE.cases) {
    const r = await creerFiche(serveur.app, cas.text);
    assert.equal(refuseParUnNom(r), cas.matches, `${cas.name} : statut ${r.statut} ${r.corps.error ?? ""} ${r.corps.reason ?? ""}`);
    assert.ok(!r.brut.includes(cas.text) || cas.text.length < 4, `${cas.name} : the answer holds the text`);
  }
  const texte = journal.texte();
  for (const nom of CAS_TEXTE.names.filter((n) => n.length > 5)) assert.ok(!texte.includes(nom), "the log holds a name");
  await serveur.app.close();
});

test("16.3: on the fictitious lists, a text holding a distinctive name of the extract is refused sensitive_name, and a name of the extract listed in the generic names is not", async () => {
  const { serveur } = monter(`${LISTES}identifiants-avec-extrait/`, true);
  assert.equal(refuseParUnNom(await creerFiche(serveur.app, "reviewed by Quillonbrook yesterday")), true, "distinctive name of the extract");
  assert.equal(refuseParUnNom(await creerFiche(serveur.app, "reviewed by Bluthfield yesterday")), true, "name of the list");
  assert.equal(refuseParUnNom(await creerFiche(serveur.app, "reviewed by Tarnowsky yesterday")), false, "generic name of the extract");
  await serveur.app.close();
});

test("16.5: the three states of the extract: absent starts with the names of the list alone; empty, generic only and unreadable stop the start naming MOTHRA_TEAM_NAMES_FILE", () => {
  const sans = chargerConfiguration(envMinimal({ MOTHRA_SENSITIVE_NAMES_FILE: `${LISTES}identifiants-sans-extrait/noms-sensibles.txt`, MOTHRA_TEAM_NAMES_FILE: undefined }));
  assert.deepEqual(sans.nomsJuges, ["Bluthfield", "XQ"]);
  const illisible = mkdtempSync(join(tmpdir(), "mothra-extrait-illisible-"));
  temporaires.push(illisible);
  writeFileSync(join(illisible, "noms-sensibles.txt"), "Bluthfield\n");
  writeFileSync(join(illisible, "equipes-lisibles.yaml"), Buffer.from([0xff, 0xfe, 0x80, 0x0a]));
  const cas: Array<[string, string]> = [
    ["empty", `${LISTES}extrait-vide/`],
    ["generic only", `${LISTES}extrait-generique/`],
    ["unreadable", `${illisible}/`],
  ];
  for (const [nom, dossier] of cas) {
    let refus: unknown = null;
    try {
      preparer(envMinimal({ MOTHRA_SENSITIVE_NAMES_FILE: `${dossier}noms-sensibles.txt`, MOTHRA_TEAM_NAMES_FILE: `${dossier}equipes-lisibles.yaml` }), {
        cheminContrat: CHEMIN_CONTRAT,
        creerAcces: () => new AccesFictif([]),
        journal: false,
        avertir: () => {},
      });
    } catch (erreur) {
      refus = erreur;
    }
    assert.ok(refus instanceof RefusDemarrage, `${nom} : a refusal was expected`);
    assert.equal(refus.code, "SETTING_INVALID", nom);
    assert.equal(refus.variable, "MOTHRA_TEAM_NAMES_FILE", nom);
    assert.equal(refus.sortie, 5, nom);
    assert.equal(refus.phrase, "mothra: refused (SETTING_INVALID) MOTHRA_TEAM_NAMES_FILE", `${nom} : no path, no name`);
  }
});

test("16.5: the three judges agree on every case, with the extract and without: the account route answers the verdict of the folder, the written text is refused exactly when it is `refused`", async () => {
  for (const [dossier, avecEquipes, cle] of [
    [`${LISTES}identifiants-avec-extrait/`, true, "verdict"],
    [`${LISTES}identifiants-sans-extrait/`, false, "verdict_without_extract"],
  ] as const) {
    const { serveur } = monter(dossier, avecEquipes);
    for (const cas of CAS_IDENTIFIANTS) {
      const attendu = cas[cle];
      const compte = await serveur.app.inject({ method: "POST", url: "/api/accounts", headers: { "x-mothra-user": "admin-a" }, payload: { id: cas.identifier, roles: ["reviewer"] } });
      if (attendu === "accepted") {
        assert.equal(compte.statusCode, 200, `${dossier} ${cas.name} : the account route`);
      } else {
        const corps = compte.json() as { error?: string };
        assert.ok((compte.statusCode === 400 && corps.error === "INVALID_REQUEST") || (compte.statusCode === 422 && corps.error === "IDENTIFIER_REFUSED"), `${dossier} ${cas.name} : the account route, status ${compte.statusCode}`);
      }
      if (["none", "list_name", "extract_name", "generic_name"].includes(cas.reason)) {
        const fiche = await creerFiche(serveur.app, cas.identifier);
        assert.equal(refuseParUnNom(fiche), attendu === "refused", `${dossier} ${cas.name} : the written text`);
      }
    }
    await serveur.app.close();
  }
});
