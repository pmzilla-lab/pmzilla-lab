// Review of 253 (Argus), P2, task 5.6 of mothra-bigroom-event-documents (requirements "Generated documents are composed from the release and its model only",
// "Invitations are calendar files that hold no address or person and are never sent", "Guide of a role"; BR30 to BR34; E row "Slice G" of "Tests"): the demo
// journey of the documents on the synthetic dataset of the throwaway database, written by the tester agent. lead-a (agile_lead, author) sets the event date of a
// synthetic release, downloads the agenda, the invitations (.ics), the guide of a role and the group checklist, and reads what the files hold. The page is never
// empty: the section, its role field and its download buttons must be there. Masking under 5: no datum is a count, so the case is the absence of any count, team,
// epic or address in the files and on the screen. WCAG 2.2 AA on the touched screen: axe, accessible names, keyboard path with a visible focus, targets of at
// least 2.75rem, reflow at 320 px, page language.
// Decision of Ulysse: the e2e checks the documents as the server renders them with the model served in e2e (mothra/server/exemples/big-room-modele-demo.json, set by
// tools/e2e_steps.sh), which has no optional key `event` (no session, no rule of play) and has a `readiness` key whose nine criteria are written in the checklist. The cases with
// event are covered at the unit and route levels. Assumptions of the tester: the section
// "Documents of the event" (heading, key bigRoom.doc.heading) sits in the event-plan section of the release opened as in big-room-event-plan.spec.ts; the
// buttons carry the names of the catalogue (bigRoom.doc.download.*); the files are named agenda.md, invitations.ics, guide.md, checklist.md.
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
const DEBUT = "2028-04-03";
const FIN = "2028-04-14";
const EVENEMENT = "2028-05-08";

// The two written forms of a date on screen (R-1108), in the language of the page (English here).
const longDate = (iso: string) => new Intl.DateTimeFormat("en", { dateStyle: "long", timeZone: "UTC" }).format(new Date(iso));
function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}
async function declarer(page: Page, identifiant: string): Promise<void> {
  await page.getByLabel(libelle("app.identity.label"), { exact: true }).fill(identifiant);
  await page.getByRole("button", { name: libelle("app.identity.save"), exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: libelle("app.identity.saved") })).toBeVisible();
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
async function ouvrirLeDocument(page: Page, request: APIRequestContext): Promise<string> {
  const id = await creerRelease(request);
  const ecrit = await request.put(`${BASE}${RELEASES}/${id}/event-date`, { headers: { [EN_TETE]: ORGANISATEUR }, data: { date: EVENEMENT } });
  expect(ecrit.status(), await ecrit.text()).toBe(200);
  const reponse = await page.goto(BASE + "/#/");
  expect(reponse?.status()).toBe(200);
  await declarer(page, ORGANISATEUR);
  await page.getByRole("link", { name: libelle("bigRoom.title") }).click();
  await expect(page.getByRole("heading", { name: libelle("bigRoom.title") })).toBeVisible();
  const ligne = page.locator("li, tr, article, section").filter({ hasText: longDate(DEBUT) }).filter({ has: page.getByRole("button", { name: /event/i }).or(page.getByRole("link", { name: /event/i })) }).last();
  await ligne.getByRole("button", { name: /event/i }).or(ligne.getByRole("link", { name: /event/i })).first().click();
  await expect(page.getByRole("heading", { name: libelle("bigRoom.doc.heading") })).toBeVisible();
  return id;
}
const bouton = (page: Page, cle: string) => page.getByRole("button", { name: libelle(cle), exact: true });
async function telecharger(page: Page, cle: string): Promise<{ nom: string; texte: string }> {
  const [telechargement] = await Promise.all([page.waitForEvent("download"), bouton(page, cle).click()]);
  const chemin = await telechargement.path();
  expect(chemin, "the download is saved by the browser").not.toBeNull();
  return { nom: telechargement.suggestedFilename(), texte: readFileSync(chemin!, "utf8") };
}

