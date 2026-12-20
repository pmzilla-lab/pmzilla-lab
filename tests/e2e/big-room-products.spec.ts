// Task 3.29 of mothra-bigroom-release-calendar, row E of the table "Tests" of the design (task 3.19; scenarios "Administrator" and "Value streams by default
// (journey)"; requirements of BR45, BR46, BR48): the demo journey of need 1b on the synthetic dataset of the throwaway database, written first by the tester
// agent, without reading the code. The administrator (admin-a) opens the Settings entry, creates a synthetic product and value stream and attaches a synthetic
// team; the organiser (lead-a) creates a named release on that product. The page is never empty. WCAG 2.2 AA on the organisation page and on the release form:
// accessible names, one level-one heading, keyboard path with a visible focus, targets of at least 24 by 24 px (2.5.8), reflow at 320 px (1.4.10).
// The texts are read from the front catalogue; keys the design does not name are looked for by an English text pattern.
// Assumptions of the tester, to confirm and never to weaken: the Settings entry is a link named by `admin.settings.title`, the organisation page a link
// named by `admin.settings.organisation` inside it, its heading `bigRoom.admin.products.title`; the product form has a text field whose label matches
// /product/i and a button matching /add|create/i; a value stream form after the product is chosen (field matching /value stream/i, button /add|create/i);
// each unattached team has a select whose label matches /value stream/i and the attachment is made by choosing an option and a button matching /attach/i;
// the release form has a field matching /release name|display name|name of the release/i and a select matching /product/i; the routes are those of the
// design and of tests/e2e/aide-organisation.ts.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";

import { ADMINISTRATEUR, EN_TETE, ORGANISME, produitSynthetique } from "./aide-organisation.ts";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const RELEASES = "/api/big-room/releases";
const ORGANISATEUR = "lead-a";

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.getByLabel(libelle("app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("app.identity.saved") })).toBeVisible();
}

async function ouvrirLOrganisation(page: Page): Promise<void> {
  expect((await page.goto(BASE + "/#/"))?.status()).toBe(200);
  await declarer(page, ADMINISTRATEUR);
  await page.getByRole("link", { name: libelle("admin.settings.title"), exact: true }).click();
  await page.getByRole("link", { name: libelle("admin.settings.organisation"), exact: true }).click();
  await expect(page.getByRole("heading", { name: libelle("bigRoom.admin.products.title") })).toBeVisible();
}

test.describe("big room planning: products, value streams and the named release", () => {
  test("the demo page is not empty: the administrator sees the organisation page with its title, a field and a button", async ({ page }) => {
    await ouvrirLOrganisation(page);
    await expect(page.getByLabel(/product/i).first()).toBeVisible();
    await expect(page.getByRole("button", { name: /add|create/i }).first()).toBeVisible();
  });

  test("the administrator creates a product and a value stream and attaches a team; the organiser creates a named release on that product", async ({ page, request }) => {
    const marque = Date.now().toString(36);
    const nomProduit = "Produit E2E " + marque;
    const nomFlux = "Flux E2E " + marque;
    const nomRelease = "Release E2E " + marque;
    await ouvrirLOrganisation(page);
    await page.getByLabel(/product/i).first().fill(nomProduit);
    await page.getByRole("button", { name: /add|create/i }).first().click();
    await expect(page.getByText(nomProduit)).toBeVisible();
    await page.getByLabel(/value stream/i).first().fill(nomFlux);
    await page.getByRole("button", { name: /add|create/i }).last().click();
    await expect(page.getByText(nomFlux)).toBeVisible();
    // The unattached teams come first: attach the first one to the value stream.
    const choix = page.getByLabel(/value stream/i).filter({ has: page.locator("option") }).first();
    await choix.selectOption({ label: nomFlux });
    // The click returns before the write reached the server: wait for the answer of the attachment before reading the organisation (R-20261114-89).
    const [rattachement] = await Promise.all([
      page.waitForResponse((r) => r.request().method() === "PUT" && r.url().includes(ORGANISME + "/teams/")),
      page.getByRole("button", { name: /attach/i }).first().click(),
    ]);
    expect(rattachement.status(), "the attachment of the team is accepted").toBe(200);
    const vues = await request.get(BASE + ORGANISME, { headers: { [EN_TETE]: ADMINISTRATEUR } });
    const flux = ((await vues.json()) as { products: Array<{ name: string; valueStreams: Array<{ name: string; teams: string[] }> }> }).products
      .find((p) => p.name === nomProduit)?.valueStreams.find((f) => f.name === nomFlux);
    expect(flux?.teams.length, "a team is attached to the value stream").toBe(1);

    // The organiser names a release on that product.
    await page.goto(BASE + "/#/");
    await declarer(page, ORGANISATEUR);
    await page.getByRole("link", { name: libelle("bigRoom.title") }).click();
    await page.getByLabel(/release name|display name|name of the release/i).fill(nomRelease);
    await page.getByLabel(/product/i).selectOption({ label: nomProduit });
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill("2027-01-04");
    await dates.nth(1).fill("2027-01-29");
    await page.getByRole("button", { name: /propose/i }).click();
    await page.getByRole("button", { name: libelle("bigRoom.action.save"), exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: libelle("bigRoom.saved") })).toBeVisible();
    const lues = await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } });
    const release = ((await lues.json()) as { releases: Array<{ name?: string; teams?: string[] }> }).releases.find((r) => r.name === nomRelease);
    expect(release, "the named release is stored").toBeDefined();
    expect(release?.teams, "its teams are those of the value stream").toEqual(flux?.teams);
  });

  test("the organiser, whose account role is agile_lead only, sees no Settings entry and is refused the routes of the organisation page", async ({ page, request }) => {
    expect((await page.goto(BASE + "/#/"))?.status()).toBe(200);
    await declarer(page, ORGANISATEUR);
    await expect(page.getByRole("link", { name: libelle("admin.settings.title"), exact: true })).toHaveCount(0);
    const r = await request.get(BASE + ORGANISME, { headers: { [EN_TETE]: ORGANISATEUR } });
    expect(r.status()).toBe(403);
    expect(await r.json()).toEqual({ error: "ROLE_REQUIRED" });
  });

  test("a release is refused without a display name: the form announces it and nothing is stored", async ({ page, request }) => {
    const p = await produitSynthetique(BASE, request);
    const avant = ((await (await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } })).json()) as { releases: unknown[] }).releases.length;
    await page.goto(BASE + "/#/");
    await declarer(page, ORGANISATEUR);
    await page.getByRole("link", { name: libelle("bigRoom.title") }).click();
    await page.getByLabel(/product/i).selectOption({ label: p.nomProduit });
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill("2027-01-04");
    await dates.nth(1).fill("2027-01-29");
    await page.getByRole("button", { name: /propose/i }).click();
    await page.getByRole("button", { name: libelle("bigRoom.action.save"), exact: true }).click();
    await expect(page.getByRole("alert")).toBeVisible();
    const apres = ((await (await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } })).json()) as { releases: unknown[] }).releases.length;
    expect(apres).toBe(avant);
  });
});

