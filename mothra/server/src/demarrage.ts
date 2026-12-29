// Start sequence (mothra-slices D7 and D17), in this order: contract (exit 3), configuration (exit 5), environment (exit 4: loopback and
// session rule, which read the validated settings). Nothing listens and nothing connects before the three checks pass.
// The pool of the database opens its connections lazily, on the first query: creating the access object is not a connection.
import { existsSync } from "node:fs";
import { join } from "node:path";

import { RefusContrat, chargerContrat, motifsDeNoms } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";
import type { Contrat } from "@mothra/contract";
import type { FastifyInstance } from "fastify";

import { accessKeyMessage, createAccessKey, writeToTerminal } from "./cle-acces.ts";
import { chargerConfiguration } from "./config/index.ts";
import type { Configuration, Environnement } from "./config/index.ts";
import { BaseIndisponible } from "./db/acces.ts";
import type { AccesVues } from "./db/acces.ts";
import { creerAccesPostgres, marqueurPostgres } from "./db/base.ts";
import { creerAccesStockage } from "./db/stockage.ts";
import type { AccesStockage, AccesStockageComplet } from "./db/stockage.ts";
import { createBacklogReader } from "./fiches/backlog.ts";
import { creerCalculCorps } from "./fiches/corps.ts";
import type { DepotUtilisateurs } from "./fiches/depot.ts";
import type { DepotReach } from "./reach/depot.ts";
import { creerCalculPanneaux } from "./fiches/panneaux.ts";
import { creerCalculTableau } from "./fiches/tableau.ts";
import { createReadThreshold, readNoThreshold } from "./service.ts";
import type { SmallNumbersStorage } from "./small-numbers/storage.ts";
import type { ModeDonnees } from "./service.ts";
import { PHRASE_COLLISION_EQUIPES, collisionsDIdentifiants, nomsDEquipes } from "./fiches/equipes.ts";
import { RefusDemarrage } from "./refus.ts";
import { AVERTISSEMENT_BUNDLE_ABSENT, DOSSIER_BUNDLE_STANDARD } from "./routes/bundle.ts";
import { construireServeur } from "./routes/serveur.ts";

// Slice 0 listens on 127.0.0.1 only, and connects to the database on the loopback only (three spellings of it).
export const ADRESSE_LOCALE = "127.0.0.1";
export const ADRESSES_BASE_LOCALES: readonly string[] = ["127.0.0.1", "::1", "localhost"];
export const PORT_STANDARD_BASE = 5432;

// The session rule is that of tests/db/garde_base_jetable.py: a throwaway port in strict decimal form (checked by the configuration
// module), other than the standard one, and equal to the lab connection port when that one is set.
export function verifierEnvironnement(config: Configuration): void {
  if (config.ecoute.hote !== ADRESSE_LOCALE || !ADRESSES_BASE_LOCALES.includes(config.base.hote)) {
    throw new RefusDemarrage("NOT_LOOPBACK");
  }
  if (config.session) {
    const jetable = config.baseJetable ? config.base.port : null;
    if (jetable === null || jetable === PORT_STANDARD_BASE || (config.portLab !== null && config.portLab !== jetable)) {
      throw new RefusDemarrage("SESSION_WITHOUT_THROWAWAY_DB");
    }
    // A-61 (audit 629, L3-02): a session serves the synthetic dataset only (invariant 7, mothra/CLAUDE.md "Start the server outside the
    // throwaway database, or use real data"). Same code and exit 4 as the rule above: it is the same session rule.
    // Remplace : rien (le contrôle de marqueur de verifierJeuDeDonnees ne couvre pas une base jetable sans marqueur). Retrait : permanent
    // tant que les sessions ne lisent aucune donnée réelle (règle de la racine).
    if (config.jeu !== "synthetic") {
      throw new RefusDemarrage("SESSION_WITHOUT_THROWAWAY_DB");
    }
  }
}

export interface OptionsDemarrage {
  cheminContrat: string | URL;
  lireFichier?: (chemin: string) => string;
  creerAcces?: (config: Configuration) => AccesVues;
  // The second connection, the storage role's (task 16.1); lazy like the first.
  creerStockage?: (config: Configuration) => AccesStockage;
  // Whether the marker of the synthetic dataset exists in the database (design D34); default: the catalogue lookup under the view role.
  lireMarqueur?: (config: Configuration) => Promise<boolean>;  journal?: { level: string; stream?: { write(message: string): void } } | false;
  // The folder of the built bundle (default: mothra/front/dist) and the sink of the start warnings (default: the standard error).
  dossierBundle?: string;
  avertir?: (message: string) => void;
  // The team identifier function (default: identifiantEquipe of the contract). A test gives a declared double of the hash to force a collision.
  identifiantEquipe?: (nom: string) => string;
  // The day of the reading, the data date of the dashboard (default: today, ISO date); a test fixes it.
  aujourdhui?: () => string;
  // The writer of the address holding the access key, real dataset only (default: the terminal); it throws when there is none.
  writeTerminal?: (text: string) => void;
}

