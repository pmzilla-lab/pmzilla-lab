// Demo journey of the identity (mothra-pmzilla-identity, specs "Blue band", "Mascot on the home", WCAG 2.2 AA): the home band is blue with a white
// title, holds the decorative Mascot and not the large silhouette; the dashboard band holds no Mascot. Written, not run, before the code
// (the final command runs it). Same address and import path as squelette.spec.ts.
import { expect, test } from "../../mothra/node_modules/@playwright/test";

const BASE = process.env.MOTHRA_E2E_URL ?? "";

test("the home band is blue with a white title, holds the Mascot as decoration and no large silhouette", async ({ page }) => {
  await page.goto(`${BASE}/`);
  const bandeau = page.locator("main .bandeau-marque").first();
  await expect(bandeau).toBeVisible();
  expect(await bandeau.evaluate((e) => getComputedStyle(e).backgroundColor)).toBe("rgb(31, 95, 184)");
  const titre = bandeau.getByRole("heading", { level: 1 });
  expect(await titre.evaluate((e) => getComputedStyle(e).color)).toBe("rgb(255, 255, 255)");
  const mascotte = bandeau.locator("svg.mascotte");
  await expect(mascotte).toHaveCount(1);
  await expect(mascotte).toHaveAttribute("aria-hidden", "true");
  await expect(page.locator("svg.silhouette-grande")).toHaveCount(0);
  // Not exposed to assistive technologies: no image role named in the band.
  await expect(bandeau.getByRole("img")).toHaveCount(0);
  // The logo stays in the side column, never in the band.
  await expect(bandeau.locator("img")).toHaveCount(0);
});

test("the focus ring inside the band is white (focus-on-hero)", async ({ page }) => {
  await page.goto(`${BASE}/`);
  const bandeau = page.locator("main .bandeau-marque").first();
  const ajoute = await bandeau.evaluate((e) => {
    const b = document.createElement("button");
    b.id = "essai-focus";
    e.appendChild(b);
    b.focus();
    return getComputedStyle(b).outlineColor;
  });
  expect(ajoute).toBe("rgb(255, 255, 255)");
});

