// Task 4.1 of mothra-bigroom-event-plan (task 4.8; requirements "The event date is proposed and set by the organiser, with warnings and no refusal", "Milestones
// are placed in calendar days before the event ...", "The annual calendar is proposed ...", "Label variant shown in both languages" for the page; design BR27, BR29,
// BR35, E row of "Tests"): the demo journey of slice G on the synthetic dataset of the throwaway database, written first by the tester agent, without reading
// the code. lead-a (agile_lead, author) opens the big room planning, finds a synthetic release, sets its event date, sees the six milestones and the
// annual calendar; an account without the role cannot set it. The page is never empty: the section, its date field, the save button, the milestones and the
// calendar must be there. Masking under 5: no new count is shown (the slice reads no flow data), so the case is the absence of any count, team or epic on the
// screen. WCAG 2.2 AA on the screen: axe (wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa), accessible names, an announced result, keyboard path with a visible focus,
// targets of at least 2.75rem (the minimum of the application), reflow at 320 px (1.4.10), page language (3.1.1).
// Assumptions of the tester, to confirm and never to weaken: the demo server of `dbtest.sh --e2e` runs with the synthetic example model of design BR35 (one
// level, milestones D-28, D-21, D-14, D-14, D-7, D-7, no anchor, no holiday, no leave period: the dbtest envelope must name it, outside tests/); the release is
// created by the API of the release calendar (POST /api/big-room/releases); the page lists the releases (each in a list item, row or section holding its
// start date in ISO form), each with a control whose accessible name matches /event/i that opens the event-plan section; the section holds a heading
// matching /event date/i, a date field labelled /event date/i, a save button named /save/i, a list of milestones (role list, name matching /milestones/i)
// and a table or list named /annual calendar/i; the dates are shown in ISO form; the saved result and the warnings are announced in an element of role
// status or alert; the texts not named by the design are looked for by their English text pattern.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";
import { produitSynthetique } from "./aide-organisation.ts";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const ORGANISATEUR = "lead-a";
const SANS_ROLE = ["guest-a", "admin-a"];
const EN_TETE = "x-mothra-user";
const RELEASES = "/api/big-room/releases";
const ETIQUETTES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const DEBUT = "2028-01-03";
const FIN = "2028-01-14";
const EVENEMENT = "2028-02-07";
// D-28, D-21, D-14, D-14, D-7, D-7 of the example model, event on a Monday, no holiday, no leave period.
const JALONS_ATTENDUS = ["2028-01-10", "2028-01-17", "2028-01-24", "2028-01-24", "2028-01-31", "2028-01-31"];

// The two written forms of a date on screen (R-1108), in the language of the page (English here).
const longDate = (iso: string) => new Intl.DateTimeFormat("en", { dateStyle: "long", timeZone: "UTC" }).format(new Date(iso));
const shortDate = (iso: string) => new Intl.DateTimeFormat("en", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(iso));
function libelle(langue: "en" | "fr", cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/" + langue + ".json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.getByLabel(libelle("en", "app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("en", "app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("en", "app.identity.saved") })).toBeVisible();
}

async function creerRelease(request: APIRequestContext): Promise<string> {
  const liste = await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } });
  const corpsListe = (await liste.json()) as { releases?: Array<{ id: string | number; debut: string }> } | Array<{ id: string | number; debut: string }>;
  const existantes = Array.isArray(corpsListe) ? corpsListe : (corpsListe.releases ?? []);
  const deja = existantes.find((r) => r.debut === DEBUT);
  if (deja !== undefined) return String(deja.id);
  const produit = await produitSynthetique(BASE, request);
  const r = await request.post(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR }, data: { debut: DEBUT, fin: FIN, iterations: [{ debut: DEBUT, fin: FIN }], name: "Release Synthetique " + DEBUT.slice(0, 4), productId: produit.produit, valueStreamIds: [produit.flux] } });
  expect([200, 201], await r.text()).toContain(r.status());
  const corps = (await r.json()) as { id?: string | number; release?: { id?: string | number } };
  return String(corps.id ?? corps.release?.id);
}

async function ouvrirLePlan(page: Page): Promise<void> {
  const reponse = await page.goto(BASE + "/#/");
  expect(reponse?.status()).toBe(200);
  await declarer(page, ORGANISATEUR);
  await page.getByRole("link", { name: libelle("en", "bigRoom.title") }).click();
  await expect(page.getByRole("heading", { name: libelle("en", "bigRoom.title") })).toBeVisible();
  const ligne = page.locator("li, tr, article, section").filter({ hasText: longDate(DEBUT) }).filter({ has: page.getByRole("button", { name: /event/i }).or(page.getByRole("link", { name: /event/i })) }).last();
  await ligne.getByRole("button", { name: /event/i }).or(ligne.getByRole("link", { name: /event/i })).first().click();
  await expect(page.getByRole("heading", { name: /event date/i })).toBeVisible();
}
const champDate = (page: Page) => page.getByLabel(/event date/i);
const enregistrer = (page: Page) => page.getByRole("button", { name: /save/i }).last();

