// Change mothra-identity-navigation, reading UX of the 14/12 (points 1, 3 and 7): written first by the tester agent, from the UX reading only. Synthetic dataset.
// Assumptions of the tester, to confirm and never to weaken: the current entry keeps `aria-current="page"` and the class `nav-entree-courante`; the logo link of the column is
// `.nav-logo`; the controls of the bottom of the column are inside `.nav-bas`; the collapse button is found by its role and its catalogue name.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "../../mothra/node_modules/@playwright/test";
import type { Page } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";

function libelle(cle: string): string {
  const catalogue = JSON.parse(readFileSync(resolve(process.cwd(), "mothra/front/src/i18n/en.json"), "utf8")) as Record<string, string>;
  return catalogue[cle] ?? "";
}

const boutonRepli = (page: Page) => page.getByRole("button", { name: new RegExp(`^(${libelle("nav.collapse")}|${libelle("nav.expand")})$`) });

test("collapsed: the current entry has aria-current=page and a marker that is not a colour (computed border, inset shadow or pseudo-element)", async ({ page }) => {
  await page.goto(BASE + "/#/");
  await boutonRepli(page).click();
  const courante = page.locator("aside nav a[aria-current='page']");
  await expect(courante).toHaveCount(1);
  const marque = await page.evaluate(() => {
    const courant = document.querySelector("aside nav a[aria-current='page']") as HTMLElement;
    const autre = [...document.querySelectorAll("aside nav a:not([aria-current])")][0] as HTMLElement;
    const lire = (e: HTMLElement) => {
      const s = getComputedStyle(e);
      const avant = getComputedStyle(e, "::before");
      return { bordure: parseFloat(s.borderInlineStartWidth) > 0 && s.borderInlineStartStyle !== "none", ombre: s.boxShadow.includes("inset"), pseudo: avant.content !== "none" && avant.content !== "normal" && parseFloat(avant.width) > 0 };
    };
    return { courant: lire(courant), autre: lire(autre) };
  });
  const porte = (m: { bordure: boolean; ombre: boolean; pseudo: boolean }) => m.bordure || m.ombre || m.pseudo;
  expect(porte(marque.courant), "the collapsed current entry carries a non-colour marker").toBe(true);
  expect(porte(marque.autre), "the other entries do not").toBe(false);
});

test("collapsed: the language selector, the identifier field and the registration button are out of the tab order and of the accessible tree", async ({ page }) => {
  await page.goto(BASE + "/#/");
  await boutonRepli(page).click();
  const cachés = await page.evaluate(() => {
    const controles = [...document.querySelectorAll(".nav-bas select, .nav-bas input, .nav-bas button")] as HTMLElement[];
    return controles.map((c) => {
      const s = getComputedStyle(c);
      const ancetre = c.closest("[inert], [hidden], [aria-hidden='true']") !== null;
      return { rendu: s.display !== "none" && s.visibility !== "hidden" && c.getClientRects().length > 0, ancetre };
    });
  });
  for (const c of cachés) expect(!c.rendu || c.ancetre, "a hidden control can neither be focused nor read").toBe(true);
  // the whole Tab sequence never lands in the bottom of the column
  await page.locator("body").click({ position: { x: 1, y: 1 } });
  for (let i = 0; i < 30; i += 1) {
    await page.keyboard.press("Tab");
    const dedans = await page.evaluate(() => document.activeElement?.closest(".nav-bas") !== null);
    expect(dedans, `Tab stop ${i + 1} is inside the hidden bottom of the column`).toBe(false);
  }
});

for (const replie of [false, true]) {
  test(`skip link focused (${replie ? "collapsed" : "expanded"}): it does not cover the logo and its focus ring is not cut by the window`, async ({ page }) => {
    await page.goto(BASE + "/#/");
    if (replie) await boutonRepli(page).click();
    // A click on the page sets the starting point of the next Tab to the clicked place (Chromium): the link takes the focus directly, which is the state measured.
    const lien = page.getByRole("link", { name: libelle("nav.skipToContent"), exact: true });
    await lien.focus();
    await expect(lien).toBeFocused();
    const mesure = await page.evaluate(() => {
      const l = document.activeElement as HTMLElement;
      const logo = document.querySelector(".nav-logo") as HTMLElement;
      const a = l.getBoundingClientRect();
      const b = logo.getBoundingClientRect();
      const s = getComputedStyle(l);
      const anneau = parseFloat(s.outlineWidth) + parseFloat(s.outlineOffset);
      const recouvre = a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
      return { recouvre, haut: a.top - anneau, gauche: a.left - anneau };
    });
    expect(mesure.recouvre, "the skip link covers the logo while it has the focus").toBe(false);
    expect(mesure.haut, "the focus ring is cut at the top of the window (WCAG 2.4.11)").toBeGreaterThanOrEqual(0);
    expect(mesure.gauche, "the focus ring is cut at the left of the window").toBeGreaterThanOrEqual(0);
  });
}

// The first Tab stop and the skip link, from the loaded page (WCAG 2.4.1; reading UX of 14/12, point A). Documented state: the page is loaded and idle, nothing has been clicked,
// the focus is on the body. Chromium keeps a starting point for the next Tab: a click, or the replacement of the node that held it, moves it, so no click is made here.
for (const largeur of [1280, 320]) {
  test(`from the loaded page at ${largeur} px, the first Tab reaches the skip link before the logo, and Enter moves the focus into the main content`, async ({ page }) => {
    await page.setViewportSize({ width: largeur, height: largeur === 320 ? 640 : 800 });
    await page.goto(BASE + "/#/");
    await page.waitForLoadState("networkidle");
    await page.keyboard.press("Tab");
    const lien = page.getByRole("link", { name: libelle("nav.skipToContent"), exact: true });
    await expect(lien, "the first Tab stop is the skip link, not the logo").toBeFocused();
    await expect(lien).toBeVisible();
    await page.keyboard.press("Enter");
    const dansMain = await page.evaluate(() => document.querySelector("main")?.contains(document.activeElement) ?? false);
    expect(dansMain, "Enter on the skip link leaves the focus outside the main content").toBe(true);
  });

  test(`collapsed at ${largeur} px, by keyboard: going back from the collapse button reaches the logo, then the skip link, which is the first stop`, async ({ page }) => {
    await page.setViewportSize({ width: largeur, height: largeur === 320 ? 640 : 800 });
    await page.goto(BASE + "/#/");
    await page.waitForLoadState("networkidle");
    const bouton = boutonRepli(page);
    for (let i = 0; i < 6 && !(await bouton.evaluate((b) => b === document.activeElement)); i += 1) await page.keyboard.press("Tab");
    await expect(bouton).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(bouton).toHaveAttribute("aria-expanded", "false");
    await page.keyboard.press("Shift+Tab");
    expect(await page.evaluate(() => document.activeElement?.matches(".nav-logo") ?? false), "the stop before the collapse button is the logo").toBe(true);
    await page.keyboard.press("Shift+Tab");
    await expect(page.getByRole("link", { name: libelle("nav.skipToContent"), exact: true }), "the stop before the logo is the skip link").toBeFocused();
    await page.keyboard.press("Enter");
    expect(await page.evaluate(() => document.querySelector("main")?.contains(document.activeElement) ?? false), "Enter on the skip link leaves the focus outside the main content").toBe(true);
  });
}
