// Task 11.1 of #714 (L8, L10, L11): the front of the local accounts. "My account" reads GET /api/me with the typed identifier; the sheet actions
// offered come from the contract's right function (roleAutorise), never from a component; the accounts entry and page exist only for the
// administrator; the page lists, creates, sets the grantable roles and deletes, every refusal translated; the note accounts.localNotice once.
// The server is a fake fetch with the rules of the account routes. No network, no database, no real account.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createElement as h } from "react";

import { ROLES_ATTRIBUABLES } from "@mothra/contract/roles";

import { Application, ecranDuHash } from "../src/Application.ts";
import { ADRESSE_COMPTES } from "../src/api/adresse.ts";
import { CLE_MOI, droitsDe, lireMoiHttp, optionsComptes, optionsMoi, sourceComptesHttp } from "../src/api/comptes.ts";
import type { Compte, Moi } from "../src/api/comptes.ts";
import type { SourceCycleFiche } from "../src/api/cycleFiche.ts";
import type { ReponseFiche } from "../src/api/fiche.ts";
import { optionsFiche } from "../src/api/ficheLecture.ts";
import { EN_TETE_UTILISATEUR } from "../src/api/http.ts";
import { ErreurApi } from "../src/api/vue.ts";
import { MonCompte } from "../src/composants/MonCompte.ts";
import { catalogues } from "../src/i18n/langue.ts";
import { PageComptes, actionsDeComptes } from "../src/pages/PageComptes.ts";
import { PageFiche } from "../src/pages/PageFiche.ts";
import { PageTableau } from "../src/pages/PageTableau.ts";
import { optionsLeadCycle } from "../src/api/leadCycle.ts";
import type { SourceLeadCycle } from "../src/api/leadCycle.ts";
import type { ReponseLeadCycle } from "@mothra/contract";
import { lignesLeadCycle, MODE_SYNTHETIQUE_NOMS, reponseServie } from "./reponses-contrat.ts";
import { cleErreur } from "../src/pages/PageSquelette.ts";
import { ficheH5 } from "./fiches-h5.ts";
import { rendre, texte as texteDuMarquage } from "./rendu.ts";
import { sources } from "./statique.ts";

const FRONT = new URL("..", import.meta.url).pathname;
const en = catalogues.en;
const fr = catalogues.fr;

const propre = (html: string): string => html.replaceAll("&#x27;", "'");
const texte = (html: string): string => propre(texteDuMarquage(html));
const json = (corps: unknown, statut = 200): Response => new Response(JSON.stringify(corps), { status: statut, headers: { "content-type": "application/json" } });
const nouveauClient = (): QueryClient => new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });

// ---- a fake server with the rules of the account routes (L8) ------------------------------------------------------------------------

class ServeurComptes {
  comptes = new Map<string, Compte>();
  appels: Array<{ methode: string; url: string; utilisateur: string | undefined; corps: unknown }> = [];

  constructor() {
    this.comptes.set("admin-a", { id: "admin-a", roles: ["admin"], admin: true });
    this.comptes.set("lead-a", { id: "lead-a", roles: ["agile_lead", "author"], admin: false });
    this.comptes.set("lead-b", { id: "lead-b", roles: ["agile_lead", "reviewer"], admin: false });
  }

