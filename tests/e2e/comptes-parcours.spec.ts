// Path of the local accounts on the synthetic dataset of the throwaway database (mothra-local-accounts task 11.2; mothra-front, "The accounts
// page lets the administrator manage accounts and roles"). The users come from UTILISATEURS_SYNTHETIQUES in tests/mothra_donnees/jeu_synthetique.py:
// admin-a (the administrator), lead-a (agile_lead, author), lead-b (agile_lead, reviewer). The account created on screen is lead-e, not lead-c:
// lead-c is already a synthetic user of the dataset, and its creation would answer ACCOUNT_EXISTS. The path: admin-a types its identifier in
// "My account", opens the accounts page and creates lead-e with the role reviewer on screen; lead-e itself reviews a draft of lead-a; the deletion of admin-a is not
// offered and its forced request shows ADMIN_PROTECTED; lead-a sees no accounts entry. The account created on screen is deleted at the end, so that the pass
// can be played again. The sheet steps go through the API, as fiche-roles.spec.ts does; the accounts steps are played in the browser. Texts are
// read from the front catalogue (the only source of Mothra's texts).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const ADMINISTRATEUR = "admin-a";
const REDACTEUR = "lead-a";
const SUR_ECRAN = "lead-e";
const EN_TETE = "x-mothra-user";
const GRAPHIQUE = "lead_cycle_h1";
const CODES_REQUIS = ["h1_lower", "h1_upper", "sample_median_min_items", "sample_p85_min_items"];
const SEUILS: Record<string, number> = { h1_lower: 1.5, h1_upper: 3, sample_median_min_items: 5, sample_p85_min_items: 20 };

const en = (utilisateur: string) => ({ [EN_TETE]: utilisateur });

function libelle(langue: "en" | "fr", cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/" + langue + ".json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.getByLabel(libelle("en", "app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("en", "app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("en", "app.identity.saved") })).toBeVisible();
}

async function poserSeuils(request: APIRequestContext): Promise<void> {
  const lu = await request.get(BASE + "/api/thresholds");
  expect(lu.status()).toBe(200);
  const presents = new Set(((await lu.json()) as { thresholds: Array<{ code: string }> }).thresholds.map((s) => s.code));
  for (const code of CODES_REQUIS.filter((c) => !presents.has(c))) {
    const pose = await request.post(BASE + "/api/thresholds", { headers: en(REDACTEUR), data: { code, value: SEUILS[code], setOn: "2026-10-27" } });
    expect(pose.status(), code).toBe(200);
  }
}