export interface Serveur {
  app: FastifyInstance;
  config: Configuration;
  contrat: Contrat;
  stockage: AccesStockage;
  // The compiled patterns of the two lists of names, read at start-up; given to the sheet routes (`fiches.motifsNoms`) when they are
  // wired, with the storage of the sheets and the body builder, which do not exist yet.
  motifsNoms: readonly RegExp[];
  // The view access; its pool is closed on a refusal when it has one (the default access has, a test double may not).
  acces: AccesVues & { fermer?: () => Promise<void> };
  routes: Array<{ method: string; url: string }>;
  // Whether the sheet routes are registered: with a complete storage access, on either dataset.
  fichesEnregistrees: boolean;
  // The teams seen in the import, read at the start from the views already served (the opaque identifier and the name): the organisation page and the
  // release routes work with the identifier, the name is served only under the setting and the account role agile_lead (R-20261205-22).
  equipes: Map<string, string>;
  // Mutable state decided after the start checks: the sheet routes are switched off when two team names give one identifier.
  etat: { fichesDesactivees: boolean };
}

function stockageComplet(s: AccesStockage): s is AccesStockageComplet {
  const x = s as Partial<AccesStockageComplet>;
  return typeof x.seuils === "function" && typeof x.creer === "function" && typeof x.utilisateurExiste === "function" && typeof x.creeeLe === "function";
}

// Whether the complete storage gives the account functions too (task 9.1): a double of the start tests may not; the real access always does.
function stockageDesComptes(s: AccesStockageComplet): boolean {
  const x = s as Partial<AccesStockageComplet>;
  return typeof x.listerComptes === "function" && typeof x.creerCompte === "function" && typeof x.definirRoles === "function" && typeof x.supprimerCompte === "function";
}

// Whether the complete storage gives the release calendar functions too (mothra-bigroom-release-calendar): a double of the start tests may not.
function stockageBigRoom(s: AccesStockageComplet): boolean {
  const x = s as Partial<AccesStockageComplet>;
  return (
    typeof x.lireReleases === "function" &&
    typeof x.lireRelease === "function" &&
    typeof x.creerRelease === "function" &&
    typeof x.modifierRelease === "function" &&
    typeof x.lireEvenement === "function" &&
    typeof x.lireEvenements === "function" &&
    typeof x.ecrireDateEvenement === "function"
  );
}

// Whether the complete storage gives the organisation functions too (need 1b): a double of the start tests may not.
function stockageOrganisation(s: AccesStockageComplet): boolean {
  const x = s as Partial<AccesStockageComplet>;
  return typeof x.lireOrganisation === "function" && typeof x.creerProduit === "function" && typeof x.rattacherEquipe === "function";
}

// Whether the complete storage gives the reach functions too (mothra-reach-by-release): a double of the start tests may not.
function hasReachStorage(s: AccesStockageComplet): s is AccesStockageComplet & DepotReach {
  const x = s as Partial<DepotReach>;
  return typeof x.insererDeclaration === "function" && typeof x.lireDernieresDeclarations === "function";
}

// The storage with the teams seen in the import given by the views read at the start (the storage reads none of them on real data).
function avecEquipes(stockage: AccesStockageComplet, equipes: ReadonlyMap<string, string>): AccesStockageComplet {
  return {
    ...stockage,
    async lireOrganisation() {
      return { ...(await stockage.lireOrganisation()), equipesVues: [...equipes.keys()] };
    },
  };
}

// The last start check, the only one that connects (design D17, D34): the database marker against MOTHRA_DATASET. `synthetic` on a database
// without the marker, or `real` on a database with it, stops the start, exit 4, naming neither the database nor a value.
export async function verifierJeuDeDonnees(
  config: Configuration,
  lireMarqueur: (config: Configuration) => Promise<boolean>,
): Promise<void> {
  let marqueur: boolean;
  try {
    marqueur = await lireMarqueur(config);
  } catch (erreur) {
    // The database does not answer: a named start refusal with its own exit code, instead of the generic failure (chimera#18).
    if (erreur instanceof BaseIndisponible) throw new RefusDemarrage("DATABASE_UNAVAILABLE");
    throw erreur;
  }
  if ((config.jeu === "synthetic") !== marqueur) {
    throw new RefusDemarrage("DATASET_MISMATCH");
  }
}

