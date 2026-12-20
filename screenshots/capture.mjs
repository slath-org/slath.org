// SPDX-FileCopyrightText: 2026 Erich Seifert <dev@erichseifert.de>
// SPDX-License-Identifier: CC-BY-SA-4.0
//
// Captures the website's screenshots from the seeded sandbox, signed in as
// sam, in light and dark: parts of pages, cut at the edges of the page's
// own elements. Writes <name>-<theme>.png into the folder given.
//
//   SLATH_URL=http://127.0.0.1:3480 SECRETS=… node capture.mjs <out-dir>

import { chromium } from "playwright";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const url = process.env.SLATH_URL;
const secrets = process.env.SECRETS;
const out = process.argv[2];
if (!url || !secrets || !out) {
  console.error("usage: SLATH_URL=… SECRETS=… node capture.mjs <out-dir>");
  process.exit(2);
}
mkdirSync(out, { recursive: true });

// Each shot: a page, how to get there, and the elements whose edges bound
// the cut (left, top, right, bottom).
const shots = [
  {
    // The merge request's headline and the stack of its changes.
    name: "stack",
    path: "/acme/storefront/merge-requests/1/changes",
    edges: {
      left: "header.page-head",
      top: "header.page-head",
      right: "#readiness",
      bottom: "section:has(> #changes-heading)",
    },
  },
  {
    // One change: its versions, the start of its brief, and the facts.
    name: "change",
    path: "/acme/storefront/merge-requests/1/changes",
    open: (page) => page.getByRole("link", { name: "Accept coupon codes on carts" }).first().click(),
    edges: {
      left: "section:has(> #change-heading)",
      top: "section:has(> #change-heading)",
      right: "aside.details-column",
      bottom: "#brief-item-1",
      bottomEdge: "top",
    },
  },
  {
    // A project's folder: the last change of each entry and its README.
    name: "folder",
    path: "/acme/storefront/tree/main/apps/web",
    edges: {
      left: ".repo-toolbar",
      top: ".repo-toolbar",
      right: ".repo-toolbar",
      bottom: "section.readme",
    },
  },
];

const PAD = 16;

async function box(page, selector) {
  const b = await page.locator(selector).first().boundingBox();
  if (!b) throw new Error(`${selector}: not on the page`);
  return b;
}

async function clipOf(page, edges) {
  const left = (await box(page, edges.left)).x - PAD;
  const top = (await box(page, edges.top)).y - PAD;
  const r = await box(page, edges.right);
  const b = await box(page, edges.bottom);
  const right = r.x + r.width + PAD;
  const bottom = edges.bottomEdge === "top" ? b.y - PAD / 2 : b.y + b.height + PAD;
  return { x: Math.max(0, left), y: Math.max(0, top), width: right - left, height: bottom - top };
}

const password = readFileSync(join(secrets, "sam-password"), "utf8").trim();
// Hinting spaces glyphs unevenly at twice the pixel density (gaps after "t").
const browser = await chromium.launch({ args: ["--font-render-hinting=none"] });
try {
  for (const theme of ["light", "dark"]) {
    // Tall enough that every cut is in the viewport without scrolling.
    const context = await browser.newContext({
      viewport: { width: 1366, height: 2400 },
      deviceScaleFactor: 2,
      colorScheme: theme,
      reducedMotion: "reduce",
      locale: "en-GB",
      timezoneId: "Europe/Berlin",
    });
    const page = await context.newPage();
    await page.goto(`${url}/-/login`);
    await page.fill('input[name="username"]', "sam");
    await page.fill('input[name="password"]', password);
    await Promise.all([
      page.waitForURL((u) => !u.pathname.startsWith("/-/login")),
      page.click('form[action="/-/login"] button[type="submit"]'),
    ]);
    for (const shot of shots) {
      await page.goto(url + shot.path);
      if (shot.open) {
        await Promise.all([page.waitForLoadState("load"), shot.open(page)]);
      }
      await page.waitForLoadState("networkidle");
      await page.evaluate(() => document.fonts.ready);
      // No focus ring or caret left from navigating.
      await page.evaluate(() => document.activeElement?.blur());
      const clip = await clipOf(page, shot.edges);
      const file = join(out, `${shot.name}-${theme}.png`);
      await page.screenshot({ path: file, clip, animations: "disabled", caret: "hide" });
      console.log(`${file}: ${Math.round(clip.width)}×${Math.round(clip.height)}`);
    }
    await context.close();
  }
} finally {
  await browser.close();
}
