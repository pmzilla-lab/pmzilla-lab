// Change mothra-identity-navigation, UX reading of the 14/12 (section "not covered"): captures taken during the end-to-end pass, because the server lives only for the pass.
// Facts that no other identity spec asserts are asserted here (R-20261214-18, reserve#348): entry Big Room by right, focus reached on the sheets, at 320 px and on the failure screen.
// The others are asserted elsewhere: the Settings entry by right (comptes-parcours, big-room-products), skip link (the 320 px capture records its focus without asserting it), focus on main, collapse button keeps focus (identite-navigation-ux, identite-navigation), Escape on the tooltip and reduced motion (identite-navigation). It writes PNG files and one JSON file of facts into the folder that the pass keeps:
// `mothra/node_modules/.cache/e2e-captures/` of the worktree (under node_modules, which Git ignores, like the results folder of the pass), or MOTHRA_E2E_CAPTURES.
// Skipped without MOTHRA_E2E_URL. Users of the synthetic dataset: admin-a (administrator), lead-a (not the administrator).
// Captures: accounts (administrator, three states), conviction sheets, focus on the sheets list (entry and content link, expanded, collapsed, 320 px), tooltip of an entry
// (hover, focus, after Escape), not the administrator (expanded, collapsed), 320 px focus, reduced motion, failure of the start screen, keyboard sequence.
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { APIRequestContext, Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const SORTIE = process.env.MOTHRA_E2E_CAPTURES ?? resolve(process.cwd(), "mothra/node_modules/.cache/e2e-captures");
const faits: Record<string, unknown> = {};

test.beforeEach(() => {
  test.skip(BASE === "", "MOTHRA_E2E_URL is not set: no server, no capture");
  mkdirSync(SORTIE, { recursive: true });
});

test.afterAll(() => {
  if (BASE !== "") writeFileSync(resolve(SORTIE, "faits.json"), JSON.stringify(faits, null, 2));
});

async function ouvrir(page: Page, adresse: string, utilisateur: string, largeur = 1280, hauteur = 800): Promise<void> {
  await page.setViewportSize({ width: largeur, height: hauteur });
  await page.addInitScript((id) => window.localStorage.setItem("mothra-user", id), utilisateur);
  await page.goto(BASE + "/" + adresse);
  await page.waitForLoadState("networkidle");
}

async function replier(page: Page): Promise<void> {
  await page.locator("button.nav-repli").click();
  await page.waitForTimeout(400);
}

// Precondition of the "content link" fact: the sheets page renders a link in main only for a sheet in progress, so the test creates one through the route
// (same path as fiche-parcours.spec.ts, hypothesis 1, team C: no transition, thresholds posted when missing).
const AUTEUR = "author-synth";
async function creerFicheEnCours(request: APIRequestContext): Promise<void> {
  const entete = { "x-mothra-user": AUTEUR };
  const lu = await request.get(`${BASE}/api/thresholds`);
  expect(lu.status()).toBe(200);
  const presents = new Set(((await lu.json()) as { thresholds: Array<{ code: string }> }).thresholds.map((s) => s.code));
  const seuils: Record<string, number> = { h1_lower: 1.5, h1_upper: 3, sample_median_min_items: 5, sample_p85_min_items: 20 };
  for (const [code, value] of Object.entries(seuils).filter(([c]) => !presents.has(c))) {
    const pose = await request.post(`${BASE}/api/thresholds`, { headers: entete, data: { code, value, setOn: "2026-10-27" } });
    expect(pose.status(), code).toBe(200);
  }
  const tableau = await request.get(`${BASE}/api/dashboards/lead_cycle`);
  expect(tableau.status()).toBe(200);
  const corps = (await tableau.json()) as { dataDate: string; teams: Array<{ teamId: string }> };
  expect(corps.teams.length).toBeGreaterThan(0);
  const creation = await request.post(`${BASE}/api/sheets`, {
    headers: entete,
    data: {
      chart: "lead_cycle_h1",
      scope: `team.${corps.teams[0].teamId}`,
      dataDate: corps.dataDate,
      managementQuestion: "predictability",
      effect: { text: "Work waits long before it starts.", lang: "en" },
      cause: { text: "The ready queue is rarely sorted.", lang: "en" },
    },
  });
  expect(creation.status(), "a sheet in progress is created as the precondition").toBe(200);
}

async function photo(page: Page, nom: string): Promise<void> {
  await page.screenshot({ path: resolve(SORTIE, nom + ".png"), fullPage: true });
}

async function tabJusqua(page: Page, selecteur: string, max = 40): Promise<boolean> {
  for (let i = 0; i < max; i += 1) {
    await page.keyboard.press("Tab");
    if (await page.evaluate((s) => document.activeElement?.matches(s) ?? false, selecteur)) return true;
  }
  return false;
}

for (const [etat, largeur] of [["deplie", 1280], ["replie", 1280], ["320-replie", 320]] as const) {
  test(`accounts (administrator) ${etat}`, async ({ page }) => {
    await ouvrir(page, "#/comptes", "admin-a", largeur, largeur === 320 ? 640 : 800);
    if (etat !== "deplie") await replier(page);
    await photo(page, `comptes--${etat}`);
  });
}

// R-835 task 4.1: `epic_governance_wait` is no longer offered; its capture gives way to the one of the backlog conviction.
for (const genre of ["lead_cycle_h1", "backlog_h2", "lead_cycle_h5"]) {
  for (const etat of ["deplie", "replie"]) {
    test(`conviction sheet ${genre} ${etat}`, async ({ page }) => {
      await ouvrir(page, `#/conviction/${genre}`, "admin-a");
      if (etat === "replie") await replier(page);
      await photo(page, `conviction-${genre}--${etat}`);
    });
  }
}

for (const [etat, largeur] of [["deplie", 1280], ["replie", 1280], ["320-deplie", 320], ["320-replie", 320]] as const) {
  test(`sheets in progress: focus on an entry and on a content link, ${etat}`, async ({ page, request }) => {
    await creerFicheEnCours(request);
    await ouvrir(page, "#/fiches", "admin-a", largeur, largeur === 320 ? 640 : 800);
    if (etat.endsWith("replie")) await replier(page);
    faits[`fiches-${etat}-entree-atteinte`] = await tabJusqua(page, "aside nav a");
    expect(faits[`fiches-${etat}-entree-atteinte`], "an entry is reached by keyboard").toBe(true);
    await photo(page, `fiches--${etat}--focus-entree`);
    faits[`fiches-${etat}-lien-de-contenu-atteint`] = await tabJusqua(page, "main a, main button");
    expect(faits[`fiches-${etat}-lien-de-contenu-atteint`], "a content link is reached by keyboard").toBe(true);
    await photo(page, `fiches--${etat}--focus-contenu`);
  });
}

// The Big Room entry: offered when the application has the source of the calendar (not the simulated dataset) and the caller holds the right `manage_big_room_calendar`
// (agile_lead: lead-a, as in big-room-calendar.spec.ts; admin-a does not hold it). The user is given by the browser memory, like the other captures.
for (const [etat, largeur] of [["deplie", 1280], ["replie", 1280], ["320-deplie", 320], ["320-replie", 320]] as const) {
  test(`column with the Big Room entry (lead-a), ${etat}`, async ({ page }) => {
    await ouvrir(page, "#/big-room", "lead-a", largeur, largeur === 320 ? 640 : 800);
    if (etat.endsWith("replie")) await replier(page);
    faits[`big-room-${etat}-entree`] = await page.locator("aside nav a[href='#/big-room']").count();
    faits[`big-room-${etat}-entree-courante`] = await page.locator("aside nav a[href='#/big-room'][aria-current='page']").count();
    expect(faits[`big-room-${etat}-entree`], "the holder of the right sees the Big Room entry").toBe(1);
    expect(faits[`big-room-${etat}-entree-courante`], "the Big Room entry is the current page").toBe(1);
    await photo(page, `big-room--${etat}`);
  });
}

test("column without the Big Room entry for a caller without the right (admin-a)", async ({ page }) => {
  await ouvrir(page, "#/", "admin-a");
  faits["big-room-admin-a-entree"] = await page.locator("aside nav a[href='#/big-room']").count();
  expect(faits["big-room-admin-a-entree"], "without the right manage_big_room_calendar, no Big Room entry").toBe(0);
  await photo(page, "big-room--sans-droit");
});

test("tooltip of an entry: hover, keyboard focus, after Escape (collapsed)", async ({ page }) => {
  await ouvrir(page, "#/fiches", "admin-a");
  await replier(page);
  const entree = page.locator("aside nav a[href='#/']");
  await entree.hover();
  await page.waitForTimeout(200);
  await photo(page, "infobulle--survol");
  await page.mouse.move(700, 400);
  await entree.focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Shift+Tab");
  await photo(page, "infobulle--focus");
  await page.keyboard.press("Escape");
  await photo(page, "infobulle--apres-echap");
  faits["infobulle-focus-apres-echap"] = await entree.evaluate((e) => e === document.activeElement);
  // the tooltip stays while the pointer is over it (1.4.13): hover the label's own position
  await entree.hover();
  const boite = await entree.boundingBox();
  if (boite !== null) await page.mouse.move(boite.x + boite.width + 40, boite.y + boite.height / 2);
  await photo(page, "infobulle--pointeur-sur-l-infobulle");
});

for (const etat of ["deplie", "replie"]) {
  test(`not the administrator (lead-a), ${etat}`, async ({ page }) => {
    await ouvrir(page, "#/", "lead-a");
    if (etat === "replie") await replier(page);
    await photo(page, `non-admin--${etat}`);
  });
}

for (const etat of ["deplie", "replie"]) {
  test(`320 px, focus on the skip link and on the first entry, ${etat}`, async ({ page }) => {
    await ouvrir(page, "#/", "admin-a", 320, 640);
    if (etat === "replie") await replier(page);
    await page.locator(".lien-evitement").focus();   // a click would move the starting point of Tab (Chromium)
    faits[`320-${etat}-lien-d-evitement`] = await page.evaluate(() => document.activeElement?.matches(".lien-evitement") ?? false);
    await photo(page, `320-${etat}--focus-lien-evitement`);
    // the DOM order is: skip link, logo, collapse button, then the entries: the button is reached before the first entry
    faits[`320-${etat}-bouton-repli`] = await tabJusqua(page, "button.nav-repli", 40);
    expect(faits[`320-${etat}-bouton-repli`], "the collapse button is reached by keyboard").toBe(true);
    await photo(page, `320-${etat}--focus-bouton-repli`);
    faits[`320-${etat}-entree`] = await tabJusqua(page, "aside nav a", 40);
    expect(faits[`320-${etat}-entree`], "an entry is reached by keyboard").toBe(true);
    await photo(page, `320-${etat}--focus-entree`);
  });
}

test("reduced motion: the collapse in its final state", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await ouvrir(page, "#/", "admin-a");
  await photo(page, "mouvement-reduit--deplie");
  await page.locator("button.nav-repli").click();
  await photo(page, "mouvement-reduit--replie-immediat");
  faits["mouvement-reduit-transition"] = await page.locator("aside").evaluate((e) => getComputedStyle(e).transitionDuration);
});

