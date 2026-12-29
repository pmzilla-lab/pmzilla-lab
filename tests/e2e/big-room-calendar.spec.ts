// Task 3.1 of mothra-bigroom-release-calendar (task 3.9; scenarios "Count deduced", "Gap (journey)", "Write without the role"): the demo journey of the
// release calendar on the synthetic dataset of the throwaway database, written first by the tester agent, without reading the code. lead-a (agile_lead,
// author) opens the big room planning, gives a release start and end, asks for the proposed iterations, edits one proposed date so that a working day is
// left uncovered, saves and sees the label of CALENDAR_GAP, nothing stored; restores the date, saves, and the release is stored with its iterations
// deduced. The page is never empty: the title, the fields and the proposal must be there. WCAG 2.2 AA on the screen: accessible names, an announced error,
// keyboard path with a visible focus, targets of at least 24 by 24 px (2.5.8), reflow at 320 px (1.4.10), page language (3.1.1). The texts are read from the
// front catalogue (the only source of Mothra's texts); a key not named by the design is looked for by its English text pattern.
// Assumptions of the tester, to confirm and never to weaken: the entry is a link named by `bigRoom.title`; the dates are `input[type="date"]` in the order
// release start, release end, then start and end of each iteration; the proposal button name matches /propose/i and the save button by its exact catalogue name `bigRoom.action.save`; the
// error is shown in an element of role alert; the routes are those of the design, GET /api/big-room/releases.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";

import { produitSynthetique } from "./aide-organisation.ts";
import type { ProduitSynthetique } from "./aide-organisation.ts";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const ORGANISATEUR = "lead-a";
const SANS_ROLE = ["guest-a", "admin-a"];
const EN_TETE = "x-mothra-user";
const RELEASES = "/api/big-room/releases";
const DEBUT = "2027-01-04";
const FIN = "2027-01-29";

// The two written forms of a date on screen (R-1108), in the language of the page (English here).
const longDate = (iso: string) => new Intl.DateTimeFormat("en", { dateStyle: "long", timeZone: "UTC" }).format(new Date(iso));
function libelle(langue: "en" | "fr", cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/" + langue + ".json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.getByLabel(libelle("en", "app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("en", "app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("en", "app.identity.saved") })).toBeVisible();
}

// The save button of the calendar by its exact accessible name from the front catalogue: the side column holds its own "Save" button (identifier field), so a
// loose /save|create/i pattern is not unique (strict mode). Same check as before: the calendar button exists, is visible and is the one clicked.
function boutonEnregistrer(page: Page) {
  return page.getByRole("button", { name: libelle("en", "bigRoom.action.save"), exact: true });
}

async function nombreDeReleases(request: APIRequestContext): Promise<number> {
  const r = await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } });
  expect(r.status()).toBe(200);
  const corps = (await r.json()) as { releases?: unknown[] } | unknown[];
  const liste = Array.isArray(corps) ? corps : corps.releases;
  expect(Array.isArray(liste), "the list of releases").toBe(true);
  return (liste as unknown[]).length;
}

// Need 1b (task 3.29, O7): a release is created with a display name and a product, both required at every write. The journey adapted to the named release
// prepares a synthetic product, a value stream and an attached team by the routes of the administrator, then names the release on the form.
// Assumptions as in tests/e2e/big-room-products.spec.ts: a field matching /release name|display name|name of the release/i and a select matching /product/i.
async function nommerLaRelease(page: Page, p: ProduitSynthetique, nom: string): Promise<void> {
  await page.getByLabel(/release name|display name|name of the release/i).fill(nom);
  await page.getByLabel(/product/i).selectOption({ label: p.nomProduit });
}

async function ouvrirLaPage(page: Page): Promise<void> {
  const reponse = await page.goto(BASE + "/#/");
  expect(reponse?.status()).toBe(200);
  await declarer(page, ORGANISATEUR);
  await page.getByRole("link", { name: libelle("en", "bigRoom.title") }).click();
  await expect(page.getByRole("heading", { name: libelle("en", "bigRoom.title") })).toBeVisible();
}