// The administrator check (design L5), after the dataset check: when MOTHRA_ADMIN_USER is set, the user must hold the stored role `admin`,
// read under the storage role. A storage access that cannot answer is a refusal, never a grant. The refusal names neither the identifier nor
// the database. Wired to the guard by task 9.1 (`administrateur` of the server options). Removal: with single sign-on, with the setting.
export async function verifierAdministrateur(config: Configuration, stockage: AccesStockage): Promise<void> {
  if (config.admin === null) {
    return;
  }
  const lecteur = stockage as Partial<DepotUtilisateurs>;
  if (typeof lecteur.estAdministrateur !== "function" || !(await lecteur.estAdministrateur(config.admin))) {
    throw new RefusDemarrage("ADMIN_UNKNOWN");
  }
}

// The whole start before listening: contract (3), configuration (5), environment (4: loopback, session rule, then the dataset check and the
// administrator check).
// It never listens; the entry listens after it. On a refusal the pools are closed, nothing having connected but the one lookup.
export async function demarrer(env: Environnement, options: OptionsDemarrage): Promise<Serveur> {
  const { accessKey, ...serveur } = prepare(env, options);
  try {
    await verifierJeuDeDonnees(serveur.config, options.lireMarqueur ?? marqueurPostgres);
    await verifierAdministrateur(serveur.config, serveur.stockage);
    // Two team names must not give one identifier (R-20261030-61): otherwise the sheet routes are not served, the rest is.
    if (serveur.fichesEnregistrees) {
      let noms: string[];
      try {
        noms = await nomsDEquipes(serveur.acces, serveur.contrat);
      } catch (erreur) {
        // The views of the application are missing or do not answer: the named refusal, never the generic failure.
        if (erreur instanceof BaseIndisponible) throw new RefusDemarrage("DATABASE_UNAVAILABLE");
        throw erreur;
      }
      for (const nom of noms) serveur.equipes.set((options.identifiantEquipe ?? identifiantEquipe)(nom), nom);
      if (collisionsDIdentifiants(noms, options.identifiantEquipe ?? identifiantEquipe).length > 0) {
        serveur.etat.fichesDesactivees = true;
        (options.avertir ?? ((message: string) => console.error(message)))(PHRASE_COLLISION_EQUIPES);
      }
    }
    // Last, once every check has passed: the address of this start, before anything listens (masking-optional D5).
    if (accessKey !== null) {
      try {
        (options.writeTerminal ?? writeToTerminal)(accessKeyMessage(serveur.config.ecoute.port, accessKey));
      } catch {
        throw new RefusDemarrage("ACCESS_KEY_NO_TERMINAL");
      }
    }
  } catch (erreur) {
    await serveur.app.close().catch(() => undefined);
    await serveur.stockage.fermer().catch(() => undefined);
    await serveur.acces.fermer?.().catch(() => undefined);
    throw erreur;
  }
  return serveur;
}

function hasSmallNumbersStorage(s: AccesStockage): s is AccesStockage & SmallNumbersStorage {
  const x = s as Partial<SmallNumbersStorage>;
  return typeof x.readSmallNumbers === "function" && typeof x.writeSmallNumbers === "function";
}

export function preparer(env: Environnement, options: OptionsDemarrage): Serveur {
  const { accessKey: _accessKey, ...serveur } = prepare(env, options);
  return serveur;
}

