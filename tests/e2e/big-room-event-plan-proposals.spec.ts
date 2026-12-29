// Gap (a) found by Ada's review of mothra-bigroom-event-plan (task 4.8 completed; requirements "The event date is proposed and set by the organiser, with
// warnings and no refusal" and "The annual calendar is proposed from the cadence and the number of cycles is deduced"): the proposals exist in the contract but no
// route nor page serves them, so the date field of the page stays empty. Same demo as big-room-event-plan.spec.ts (synthetic dataset of the throwaway database,
// lead-a), written by the tester agent, without reading the code. Masking under 5: no new count (dates only), the screen shows no count, team or epic. WCAG 2.2 AA
// on the touched screen: axe, accessible names, an announced result, targets of at least 2.75rem. The page is never empty.
// Assumptions of the tester, to confirm and never to weaken: two synthetic releases are created by the API (2029-01-01 to 2029-01-12 and 2029-01-15 to
// 2029-01-26, both starting on a Monday, no holiday and no leave period in the example model); the date field of the first one is prefilled with the proposal
// (the Monday 2029-01-08, the first working day of the week before 2029-01-15) while no date is set, and the proposal writes nothing; the page shows a list
// named /proposed annual calendar/i whose first cycle starts on the first Monday of the year (2029-01-01); the other texts are looked for by their English pattern.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";
import { produitSynthetique } from "./aide-organisation.ts";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const ORGANISATEUR = "lead-a";
const EN_TETE = "x-mothra-user";
const RELEASES = "/api/big-room/releases";
const ETIQUETTES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const PREMIERE = { debut: "2029-01-01", fin: "2029-01-12" };
const SUIVANTE = { debut: "2029-01-15", fin: "2029-01-26" };
const PROPOSEE = "2029-01-08";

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

async function creer(request: APIRequestContext, calendrier: { debut: string; fin: string }): Promise<string> {
  const liste = await request.get(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR } });
  const corpsListe = (await liste.json()) as { releases?: Array<{ id: string | number; debut: string }> } | Array<{ id: string | number; debut: string }>;
  const existantes = Array.isArray(corpsListe) ? corpsListe : (corpsListe.releases ?? []);
  const deja = existantes.find((r) => r.debut === calendrier.debut);
  if (deja !== undefined) return String(deja.id);
  const produit = await produitSynthetique(BASE, request);
  const r = await request.post(BASE + RELEASES, { headers: { [EN_TETE]: ORGANISATEUR }, data: { ...calendrier, iterations: [{ debut: calendrier.debut, fin: calendrier.fin }], name: "Release Synthetique " + calendrier.debut.slice(0, 4), productId: produit.produit, valueStreamIds: [produit.flux] } });
  expect([200, 201], await r.text()).toContain(r.status());
  const corps = (await r.json()) as { id?: string | number; release?: { id?: string | number } };
  return String(corps.id ?? corps.release?.id);
}

async function ouvrirLePlan(page: Page, request: APIRequestContext): Promise<string> {
  const id = await creer(request, PREMIERE);
  await creer(request, SUIVANTE);
  const reponse = await page.goto(BASE + "/#/");
  expect(reponse?.status()).toBe(200);
  await declarer(page, ORGANISATEUR);
  await page.getByRole("link", { name: libelle("en", "bigRoom.title") }).click();
  await expect(page.getByRole("heading", { name: libelle("en", "bigRoom.title") })).toBeVisible();
  const ligne = page.locator("li, tr, article, section").filter({ hasText: longDate(PREMIERE.debut) }).filter({ has: page.getByRole("button", { name: /event/i }).or(page.getByRole("link", { name: /event/i })) }).last();
  await ligne.getByRole("button", { name: /event/i }).or(ligne.getByRole("link", { name: /event/i })).first().click();
  await expect(page.getByRole("heading", { name: /event date/i })).toBeVisible();
  return id;
}
const champDate = (page: Page) => page.getByLabel(/event date/i);