test("start screen: failure state and its retry button, expanded and at 320 px", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort());
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(BASE + "/#/");
  await page.waitForTimeout(1500);
  await photo(page, "demarrage-echec--1280");
  faits["demarrage-echec-focus-reessayer"] = await tabJusqua(page, "button", 10);
  expect(faits["demarrage-echec-focus-reessayer"], "the retry button is reached by keyboard").toBe(true);
  await photo(page, "demarrage-echec--focus-reessayer");
  await page.setViewportSize({ width: 320, height: 640 });
  await photo(page, "demarrage-echec--320");
});

test("keyboard sequence: skip link then the main content, collapse then the button keeps the focus", async ({ page }) => {
  await ouvrir(page, "#/", "admin-a");
  await page.keyboard.press("Tab");   // no click before: the first Tab stop of the document is the skip link
  await photo(page, "sequence--1-tab-lien-d-evitement");
  const avant = page.url();
  await page.keyboard.press("Enter");
  await photo(page, "sequence--2-entree-focus-contenu");
  faits["sequence-focus-sur-main"] = await page.evaluate(() => document.activeElement?.tagName === "MAIN");
  faits["sequence-adresse-inchangee"] = page.url() === avant;
  await tabJusqua(page, "button.nav-repli", 60);
  await page.keyboard.press("Enter");
  await photo(page, "sequence--3-repli-par-clavier");
  faits["sequence-bouton-garde-le-focus"] = await page.evaluate(() => document.activeElement?.matches("button.nav-repli") ?? false);
});