test.describe("big room planning: the release calendar", () => {
  test("the demo page is not empty: a title, date fields and the proposal and save buttons", async ({ page }) => {
    await ouvrirLaPage(page);
    expect(await page.locator('input[type="date"]').count()).toBeGreaterThanOrEqual(2);
    await expect(page.getByRole("button", { name: /propose/i })).toBeVisible();
    await expect(boutonEnregistrer(page)).toBeVisible();
  });

  test("create a release, edit a proposed date, see CALENDAR_GAP and nothing stored; restore the date and the release is stored", async ({ page, request }) => {
    const produit = await produitSynthetique(BASE, request);
    const avant = await nombreDeReleases(request);
    await ouvrirLaPage(page);
    await nommerLaRelease(page, produit, "Release du parcours " + produit.nomProduit.slice(-12));
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill(DEBUT);
    await dates.nth(1).fill(FIN);
    await page.getByRole("button", { name: /propose/i }).click();
    // The proposal over the aligned range gives two iterations: 4 to 15 January, 18 to 29 January. Four more date fields appear.
    await expect(dates).toHaveCount(6);
    await expect(dates.nth(2)).toHaveValue("2027-01-04");
    await expect(dates.nth(3)).toHaveValue("2027-01-15");
    await expect(dates.nth(4)).toHaveValue("2027-01-18");
    await expect(dates.nth(5)).toHaveValue("2027-01-29");
    // Edit a proposed date: the first iteration now ends on Thursday 14 January, Friday 15 January is uncovered.
    await dates.nth(3).fill("2027-01-14");
    await boutonEnregistrer(page).click();
    const alerte = page.getByRole("alert");
    await expect(alerte).toContainText(libelle("en", "bigRoom.error.CALENDAR_GAP"));
    expect(await nombreDeReleases(request)).toBe(avant);
    // Restore the date: the release is stored and its two iterations are deduced, never typed.
    await dates.nth(3).fill("2027-01-15");
    await boutonEnregistrer(page).click();
    await expect(alerte).toHaveCount(0);
    expect(await nombreDeReleases(request)).toBe(avant + 1);
  });

  test("an account without agile_lead is refused 403 ROLE_REQUIRED on the three routes, with no data", async ({ request }) => {
    for (const utilisateur of SANS_ROLE) {
      const corps = { debut: DEBUT, fin: FIN, iterations: [{ debut: DEBUT, fin: "2027-01-15" }, { debut: "2027-01-18", fin: FIN }] };
      const reponses = [
        await request.get(BASE + RELEASES, { headers: { [EN_TETE]: utilisateur } }),
        await request.post(BASE + RELEASES, { headers: { [EN_TETE]: utilisateur }, data: corps }),
        await request.put(BASE + RELEASES + "/1", { headers: { [EN_TETE]: utilisateur }, data: corps }),
      ];
      for (const r of reponses) {
        expect(r.status(), utilisateur).toBe(403);
        expect(await r.json(), utilisateur).toEqual({ error: "ROLE_REQUIRED" });
      }
    }
  });

  test("the answers of the module hold no flow view and no masked cell: the calendar reads nothing masked", async ({ request }) => {
    const r = await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } });
    const texte = await r.text();
    expect(texte).not.toMatch(/masked|masqué|"cells?"|"columns"/i);
  });
});