  fetch: typeof fetch = async (entree, options = {}) => {
    const url = String(entree);
    const methode = options.method ?? "GET";
    const entetes = (options.headers ?? {}) as Record<string, string>;
    const utilisateur = entetes[EN_TETE_UTILISATEUR];
    const corps = options.body === undefined ? undefined : JSON.parse(String(options.body));
    this.appels.push({ methode, url, utilisateur, corps });
    if (utilisateur === undefined) return json({ error: "INVALID_REQUEST" }, 400);
    const appelant = this.comptes.get(utilisateur);
    if (appelant === undefined) return json({ error: "UNKNOWN_USER" }, 403);
    if (methode === "GET" && url === "/api/me") return json(appelant);
    if (!appelant.admin) return json({ error: "ROLE_REQUIRED" }, 403);
    if (methode === "GET" && url === "/api/accounts") return json({ accounts: [...this.comptes.values()].sort((a, b) => a.id.localeCompare(b.id)) });
    if (methode === "POST" && url === "/api/accounts") {
      if (corps.roles.includes("management")) return json({ error: "ROLE_REFUSED_IN_HYDRA" }, 422);
      if (this.comptes.has(corps.id)) return json({ error: "ACCOUNT_EXISTS" }, 409);
      const compte = { id: corps.id, roles: corps.roles, admin: false };
      this.comptes.set(corps.id, compte);
      return json(compte);
    }
    const un = /^\/api\/accounts\/([a-z0-9_-]+)(\/roles)?$/.exec(url);
    if (un === null) return json({ error: "NOT_FOUND" }, 404);
    const compte = this.comptes.get(un[1]);
    if (compte === undefined) return json({ error: "UNKNOWN_ACCOUNT" }, 404);
    if (methode === "PUT" && un[2] === "/roles") {
      if (corps.roles.includes("management")) return json({ error: "ROLE_REFUSED_IN_HYDRA" }, 422);
      compte.roles = compte.admin ? ["admin", ...corps.roles] : corps.roles;
      return json(compte);
    }
    if (methode === "DELETE") {
      if (compte.admin) return json({ error: "ADMIN_PROTECTED" }, 409);
      this.comptes.delete(compte.id);
      return json({ deleted: true });
    }
    return json({ error: "NOT_FOUND" }, 404);
  };
}

// ---- the catalogue ------------------------------------------------------------------------------------------------------------------

test("the codes and the labels of the accounts are the exact texts of L11, in both languages, and each code goes through the common path", () => {
  const attendus: Record<string, [string, string]> = {
    "error.UNKNOWN_ACCOUNT": ["This account does not exist.", "Ce compte n'existe pas."],
    "error.ACCOUNT_EXISTS": ["An account with this identifier already exists.", "Un compte porte déjà cet identifiant."],
    "error.ADMIN_PROTECTED": ["The administrator's account cannot be deleted.", "Le compte de l'administrateur ne peut pas être supprimé."],
    "error.IDENTIFIER_REFUSED": [
      "This identifier is refused: use a pseudonym, never a name or an address.",
      "Cet identifiant est refusé : utilisez un pseudonyme, jamais un nom ni une adresse.",
    ],
    "error.ROLE_REFUSED_IN_HYDRA": [
      "The Management role cannot be granted yet: it will come with the management screens.",
      "Le rôle Direction ne peut pas encore être attribué : il arrivera avec les écrans de direction.",
    ],
    "accounts.title": ["Accounts", "Comptes"],
    "accounts.localNotice": ["Roles guard against mistakes on this machine; they are not a protection.", "Les rôles évitent les erreurs sur ce poste ; ce ne sont pas une protection."],
  };
  for (const [cle, [anglais, francais]] of Object.entries(attendus)) {
    assert.equal(en[cle], anglais, cle);
    assert.equal(fr[cle], francais, cle);
  }
  for (const code of ["UNKNOWN_ACCOUNT", "ACCOUNT_EXISTS", "ADMIN_PROTECTED", "IDENTIFIER_REFUSED", "ROLE_REFUSED_IN_HYDRA"]) {
    assert.equal(cleErreur(code), "error." + code);
  }
  // No release name in the refusal of Management (L11).
  assert.doesNotMatch(en["error.ROLE_REFUSED_IN_HYDRA"] + fr["error.ROLE_REFUSED_IN_HYDRA"], /hydra|\bV\d/i);
});

// ---- the right function -------------------------------------------------------------------------------------------------------------

test("the actions offered come from roleAutorise: reviewer without author reviews and does not publish; the administrator manages accounts; nobody known-less does anything", () => {
  const relecteur = droitsDe({ id: "lead-b", roles: ["agile_lead", "reviewer"], admin: false });
  assert.equal(relecteur("review_sheet"), true);
  assert.equal(relecteur("publish_sheet"), false);
  assert.equal(relecteur("manage_accounts"), false);
  const auteur = droitsDe({ id: "lead-a", roles: ["agile_lead", "author"], admin: false });
  assert.equal(auteur("publish_sheet"), true);
  assert.equal(auteur("review_sheet"), false);
  const administrateur = droitsDe({ id: "admin-a", roles: ["admin"], admin: true });
  assert.equal(administrateur("manage_accounts"), true);
  assert.equal(administrateur("review_sheet"), false);
  // Holding the role without being the designated administrator is not enough.
  assert.equal(droitsDe({ id: "x", roles: ["admin"], admin: false })("manage_accounts"), false);
  const inconnu = droitsDe(undefined);
  for (const action of ["review_sheet", "publish_sheet", "manage_accounts", "create_sheet"] as const) assert.equal(inconnu(action), false, action);
});

