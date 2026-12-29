// Storage access of the server (task 16.1, ADR 0006): the second connection, opened under the storage role only, whose search path is the
// schema mothra. It never reads a view: the views go through the first connection (base.ts), under the view-limited role. The two pools
// never share a role nor a secret; the secret comes from the configuration module, as a function, and is never logged.
import pg from "pg";

import { BaseIndisponible } from "./acces.ts";
import type { Configuration } from "../config/index.ts";
import type { Contest, ContestClosingCause, TexteLibre } from "@mothra/contract";
import { FicheDejaPubliee, LIMITE_LISTE_FICHES, SheetNoLongerPublished } from "../fiches/depot.ts";
import { reglagesDeRelease } from "@mothra/contract/big-room";
import type { Iteration } from "@mothra/contract/big-room";
import type { DeclarationStockee, DepotReach } from "../reach/depot.ts";
import type { SmallNumbersStorage } from "../small-numbers/storage.ts";
import type { CalendrierAEnregistrer, DepotBigRoom, EvenementStocke, ReleaseStockee } from "../big-room/depot.ts";
import { NomDejaUtilise } from "../organisation/depot.ts";
import { drawTeamNumbers } from "../organisation/drawTeamNumbers.ts";
import type { DepotOrganisation, OrganisationStockee, ProduitStocke } from "../organisation/depot.ts";
import type { CompteStocke, ContenuFige, DepotComptes, DepotContests, SheetStore, SheetListFilter, DepotSeuils, DepotUtilisateurs, FicheListee, FicheStockee, SeuilStocke } from "../fiches/depot.ts";

// Thrown by the storage when an entry of the threshold history is given without the role of its author (R-20261116-52): a code, no detail.
export class RoleRequis extends Error {
  readonly code = "ROLE_REQUIRED";
  constructor() {
    super("role required");
    this.name = "RoleRequis";
  }
}

// Upper bound of one query (milliseconds), set on the session by the driver.
export const DELAI_REQUETE_STOCKAGE_MS = 5000;

// The access the start-up holds (the test doubles of the start-up give only these two methods); the thresholds and the sheets come with
// `AccesStockageComplet`.
export interface AccesStockageComplet extends AccesStockage, DepotContests, DepotSeuils, SheetStore, DepotUtilisateurs, DepotComptes, DepotBigRoom, DepotOrganisation {}

// The releases of the big room planning read at once, newest first (task 3.6): a safe bound, the list is the organiser's own.
const LIMITE_RELEASES = 200;
const MOTIF_RELEASE = /^[0-9]{1,18}$/;

// A release with the dates in force (the latest recorded) and its iterations in order; `SQL_RELEASES` takes an optional identifier ($1, null for all) and the
// bound of the list ($2). The filtered form (`SQL_RELEASES_FILTREES`, mothra-bigroom-slice-g-fixes D1) filters by what the read needs and applies no recency bound
// when $2 is null: $3 keeps the releases that start after that date (the earliest first), $4 and $5 keep those whose dates overlap [$5, $4] (a year).
function sqlReleases(filtre: boolean): string {
  return (
  "SELECT r.id::text AS id, to_char(d.starts_on, 'YYYY-MM-DD') AS debut, to_char(d.ends_on, 'YYYY-MM-DD') AS fin, " +
  "COALESCE(json_agg(json_build_object('debut', to_char(i.starts_on, 'YYYY-MM-DD'), 'fin', to_char(i.ends_on, 'YYYY-MM-DD')) ORDER BY i.iteration_no) " +
  "FILTER (WHERE i.id IS NOT NULL), '[]'::json) AS iterations, " +
  // Need 1b: the display name in force (the latest recorded, null for a release of need 1a), the value streams and the teams kept at creation, and the product
  // they belong to (null while the release holds none).
  "(SELECT n.name FROM big_room_release_names n WHERE n.release_id = r.id ORDER BY n.id DESC LIMIT 1) AS name, " +
  "(SELECT v.product_id::text FROM big_room_release_value_streams rv JOIN value_streams v ON v.id = rv.value_stream_id WHERE rv.release_id = r.id ORDER BY rv.id LIMIT 1) AS product_id, " +
  "COALESCE((SELECT json_agg(rv.value_stream_id::text ORDER BY rv.value_stream_id) FROM big_room_release_value_streams rv WHERE rv.release_id = r.id), '[]'::json) AS value_stream_ids, " +
  "COALESCE((SELECT json_agg(rt.team_id ORDER BY rt.team_id) FROM big_room_release_teams rt WHERE rt.release_id = r.id), '[]'::json) AS teams " +
  "FROM big_room_releases r " +
  "JOIN LATERAL (SELECT * FROM big_room_release_dates WHERE release_id = r.id ORDER BY id DESC LIMIT 1) d ON true " +
  "LEFT JOIN big_room_iteration_dates i ON i.release_dates_id = d.id " +
  "WHERE ($1::bigint IS NULL OR r.id = $1::bigint) " +
  (filtre ? "AND ($3::date IS NULL OR d.starts_on > $3::date) AND ($4::date IS NULL OR d.starts_on <= $4::date) AND ($5::date IS NULL OR d.ends_on >= $5::date) " : "") +
  "GROUP BY r.id, d.id, d.starts_on, d.ends_on ORDER BY " +
  (filtre ? "CASE WHEN $3::date IS NOT NULL THEN d.starts_on END ASC, " : "") +
  "r.id DESC LIMIT $2"
  );
}
const SQL_RELEASES = sqlReleases(false);
const SQL_RELEASES_FILTREES = sqlReleases(true);

function releaseDeLigne(ligne: Record<string, unknown>): ReleaseStockee {
  return {
    id: String(ligne.id),
    debut: String(ligne.debut),
    fin: String(ligne.fin),
    iterations: ligne.iterations as Iteration[],
    name: typeof ligne.name === "string" ? ligne.name : null,
    productId: typeof ligne.product_id === "string" ? ligne.product_id : null,
    valueStreamIds: (ligne.value_stream_ids as string[] | null) ?? [],
    teams: (ligne.teams as string[] | null) ?? [],
  };
}