test.describe("big room planning: the proposals of the event plan", () => {
  test("The event date is proposed: the date field holds the first working day of the week before the next cycle while no date is set, and the proposal writes nothing", async ({ page, request }) => {
    const id = await ouvrirLePlan(page, request);
    await expect(champDate(page)).toHaveValue(PROPOSEE);
    const plan = await request.get(`${BASE}${RELEASES}/${id}/event-plan`, { headers: { [EN_TETE]: ORGANISATEUR } });
    expect([200, 409], await plan.text()).toContain(plan.status());
    if (plan.status() === 200) expect(((await plan.json()) as { dateEvenement: string | null }).dateEvenement, "the proposal is not a stored date").toBeNull();
    const proposition = await request.get(`${BASE}${RELEASES}/${id}/event-date-proposal`, { headers: { [EN_TETE]: ORGANISATEUR } });
    expect(proposition.status(), await proposition.text()).toBe(200);
    expect(await proposition.json()).toEqual({ date: PROPOSEE });
  });

  test("The annual calendar is proposed: the page lists the proposed cycles, the first starting on the first Monday of the year, with no number of cycles typed", async ({ page, request }) => {
    await ouvrirLePlan(page, request);
    const propose = page.getByRole("list", { name: /proposed annual calendar/i });
    await expect(propose).toBeVisible();
    expect(await propose.getByRole("listitem").count()).toBeGreaterThan(0);
    await expect(propose.getByRole("listitem").first()).toContainText(shortDate(PREMIERE.debut));
    await expect(page.getByLabel(/number of cycles|cycle count/i)).toHaveCount(0);
    const reponse = await request.get(`${BASE}/api/big-room/annual-calendar/proposal?year=2029`, { headers: { [EN_TETE]: ORGANISATEUR } });
    expect(reponse.status(), await reponse.text()).toBe(200);
    const corps = (await reponse.json()) as { releases: Array<{ debut: string }> };
    expect(corps.releases[0]!.debut).toBe(PREMIERE.debut);
  });

  test("the proposals need the role: without agile_lead the two routes answer 403 ROLE_REQUIRED", async ({ request }) => {
    const id = await creer(request, PREMIERE);
    for (const utilisateur of ["guest-a", "admin-a"]) {
      for (const url of [`${BASE}${RELEASES}/${id}/event-date-proposal`, `${BASE}/api/big-room/annual-calendar/proposal?year=2029`]) {
        const r = await request.get(url, { headers: { [EN_TETE]: utilisateur } });
        expect(r.status(), `${url} ${utilisateur}`).toBe(403);
        expect(await r.json()).toEqual({ error: "ROLE_REQUIRED" });
      }
    }
  });

  test("no new datum to mask: the screen with its proposals shows no count, no team and no epic", async ({ page, request }) => {
    await ouvrirLePlan(page, request);
    await expect(champDate(page)).toHaveValue(PROPOSEE);
    const texte = (await page.locator("main").innerText()).toLowerCase();
    expect(texte).not.toMatch(/\bepics?\b|\bteams?\b|tickets?|masked|masqué/);
  });

  test("WCAG 2.2 AA: axe finds no violation with the proposals shown, the proposed list has an accessible name, every control is at least 2.75rem", async ({ page, request }) => {
    await ouvrirLePlan(page, request);
    await expect(page.getByRole("list", { name: /proposed annual calendar/i })).toBeVisible();
    const r = await new AxeBuilder({ page }).withTags(ETIQUETTES).analyze();
    expect(r.violations.map((v) => v.id), r.violations.map((v) => v.id).join(", ")).toEqual([]);
    await page.evaluate(() => document.fonts.ready);
    const minimum = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.75);
    const petits = await page.evaluate((m) => [...document.querySelectorAll("main button, main input, main select, main a")]
      .map((e) => ({ e: e as HTMLElement, r: (e as HTMLElement).getBoundingClientRect() }))
      .filter(({ r }) => r.width > 0 && r.height > 0 && (r.width < m - 0.5 || r.height < m - 0.5))
      .map(({ e, r }) => e.tagName + ":" + (e.textContent ?? "").trim().slice(0, 30) + " (" + r.width.toFixed(1) + "x" + r.height.toFixed(1) + " px)"), minimum);
    expect(petits, "controls under 2.75rem").toEqual([]);
  });
});