// ---- GET /api/me --------------------------------------------------------------------------------------------------------------------

test("GET /api/me is read with the typed identifier; a refusal is a code of the catalogue, a malformed answer the internal error", async () => {
  const serveur = new ServeurComptes();
  assert.deepEqual(await lireMoiHttp(() => "lead-b", serveur.fetch), { id: "lead-b", roles: ["agile_lead", "reviewer"], admin: false });
  assert.deepEqual(serveur.appels.map((a) => [a.methode, a.url, a.utilisateur]), [["GET", "/api/me", "lead-b"]]);
  await assert.rejects(lireMoiHttp(() => "nobody", serveur.fetch), (e: unknown) => e instanceof ErreurApi && e.code === "UNKNOWN_USER");
  await assert.rejects(lireMoiHttp(() => undefined, serveur.fetch), (e: unknown) => e instanceof ErreurApi && e.code === "INVALID_REQUEST");
  const informe: typeof fetch = async () => json({ id: "lead-b", roles: ["emperor"], admin: false });
  await assert.rejects(lireMoiHttp(() => "lead-b", informe), (e: unknown) => e instanceof ErreurApi && e.code === "INTERNAL");
  const sansReseau: typeof fetch = async () => Promise.reject(new Error("offline"));
  await assert.rejects(lireMoiHttp(() => "lead-b", sansReseau), (e: unknown) => e instanceof ErreurApi && e.code === "SERVER_UNREACHABLE");
});

// ---- the client of the account routes -----------------------------------------------------------------------------------------------

test("the client lists, creates, sets the roles and deletes through the four routes of L8, with the caller's identifier", async () => {
  const serveur = new ServeurComptes();
  const source = sourceComptesHttp(() => "admin-a", serveur.fetch);
  assert.deepEqual((await source.lister()).map((c) => c.id), ["admin-a", "lead-a", "lead-b"]);
  assert.deepEqual(await source.creer("lead-c", ["reviewer"]), { ok: true });
  assert.deepEqual(await source.changerRoles("lead-c", ["author", "reviewer"]), { ok: true });
  assert.deepEqual(await source.supprimer("lead-c"), { ok: true });
  assert.deepEqual(
    serveur.appels.map((a) => [a.methode, a.url, a.utilisateur, a.corps]),
    [
      ["GET", "/api/accounts", "admin-a", undefined],
      ["POST", "/api/accounts", "admin-a", { id: "lead-c", roles: ["reviewer"] }],
      ["PUT", "/api/accounts/lead-c/roles", "admin-a", { roles: ["author", "reviewer"] }],
      ["DELETE", "/api/accounts/lead-c", "admin-a", undefined],
    ],
  );
});

test("each refusal of the account routes is kept as its code; an unknown code is the internal error; a list refusal is an ErreurApi", async () => {
  const serveur = new ServeurComptes();
  const admin = sourceComptesHttp(() => "admin-a", serveur.fetch);
  assert.deepEqual(await admin.creer("lead-a", ["author"]), { ok: false, code: "ACCOUNT_EXISTS" });
  assert.deepEqual(await admin.creer("lead-d", ["management"]), { ok: false, code: "ROLE_REFUSED_IN_HYDRA" });
  assert.deepEqual(await admin.changerRoles("ghost", ["author"]), { ok: false, code: "UNKNOWN_ACCOUNT" });
  assert.deepEqual(await admin.supprimer("admin-a"), { ok: false, code: "ADMIN_PROTECTED" });
  const identifiantRefuse: typeof fetch = async () => json({ error: "IDENTIFIER_REFUSED" }, 422);
  assert.deepEqual(await sourceComptesHttp(() => "admin-a", identifiantRefuse).creer("x", []), { ok: false, code: "IDENTIFIER_REFUSED" });
  const inconnu: typeof fetch = async () => json({ error: "SOMETHING_ELSE" }, 500);
  assert.deepEqual(await sourceComptesHttp(() => "admin-a", inconnu).supprimer("x"), { ok: false, code: "INTERNAL" });
  const simple = sourceComptesHttp(() => "lead-a", serveur.fetch);
  await assert.rejects(simple.lister(), (e: unknown) => e instanceof ErreurApi && e.code === "ROLE_REQUIRED");
  assert.deepEqual(await simple.creer("lead-z", []), { ok: false, code: "ROLE_REQUIRED" });
});