test.describe("big room planning: the organisation page, WCAG 2.2 AA", () => {
  test("every field and button has an accessible name, the language is set, one level-one heading", async ({ page }) => {
    await ouvrirLOrganisation(page);
    expect(await page.locator("html").getAttribute("lang")).toMatch(/^(en|fr)/);
    const sansNom = await page.evaluate(() =>
      [...document.querySelectorAll("main input, main select, main textarea, main button")].filter((e) => {
        const el = e as HTMLInputElement;
        const nom = (el.getAttribute("aria-label") ?? "").trim() || (el.labels && el.labels.length > 0 ? el.labels[0].textContent?.trim() : "") || (el.getAttribute("aria-labelledby") ? "x" : "") || (el.tagName === "BUTTON" ? el.textContent?.trim() : "");
        return !nom;
      }).length,
    );
    expect(sansNom, "controls without an accessible name").toBe(0);
    expect(await page.locator("h1").count()).toBe(1);
  });

  test("the name refused by the control is announced in an alert that names the problem, never by colour alone", async ({ page }) => {
    await ouvrirLOrganisation(page);
    await page.getByLabel(/product/i).first().fill("é".repeat(61));
    await page.getByRole("button", { name: /add|create/i }).first().click();
    const alerte = page.getByRole("alert");
    await expect(alerte).toBeVisible();
    expect((await alerte.innerText()).trim().length).toBeGreaterThan(10);
  });

  test("keyboard: the fields and buttons of the page are reached by Tab with a visible focus", async ({ page }) => {
    await ouvrirLOrganisation(page);
    await page.getByLabel(/product/i).first().focus();
    const BORNE = 20;
    let bouton = false;
    for (let i = 0; i < BORNE && !bouton; i++) {
      const etat = await page.evaluate(() => {
        const e = document.activeElement as HTMLElement | null;
        if (e === null || e === document.body) return null;
        const s = getComputedStyle(e);
        return { balise: e.tagName, visible: (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== "none" };
      });
      expect(etat, "focus lost at step " + i).not.toBeNull();
      expect(etat?.visible, "focus indicator at step " + i).toBe(true);
      if (etat?.balise === "BUTTON") bouton = true;
      else await page.keyboard.press("Tab");
    }
    expect(bouton, "a button is reached by Tab").toBe(true);
  });

  test("targets are at least 24 by 24 CSS pixels (2.5.8)", async ({ page }) => {
    await ouvrirLOrganisation(page);
    const petits = await page.evaluate(() =>
      [...document.querySelectorAll("main input, main button, main a, main select")].map((e) => e.getBoundingClientRect()).filter((r) => r.width > 0 && (r.width < 24 || r.height < 24)).length,
    );
    expect(petits).toBe(0);
  });

  test("reflow at 320 px: no horizontal scroll (1.4.10)", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await ouvrirLOrganisation(page);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(1);
  });

  test("the organisation page shows no team name to an administrator without the account role agile_lead, whatever the setting", async ({ page }) => {
    await ouvrirLOrganisation(page);
    const noms = await page.evaluate(() => document.querySelector("main")?.textContent ?? "");
    expect(noms).not.toMatch(/Zorglub|equipes-lisibles/i);
  });
});