test.describe("accounts path: admin-a, lead-e, lead-a", () => {
  // The tests depend on each other: lead-e is created on screen by test 1, reviews in test 2, and is deleted on screen by the last test.
  test.describe.configure({ mode: "serial" });
  // A leftover of a former pass is deleted first (through the API, as admin-a), so that the screen creation never answers ACCOUNT_EXISTS.
  test.beforeAll(async ({ request }) => {
    const lu = await request.get(BASE + "/api/accounts", { headers: en(ADMINISTRATEUR) });
    expect(lu.status()).toBe(200);
    await request.delete(BASE + "/api/accounts/" + SUR_ECRAN, { headers: en(ADMINISTRATEUR) });
  });

  test("admin-a creates lead-e with the reviewer role on the accounts page, and the list shows its label", async ({ page }) => {
    const reponse = await page.goto(BASE + "/#/");
    expect(reponse?.status()).toBe(200);
    await declarer(page, ADMINISTRATEUR);
    await page.getByRole("link", { name: libelle("en", "admin.settings.title"), exact: true }).click();
    await page.getByRole("link", { name: libelle("en", "accounts.title"), exact: true }).click();
    await expect(page.getByRole("heading", { name: libelle("en", "accounts.title") })).toBeVisible();
    await expect(page.getByText(libelle("en", "accounts.localNotice"))).toHaveCount(1);
    await page.getByLabel(libelle("en", "accounts.id.label"), { exact: true }).fill(SUR_ECRAN);
    await page.getByRole("checkbox", { name: libelle("en", "role.reviewer"), exact: true }).first().check();
    await page.getByRole("button", { name: libelle("en", "accounts.create"), exact: true }).click();
    const ligne = page.locator('[data-compte="' + SUR_ECRAN + '"]');
    await expect(ligne).toBeVisible();
    await expect(ligne).toContainText(libelle("en", "role.reviewer"));
  });

  test("lead-e, created on screen, reviews a draft of lead-a", async ({ request }) => {
    await poserSeuils(request);
    const tableau = await request.get(BASE + "/api/dashboards/lead_cycle");
    expect(tableau.status()).toBe(200);
    const corps = (await tableau.json()) as { dataDate: string; teams: Array<{ teamId: string }> };
    const scope = "team." + corps.teams[0].teamId;
    const creation = await request.post(BASE + "/api/sheets", { headers: en(REDACTEUR), data: { chart: GRAPHIQUE, scope, dataDate: corps.dataDate, managementQuestion: "predictability" } });
    expect(creation.status()).toBe(200);
    const brouillon = (await creation.json()) as { id: string };
    const fiche = BASE + "/api/sheets/" + brouillon.id;
    const complement = { effect: { text: "Work waits long before it starts.", lang: "en" }, cause: { text: "The ready queue is rarely sorted.", lang: "en" } };
    expect((await request.patch(fiche, { headers: en(REDACTEUR), data: complement })).status()).toBe(200);
    const relecture = await request.post(fiche + "/review", { headers: en(SUR_ECRAN), data: { managementQuestion: "predictability", ...complement } });
    expect(relecture.status()).toBe(200);
    expect(((await relecture.json()) as { state: string }).state).toBe("reviewed");
  });

  test("the deletion of admin-a is not offered, and its forced request shows ADMIN_PROTECTED", async ({ page, request }) => {
    await page.goto(BASE + "/#/");
    await declarer(page, ADMINISTRATEUR);
    await page.getByRole("link", { name: libelle("en", "admin.settings.title"), exact: true }).click();
    await page.getByRole("link", { name: libelle("en", "accounts.title"), exact: true }).click();
    const ligneAdmin = page.locator('[data-compte="' + ADMINISTRATEUR + '"]');
    await expect(ligneAdmin).toBeVisible();
    await expect(ligneAdmin.getByRole("button", { name: libelle("en", "accounts.delete"), exact: true })).toHaveCount(0);
    const force = await request.delete(BASE + "/api/accounts/" + ADMINISTRATEUR, { headers: en(ADMINISTRATEUR) });
    expect(force.status()).toBe(409);
    expect(await force.json()).toEqual({ error: "ADMIN_PROTECTED" });
    // On the screen the deletion is offered for the other accounts only (the administrator's own is not offered).
    await expect(page.locator('[data-compte="' + SUR_ECRAN + '"]').getByRole("button", { name: libelle("en", "accounts.delete"), exact: true })).toHaveCount(1);
  });

  test("lead-a sees no accounts entry, and its forced request is refused ROLE_REQUIRED", async ({ page, request }) => {
    await page.goto(BASE + "/#/");
    await declarer(page, REDACTEUR);
    await expect(page.getByRole("link", { name: libelle("en", "nav.home"), exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: libelle("en", "accounts.title"), exact: true })).toHaveCount(0);
    await expect(page.getByRole("link", { name: libelle("en", "admin.settings.title"), exact: true })).toHaveCount(0);
    const force = await request.get(BASE + "/api/accounts", { headers: en(REDACTEUR) });
    expect(force.status()).toBe(403);
    expect(await force.json()).toEqual({ error: "ROLE_REQUIRED" });
  });

  test("admin-a deletes lead-e from the accounts page", async ({ page }) => {
    await page.goto(BASE + "/#/");
    await declarer(page, ADMINISTRATEUR);
    await page.getByRole("link", { name: libelle("en", "admin.settings.title"), exact: true }).click();
    await page.getByRole("link", { name: libelle("en", "accounts.title"), exact: true }).click();
    const ligne = page.locator('[data-compte="' + SUR_ECRAN + '"]');
    await expect(ligne).toBeVisible();
    await ligne.getByRole("button", { name: libelle("en", "accounts.delete"), exact: true }).click();
    await expect(ligne).toHaveCount(0);
  });
});