// ---- the accounts page --------------------------------------------------------------------------------------------------------------

async function pageComptes(serveur: ServeurComptes, langue: "en" | "fr" = "en", props: { refusInitial?: string } = {}): Promise<string> {
  const source = sourceComptesHttp(() => "admin-a", serveur.fetch);
  const client = nouveauClient();
  await client.prefetchQuery(optionsComptes(source.lister));
  return propre(rendre(h(QueryClientProvider, { client }, h(PageComptes, { source, ...props })), langue));
}

const cases = (html: string): string[] => [...html.matchAll(/<input\b[^>]*type="checkbox"[^>]*>/g)].map((m) => /value="([^"]*)"/.exec(m[0])?.[1] ?? "");

test("the page lists the accounts by identifier with the labels of their roles, in each language, and nothing else of them", async () => {
  const serveur = new ServeurComptes();
  const html = await pageComptes(serveur);
  const t = texte(html);
  for (const id of ["admin-a", "lead-a", "lead-b"]) assert.ok(t.includes(id), id);
  assert.ok(t.includes(en["accounts.title"]));
  assert.ok(t.includes(en["role.admin"]) && t.includes(en["role.author"]) && t.includes(en["role.reviewer"]));
  assert.doesNotMatch(t, /agile_lead|reviewer\b.*author_/);
  const francais = texte(await pageComptes(serveur, "fr"));
  assert.ok(francais.includes(fr["accounts.title"]) && francais.includes("Relecteur") && francais.includes("Administrateur"));
});

test("the note accounts.localNotice is shown once, in each language", async () => {
  const serveur = new ServeurComptes();
  for (const [langue, catalogue] of [["en", en], ["fr", fr]] as const) {
    const t = texte(await pageComptes(serveur, langue));
    assert.equal(t.split(catalogue["accounts.localNotice"]).length - 1, 1, langue);
  }
});

test("the page never offers admin as a grantable role: every role box is one of the four grantable roles", async () => {
  const html = await pageComptes(new ServeurComptes());
  const valeurs = cases(html);
  assert.ok(valeurs.length > 0);
  assert.ok(valeurs.every((v) => (ROLES_ATTRIBUABLES as readonly string[]).includes(v)), valeurs.join(","));
  assert.ok(!valeurs.includes("admin"));
  // The creation form offers the four grantable roles.
  for (const role of ROLES_ATTRIBUABLES) assert.ok(valeurs.includes(role), role);
});

test("the delete action is offered on each account except the administrator's", async () => {
  const html = await pageComptes(new ServeurComptes());
  const suppressions = [...html.matchAll(/<button\b[^>]*>Delete<\/button>/g)];
  assert.equal(suppressions.length, 2);
  const ligneAdmin = /<li\b[^>]*data-compte="admin-a"[\s\S]*?<\/li>/.exec(html)?.[0] ?? "";
  assert.ok(ligneAdmin.includes("admin-a"));
  assert.doesNotMatch(ligneAdmin, /<button\b[^>]*>Delete<\/button>/);
  const ligneLead = /<li\b[^>]*data-compte="lead-a"[\s\S]*?<\/li>/.exec(html)?.[0] ?? "";
  assert.match(ligneLead, /<button\b[^>]*>Delete<\/button>/);
});

