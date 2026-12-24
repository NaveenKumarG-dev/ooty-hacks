import { chromium } from "playwright-core";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_4_contain_visualization");
const beforeDir = resolve(outDir, "screenshots/before");
mkdirSync(beforeDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });

try {
  // Capture synthetic high-wind BEFORE at 1920x1080, 1440x900, 1366x768 (shows long wind arrows!)
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await ctx.newPage();
  await page.goto(base + "/#contain", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.locator(".ct-leaflet").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(700);
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(700);

  await page.screenshot({ path: resolve(beforeDir, "01_wind_split_1920x1080.png") });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(beforeDir, "02_wind_split_1440x900.png") });
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(beforeDir, "03_wind_split_1366x768.png") });

  // Diff & Avoided BEFORE at 1920x1080
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.waitForTimeout(400);
  await page.getByRole("tab", { name: "Diff overlay" }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(beforeDir, "04_wind_diff_1920x1080.png") });
  await page.getByRole("tab", { name: "Avoided area" }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(beforeDir, "05_wind_avoided_1920x1080.png") });
  await ctx.close();

  // Kelly T0 BEFORE at 1920x1080
  const ctx2 = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const p2 = await ctx2.newPage();
  await p2.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await p2.locator(".status .connected").waitFor({ timeout: 25000 });
  await p2.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await p2.getByRole("button", { name: /Run detection/i }).click();
  await p2.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await p2.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await p2.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await p2.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await p2.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });
  await p2.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await p2.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  await p2.getByRole("button", { name: /Run simulation/i }).click();
  await p2.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await p2.waitForTimeout(700);
  await p2.screenshot({ path: resolve(beforeDir, "06_kelly_T0_split_1920x1080.png") });
  await ctx2.close();
  console.log("BEFORE_SHOTS_OK");
} finally {
  await browser.close();
}