// F3 (Argus): each conviction page of the closed list opens with the one band, first child of main, holding the only h1 and the small silhouette.
for (const genre of ["lead_cycle_h1", "lead_cycle_h5", "epic_governance_wait"]) {
  test(`the conviction page ${genre} opens with the brand band, first child of main, one h1, decorative small silhouette`, async ({ page }) => {
    await page.goto(`${BASE}/#/conviction/${genre}`);
    const bandeau = page.locator("main > .bandeau-marque:first-child");
    await expect(bandeau).toHaveCount(1);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
    await expect(bandeau.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(bandeau.locator("svg.silhouette-petite")).toHaveCount(1);
    await expect(bandeau.locator("svg.silhouette-petite")).toHaveAttribute("aria-hidden", "true");
    await expect(page.locator("svg.mascotte")).toHaveCount(0);
    await expect(bandeau.getByRole("img")).toHaveCount(0);
    expect(await bandeau.evaluate((e) => getComputedStyle(e).backgroundColor)).toBe("rgb(31, 95, 184)");
  });
}

test("the dashboard band holds no Mascot and keeps the small silhouette", async ({ page }) => {
  await page.goto(`${BASE}/`);
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Lead time against cycle time" })).toBeVisible();
  await expect(page.locator("svg.mascotte")).toHaveCount(0);
  await expect(page.locator("main .bandeau-marque svg.silhouette-petite")).toHaveCount(1);
});

// WCAG 2.2 AA, points that the UX review (revues/identite-ux.md, F1) found unproved by static captures: 200 % zoom and reflow
// (1.4.4, 1.4.10), reading order (1.3.2), keyboard focus (2.4.3, 2.4.7). Zoom 200 % of a 1280 px window is a 640 px CSS viewport; reflow is 320 px.
// Screenshots are attached to the Playwright report.
const ECRANS: { nom: string; ouvrir: (page: import("../../mothra/node_modules/@playwright/test").Page) => Promise<void> }[] = [
  { nom: "home", ouvrir: async (page) => { await page.goto(`${BASE}/`); } },
  {
    nom: "dashboard",
    ouvrir: async (page) => {
      await page.goto(`${BASE}/`);
      await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Dashboard" }).click();
      await expect(page.getByRole("heading", { name: "Lead time against cycle time" })).toBeVisible();
    },
  },
  { nom: "conviction", ouvrir: async (page) => { await page.goto(`${BASE}/#/conviction/lead_cycle_h1`); } },
];

for (const ecran of ECRANS) {
  for (const [largeur, critere] of [[640, "1.4.4 zoom 200 %"], [320, "1.4.10 reflow 320 px"]] as const) {
    test(`${ecran.nom}: ${critere} keeps the content and has no horizontal scroll`, async ({ page }, testInfo) => {
      await page.setViewportSize({ width: largeur, height: 800 });
      await ecran.ouvrir(page);
      await expect(page.locator("main").getByRole("heading", { level: 1 })).toBeVisible();
      const mesure = await page.evaluate(() => {
        const racine = document.documentElement;
        const main = document.querySelector("main");
        const debordants = Array.from(document.querySelectorAll("main *")).filter((e) => {
          const r = e.getBoundingClientRect();
          return r.width > 0 && (r.right > window.innerWidth + 1 || r.left < -1);
        }).length;
        return { defilement: racine.scrollWidth - racine.clientWidth, debordants, texteMain: (main?.textContent ?? "").trim().length };
      });
      expect(mesure.defilement).toBeLessThanOrEqual(0);
      expect(mesure.debordants).toBe(0);
      expect(mesure.texteMain).toBeGreaterThan(0);
      await testInfo.attach(`${ecran.nom}-${largeur}px`, { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });
    });
  }

  test(`${ecran.nom}: 1.3.2 DOM order of the landmarks is the visual order (side column, then band first in main, then content)`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await ecran.ouvrir(page);
    await expect(page.locator("main").getByRole("heading", { level: 1 })).toBeVisible();
    const ordre = await page.evaluate(() => {
      const nav = document.querySelector("nav");
      const main = document.querySelector("main");
      if (!nav || !main) return null;
      const enfants = Array.from(main.children).map((e) => e.getBoundingClientRect().top);
      return {
        navAvantMain: !!(nav.compareDocumentPosition(main) & Node.DOCUMENT_POSITION_FOLLOWING),
        navAGauche: nav.getBoundingClientRect().left <= main.getBoundingClientRect().left,
        bandeauPremier: main.firstElementChild?.classList.contains("bandeau-marque") ?? false,
        hauteursCroissantes: enfants.every((t, i) => i === 0 || t >= enfants[i - 1] - 1),
      };
    });
    expect(ordre).not.toBeNull();
    expect(ordre).toEqual({ navAvantMain: true, navAGauche: true, bandeauPremier: true, hauteursCroissantes: true });
    await testInfo.attach(`${ecran.nom}-ordre-lecture`, { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });
  });

  test(`${ecran.nom}: 2.4.3 and 2.4.7 tab order follows the DOM and every focus stop shows a visible indicator`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await ecran.ouvrir(page);
    await expect(page.locator("main").getByRole("heading", { level: 1 })).toBeVisible();
    expect(await page.locator("[tabindex]:not([tabindex='0']):not([tabindex='-1'])").count()).toBe(0);
    const arrets: { visible: boolean; indicateur: boolean; position: number }[] = [];
    for (let i = 0; i < 25; i++) {
      await page.keyboard.press("Tab");
      const arret = await page.evaluate(() => {
        const e = document.activeElement as HTMLElement | null;
        if (!e || e === document.body) return null;
        const r = e.getBoundingClientRect();
        const s = getComputedStyle(e);
        const tous = Array.from(document.querySelectorAll("a[href],button,input,select,textarea,[tabindex='0']"));
        return {
          visible: r.width > 0 && r.height > 0,
          indicateur: (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2) || (s.boxShadow !== "none" && s.boxShadow !== ""),
          position: tous.indexOf(e),
        };
      });
      if (!arret) break;
      arrets.push(arret);
      if (i === 2) await testInfo.attach(`${ecran.nom}-focus`, { body: await page.screenshot(), contentType: "image/png" });
    }
    expect(arrets.length).toBeGreaterThan(0);
    for (const a of arrets) {
      expect(a.visible).toBe(true);
      expect(a.indicateur).toBe(true);
    }
    const positions = arrets.map((a) => a.position);
    expect(positions).toEqual([...positions].sort((x, y) => x - y));
  });
}
