import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_3_5");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const report = { page_errors: [], console_errors: [], failed_api_requests: [], workflows: {} };

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => report.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (!txt.includes("tile.") && !txt.includes("ArcGIS") && !txt.includes("openstreetmap")) {
        report.console_errors.push(txt);
      }
    }
  });
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      report.failed_api_requests.push({ url: res.url(), status: res.status() });
    }
  });

  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 20000 });
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.waitForTimeout(1200);

  // Verify Kelly Fire is auto-loaded as default!
  const headingMeta = await page.locator(".heading .meta").innerText();
  assert.match(headingMeta, /Kelly Fire — Historical Satellite Replay/i);
  assert.match(headingMeta, /S2B_10TDM_20230815_0_L2A/);
  await page.screenshot({ path: resolve(shotsDir, "11_kelly_default_loaded_1440x900.png") });
  report.workflows.kelly_default_loaded = "passed";

  // Run LIVE detection on cached raw Sentinel-2 Day 0 COG
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 45000 });
  await page.waitForTimeout(1000);
  const detTxt = await page.locator(".pg-side-body").innerText();
  assert.match(detTxt, /34\s*\(1\.36 ha\)/);
  await page.screenshot({ path: resolve(shotsDir, "12_kelly_detection_day0_1440x900.png") });
  report.workflows.kelly_live_detection = "passed";

  // Wait for Env/Compat (validated US FBFM40!) & verify logistic+guided_net is selected!
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.waitForTimeout(600);
  const envTxt = await page.locator(".pg-side-body").innerText();
  assert.match(envTxt, /validated_conus_fbfm40/);
  await page.screenshot({ path: resolve(shotsDir, "13_kelly_env_fbfm40_1440x900.png") });
  report.workflows.kelly_validated_fbfm40 = "passed";

  // Run LIVE frozen hybrid logistic+guided_net forecast (+48h!)
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.waitForTimeout(400);
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator(".sr-wrap .rf-chart").waitFor({ timeout: 60000 });
  await page.waitForTimeout(800);
  const fcTxt = await page.locator(".pg-side-body").innerText();
  assert.match(fcTxt, /logistic\+guided_net/);
  assert.match(fcTxt, /4\.62/);
  await page.screenshot({ path: resolve(shotsDir, "14_kelly_hybrid_forecast_48h_1440x900.png") });
  report.workflows.kelly_hybrid_forecast_48h = "passed";

  // Scrub to +48h frame to show full progression overlay
  await page.locator(".sr-wrap .rf-plot button").last().click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(shotsDir, "15_kelly_hybrid_plus48h_map_1440x900.png") });

  assert.equal(report.page_errors.length, 0);
  assert.equal(report.console_errors.length, 0);
  assert.equal(report.failed_api_requests.length, 0);
  writeFileSync(resolve(outDir, "kelly_browser_verification.json"), JSON.stringify(report, null, 2));
  console.log("ALL KELLY FIRE BROWSER VERIFICATION WORKFLOWS PASSED!");
} finally {
  await browser.close();
}