// The fault of the database as the log keeps it (BR50): the SQLSTATE only, never the message (it may hold a value).
function indisponible(erreur: unknown): BaseIndisponible {
  const code = typeof erreur === "object" && erreur !== null ? (erreur as { code?: unknown }).code : undefined;
  return new BaseIndisponible(typeof code === "string" ? code : undefined);
}

// The display name, the value streams and the teams of a release (insert only, dated by the table), inside the caller's transaction.
async function enregistrerChoix(client: pg.PoolClient, idRelease: string, entree: CalendrierAEnregistrer): Promise<void> {
  await client.query("INSERT INTO big_room_release_names (release_id, name, recorded_by) VALUES ($1, $2, $3)", [idRelease, entree.name, entree.role]);
  if (entree.choix === undefined) return;
  await client.query("INSERT INTO big_room_release_value_streams (release_id, value_stream_id) SELECT $1::bigint, unnest($2::bigint[])", [idRelease, [...entree.choix.valueStreamIds]]);
  if (entree.choix.equipes.length > 0) {
    await client.query("INSERT INTO big_room_release_teams (release_id, team_id) SELECT $1::bigint, unnest($2::text[])", [idRelease, [...entree.choix.equipes]]);
  }
}

// A name taken by a concurrent write (unique index of the active names): the name is in use; any other fault is the storage unavailable.
function nomOuIndisponible(erreur: unknown): Error {
  return typeof erreur === "object" && erreur !== null && (erreur as { code?: unknown }).code === "23505" ? new NomDejaUtilise() : new BaseIndisponible();
}

// The identifier of a product or value stream of the organisation tables (bigint): anything else is an unknown one, never a query.
const MOTIF_NUMERO = /^[0-9]{1,18}$/;
const PRODUIT_SQL = "SELECT p.id::text AS pid, p.name AS pname, p.retired AS pretired, v.id::text AS vid, v.name AS vname, v.retired AS vretired FROM products p LEFT JOIN value_streams v ON v.product_id = p.id ORDER BY p.id, v.id";

// The same releases with their latest event date and the model copied into them (mothra-bigroom-event-plan, tasks 4.4 and 4.6); same parameters as SQL_RELEASES.
function sqlEvenements(sqlLesReleases: string): string {
  return (
  "SELECT x.*, " +
  "(SELECT to_char(e.event_on, 'YYYY-MM-DD') FROM big_room_event_dates e WHERE e.release_id = x.id::bigint ORDER BY e.id DESC LIMIT 1) AS date_evenement, " +
  "(SELECT count(*)::int FROM big_room_event_dates e WHERE e.release_id = x.id::bigint) AS nb_dates, " +
  "(SELECT m.model FROM big_room_release_models m WHERE m.release_id = x.id::bigint) AS modele " +
  "FROM (" + sqlLesReleases + ") x ORDER BY x.id::bigint DESC"
  );
}
const SQL_EVENEMENTS = sqlEvenements(SQL_RELEASES);
const SQL_EVENEMENTS_FILTRES = sqlEvenements(SQL_RELEASES_FILTREES);

function evenementDeLigne(ligne: Record<string, unknown>): EvenementStocke {
  const modele = ligne.modele;
  return {
    release: releaseDeLigne(ligne),
    dateEvenement: typeof ligne.date_evenement === "string" ? ligne.date_evenement : null,
    modele: modele !== null && typeof modele === "object" ? (modele as Record<string, unknown>) : null,
    ...(typeof ligne.nb_dates === "number" ? { sequence: Math.max(0, ligne.nb_dates - 1) } : {}),
  };
}

// The copy of the model into a release, posed once (a second copy is never written), inside the caller's transaction.
async function copierModele(client: pg.PoolClient, idRelease: string, modele: Record<string, unknown>, role: string): Promise<void> {
  await client.query("INSERT INTO big_room_release_models (release_id, model, recorded_by) VALUES ($1, $2::jsonb, $3) ON CONFLICT (release_id) DO NOTHING", [idRelease, JSON.stringify(modele), role]);
}

// The dates of a release, recorded as a new row and its iterations (insert only), inside the caller's transaction.
async function enregistrerDates(client: pg.PoolClient, idRelease: string, entree: CalendrierAEnregistrer): Promise<void> {
  const ordre = [...entree.iterations].sort((a, b) => (a.debut < b.debut ? -1 : a.debut > b.debut ? 1 : 0));
  const dates = await client.query(
    "INSERT INTO big_room_release_dates (release_id, starts_on, ends_on, recorded_by) VALUES ($1, $2, $3, $4) RETURNING id",
    [idRelease, entree.debut, entree.fin, entree.role],
  );
  const idDates = String((dates.rows[0] as { id: string }).id);
  await client.query(
    "INSERT INTO big_room_iteration_dates (release_dates_id, iteration_no, starts_on, ends_on) SELECT $1::bigint, t.n, t.d, t.f FROM unnest($2::int[], $3::date[], $4::date[]) AS t(n, d, f)",
    [idDates, ordre.map((_, k) => k + 1), ordre.map((i) => i.debut), ordre.map((i) => i.fin)],
  );
}

// The pattern of an identifier of `mothra.users` (migration 0024): a malformed identifier never reaches a query.
const MOTIF_IDENTIFIANT = /^[a-z0-9][a-z0-9_-]{0,63}$/;

// The account rows: `roles` comes back as an array of text (sorted by the query), `admin` is held in it.
function compteDeLigne(id: string, roles: unknown): CompteStocke {
  const liste = Array.isArray(roles) ? roles.map(String) : [];
  return { id, roles: liste, admin: liste.includes("admin") };
}

export interface AccesStockage {
  // The role of the session, to check which connection is open. Any failure of the database gives BaseIndisponible, without detail.
  roleCourant(): Promise<string>;
  fermer(): Promise<void>;
}

