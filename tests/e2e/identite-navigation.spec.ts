// Change mothra-identity-navigation (task 1.1 tests first; design N1 to N4, rows E of "Tests"): written first by the tester agent, from the validated spec only.
// Scenarios: Collapse by keyboard, Visible label on focus, Missing accessible name (axe), Start screen failure state, Narrow viewport, Reduced motion,
// Every control, First Tab stop, Change of screen, Reload; unique document titles. Synthetic dataset, administrator user lead-a for the accounts screen.
// Assumptions of the tester, to confirm and never to weaken: `@axe-core/playwright` pinned in the devDependencies of `mothra` (task 2.1); the collapse button is
// found by its role and its catalogue name; the skip link by its catalogue text; entries are the links of the navigation of the side column; the start screen
// is reached by aborting (failure) or holding (probe) the requests to /api/; labels are read from the English catalogue.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "../../mothra/node_modules/@axe-core/playwright";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";
const ETIQUETTES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

async function declarerAdmin(page: Page): Promise<void> {
  await page.goto(BASE + "/#/");
  await page.getByLabel(libelle("app.identity.label"), { exact: true }).fill("lead-a");
  await page.getByRole("button", { name: libelle("app.identity.save"), exact: true }).click();
}

async function lireAdressesDuMenu(page: Page): Promise<string[]> {
  const liens = await page.locator("aside nav a").evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).getAttribute("href") ?? "").filter((h) => h.startsWith("#/")));
  return [...new Set(liens)];
}

// The convictions entries come with the dashboard answer, after the first paint: wait for the requests to settle, then for two identical reads
// (stability of the menu) before reading; no assertion changes.
async function adressesDuMenu(page: Page): Promise<string[]> {
  await page.waitForLoadState("networkidle");
  let precedent = await lireAdressesDuMenu(page);
  for (let essai = 0; essai < 20; essai++) {
    await page.waitForTimeout(150);
    const courant = await lireAdressesDuMenu(page);
    if (JSON.stringify(courant) === JSON.stringify(precedent)) return courant;
    precedent = courant;
  }
  return precedent;
}

const boutonRepli = (page: Page) => page.getByRole("button", { name: new RegExp(`^(${libelle("nav.collapse")}|${libelle("nav.expand")})$`) });

async function axe(page: Page, ecran: string, etat: "déplié" | "replié"): Promise<void> {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETTES).analyze();
  expect(r.violations.map((v) => v.id), `violations axe : ${ecran} (${etat}) : ${r.violations.map((v) => v.id).join(", ")}`).toEqual([]);
}

test("collapse by keyboard: aria-expanded becomes false, the name becomes the expand name, focus stays on the button, every entry is still found by its label", async ({ page }) => {
  await page.goto(BASE + "/#/");
  const bouton = boutonRepli(page);
  await expect(bouton).toHaveAttribute("aria-expanded", "true");
  await expect(bouton).toHaveAccessibleName(libelle("nav.collapse"));
  const avant = await adressesDuMenu(page);
  await bouton.focus();
  await page.keyboard.press("Enter");
  await expect(bouton).toHaveAttribute("aria-expanded", "false");
  await expect(bouton).toHaveAccessibleName(libelle("nav.expand"));
  await expect(bouton).toBeFocused();
  await expect(page.getByRole("link", { name: libelle("nav.home") })).toHaveCount(1);
  expect(await adressesDuMenu(page)).toEqual(avant);
});

test("collapsed: a keyboard focus on an entry shows its label visibly, Escape hides it without moving focus", async ({ page }) => {
  await page.goto(BASE + "/#/");
  await boutonRepli(page).click();
  const entree = page.getByRole("link", { name: libelle("nav.home") });
  await entree.focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Shift+Tab");
  await expect(entree).toBeFocused();
  const visible = await entree.evaluate((e) => {
    const r = e.getBoundingClientRect();
    const voisin = document.elementFromPoint(r.right + 8, r.top + r.height / 2);
    return voisin !== null && (voisin.textContent ?? "").includes(e.textContent ?? "") && getComputedStyle(voisin).visibility !== "hidden";
  });
  expect(visible, "the label is shown next to the focused entry").toBe(true);
  await page.keyboard.press("Escape");
  await expect(entree).toBeFocused();
});

test("collapsed: the main column reads the wide content width token", async ({ page }) => {
  await page.goto(BASE + "/#/");
  const normal = await page.locator("main").evaluate((e) => getComputedStyle(e).maxWidth);
  await boutonRepli(page).click();
  const large = await page.locator("main").evaluate((e) => getComputedStyle(e).maxWidth);
  expect(large).not.toBe(normal);
  const jeton = await page.evaluate(() => {
    const sonde = document.createElement("div");
    sonde.style.maxWidth = "var(--content-max-width-wide)";
    document.body.appendChild(sonde);
    const valeur = getComputedStyle(sonde).maxWidth;
    sonde.remove();
    return valeur;
  });
  expect(large, "the collapsed main column reads content-max-width-wide").toBe(jeton);
});

test("the collapsed state is kept between screens, expanded at each load, and nothing is written to browser storage", async ({ page }) => {
  await page.goto(BASE + "/#/");
  const stockage = () => page.evaluate(() => JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)]));
  const avant = await stockage();
  await boutonRepli(page).click();
  await page.getByRole("link", { name: libelle("nav.dashboard") }).click();
  await expect(boutonRepli(page)).toHaveAttribute("aria-expanded", "false");
  expect(await stockage()).toBe(avant);
  await page.reload();
  await expect(boutonRepli(page)).toHaveAttribute("aria-expanded", "true");
});