test("a refusal is shown through the catalogue, never as its code nor with an identifier", async () => {
  const serveur = new ServeurComptes();
  for (const code of ["UNKNOWN_ACCOUNT", "ACCOUNT_EXISTS", "ADMIN_PROTECTED", "IDENTIFIER_REFUSED", "ROLE_REFUSED_IN_HYDRA", "ROLE_REQUIRED"]) {
    for (const [langue, catalogue] of [["en", en], ["fr", fr]] as const) {
      const html = await pageComptes(serveur, langue, { refusInitial: code });
      assert.match(html, /role="alert"/, code);
      assert.ok(texte(html).includes(catalogue["error." + code]), code + langue);
      assert.doesNotMatch(texte(html), new RegExp(code), code);
    }
  }
  assert.doesNotMatch(texte(await pageComptes(serveur)), /role="alert"/);
});

test("the actions of the page call the source, read the list again after a success and give back the code of a refusal", async () => {
  const serveur = new ServeurComptes();
  const source = sourceComptesHttp(() => "admin-a", serveur.fetch);
  const client = nouveauClient();
  await client.prefetchQuery(optionsComptes(source.lister));
  const actions = actionsDeComptes(source, client);
  assert.deepEqual(await actions.creer("lead-c", ["reviewer"]), { ok: true });
  assert.deepEqual((client.getQueryData(optionsComptes(source.lister).queryKey) as Compte[] | undefined)?.map((c) => c.id), ["admin-a", "lead-a", "lead-b"]);
  assert.equal(client.getQueryState(optionsComptes(source.lister).queryKey)?.isInvalidated, true);
  assert.deepEqual(await actions.creer("lead-c", ["reviewer"]), { ok: false, code: "ACCOUNT_EXISTS" });
  assert.deepEqual(await actions.supprimer("admin-a"), { ok: false, code: "ADMIN_PROTECTED" });
  assert.deepEqual(await actions.changerRoles("lead-c", ["author"]), { ok: true });
  assert.deepEqual(await actions.supprimer("lead-c"), { ok: true });
});

// ---- "My account" and the application -----------------------------------------------------------------------------------------------

const lecteurSimple = (valeur: string | undefined) => ({ lire: () => valeur, ecrire: () => "saved" as const });

test("My account keeps the identifier field and shows the labels of the roles read, never an identifier outside the field", () => {
  const moi: Moi = { id: "lead-b", roles: ["agile_lead", "reviewer"], admin: false };
  for (const [langue, catalogue] of [["en", en], ["fr", fr]] as const) {
    const html = propre(rendre(h(MonCompte, { ...lecteurSimple("lead-b"), moi }), langue));
    const t = texte(html);
    assert.ok(t.includes(catalogue["account.me.title"]), langue);
    assert.ok(t.includes(catalogue["role.agile_lead"]) && t.includes(catalogue["role.reviewer"]), langue);
    assert.ok(!t.includes(catalogue["role.admin"]), langue);
    assert.ok(t.includes(catalogue["account.me.declared"]), langue);
    assert.match(html, /<input\b[^>]*type="text"[^>]*value="lead-b"/);
    assert.ok(!t.includes("lead-b"), "identifier outside the field: " + langue);
  }
  assert.ok(texte(rendre(h(MonCompte, { ...lecteurSimple("guest-a"), moi: { id: "guest-a", roles: [], admin: false } }), "en")).includes(en["accounts.noRole"]));
  const refuse = rendre(h(MonCompte, { ...lecteurSimple("nobody"), refus: "UNKNOWN_USER" }), "en");
  assert.ok(texte(refuse).includes(en["error.UNKNOWN_USER"]));
  assert.doesNotMatch(texte(refuse), /UNKNOWN_USER/);
});

const CYCLE: SourceCycleFiche = { lister: async () => [], relire: async () => ({ ok: true }), publier: async () => ({ ok: true }) };

async function application(utilisateur: string, props: Partial<Parameters<typeof Application>[0]> = {}, etat: "draft" | "reviewed" = "draft"): Promise<string> {
  const serveur = new ServeurComptes();
  const client = nouveauClient();
  const lireMoi = () => lireMoiHttp(() => utilisateur, serveur.fetch);
  await client.prefetchQuery(optionsMoi(lireMoi));
  const lireFiche = async (id: string): Promise<ReponseFiche> => ({ ...ficheH5("refuted", { etat }), id }) as ReponseFiche;
  await client.prefetchQuery(optionsFiche(lireFiche, "1"));
  const comptes = sourceComptesHttp(() => utilisateur, serveur.fetch);
  await client.prefetchQuery(optionsComptes(comptes.lister));
  const identifiant = lecteurSimple(utilisateur);
  return propre(rendre(h(QueryClientProvider, { client }, h(Application, { lireFiche, cycle: CYCLE, lireMoi, comptes, identifiant, ...props })), "en"));
}