export function parametresStockage(config: Configuration): pg.PoolConfig {
  return {
    host: config.stockage.hote,
    port: config.stockage.port,
    database: config.stockage.nom,
    user: config.stockage.utilisateur,
    password: config.stockage.motDePasse,
    options: "-c search_path=mothra",
    statement_timeout: DELAI_REQUETE_STOCKAGE_MS,
    max: 2,
    connectionTimeoutMillis: 3000,
    idleTimeoutMillis: 10000,
  };
}

// The pool opens its connections lazily, on the first query: creating the access object is not a connection.
// `equipesVues`: the teams seen in the import (opaque identifiers), given by the caller: the storage reads no view and names no flow object (invariant 1); without
// it the list is empty. The server gives it the list read at the start from the views it already serves (`avecEquipes`, demarrage.ts).
export function creerAccesStockage(config: Configuration, equipesVues: () => Promise<string[]> = async () => []): AccesStockageComplet & DepotReach & SmallNumbersStorage {
  const pool = new pg.Pool(parametresStockage(config));
  // An idle client failing must never crash the process nor print the driver's message.
  pool.on("error", () => {});
  return {
    async roleCourant(): Promise<string> {
      try {
        const resultat = await pool.query("SELECT current_user AS role");
        return String((resultat.rows[0] as { role: string }).role);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The threshold history, insertion and reading only (the role has no update and no delete on it). Parameters only, no text built from a value.
    async seuils(): Promise<SeuilStocke[]> {
      try {
        const resultat = await pool.query(
          "SELECT threshold_code AS code, value::float8 AS value, to_char(set_on, 'YYYY-MM-DD') AS \"setOn\", set_by AS \"setBy\" FROM threshold_history ORDER BY set_on, id",
        );
        return resultat.rows as SeuilStocke[];
      } catch {
        throw new BaseIndisponible();
      }
    },
    async ajouterSeuil(seuil: SeuilStocke): Promise<void> {
      // The role is mandatory (design L2, L7; decisions R-20261116-23 and R-20261116-52): an entry without it is refused with a code before any
      // connection and nothing is written. The old rows at `not_recorded` stay readable; only the write without a role is refused.
      if ((seuil as Partial<SeuilStocke>).setByRole !== "author") {
        throw new RoleRequis();
      }
      try {
        await pool.query("INSERT INTO threshold_history (threshold_code, value, set_on, set_by, set_by_role) VALUES ($1, $2, $3, $4, $5)", [
          seuil.code,
          seuil.value,
          seuil.setOn,
          seuil.setBy,
          seuil.setByRole,
        ]);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The sheets (task 18.1, migrations 0024 and 0027). Parameters only. Any failure of the database, a refused value included, gives
    // BaseIndisponible without detail: the request forms are checked before (request schema), so a refusal here is a fault.
    async creer(entree: Parameters<SheetStore["creer"]>[0]): Promise<string> {
      try {
        const resultat = await pool.query(
          "INSERT INTO sheets (kind, scope, data_date, management_question, effect_text, effect_lang, cause_text, cause_lang, created_by, replaces) " +
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::bigint) RETURNING id::text AS id",
          [
            entree.chart,
            entree.scope,
            entree.dataDate,
            entree.managementQuestion ?? null,
            entree.effect?.text ?? null,
            entree.effect?.lang ?? null,
            entree.cause?.text ?? null,
            entree.cause?.lang ?? null,
            entree.createdBy,
            entree.replaces ?? null,
          ],
        );
        return String((resultat.rows[0] as { id: string }).id);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The sheets of one state (A-04): identifier, kind, scope, data date, state; the newest first, bounded unless `limit` is null (`LIMIT NULL`). Parameters only; the state is one of
    // the three of the table (the route checks it before). No written text and no published content is read. The order names the column
    // (`sheets.id`): a bare `id` would sort on the text alias of the output, "9" after "10" (tests/db/test_mothra_liste_fiches.py).
    async lister(etat: Parameters<SheetStore["lister"]>[0], limit: number | null = LIMITE_LISTE_FICHES, filter: SheetListFilter = {}): Promise<FicheListee[]> {
      // The published sheets of one kind: by data date, then by publication (R-1112); every other list: by creation.
      const byDate = etat === "published" && filter.chart !== undefined;
      const order = byDate ? "sheets.data_date DESC, (SELECT max(p.published_at) FROM published_versions p WHERE p.sheet_id = sheets.id) DESC NULLS LAST, sheets.id DESC" : "sheets.id DESC";
      try {
        const resultat = await pool.query(
          "SELECT id::text AS id, kind, scope, to_char(data_date, 'YYYY-MM-DD') AS data_date, state FROM sheets " +
            `WHERE state = $1 AND ($3::text IS NULL OR kind::text = $3) AND ($4::text[] IS NULL OR kind::text = ANY($4)) ORDER BY ${order} LIMIT $2`,
          [etat, limit, filter.chart ?? null, filter.openCharts ?? null],
        );
        return (resultat.rows as Array<Record<string, unknown>>).map((ligne) => ({
          id: String(ligne.id),
          chart: String(ligne.kind),
          scope: String(ligne.scope),
          dataDate: String(ligne.data_date),
          state: ligne.state as FicheListee["state"],
        }));
      } catch {
        throw new BaseIndisponible();
      }
    },
    async lire(id: string): Promise<FicheStockee | null> {
      // An identifier that is not a number is an unknown sheet, never a query.
      if (!/^[0-9]{1,18}$/.test(id)) return null;
      try {
        const resultat = await pool.query(
          "SELECT s.id::text AS id, s.kind, s.scope, to_char(s.data_date, 'YYYY-MM-DD') AS data_date, s.state, s.management_question, " +
            "s.effect_text, s.effect_lang, s.cause_text, s.cause_lang, s.created_by, s.reviewed_by, s.replaces::text AS replaces, " +
            "v.version, v.content, v.fingerprint, v.published_by, to_char(v.published_at, 'YYYY-MM-DD') AS published_on " +
            "FROM sheets s LEFT JOIN LATERAL (SELECT * FROM published_versions p WHERE p.sheet_id = s.id ORDER BY p.version DESC LIMIT 1) v ON true " +
            "WHERE s.id = $1",
          [id],
        );
        const ligne = resultat.rows[0] as Record<string, unknown> | undefined;
        return ligne === undefined ? null : ficheDeLigne(ligne);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The day the sheet was created, `created_at` of the table (task 18.4, Q8): the first reading of its data.
    async creeeLe(id: string): Promise<string | null> {
      if (!/^[0-9]{1,18}$/.test(id)) return null;
      try {
        const resultat = await pool.query("SELECT to_char(created_at, 'YYYY-MM-DD') AS created_on FROM sheets WHERE id = $1", [id]);
        const ligne = resultat.rows[0] as { created_on: string } | undefined;
        return ligne === undefined ? null : ligne.created_on;
      } catch {
        throw new BaseIndisponible();
      }
    },
    // Only the fields given change (COALESCE keeps the others); a draft only. A text and its language move together (the table checks it).
    async modifier(id: string, changement: Parameters<SheetStore["modifier"]>[1]): Promise<void> {
      try {
        await pool.query(
          "UPDATE sheets SET management_question = COALESCE($2, management_question), " +
            "effect_text = COALESCE($3, effect_text), effect_lang = COALESCE($4, effect_lang), " +
            "cause_text = COALESCE($5, cause_text), cause_lang = COALESCE($6, cause_lang), updated_at = now() " +
            "WHERE id = $1 AND state = 'draft'",
          [
            id,
            changement.managementQuestion ?? null,
            changement.effect?.text ?? null,
            changement.effect?.lang ?? null,
            changement.cause?.text ?? null,
            changement.cause?.lang ?? null,
          ],
        );
      } catch {
        throw new BaseIndisponible();
      }
    },
    // Whether the pseudonymous identifier is a user of the application. A malformed identifier never reaches the query.
    async utilisateurExiste(id: string): Promise<boolean> {
      if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(id)) return false;
      try {
        const resultat = await pool.query("SELECT 1 FROM users WHERE id = $1", [id]);
        return resultat.rows.length > 0;
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The roles of a user (design L2, L4): one query, sorted. A malformed identifier never reaches the query.
    async rolesDe(id: string): Promise<string[]> {
      if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(id)) return [];
      try {
        const resultat = await pool.query("SELECT role FROM user_roles WHERE user_id = $1 ORDER BY role", [id]);
        return (resultat.rows as Array<{ role: string }>).map((ligne) => String(ligne.role));
      } catch {
        throw new BaseIndisponible();
      }
    },
    // Whether the user holds the stored role `admin` (design L5).
    async estAdministrateur(id: string): Promise<boolean> {
      if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(id)) return false;
      try {
        const resultat = await pool.query("SELECT 1 FROM user_roles WHERE user_id = $1 AND role = 'admin'", [id]);
        return resultat.rows.length > 0;
      } catch {
        throw new BaseIndisponible();
      }
    },
    // --- comptes : début ---
    // The accounts (design L8, task 9.1): the only statements the account routes cause, on `users` and `user_roles` and no other table. Parameters
    // only. Any failure of the database, a refused value included, gives BaseIndisponible without detail: the request forms are checked before.
    // The neutral order of the identifier is the order of the code units (collation "C"), never the collation of the database.
    async listerComptes(): Promise<CompteStocke[]> {
      try {
        const resultat = await pool.query(
          "SELECT u.id, COALESCE(array_agg(r.role ORDER BY r.role) FILTER (WHERE r.role IS NOT NULL), '{}') AS roles " +
            'FROM users u LEFT JOIN user_roles r ON r.user_id = u.id GROUP BY u.id ORDER BY u.id COLLATE "C"',
        );
        return (resultat.rows as Array<{ id: string; roles: unknown }>).map((ligne) => compteDeLigne(String(ligne.id), ligne.roles));
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The user and its roles in one transaction; an existing identifier ends the transaction with nothing written (null).
    async creerCompte(id: string, roles: readonly string[]): Promise<CompteStocke | null> {
      if (!MOTIF_IDENTIFIANT.test(id)) return null;
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        const cree = await client.query("INSERT INTO users (id) VALUES ($1) ON CONFLICT (id) DO NOTHING RETURNING id", [id]);
        if (cree.rows.length === 0) {
          await client.query("ROLLBACK");
          return null;
        }
        const grantables = [...new Set(roles)].filter((role) => role !== "admin").sort();
        await client.query("INSERT INTO user_roles (user_id, role) SELECT $1::text, unnest($2::text[])", [id, grantables]);
        await client.query("COMMIT");
        return compteDeLigne(id, grantables);
      } catch {
        await client.query("ROLLBACK").catch(() => {});
        throw new BaseIndisponible();
      } finally {
        client.release();
      }
    },
    // The grantable roles are replaced in one transaction under the row lock of the user; the `admin` row is never touched (a delete and an insert,
    // the table has no update). No user, no write (null).
    async definirRoles(id: string, roles: readonly string[]): Promise<CompteStocke | null> {
      if (!MOTIF_IDENTIFIANT.test(id)) return null;
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        const present = await client.query("SELECT 1 FROM users WHERE id = $1 FOR UPDATE", [id]);
        if (present.rows.length === 0) {
          await client.query("ROLLBACK");
          return null;
        }
        const grantables = [...new Set(roles)].filter((role) => role !== "admin").sort();
        await client.query("DELETE FROM user_roles WHERE user_id = $1 AND role <> 'admin'", [id]);
        await client.query("INSERT INTO user_roles (user_id, role) SELECT $1::text, unnest($2::text[])", [id, grantables]);
        const apres = await client.query("SELECT role FROM user_roles WHERE user_id = $1 ORDER BY role", [id]);
        await client.query("COMMIT");
        return compteDeLigne(id, (apres.rows as Array<{ role: string }>).map((ligne) => ligne.role));
      } catch {
        await client.query("ROLLBACK").catch(() => {});
        throw new BaseIndisponible();
      } finally {
        client.release();
      }
    },
    // The user is deleted and its roles cascade; the administrator is refused here and, whatever the caller, by the trigger of the table
    // (ADMIN_PROTECTED), so that a race cannot delete it. The sheets, the frozen versions and the history keep the copied identifier.
    async supprimerCompte(id: string): Promise<"deleted" | "unknown" | "admin_protected"> {
      if (!MOTIF_IDENTIFIANT.test(id)) return "unknown";
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        const present = await client.query("SELECT 1 FROM users WHERE id = $1 FOR UPDATE", [id]);
        if (present.rows.length === 0) {
          await client.query("ROLLBACK");
          return "unknown";
        }
        const admin = await client.query("SELECT 1 FROM user_roles WHERE user_id = $1 AND role = 'admin'", [id]);
        if (admin.rows.length > 0) {
          await client.query("ROLLBACK");
          return "admin_protected";
        }
        await client.query("DELETE FROM users WHERE id = $1", [id]);
        await client.query("COMMIT");
        return "deleted";
      } catch (erreur) {
        await client.query("ROLLBACK").catch(() => {});
        if (erreur instanceof Error && /ADMIN_PROTECTED/.test(erreur.message)) return "admin_protected";
        throw new BaseIndisponible();
      } finally {
        client.release();
      }
    },
    // --- comptes : fin ---
    async relire(id: string, reviewer: string, read?: Parameters<SheetStore["relire"]>[2]): Promise<boolean> {
      try {
        // The content read is compared by the UPDATE itself, so a change made between the reading and this write is not reviewed.
        const written = await pool.query(
          "UPDATE sheets SET state = 'reviewed', reviewed_by = $2, updated_at = now() WHERE id = $1 AND state = 'draft' " +
            "AND ($3::text IS NULL OR (management_question::text = $3 AND effect_text = $4 AND effect_lang::text = $5 AND cause_text = $6 AND cause_lang::text = $7))",
          [id, reviewer, read?.managementQuestion ?? null, read?.effect.text ?? null, read?.effect.lang ?? null, read?.cause.text ?? null, read?.cause.lang ?? null],
        );
        return written.rowCount !== 0;
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The freeze: the next version of the sheet is inserted (insert only, never changed) and the state becomes `published`, in one transaction.
    async publier(id: string, entree: Parameters<SheetStore["publier"]>[1]): Promise<{ version: number; publishedOn: string }> {
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        // The state is checked again here, under the row lock of this UPDATE: only a reviewed sheet is frozen, and two requests cannot both
        // freeze it. No row: the sheet was published (or changed) in between, the transaction ends and the route answers VERSION_FROZEN.
        const etat = await client.query("UPDATE sheets SET state = 'published', updated_at = now() WHERE id = $1 AND state = 'reviewed' RETURNING id", [id]);
        if (etat.rows.length === 0) {
          await client.query("ROLLBACK");
          throw new FicheDejaPubliee();
        }
        const inseree = await client.query(
          "INSERT INTO published_versions (sheet_id, version, content, fingerprint, published_by) " +
            "SELECT $1::bigint, COALESCE($5::integer, COALESCE(MAX(version), 0) + 1), $2::jsonb, $3::text, $4::text FROM published_versions WHERE sheet_id = $1::bigint " +
            "RETURNING version, to_char(published_at, 'YYYY-MM-DD') AS published_on",
          [id, JSON.stringify(entree.content), entree.fingerprint, entree.publishedBy, entree.version ?? null],
        );
        // A correction, in the same transaction: the former sheet becomes `replaced` and its open contests are closed by it. No row: another
        // correction was published first.
        if (entree.replaces !== undefined) {
          const former = await client.query("UPDATE sheets SET state = 'replaced', updated_at = now() WHERE id = $1 AND state = 'published' RETURNING id", [entree.replaces]);
          if (former.rows.length === 0) {
            await client.query("ROLLBACK");
            throw new SheetNoLongerPublished();
          }
          await client.query(
            "INSERT INTO contest_closings (contest_id, cause) SELECT c.id, 'corrected' FROM contests c " +
              "WHERE c.sheet_id = $1 AND NOT EXISTS (SELECT 1 FROM contest_closings x WHERE x.contest_id = c.id)",
            [entree.replaces],
          );
        }
        await client.query("COMMIT");
        const ligne = inseree.rows[0] as { version: number; published_on: string };
        return { version: Number(ligne.version), publishedOn: ligne.published_on };
      } catch (erreur) {
        if (erreur instanceof FicheDejaPubliee || erreur instanceof SheetNoLongerPublished) throw erreur;
        await client.query("ROLLBACK").catch(() => {});
        throw new BaseIndisponible();
      } finally {
        client.release();
      }
    },
    // The contests (mothra-slice-2, migration 0061): insert only, a closing being a row of its own. Parameters only.
    async addContest(entry: Parameters<DepotContests["addContest"]>[0]): Promise<Contest> {
      let row: { id: string; date: string } | undefined;
      try {
        // One statement: the sheet is still the published one, checked under a share lock that the publication of a correction waits for.
        const result = await pool.query(
          "INSERT INTO contests (sheet_id, version, contester, contester_role, reason, body) " +
            "SELECT id, $2::integer, $3::text, $4::text, $5::text, $6::text FROM sheets WHERE id = $1::bigint AND state = 'published' FOR SHARE " +
            "RETURNING id::text AS id, to_char(created_at, 'YYYY-MM-DD') AS date",
          [entry.sheet, entry.version, entry.contester, entry.role, entry.reason, entry.text],
        );
        row = result.rows[0] as { id: string; date: string } | undefined;
      } catch {
        throw new BaseIndisponible();
      }
      if (row === undefined) throw new SheetNoLongerPublished();
      return { id: row.id, date: row.date, contester: entry.contester, role: entry.role, reason: entry.reason, text: entry.text };
    },
    async listContests(sheet: string): Promise<Contest[]> {
      if (!/^[0-9]{1,18}$/.test(sheet)) return [];
      try {
        const result = await pool.query(
          "SELECT c.id::text AS id, c.contester, c.contester_role AS role, c.reason, c.body AS text, to_char(c.created_at, 'YYYY-MM-DD') AS date, x.cause " +
            "FROM contests c LEFT JOIN contest_closings x ON x.contest_id = c.id WHERE c.sheet_id = $1 ORDER BY c.id",
          [sheet],
        );
        return (result.rows as Array<Contest & { cause: Contest["closedCause"] | null }>).map(({ cause, ...contest }) => (cause ? { ...contest, closedCause: cause } : contest));
      } catch {
        throw new BaseIndisponible();
      }
    },
    async closeContest(id: string, cause: ContestClosingCause): Promise<boolean> {
      try {
        const result = await pool.query("INSERT INTO contest_closings (contest_id, cause) VALUES ($1, $2) ON CONFLICT (contest_id) DO NOTHING RETURNING contest_id", [id, cause]);
        return result.rows.length > 0;
      } catch {
        throw new BaseIndisponible();
      }
    },
    // --- big room : début ---
    // The release calendar of the big room planning (mothra-bigroom-release-calendar, tasks 3.5 and 3.6): the tables `big_room_*` (insert only) and a
    // read of `organisation_settings`, never written here (its writer is the later administration change, BR48). Parameters only. Any failure of the
    // database gives BaseIndisponible without detail: the calendar is checked by the route before.
    async lireReleases(apresLe?: string): Promise<ReleaseStockee[]> {
      try {
        // With a date: the release that starts the earliest after it, whatever its age (no recency bound, mothra-bigroom-slice-g-fixes D1).
        const resultat = apresLe === undefined ? await pool.query(SQL_RELEASES, [null, LIMITE_RELEASES]) : await pool.query(SQL_RELEASES_FILTREES, [null, 1, apresLe, null, null]);
        return (resultat.rows as Array<Record<string, unknown>>).map(releaseDeLigne);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // One release by its identifier: the list above is bounded to the newest, an older release is still read here. An identifier that is not a number is unknown.
    async lireRelease(id: string): Promise<ReleaseStockee | null> {
      if (!MOTIF_RELEASE.test(id)) return null;
      try {
        const resultat = await pool.query(SQL_RELEASES, [id, 1]);
        const ligne = (resultat.rows as Array<Record<string, unknown>>)[0];
        return ligne === undefined ? null : releaseDeLigne(ligne);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The release, the copy of the settings in force (neutral defaults for a value not stored) and its first dates, in one transaction.
    async creerRelease(entree: CalendrierAEnregistrer): Promise<ReleaseStockee> {
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        const reglages = (
          await client.query(
            "SELECT size_s_value::float8 AS s, size_m_value::float8 AS m, size_l_value::float8 AS l, default_load_threshold::float8 AS seuil FROM organisation_settings LIMIT 1",
          )
        ).rows[0] as { s: number | null; m: number | null; l: number | null; seuil: number | null } | undefined;
        const choisis = reglagesDeRelease(reglages);
        const cree = await client.query(
          "INSERT INTO big_room_releases (size_s, size_m, size_l, load_threshold, created_by) VALUES ($1, $2, $3, $4, $5) RETURNING id::text AS id",
          [
            choisis.tailleS,
            choisis.tailleM,
            choisis.tailleL,
            choisis.seuilDeCharge,
            entree.role,
          ],
        );
        const id = String((cree.rows[0] as { id: string }).id);
        await enregistrerDates(client, id, entree);
        await enregistrerChoix(client, id, entree);
        if (entree.modele !== undefined) await copierModele(client, id, entree.modele, entree.role);
        const relue = await client.query(SQL_RELEASES, [id, 1]);
        await client.query("COMMIT");
        return releaseDeLigne(relue.rows[0] as Record<string, unknown>);
      } catch (erreur) {
        await client.query("ROLLBACK").catch(() => {});
        throw indisponible(erreur);
      } finally {
        client.release();
      }
    },
    async modifierRelease(id: string, entree: CalendrierAEnregistrer): Promise<ReleaseStockee | null> {
      // An identifier that is not a number is an unknown release, never a query.
      if (!MOTIF_RELEASE.test(id)) return null;
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        // No row lock: the storage role holds no UPDATE on the insert-only tables (FOR SHARE needs it), and nothing deletes a release.
        const presente = await client.query("SELECT 1 FROM big_room_releases WHERE id = $1", [id]);
        if (presente.rows.length === 0) {
          await client.query("ROLLBACK");
          return null;
        }
        await enregistrerDates(client, id, entree);
        // The display name is a new dated row only when it changed (or when the release is completed): the earlier rows stay.
        const actuel = await client.query("SELECT name FROM big_room_release_names WHERE release_id = $1 ORDER BY id DESC LIMIT 1", [id]);
        if ((actuel.rows[0] as { name?: string } | undefined)?.name !== entree.name || entree.choix !== undefined) await enregistrerChoix(client, id, entree);
        const relue = await client.query(SQL_RELEASES, [id, 1]);
        await client.query("COMMIT");
        return releaseDeLigne(relue.rows[0] as Record<string, unknown>);
      } catch (erreur) {
        await client.query("ROLLBACK").catch(() => {});
        throw indisponible(erreur);
      } finally {
        client.release();
      }
    },
    // The event plan of the big room planning (mothra-bigroom-event-plan, tasks 4.4 and 4.6): the dated event dates and the copied models, insert only.
    async lireEvenement(id: string): Promise<EvenementStocke | null> {
      if (!MOTIF_RELEASE.test(id)) return null;
      try {
        const resultat = await pool.query(SQL_EVENEMENTS, [id, 1]);
        const ligne = resultat.rows[0] as Record<string, unknown> | undefined;
        return ligne === undefined ? null : evenementDeLigne(ligne);
      } catch {
        throw new BaseIndisponible();
      }
    },
    async lireEvenements(annee?: string): Promise<EvenementStocke[]> {
      try {
        // With a year: every release whose dates overlap it, whatever its age (no recency bound, mothra-bigroom-slice-g-fixes D1).
        const resultat =
          annee === undefined ? await pool.query(SQL_EVENEMENTS, [null, LIMITE_RELEASES]) : await pool.query(SQL_EVENEMENTS_FILTRES, [null, null, null, `${annee}-12-31`, `${annee}-01-01`]);
        return (resultat.rows as Array<Record<string, unknown>>).map(evenementDeLigne);
      } catch {
        throw new BaseIndisponible();
      }
    },
    async ecrireDateEvenement(id: string, date: string, role: "agile_lead", modeleEnVigueur: Record<string, unknown>): Promise<EvenementStocke | null> {
      if (!MOTIF_RELEASE.test(id)) return null;
      let client: pg.PoolClient;
      try {
        client = await pool.connect();
      } catch {
        throw new BaseIndisponible();
      }
      try {
        await client.query("BEGIN");
        const presente = await client.query("SELECT 1 FROM big_room_releases WHERE id = $1", [id]);
        if (presente.rows.length === 0) {
          await client.query("ROLLBACK");
          return null;
        }
        // A release created without a model receives the model in force once, here; a release that has its copy keeps it (the insert does nothing).
        await copierModele(client, id, modeleEnVigueur, role);
        await client.query("INSERT INTO big_room_event_dates (release_id, event_on, recorded_by) VALUES ($1, $2, $3)", [id, date, role]);
        const relue = await client.query(SQL_EVENEMENTS, [id, 1]);
        await client.query("COMMIT");
        return evenementDeLigne(relue.rows[0] as Record<string, unknown>);
      } catch {
        await client.query("ROLLBACK").catch(() => {});
        throw new BaseIndisponible();
      } finally {
        client.release();
      }
    },
    // --- big room : fin ---
    // The small numbers setting (masking-optional D6): one row at most, updated in place. Any failure gives BaseIndisponible without detail.
    async readSmallNumbers() {
      try {
        const result = await pool.query("SELECT enabled, threshold FROM small_numbers");
        const row = result.rows[0] as { enabled: boolean; threshold: number } | undefined;
        return row === undefined ? null : { enabled: row.enabled, threshold: row.threshold };
      } catch {
        throw new BaseIndisponible();
      }
    },
    async writeSmallNumbers({ enabled, threshold }) {
      try {
        await pool.query(
          "WITH updated AS (UPDATE small_numbers SET enabled = $1, threshold = $2, changed_on = current_date RETURNING 1) " +
            "INSERT INTO small_numbers (enabled, threshold, changed_on) SELECT $1::boolean, $2::integer, current_date WHERE NOT EXISTS (SELECT 1 FROM updated)",
          [enabled, threshold],
        );
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The reach declarations (mothra-reach-by-release, D2): insert only. A release identifier that is not a number never reaches a query.
    async insererDeclaration(release, counts): Promise<{ declaredAt: string }> {
      if (!MOTIF_RELEASE.test(release)) throw new BaseIndisponible();
      try {
        const resultat = await pool.query(
          "INSERT INTO reach_declarations (release_id, solution, need, outcome) VALUES ($1::bigint, $2, $3, $4) RETURNING to_char(declared_at, 'YYYY-MM-DD') AS declared_at",
          [release, counts.solution, counts.need, counts.outcome],
        );
        return { declaredAt: String((resultat.rows[0] as { declared_at: string }).declared_at) };
      } catch {
        throw new BaseIndisponible();
      }
    },
    async lireDernieresDeclarations(releases): Promise<DeclarationStockee[]> {
      try {
        const resultat = await pool.query(
          "SELECT DISTINCT ON (release_id) release_id::text AS release, solution, need, outcome, to_char(declared_at, 'YYYY-MM-DD') AS declared_on " +
            "FROM reach_declarations WHERE release_id = ANY($1::bigint[]) ORDER BY release_id, declared_at DESC",
          [releases.filter((r) => MOTIF_RELEASE.test(r))],
        );
        return (resultat.rows as Array<Record<string, unknown>>).map((l) => ({
          release: String(l.release),
          solution: Number(l.solution),
          need: Number(l.need),
          outcome: Number(l.outcome),
          declaredAt: String(l.declared_on),
        }));
      } catch {
        throw new BaseIndisponible();
      }
    },
    // --- organisation : début ---
    // The organisation page of need 1b (task 3.17): the products, value streams and attachments of the teams, as current state (updated in place, nothing
    // deleted). The teams seen in the import: see `creerAccesStockage`. Parameters only; any failure gives BaseIndisponible without detail.
    async lireOrganisation(): Promise<OrganisationStockee> {
      try {
        const lignes = (await pool.query(PRODUIT_SQL)).rows as Array<Record<string, unknown>>;
        const rattachements = (await pool.query("SELECT team_id, value_stream_id::text AS vid FROM team_attachments")).rows as Array<{ team_id: string; vid: string }>;
        const produits = new Map<string, ProduitStocke>();
        for (const l of lignes) {
          const pid = String(l.pid);
          const produit = produits.get(pid) ?? { id: pid, name: String(l.pname), retired: l.pretired === true, valueStreams: [] };
          produits.set(pid, produit);
          if (l.vid !== null && l.vid !== undefined) {
            const vid = String(l.vid);
            produit.valueStreams.push({ id: vid, name: String(l.vname), retired: l.vretired === true, teams: rattachements.filter((r) => r.vid === vid).map((r) => r.team_id).sort() });
          }
        }
        return { produits: [...produits.values()], equipesVues: await equipesVues() };
      } catch (erreur) {
        throw erreur instanceof BaseIndisponible ? erreur : new BaseIndisponible();
      }
    },
    async creerProduit(name: string): Promise<string> {
      try {
        return String(((await pool.query("INSERT INTO products (name) VALUES ($1) RETURNING id::text AS id", [name])).rows[0] as { id: string }).id);
      } catch (erreur) {
        throw nomOuIndisponible(erreur);
      }
    },
    async renommerProduit(id: string, name: string): Promise<void> {
      if (!MOTIF_NUMERO.test(id)) return;
      try {
        await pool.query("UPDATE products SET name = $2 WHERE id = $1::bigint", [id, name]);
      } catch (erreur) {
        throw nomOuIndisponible(erreur);
      }
    },
    async retirerProduit(id: string): Promise<void> {
      if (!MOTIF_NUMERO.test(id)) return;
      try {
        await pool.query("UPDATE products SET retired = true WHERE id = $1::bigint", [id]);
      } catch {
        throw new BaseIndisponible();
      }
    },
    async creerValueStream(produitId: string, name: string): Promise<string> {
      if (!MOTIF_NUMERO.test(produitId)) throw new BaseIndisponible();
      try {
        return String(((await pool.query("INSERT INTO value_streams (product_id, name) VALUES ($1::bigint, $2) RETURNING id::text AS id", [produitId, name])).rows[0] as { id: string }).id);
      } catch (erreur) {
        throw nomOuIndisponible(erreur);
      }
    },
    async renommerValueStream(id: string, name: string): Promise<void> {
      if (!MOTIF_NUMERO.test(id)) return;
      try {
        await pool.query("UPDATE value_streams SET name = $2 WHERE id = $1::bigint", [id, name]);
      } catch (erreur) {
        throw nomOuIndisponible(erreur);
      }
    },
    async retirerValueStream(id: string): Promise<void> {
      if (!MOTIF_NUMERO.test(id)) return;
      try {
        await pool.query("UPDATE value_streams SET retired = true WHERE id = $1::bigint", [id]);
      } catch {
        throw new BaseIndisponible();
      }
    },
    // One row per team: attaching it again moves it.
    async rattacherEquipe(equipe: string, valueStreamId: string): Promise<void> {
      if (!MOTIF_NUMERO.test(valueStreamId)) throw new BaseIndisponible();
      try {
        await pool.query(
          "INSERT INTO team_attachments (team_id, value_stream_id) VALUES ($1, $2::bigint) ON CONFLICT (team_id) DO UPDATE SET value_stream_id = EXCLUDED.value_stream_id",
          [equipe, valueStreamId],
        );
      } catch {
        throw new BaseIndisponible();
      }
    },
    // The lasting team numbers (mothra-bigroom-team-labels, D2, D3): read, then, only when one is missing, one transaction under one lock that reads again
    // before it draws. The lock is on team_attachments because the role holds no UPDATE right on team_numbers (D1), which a self-conflicting mode needs;
    // this mode blocks neither the reads nor the writes of the attachments.
    async numerosEquipes(teams: readonly string[]): Promise<Map<string, number>> {
      const wanted = [...new Set(teams)];
      type Row = { team_id: string; number: number };
      const sql = "SELECT team_id, number FROM team_numbers";
      const pick = (stored: ReadonlyMap<string, number>) => new Map(wanted.map((team) => [team, stored.get(team)!]));
      const byTeam = (result: pg.QueryResult) => new Map((result.rows as Row[]).map((row) => [row.team_id, row.number]));
      let client: pg.PoolClient | undefined;
      try {
        const before = byTeam(await pool.query(sql));
        if (wanted.every((team) => before.has(team))) return pick(before);
        client = await pool.connect();
        await client.query("BEGIN");
        await client.query("LOCK TABLE team_attachments IN SHARE UPDATE EXCLUSIVE MODE");
        const stored = byTeam(await client.query(sql));
        const drawn = drawTeamNumbers(wanted.filter((team) => !stored.has(team)), Math.max(0, ...stored.values()));
        await client.query("INSERT INTO team_numbers (team_id, number) SELECT * FROM unnest($1::text[], $2::int[])", [[...drawn.keys()], [...drawn.values()]]);
        await client.query("COMMIT");
        return pick(new Map([...stored, ...drawn]));
      } catch {
        await client?.query("ROLLBACK").catch(() => {});
        throw new BaseIndisponible();
      } finally {
        client?.release();
      }
    },
    // --- organisation : fin ---
    async fermer(): Promise<void> {
      await pool.end();
    },
  };
}

// A row of the join: the sheet and its latest published version, when there is one.
function ficheDeLigne(l: Record<string, unknown>): FicheStockee {
  const texte = (t: unknown, lang: unknown): TexteLibre | undefined =>
    typeof t === "string" && (lang === "fr" || lang === "en") ? { text: t, lang } : undefined;
  const fiche: FicheStockee = {
    id: String(l.id),
    chart: String(l.kind),
    scope: String(l.scope ?? ""),
    dataDate: String(l.data_date ?? ""),
    state: l.state as FicheStockee["state"],
    managementQuestion: (l.management_question ?? undefined) as FicheStockee["managementQuestion"],
    effect: texte(l.effect_text, l.effect_lang),
    cause: texte(l.cause_text, l.cause_lang),
    createdBy: String(l.created_by),
    reviewedBy: typeof l.reviewed_by === "string" ? l.reviewed_by : undefined,
    ...(typeof l.replaces === "string" ? { replaces: l.replaces } : {}),
  };
  if (l.version !== null && l.version !== undefined) {
    fiche.published = {
      version: Number(l.version),
      content: l.content as ContenuFige,
      fingerprint: String(l.fingerprint),
      publishedBy: String(l.published_by),
      publishedOn: String(l.published_on),
    };
  }
  return fiche;
}