test.describe("big room planning: the event plan", () => {
  test("the demo page is not empty: the section, the date field, the save button and the annual calendar are there", async ({ page, request }) => {
    await creerRelease(request);
    await ouvrirLePlan(page);
    await expect(champDate(page)).toBeVisible();
    await expect(enregistrer(page)).toBeVisible();
    await expect(page.getByRole("heading", { name: "Annual calendar", exact: true })).toBeVisible();
  });

  test("set the event date: the date is announced as saved, the six milestones of the model are listed with their dates, the annual calendar shows the release", async ({ page, request }) => {
    const id = await creerRelease(request);
    await ouvrirLePlan(page);
    await champDate(page).fill(EVENEMENT);
    await enregistrer(page).click();
    await expect(page.getByRole("status").or(page.getByRole("alert")).filter({ hasText: /saved|recorded|set/i }).first()).toBeVisible();
    const jalons = page.getByRole("list", { name: /milestones/i });
    await expect(jalons).toBeVisible();
    await expect(jalons.getByRole("listitem")).toHaveCount(JALONS_ATTENDUS.length);
    for (const date of new Set(JALONS_ATTENDUS)) await expect(jalons).toContainText(shortDate(date));
    const calendrier = page.getByRole("table", { name: "Annual calendar", exact: true }).or(page.getByRole("list", { name: "Annual calendar", exact: true }));
    await expect(calendrier).toContainText(longDate(EVENEMENT));
    // The server holds the same plan: the page shows what the route answers, it computes nothing.
    const plan = await request.get(`${BASE}${RELEASES}/${id}/event-plan`, { headers: { [EN_TETE]: ORGANISATEUR } });
    expect(plan.status()).toBe(200);
    const corps = (await plan.json()) as { dateEvenement: string; jalons: Array<{ date: string }> };
    expect(corps.dateEvenement).toBe(EVENEMENT);
    expect(corps.jalons.map((j) => j.date)).toEqual(JALONS_ATTENDUS);
  });

  test("no new datum to mask: the screen shows no count, no team and no epic, only dates and labels", async ({ page, request }) => {
    await creerRelease(request);
    await ouvrirLePlan(page);
    await champDate(page).fill(EVENEMENT);
    await enregistrer(page).click();
    await expect(page.getByRole("list", { name: /milestones/i })).toBeVisible();
    const texte = (await page.locator("main").innerText()).toLowerCase();
    expect(texte).not.toMatch(/\bepics?\b|\bteams?\b|tickets?|masked|masqué/);
  });

  test("without the role the event date cannot be set: the route answers 403 ROLE_REQUIRED", async ({ request }) => {
    const id = await creerRelease(request);
    for (const utilisateur of SANS_ROLE) {
      const r = await request.put(`${BASE}${RELEASES}/${id}/event-date`, { headers: { [EN_TETE]: utilisateur }, data: { date: EVENEMENT } });
      expect(r.status(), utilisateur).toBe(403);
      expect(await r.json()).toEqual({ error: "ROLE_REQUIRED" });
    }
  });

  test("WCAG 2.2 AA: axe finds no violation on the screen, the page language is set, the fields have accessible names", async ({ page, request }) => {
    await creerRelease(request);
    await ouvrirLePlan(page);
    await champDate(page).fill(EVENEMENT);
    await enregistrer(page).click();
    await expect(page.getByRole("list", { name: /milestones/i })).toBeVisible();
    const r = await new AxeBuilder({ page }).withTags(ETIQUETTES).analyze();
    expect(r.violations.map((v) => v.id), r.violations.map((v) => v.id).join(", ")).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.lang)).toMatch(/^(en|fr)/);
    await expect(champDate(page)).toHaveAccessibleName(/event date/i);
    await expect(enregistrer(page)).toHaveAccessibleName(/save/i);
  });

  test("WCAG 2.2 AA: the keyboard reaches the date field and the save button with a visible focus, and Enter on the button sets the date", async ({ page, request }) => {
    await creerRelease(request);
    await ouvrirLePlan(page);
    await champDate(page).focus();
    await champDate(page).fill(EVENEMENT);
    const contour = await champDate(page).evaluate((e) => { const s = getComputedStyle(e); return { style: s.outlineStyle, largeur: parseFloat(s.outlineWidth), ombre: s.boxShadow }; });
    expect(contour.style !== "none" && contour.largeur > 0 || contour.ombre !== "none", "a visible focus ring on the date field").toBe(true);
    await enregistrer(page).focus();
    await expect(enregistrer(page)).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("list", { name: /milestones/i })).toBeVisible();
  });

  test("WCAG 2.2 AA: every control of the section is at least 2.75rem (2.5.8 and the minimum of the application), and nothing scrolls sideways at 320 px (1.4.10)", async ({ page, request }) => {
    await creerRelease(request);
    await ouvrirLePlan(page);
    await champDate(page).fill(EVENEMENT);
    await enregistrer(page).click();
    await expect(page.getByRole("list", { name: /milestones/i })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    const minimum = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.75);
    const petits = await page.evaluate((m) => [...document.querySelectorAll("main button, main input, main select, main a")]
      .map((e) => ({ e: e as HTMLElement, r: (e as HTMLElement).getBoundingClientRect() }))
      .filter(({ r }) => r.width > 0 && r.height > 0 && (r.width < m - 0.5 || r.height < m - 0.5))
      .map(({ e, r }) => e.tagName + ":" + (e.textContent ?? "").trim().slice(0, 30) + " (" + r.width.toFixed(1) + "x" + r.height.toFixed(1) + " px)"), minimum);
    expect(petits, "controls under 2.75rem").toEqual([]);
    await page.setViewportSize({ width: 320, height: 640 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), "horizontal scroll at 320 px").toBeLessThanOrEqual(0);
    await expect(champDate(page)).toBeVisible();
    await expect(page.getByRole("list", { name: /milestones/i })).toBeVisible();
  });
});