// The key stays out of `Serveur`: only the start writes it, on the terminal.
function prepare(env: Environnement, options: OptionsDemarrage): Serveur & { accessKey: string | null } {
  let contrat: Contrat;
  try {
    contrat = chargerContrat(options.cheminContrat);
  } catch (erreur) {
    if (erreur instanceof RefusContrat) {
      throw new RefusDemarrage(erreur.code);
    }
    throw erreur;
  }
  const config = chargerConfiguration(env, options.lireFichier);
  verifierEnvironnement(config);
  const acces = (options.creerAcces ?? creerAccesPostgres)(config);
  const stockage = (options.creerStockage ?? creerAccesStockage)(config);
  const dossierBundle = options.dossierBundle ?? DOSSIER_BUNDLE_STANDARD;
  // The patterns of the written-text check and the identifier judge of the account routes: the judged names of the single source, served by the producer
  // at start (design L8, L14, tasks 9.4 and 16.2b, R-20261115-87 S1), nothing else; the server reads no names file.
  const motifsNoms = motifsDeNoms(config.nomsJuges);
  const motifsIdentifiants = motifsNoms;
  const etat = { fichesDesactivees: false };
  const equipes = new Map<string, string>();
  // The sheet routes do not depend on the dataset: a kind not open on real data is refused by the sheets themselves (masking-optional D4).
  const fichesEnregistrees = stockageComplet(stockage);
  const mode: ModeDonnees = { jeu: config.jeu, afficherNoms: config.afficherNomsEquipes };
  const accessKey = config.jeu === "real" ? createAccessKey() : null;
  const lireSeuil = hasSmallNumbersStorage(stockage) ? createReadThreshold(stockage) : readNoThreshold;
  const { app, routes } = construireServeur({
    contrat,
    acces,
    lireSeuil,
    accessKey,
    journal: options.journal ?? { level: "info" },
    dossierBundle,
    afficherNoms: config.afficherNomsEquipes,
    // The setting MOTHRA_ADMIN_USER reaches the guard (design L5, task 9.1): the stored role confirms it at start (`verifierAdministrateur`).
    administrateur: config.admin,
    ...(fichesEnregistrees && stockageComplet(stockage)
      ? {
          // The account routes (task 9.1): with the complete storage, the account functions given; their identifier judge reads the judged names.
          ...(stockageDesComptes(stockage) ? { comptes: { depot: stockage, motifsIdentifiants } } : {}),
          // The release calendar of the big room planning (need 1a): with the complete storage, the calendar functions given; no view is read.
          // The teams seen in the import come from the views read at the start, never from the storage.
          ...(stockageBigRoom(stockage) ? { bigRoom: { depot: avecEquipes(stockage, equipes), motifsNoms, fichierModele: config.bigRoom.fichierModele, fichierFeries: config.bigRoom.fichierFeries } } : {}),
          // The reach routes (mothra-reach-by-release): their storage and the dataset; closed on real data by the routes themselves.
          ...(stockageBigRoom(stockage) && hasReachStorage(stockage) ? { reach: { depot: stockage, jeu: config.jeu } } : {}),
          ...(hasSmallNumbersStorage(stockage) ? { smallNumbers: stockage } : {}),
          // The organisation page of need 1b: its storage and the setting of the team names.
          ...(stockageOrganisation(stockage)
            ? { organisation: { depot: avecEquipes(stockage, equipes), motifsNoms, nomsEquipes: { ouvert: () => config.afficherNomsEquipes, nom: (id: string) => equipes.get(id) } } }
            : {}),
          fiches: {
            nomsEquipes: { ouvert: () => config.afficherNomsEquipes, nom: (id: string) => equipes.get(id) },
            depot: stockage,
            ...creerCalculCorps({
              acces,
              contrat,
              lireSeuil,
              depot: stockage,
              identifiantEquipe: options.identifiantEquipe ?? identifiantEquipe,
              mode,
            }),
            motifsNoms,
            desactivees: () => etat.fichesDesactivees,
            ...(options.aujourdhui ? { aujourdhui: options.aujourdhui } : {}),
          },
          tableaux: {
            ...creerCalculTableau({
              acces,
              contrat,
              lireSeuil,
              depot: stockage,
              identifiantEquipe: options.identifiantEquipe ?? identifiantEquipe,
              aujourdhui: options.aujourdhui ?? (() => new Date().toISOString().slice(0, 10)),
            }),
            mode,
            desactivees: () => etat.fichesDesactivees,
            aujourdhui: options.aujourdhui ?? (() => new Date().toISOString().slice(0, 10)),
            readBacklog: createBacklogReader({
              acces,
              contrat,
              lireSeuil,
              identifiantEquipe: options.identifiantEquipe ?? identifiantEquipe,
              mode,
            }),
          },
          // The panel routes of the product-scope dashboard (task 37.1): cut after a collision of team identifiers, like the sheets.
          panneaux: {
            ...creerCalculPanneaux({
              acces,
              contrat,
              lireSeuil,
              identifiantEquipe: options.identifiantEquipe ?? identifiantEquipe,
            }),
            mode,
            aujourdhui: options.aujourdhui ?? (() => new Date().toISOString().slice(0, 10)),
            desactivees: () => etat.fichesDesactivees,
          },
        }
      : {}),
  });
  // A bundle not built is not a refusal (answer Q4): the server starts, warns once without a path, and answers BUNDLE_MISSING on its pages.
  if (!existsSync(join(dossierBundle, "index.html"))) {
    (options.avertir ?? ((message: string) => console.error(message)))(AVERTISSEMENT_BUNDLE_ABSENT);
  }
  return { app, config, contrat, stockage, motifsNoms, acces, routes, fichesEnregistrees, equipes, etat, accessKey };
}