test.describe("big room planning: the release calendar, WCAG 2.2 AA", () => {
  test("every field and button has an accessible name, the language of the page is set, one level-one heading", async ({ page }) => {
    await ouvrirLaPage(page);
    await page.locator('input[type="date"]').nth(0).fill(DEBUT);
    await page.locator('input[type="date"]').nth(1).fill(FIN);
    await page.getByRole("button", { name: /propose/i }).click();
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

  test("the refusal is announced (role alert) and tied to the page, never by colour alone: the text names the problem", async ({ page, request }) => {
    const produit = await produitSynthetique(BASE, request);
    await ouvrirLaPage(page);
    await nommerLaRelease(page, produit, "Release alerte " + produit.nomProduit.slice(-12));
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill(DEBUT);
    await dates.nth(1).fill(FIN);
    await page.getByRole("button", { name: /propose/i }).click();
    await dates.nth(3).fill("2027-01-14");
    await boutonEnregistrer(page).click();
    const alerte = page.getByRole("alert");
    await expect(alerte).toBeVisible();
    expect((await alerte.innerText()).trim().length).toBeGreaterThan(10);
    await expect(alerte).toContainText(libelle("en", "bigRoom.error.CALENDAR_GAP"));
  });

  test("keyboard: the fields and the buttons are reached by Tab with a visible focus, in the reading order", async ({ page }) => {
    await ouvrirLaPage(page);
    await page.locator('input[type="date"]').nth(0).focus();
    // A Chromium date input takes several tab stops (day, month, year): bound the walk instead of counting stops.
    const BORNE = 30;
    const vus: string[] = [];
    let bouton = false;
    for (let i = 0; i < BORNE && !bouton; i++) {
      const etat = await page.evaluate(() => {
        const e = document.activeElement as HTMLElement | null;
        if (e === null || e === document.body) return null;
        const s = getComputedStyle(e);
        const visible = (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== "none";
        const r = e.getBoundingClientRect();
        return { balise: e.tagName, visible, dansLaFenetre: r.top >= 0 && r.bottom <= window.innerHeight + 1 };
      });
      expect(etat, "focus lost at step " + i).not.toBeNull();
      expect(etat?.visible, "focus indicator at step " + i).toBe(true);
      vus.push(etat?.balise ?? "");
      if (etat?.balise === "BUTTON") { bouton = true; break; }
      await page.keyboard.press("Tab");
    }
    expect(bouton, "a button is reached by Tab within " + BORNE + " stops").toBe(true);
    expect(vus[0]).toBe("INPUT");
  });

  test("targets are at least 24 by 24 CSS pixels (2.5.8)", async ({ page }) => {
    await ouvrirLaPage(page);
    const petits = await page.evaluate(() =>
      [...document.querySelectorAll("main input, main button, main a, main select")]
        .map((e) => e.getBoundingClientRect())
        .filter((r) => r.width > 0 && (r.width < 24 || r.height < 24)).length,
    );
    expect(petits).toBe(0);
  });

  test("reflow at 320 px: no horizontal scroll (1.4.10)", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await ouvrirLaPage(page);
    const defilement = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(defilement).toBeLessThanOrEqual(1);
  });
});

// Review 251-1a (P1, blocking): one write at a time. The tables are insert-only, so a doubled release is permanent.
async function creerParApi(request: APIRequestContext, debut: string, fin: string, iterations: Array<{ debut: string; fin: string }>): Promise<string> {
  const produit = await produitSynthetique(BASE, request);
  const r = await request.post(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR }, data: { debut, fin, iterations, name: "Release API " + produit.nomProduit.slice(-12), productId: produit.produit } });
  // The creation route answers 200 with the release (its response schema holds no 201): the same status as the other tests of the module.
  expect(r.status()).toBe(200);
  return ((await r.json()) as { id: string }).id;
}

async function lireRelease(request: APIRequestContext, id: string): Promise<{ debut: string; fin: string; iterations: Array<{ debut: string; fin: string }> }> {
  const r = await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } });
  const corps = (await r.json()) as { releases: Array<{ id: string; debut: string; fin: string; iterations: Array<{ debut: string; fin: string }> }> };
  const trouvee = corps.releases.find((x) => x.id === id);
  expect(trouvee, "release " + id).toBeDefined();
  return trouvee!;
}

test.describe("big room planning: one write at a time (review 251-1a, P1)", () => {
  test("a double click on save stores one release, not two", async ({ page, request }) => {
    const produit = await produitSynthetique(BASE, request);
    const avant = await nombreDeReleases(request);
    await ouvrirLaPage(page);
    await nommerLaRelease(page, produit, "Release double clic " + produit.nomProduit.slice(-12));
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill("2027-07-05");
    await dates.nth(1).fill("2027-07-30");
    await page.getByRole("button", { name: /propose/i }).click();
    await expect(dates).toHaveCount(6);
    await boutonEnregistrer(page).dblclick();
    await expect(page.getByRole("status").filter({ hasText: libelle("en", "bigRoom.saved") })).toBeVisible();
    // Let a second write, if any, reach the server before the count.
    await page.waitForTimeout(1000);
    expect(await nombreDeReleases(request)).toBe(avant + 1);
  });

  test("changing release while a save is in flight never writes the dates of one release on the other", async ({ page, request }) => {
    const idA = await creerParApi(request, "2027-03-01", "2027-03-26", [{ debut: "2027-03-01", fin: "2027-03-12" }, { debut: "2027-03-15", fin: "2027-03-26" }]);
    const idB = await creerParApi(request, "2027-05-03", "2027-05-28", [{ debut: "2027-05-03", fin: "2027-05-14" }, { debut: "2027-05-17", fin: "2027-05-28" }]);
    const avantA = await lireRelease(request, idA);
    const avantB = await lireRelease(request, idB);
    // Hold every save of the page for a while, so the click on the other release lands while the first save is in flight.
    await page.route("**/api/big-room/releases/*", async (route) => {
      if (route.request().method() === "PUT") await new Promise((fin) => setTimeout(fin, 1500));
      await route.continue();
    });
    await ouvrirLaPage(page);
    const edition = libelle("en", "bigRoom.action.edit");
    await page.locator("li.big-room-release").filter({ hasText: longDate("2027-03-01") }).first().getByRole("button", { name: edition, exact: true }).click();
    const dates = page.locator('input[type="date"]');
    await expect(dates.nth(0)).toHaveValue("2027-03-01");
    await boutonEnregistrer(page).click();
    // While the save runs the change of release is blocked (review 251-1a, delta, point 1): the buttons are off, a forced click does nothing, and the form
    // keeps the dates of A for the whole write. With a page that lets the change through, the form shows B here, and this assertion fails.
    const editerB = page.locator("li.big-room-release").filter({ hasText: longDate("2027-05-03") }).first().getByRole("button", { name: edition, exact: true });
    await expect(editerB).toBeDisabled();
    await expect(boutonEnregistrer(page)).toBeDisabled();
    await editerB.click({ force: true });
    await expect(dates.nth(0)).toHaveValue("2027-03-01");
    await page.waitForTimeout(2500);
    await expect(dates.nth(0)).toHaveValue("2027-03-01");
    // The write is over: the change of release works again, and the form ends on B, saved for B.
    await expect(editerB).toBeEnabled();
    await editerB.click();
    await expect(dates.nth(0)).toHaveValue("2027-05-03");
    await boutonEnregistrer(page).click();
    await page.waitForTimeout(2500);
    const apresA = await lireRelease(request, idA);
    const apresB = await lireRelease(request, idB);
    expect(apresA, "release A keeps its own dates").toEqual(avantA);
    expect(apresB, "release B keeps its own dates").toEqual(avantB);
  });
});