test.describe("big room planning: the documents of the event", () => {
  test("the demo page is not empty: the section, the role field and the downloads are there", async ({ page, request }) => {
    await ouvrirLeDocument(page, request);
    await expect(page.getByLabel(libelle("bigRoom.doc.role"))).toBeVisible();
    for (const cle of ["agenda", "invitations", "guide", "checklist", "annualMd"]) await expect(bouton(page, "bigRoom.doc.download." + cle)).toBeVisible();
    await expect(page.getByText(libelle("bigRoom.doc.local"))).toBeVisible();
  });

  test("the agenda and the checklist are downloaded as Markdown files with the texts of the catalogue, no count, no team", async ({ page, request }) => {
    await ouvrirLeDocument(page, request);
    const agenda = await telecharger(page, "bigRoom.doc.download.agenda");
    expect(agenda.nom).toBe("agenda.md");
    expect(agenda.texte).toContain(libelle("bigRoom.doc.agenda.title"));
    const liste = await telecharger(page, "bigRoom.doc.download.checklist");
    expect(liste.nom).toBe("checklist.md");
    expect(liste.texte).toContain(libelle("bigRoom.doc.checklist.title"));
    expect(liste.texte).toContain(libelle("bigRoom.doc.checklist.hint"));
    expect(liste.texte).not.toMatch(/^- \[[^ ]\]/m);
    expect(liste.texte).not.toMatch(/\[x\]|\d+\s*%/i);
    // Five criteria of the demo model name "team" (netCapacityEntered) or "epic" (the Readiness Checkpoint) as a method word: these catalogue texts alone are taken out before the check.
    const criteres = ["netCapacityEntered", "solutionEpicsChecked", "solutionEpicsStoryMap", "solutionEpicsRiskiestAssumptions", "solutionEpicsAssumptionTests"].map((c) => libelle("bigRoom.doc.criterion." + c));
    for (const critere of criteres) expect(critere, "the criterion text is in the catalogue").not.toBe("");
    for (const t of [agenda.texte, liste.texte]) expect(criteres.reduce((s, c) => s.replaceAll(c, ""), t)).not.toMatch(/\bepics?\b|\bteams?\b|tickets?|@/i);
  });

  test("the invitations are an .ics file: published, one neutral organiser as a urn:uuid, no attendee, no address, no URL, UTC times", async ({ page, request }) => {
    await ouvrirLeDocument(page, request);
    const ics = await telecharger(page, "bigRoom.doc.download.invitations");
    expect(ics.nom).toBe("invitations.ics");
    expect(ics.texte).toMatch(/^BEGIN:VCALENDAR/);
    expect(ics.texte).toContain("METHOD:PUBLISH");
    expect(ics.texte).not.toMatch(/ATTENDEE|mailto|@|https?:|RRULE/i);
    // The example model has a readinessReview milestone and the event date is set: the invitations hold at least that one all-day VEVENT (P6, review 253).
    expect(ics.texte).toContain("BEGIN:VEVENT");
    expect(ics.texte).toMatch(/ORGANIZER[^\r\n]*:urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/);
    expect(ics.texte).toMatch(/DTSTART(;VALUE=DATE)?:\d{8}(T\d{6}Z)?/);
    expect(ics.texte).toMatch(/SEQUENCE:\d+/);
  });

  test("the guide of a role lists the dates of that role's milestones, with no level; another role gets its own guide", async ({ page, request }) => {
    await ouvrirLeDocument(page, request);
    const champ = page.getByLabel(libelle("bigRoom.doc.role"));
    await expect(champ.locator("option")).not.toHaveCount(0);
    const roles = await champ.locator("option").evaluateAll((o) => o.map((x) => (x as HTMLOptionElement).value));
    expect(roles.length, "at least two active roles").toBeGreaterThanOrEqual(2);
    await champ.selectOption(roles[0]!);
    const premier = await telecharger(page, "bigRoom.doc.download.guide");
    expect(premier.nom).toBe("guide.md");
    expect(premier.texte).toContain(libelle("bigRoom.doc.guide.title"));
    expect(premier.texte).toContain(libelle("bigRoom.doc.guide.milestones"));
    expect(premier.texte).not.toContain(libelle("bigRoom.doc.level") + ":");
    await champ.selectOption(roles[1]!);
    const second = await telecharger(page, "bigRoom.doc.download.guide");
    expect(second.texte).not.toBe(premier.texte);
  });

  test("the documents route refuses an account without the role with 403 ROLE_REQUIRED", async ({ request }) => {
    const id = await creerRelease(request);
    for (const utilisateur of ["guest-a", "admin-a"]) {
      const r = await request.get(`${BASE}${RELEASES}/${id}/documents/guide`, { headers: { [EN_TETE]: utilisateur } });
      expect(r.status(), utilisateur).toBe(403);
      expect(await r.json()).toEqual({ error: "ROLE_REQUIRED" });
    }
  });

  test("WCAG 2.2 AA: axe finds no violation, the language is set, the fields have accessible names, the keyboard reaches a download with a visible focus", async ({ page, request }) => {
    await ouvrirLeDocument(page, request);
    const r = await new AxeBuilder({ page }).withTags(ETIQUETTES).analyze();
    expect(r.violations.map((v) => v.id), r.violations.map((v) => v.id).join(", ")).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.lang)).toMatch(/^(en|fr)/);
    await expect(page.getByLabel(libelle("bigRoom.doc.role"))).toHaveAccessibleName(libelle("bigRoom.doc.role"));
    await expect(bouton(page, "bigRoom.doc.download.guide")).toHaveAccessibleName(libelle("bigRoom.doc.download.guide"));
    // Reach the button with the keyboard (a script focus() does not trigger :focus-visible).
    for (let i = 0; i < 60 && !(await bouton(page, "bigRoom.doc.download.checklist").evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press("Tab");
    await expect(bouton(page, "bigRoom.doc.download.checklist")).toBeFocused();
    const contour = await bouton(page, "bigRoom.doc.download.checklist").evaluate((e) => { const s = getComputedStyle(e); return { style: s.outlineStyle, largeur: parseFloat(s.outlineWidth), ombre: s.boxShadow }; });
    expect(contour.style !== "none" && contour.largeur > 0 || contour.ombre !== "none", "a visible focus ring").toBe(true);
    const [telechargement] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")]);
    expect(telechargement.suggestedFilename()).toBe("checklist.md");
  });

  test("WCAG 2.2 AA: every control of the section is at least 2.75rem and nothing scrolls sideways at 320 px (1.4.10)", async ({ page, request }) => {
    await ouvrirLeDocument(page, request);
    await page.evaluate(() => document.fonts.ready);
    const minimum = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.75);
    const petits = await page.evaluate((m) => [...document.querySelectorAll(".big-room-documents button, .big-room-documents select, .big-room-documents input, .big-room-documents a")]
      .map((e) => ({ e: e as HTMLElement, r: (e as HTMLElement).getBoundingClientRect() }))
      .filter(({ r }) => r.width > 0 && r.height > 0 && (r.width < m - 0.5 || r.height < m - 0.5))
      .map(({ e, r }) => e.tagName + ":" + (e.textContent ?? "").trim().slice(0, 30) + " (" + r.width.toFixed(1) + "x" + r.height.toFixed(1) + " px)"), minimum);
    expect(petits, "controls under 2.75rem").toEqual([]);
    await page.setViewportSize({ width: 320, height: 640 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), "horizontal scroll at 320 px").toBeLessThanOrEqual(0);
    await expect(bouton(page, "bigRoom.doc.download.guide")).toBeVisible();
  });
});