test("the accounts address is #/comptes, a screen of its own", () => {
  assert.equal(ADRESSE_COMPTES, "#/comptes");
  assert.equal(ecranDuHash("#/comptes"), "comptes");
});

test("the accounts entry and page are shown only when admin is true", async () => {
  const admin = await application("admin-a", { ecranInitial: "comptes" });
  // The entry of the menu is Settings (task 3.25, BR48), current on the accounts page it holds; no direct accounts entry.
  assert.match(admin, /<a href="#\/reglages" class="nav-entree nav-entree-courante" aria-current="page">(?:<svg(?:(?!<\/svg>)[\s\S])*<\/svg>)<span class="nav-etiquette">Settings<\/span><\/a>/);
  assert.doesNotMatch(admin, /<a href="#\/comptes" class="nav-entree/);
  assert.ok(texte(admin).includes(en["accounts.localNotice"]));
  const lead = await application("lead-a", { ecranInitial: "squelette" });
  assert.doesNotMatch(lead, /href="#\/(comptes|reglages)"/);
  // Forced onto the address, the screen falls back to the home: the entry hidden is not the protection (the server answers ROLE_REQUIRED), but nothing is offered.
  const force = await application("lead-a", { ecranInitial: "comptes" });
  assert.doesNotMatch(force, /href="#\/(comptes|reglages)"/);
  assert.ok(!texte(force).includes(en["accounts.localNotice"]));
});

test("a screen without the source of the accounts, or without the reading of the caller, offers no accounts entry", async () => {
  assert.doesNotMatch(await application("admin-a", { comptes: undefined }), /href="#\/(comptes|reglages)"/);
  assert.doesNotMatch(await application("admin-a", { lireMoi: undefined }), /href="#\/(comptes|reglages)"/);
});

test("lead-b, reviewer without author, is offered the review of a draft; lead-a, author without reviewer, is not", async () => {
  const lectureB = await application("lead-b", { ecranInitial: "fiche", ficheInitiale: "1" }, "draft");
  assert.match(lectureB, /fiche-bouton">Mark as reviewed</);
  const lectureA = await application("lead-a", { ecranInitial: "fiche", ficheInitiale: "1" }, "draft");
  assert.doesNotMatch(lectureA, /fiche-bouton">Mark as reviewed</);
});

test("lead-b is offered no publication of a reviewed sheet; lead-a is", async () => {
  assert.doesNotMatch(await application("lead-b", { ecranInitial: "fiche", ficheInitiale: "1" }, "reviewed"), /fiche-bouton">Publish</);
  assert.match(await application("lead-a", { ecranInitial: "fiche", ficheInitiale: "1" }, "reviewed"), /fiche-bouton">Publish</);
});

test("My account is in the side column, with the roles of the caller", async () => {
  const html = await application("lead-b");
  assert.ok(texte(html).includes(en["account.me.title"]));
  assert.ok(texte(html).includes(en["role.reviewer"]));
  assert.ok(CLE_MOI.length > 0);
});

test("PageFiche without a rights function keeps offering the actions (the server stays the authority)", async () => {
  const client = nouveauClient();
  const lireFiche = async (id: string): Promise<ReponseFiche> => ({ ...ficheH5("refuted", { etat: "draft" }), id }) as ReponseFiche;
  await client.prefetchQuery(optionsFiche(lireFiche, "1"));
  const html = propre(rendre(h(QueryClientProvider, { client }, h(PageFiche, { id: "1", lire: lireFiche, cycle: CYCLE })), "en"));
  assert.match(html, /fiche-bouton">Mark as reviewed</);
});

// ---- the creation of a sheet follows create_sheet (spec mothra-front, "offer only the actions that roleAutorise allows") -------------------

const REPONSE_TABLEAU = reponseServie(MODE_SYNTHETIQUE_NOMS, lignesLeadCycle(), "2026-10-27") as ReponseLeadCycle;
const SOURCE_TABLEAU: SourceLeadCycle = { lire: async () => REPONSE_TABLEAU, creer: async () => ({ id: "x-1", state: "draft" }), simulee: false };

function tableauAvecDroits(moi: Moi | undefined, sansDroits = false): string {
  const client = nouveauClient();
  client.setQueryData(optionsLeadCycle(SOURCE_TABLEAU.lire).queryKey, REPONSE_TABLEAU);
  const droits = sansDroits ? undefined : droitsDe(moi);
  return propre(rendre(h(QueryClientProvider, { client }, h(PageTableau, { source: SOURCE_TABLEAU, droits })), "en"));
}

test("the button that makes a sheet is offered to lead-a (author) and not to lead-b (reviewer only) nor to guest-a (no role)", () => {
  const bouton = en["tableau.makeSheet"];
  assert.ok(tableauAvecDroits({ id: "lead-a", roles: ["agile_lead", "author"], admin: false }).includes(bouton));
  assert.ok(!tableauAvecDroits({ id: "lead-b", roles: ["agile_lead", "reviewer"], admin: false }).includes(bouton));
  assert.ok(!tableauAvecDroits({ id: "guest-a", roles: [], admin: false }).includes(bouton));
  // No reading of the caller yet (or none): nothing is known, so nothing is offered through the rights function; without the function the offer is unchanged.
  assert.ok(!tableauAvecDroits(undefined).includes(bouton));
  assert.ok(tableauAvecDroits(undefined, true).includes(bouton));
});

test("the shell hands the rights function to the dashboard: lead-b is not offered the creation of a sheet", async () => {
  const serveur = new ServeurComptes();
  const rendu = async (utilisateur: string): Promise<string> => {
    const client = nouveauClient();
    const lireMoi = () => lireMoiHttp(() => utilisateur, serveur.fetch);
    await client.prefetchQuery(optionsMoi(lireMoi));
    client.setQueryData(optionsLeadCycle(SOURCE_TABLEAU.lire).queryKey, REPONSE_TABLEAU);
    return propre(rendre(h(QueryClientProvider, { client }, h(Application, { lireFiche: async () => { throw new Error("unused"); }, cycle: CYCLE, lireMoi, tableau: SOURCE_TABLEAU, ecranInitial: "tableau" })), "en"));
  };
  assert.ok((await rendu("lead-a")).includes(en["tableau.makeSheet"]));
  assert.ok(!(await rendu("lead-b")).includes(en["tableau.makeSheet"]));
});

// ---- static: no component decides a right -------------------------------------------------------------------------------------------

test("no component, page or the shell decides a right: roleAutorise and the role literals live in the api folder and the catalogue table only", () => {
  const fichiers = [...sources(FRONT, "src/composants", [".ts"]), ...sources(FRONT, "src/pages", [".ts"]), ...sources(FRONT, "src", [".ts"]).filter((s) => s.nom === "src/Application.ts")];
  assert.ok(fichiers.some((f) => f.nom === "src/pages/PageComptes.ts") && fichiers.some((f) => f.nom === "src/composants/MonCompte.ts"));
  const trouves: string[] = [];
  for (const { nom, contenu } of fichiers) {
    const code = contenu.replace(/\/\/.*$/gm, "");
    for (const motif of [/roleAutorise/, /DROIT_REQUIS/, /\.roles\.(includes|some|find|indexOf)\(/, /["'](admin|author|reviewer|agile_lead|management)["']/]) {
      if (motif.test(code)) trouves.push(nom + " : " + motif);
    }
  }
  assert.deepEqual(trouves, []);
  const droits = readFileSync(FRONT + "src/api/comptes.ts", "utf8");
  assert.match(droits, /roleAutorise/);
});

test("no component stores the roles beyond the screen: no storage call in the accounts files", () => {
  for (const nom of ["src/pages/PageComptes.ts", "src/composants/MonCompte.ts", "src/api/comptes.ts"]) {
    assert.doesNotMatch(readFileSync(FRONT + nom, "utf8").replace(/\/\/.*$/gm, ""), /localStorage|sessionStorage|document\.cookie|console\./, nom);
  }
});