// Review 251-1a, delta (point 2): the two messages raised by the page itself and the link of a refusal about the iterations to their fields.
test.describe("big room planning: messages of the page and the link of the error to the iteration fields", () => {
  test("proposing with an empty release date announces RELEASE_DATES_MISSING, not the order of the dates", async ({ page }) => {
    await ouvrirLaPage(page);
    await page.getByRole("button", { name: /propose/i }).click();
    const alerte = page.getByRole("alert");
    await expect(alerte).toContainText(libelle("en", "bigRoom.error.RELEASE_DATES_MISSING"));
    await expect(alerte).not.toContainText(libelle("en", "bigRoom.error.RELEASE_DATES_INVALID"));
    // Saving with empty dates says the same, and nothing is sent.
    await boutonEnregistrer(page).click();
    await expect(alerte).toContainText(libelle("en", "bigRoom.error.RELEASE_DATES_MISSING"));
  });

  test("a release shorter than one whole iteration announces PROPOSAL_EMPTY and shows no iteration field", async ({ page }) => {
    await ouvrirLaPage(page);
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill("2027-01-04");
    await dates.nth(1).fill("2027-01-08");
    await page.getByRole("button", { name: /propose/i }).click();
    await expect(page.getByRole("alert")).toContainText(libelle("en", "bigRoom.error.PROPOSAL_EMPTY"));
    await expect(dates).toHaveCount(2);
  });

  test("a refusal about the iterations is tied to every iteration field (aria-describedby, aria-invalid), not to the release fields", async ({ page, request }) => {
    const produit = await produitSynthetique(BASE, request);
    await ouvrirLaPage(page);
    await nommerLaRelease(page, produit, "Release liens " + produit.nomProduit.slice(-12));
    const dates = page.locator('input[type="date"]');
    await dates.nth(0).fill(DEBUT);
    await dates.nth(1).fill(FIN);
    await page.getByRole("button", { name: /propose/i }).click();
    await dates.nth(3).fill("2027-01-14");
    await boutonEnregistrer(page).click();
    const alerte = page.getByRole("alert");
    await expect(alerte).toContainText(libelle("en", "bigRoom.error.CALENDAR_GAP"));
    const id = await alerte.getAttribute("id");
    expect(id, "the alert has an id").toBeTruthy();
    for (const k of [2, 3, 4, 5]) {
      await expect(dates.nth(k)).toHaveAttribute("aria-describedby", id!);
      await expect(dates.nth(k)).toHaveAttribute("aria-invalid", "true");
    }
    for (const k of [0, 1]) {
      await expect(dates.nth(k)).not.toHaveAttribute("aria-describedby", /.+/);
      await expect(dates.nth(k)).not.toHaveAttribute("aria-invalid", "true");
    }
  });
});
