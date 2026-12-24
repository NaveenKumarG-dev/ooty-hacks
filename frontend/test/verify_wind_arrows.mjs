import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_4");
const shotsDir = resolve(outDir, "screenshots/wind_arrows");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const summary = {
  page_errors: [],
  console_errors: [],
  historical: {},
  satellite: {},
};

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => summary.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (!txt.includes("tile.") && !txt.includes("ArcGIS") && !txt.includes("openstreetmap")) {
        summary.console_errors.push(txt);
      }
    }
  });

  // --- 1. Historical REACT map ---
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.locator(".rf-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  // Wait for wind arrowheads to appear
  await page.locator(".rf-map-shell .fl-wind-arrowhead").first().waitFor({ timeout: 25000 });
  await page.waitForTimeout(1200);

  const histStats = await page.evaluate(() => {
    const mapRoot = document.querySelector(".rf-map-shell");
    const arrowheads = mapRoot.querySelectorAll(".fl-wind-arrowhead svg path");
    const circleTips = mapRoot.querySelectorAll("path.leaflet-interactive[d*='a3']");
    const legendArrow = mapRoot.querySelector(".rf-map-legend .fl-wind-legend-icon");
    const rotations = [...arrowheads].slice(0, 6).map((p) => p.getAttribute("transform"));
    return {
      arrowhead_count: arrowheads.length,
      circle_tip_count: circleTips.length,
      has_legend_arrow_svg: Boolean(legendArrow),
      sample_transforms: rotations,
    };
  });
  summary.historical = histStats;
  assert.ok(histStats.arrowhead_count > 0, "Expected directional wind arrowheads on Historical REACT");
  assert.equal(histStats.circle_tip_count, 0, "Found legacy circular wind tip markers on Historical REACT");
  assert.equal(histStats.has_legend_arrow_svg, true, "Missing arrow SVG in Historical REACT legend");

  await page.screenshot({ path: resolve(shotsDir, "after_historical_react_1440x900.png") });

  // Toggle wind layer off and verify arrows + legend hide cleanly
  await page.getByRole("button", { name: /Layers|Overlays/i }).first().click();
  const windCheckbox = page.locator("label", { hasText: /Wind vectors/i }).locator("input[type='checkbox']");
  await windCheckbox.uncheck();
  await page.waitForTimeout(250);
  const histHidden = await page.locator(".rf-map-shell .fl-wind-arrowhead").count();
  assert.equal(histHidden, 0, "Wind arrowheads did not hide when layer unchecked");
  await windCheckbox.check();
  await page.waitForTimeout(250);
  await page.getByRole("button", { name: /Layers|Overlays/i }).first().click();
  summary.historical.toggle_visibility_verified = true;

  // Zoom in once and screenshot to verify readable arrow dimensions
  await page.locator(".rf-map-shell").getByRole("button", { name: /Zoom in/i }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(shotsDir, "after_historical_react_zoomed.png") });

  // --- 2. Satellite REACT map (Kelly Fire Day 0) ---
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.locator(".sr-map-shell .fl-wind-arrowhead").first().waitFor({ timeout: 25000 });
  await page.waitForTimeout(1000);

  const satStats = await page.evaluate(() => {
    const mapRoot = document.querySelector(".sr-map-shell");
    const arrowheads = mapRoot.querySelectorAll(".fl-wind-arrowhead svg path");
    const circleTips = mapRoot.querySelectorAll("path.leaflet-interactive[d*='a3.2']");
    const legendArrow = mapRoot.querySelector(".rf-map-legend .fl-wind-legend-icon");
    const rotations = [...arrowheads].slice(0, 6).map((p) => p.getAttribute("transform"));
    return {
      arrowhead_count: arrowheads.length,
      circle_tip_count: circleTips.length,
      has_legend_arrow_svg: Boolean(legendArrow),
      sample_transforms: rotations,
    };
  });
  summary.satellite = satStats;
  assert.ok(satStats.arrowhead_count > 0, "Expected directional wind arrowheads on Satellite REACT");
  assert.equal(satStats.circle_tip_count, 0, "Found legacy circular wind tip markers on Satellite REACT");
  assert.equal(satStats.has_legend_arrow_svg, true, "Missing arrow SVG in Satellite REACT legend");

  await page.screenshot({ path: resolve(shotsDir, "after_satellite_react_1440x900.png") });

  // Verify arrowhead zoom-in on Satellite REACT
  await page.locator(".sr-map-shell").getByRole("button", { name: /Zoom in/i }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(shotsDir, "after_satellite_react_zoomed.png") });

  // Hover one arrowhead to confirm tooltip appears cleanly
  const firstHead = page.locator(".sr-map-shell .fl-wind-arrowhead").first();
  await firstHead.hover();
  await page.waitForTimeout(300);
  const tipCount = await page.locator(".leaflet-tooltip").count();
  summary.satellite.tooltip_visible_on_hover = tipCount > 0;
  summary.satellite.tooltip_text = tipCount > 0 ? await page.locator(".leaflet-tooltip").first().innerText() : "";

  assert.equal(summary.page_errors.length, 0, "Page errors: " + JSON.stringify(summary.page_errors));
  assert.equal(summary.console_errors.length, 0, "Console errors: " + JSON.stringify(summary.console_errors));

  writeFileSync(resolve(outDir, "wind_arrow_verification.json"), JSON.stringify(summary, null, 2));
  console.log("WIND_ARROW_VERIFICATION_OK", JSON.stringify(summary, null, 2));
} finally {
  await browser.close();
}