test("the skip link is the first Tab stop, visible when focused, and moves focus to the main content", async ({ page }) => {
  await page.goto(BASE + "/#/");
  // The spec makes the skip link the first focusable element of every screen of the shell (N3), and the start screen is not one: wait for the shell before the first Tab.
  await page.locator("aside nav").waitFor();
  await page.keyboard.press("Tab");
  const lien = page.getByRole("link", { name: libelle("nav.skipToContent") });
  await expect(lien).toBeFocused();
  await expect(lien).toBeVisible();
  const boite = await lien.boundingBox();
  expect(boite !== null && boite.x >= 0 && boite.y >= 0, "the focused skip link is on screen").toBe(true);
  await page.keyboard.press("Enter");
  expect(await page.evaluate(() => document.activeElement?.tagName)).toBe("MAIN");
});

test("every screen, expanded and collapsed: no axe violation (wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa), one document title per screen, no horizontal scroll at 320 px", async ({ page }) => {
  await declarerAdmin(page);
  const adresses = await adressesDuMenu(page);
  expect(adresses.length, "home, convictions, dashboard, sheets and accounts").toBeGreaterThanOrEqual(5);
  const titres = new Set<string>();
  for (const adresse of adresses) {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(BASE + "/" + adresse);
    await axe(page, adresse, "déplié");
    titres.add(await page.title());
    await boutonRepli(page).click();
    await axe(page, adresse, "replié");
    await page.setViewportSize({ width: 320, height: 640 });
    await page.goto(BASE + "/" + adresse);
    const defilement = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(defilement, `défilement horizontal à 320 px : ${adresse}`).toBeLessThanOrEqual(0);
  }
  expect(titres.size, "document titles unique per screen").toBe(adresses.length);
});

test("start screen: axe runs on its failure state (probe aborted, retry button checked) and on its probe state (probe held)", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort());
  await page.goto(BASE + "/#/");
  const reessayer = page.getByRole("button", { name: libelle("page.retry") });
  await expect(reessayer).toBeVisible();
  await axe(page, "démarrage (échec)", "déplié");
  const boite = await reessayer.boundingBox();
  expect(boite !== null && boite.width >= 44 && boite.height >= 44, "the retry button meets the minimum target").toBe(true);
  await page.unroute("**/api/**");
  await page.route("**/api/**", async (route) => {
    await new Promise((fin) => setTimeout(fin, 4000));
    await route.continue();
  });
  await page.goto(BASE + "/#/");
  await axe(page, "démarrage (sonde)", "déplié");
  await page.setViewportSize({ width: 320, height: 640 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), "défilement horizontal à 320 px : démarrage").toBeLessThanOrEqual(0);
});

test("reduced motion: the transition duration of the entries and the collapse button is zero", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(BASE + "/#/");
  for (const localisateur of [page.locator("aside nav a").first(), boutonRepli(page)]) {
    const duree = await localisateur.evaluate((e) => getComputedStyle(e).transitionDuration);
    expect(duree.split(",").every((d) => parseFloat(d) === 0), "transition duration " + duree).toBe(true);
  }
});

test("every focusable element outside running text is at least the minimum target (2.75rem) on every screen, language selector, identifier field and filters included", async ({ page }) => {
  await declarerAdmin(page);
  const minimum = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize) * 2.75);
  for (const adresse of await adressesDuMenu(page)) {
    await page.goto(BASE + "/" + adresse);
    await page.evaluate(() => document.fonts.ready);
    const mesurer = () => page.evaluate((m) =>
      [...document.querySelectorAll("a, button, select, input, label")]
        .filter((e) => {
          const el = e as HTMLElement;
          const r = el.getBoundingClientRect();
          if (r.width === 0 || r.height === 0) return false;
          if (el.tagName === "LABEL" && el.querySelector("input, select, textarea") === null) return false;
          if (el.tagName === "A" && el.closest("p, li") !== null && (el.closest("p, li")!.textContent ?? "").trim() !== (el.textContent ?? "").trim()) return false;
          return r.width < m - 0.5 || r.height < m - 0.5;
        })
        .map((e) => {
          const r = (e as HTMLElement).getBoundingClientRect();
          return (e as HTMLElement).tagName + ":" + ((e as HTMLElement).textContent ?? "").trim().slice(0, 30) + " (" + r.width.toFixed(1) + "x" + r.height.toFixed(1) + " px)";
        }),
    minimum);
    // Stabilised measure: two identical successive measures once the fonts are loaded, before the assertion.
    let petits = await mesurer();
    for (let essai = 0; essai < 20; essai++) {
      await page.waitForTimeout(100);
      const suivante = await mesurer();
      const stable = JSON.stringify(suivante) === JSON.stringify(petits);
      petits = suivante;
      if (stable) break;
    }
    expect(petits, `targets under the minimum (${minimum}px, 2.75rem) on page ${adresse}: element and measured size listed`).toEqual([]);
  }
});

test("the focus ring stays visible on every control of the navigation and on the collapse button", async ({ page }) => {
  await page.goto(BASE + "/#/");
  await page.keyboard.press("Tab");
  for (let i = 0; i < 12; i++) {
    await page.keyboard.press("Tab");
    const ok = await page.evaluate(() => {
      const e = document.activeElement as HTMLElement | null;
      if (e === null || e === document.body) return true;
      const s = getComputedStyle(e);
      return (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== "none";
    });
    expect(ok, "focus indicator at stop " + i).toBe(true);
  }
});
