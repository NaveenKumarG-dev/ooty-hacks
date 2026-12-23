import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const outDir = resolve(here, "../../reports/phase_10_2_prevent_geospatial");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const report = {
  base_url: base,
  tests: {},
  console_errors: [],
  page_errors: [],
  screenshots: [],
};

async function shot(page, name) {
  const full = resolve(shotsDir, name);
  await page.screenshot({ path: full, fullPage: true });
  report.screenshots.push(name);
  console.log("  [SHOT]", name);
}

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 920 } });
  page.on("pageerror", (e) => report.page_errors.push(e.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") report.console_errors.push(msg.text());
  });

  // === TEST A: Default Mudumalai region ===
  await page.goto(base + "/#risk", { waitUntil: "networkidle" });
  await page.locator(".pg-leaflet").waitFor({ timeout: 25000 });
  await page.getByText("Mudumalai", { exact: false }).first().waitFor();
  await page.getByText("API connected").waitFor({ timeout: 20000 });
  await page.getByText("Experimental · Unvalidated for India").waitFor();
  // Give satellite tiles a brief moment to settle for clean visual capture
  await page.waitForTimeout(2000);
  await shot(page, "01_risk_default_mudumalai_empty.png");

  // Click shared header "Run simulation" button
  await page.locator("header ~ main .primary, main .heading .primary").first().click();
  await page.locator(".pg-raster-overlay").waitFor({ timeout: 60000 });
  await page.getByText("within_grid_rank_v1").first().waitFor();
  // Assert dynamic bands & weather updated
  const bandCnt = await page.locator(".band").count();
  assert.equal(bandCnt, 5);
  const tempText = await page.locator(".weather b").first().innerText();
  assert.doesNotMatch(tempText, /^—/);
  await page.waitForTimeout(1000);
  await shot(page, "02_risk_mudumalai_susceptibility.png");

  // Switch to Elevation layer + adjust opacity
  await page.getByRole("button", { name: "Layers" }).click();
  await page.getByText("Elevation (Copernicus DEM GLO-30, m)").click();
  await page.locator(".pg-opacity input[type='range']").fill("0.85");
  await page.waitForTimeout(400);
  await shot(page, "03_risk_mudumalai_elevation_layer.png");

  // Switch back to Susceptibility and click center of map to inspect cell
  await page.getByText("Relative susceptibility bands").click();
  await page.getByRole("button", { name: "Layers" }).click(); // close menu
  const mapBox = await page.locator(".pg-leaflet").boundingBox();
  await page.mouse.click(mapBox.x + mapBox.width / 2, mapBox.y + mapBox.height / 2);
  await page.locator(".pg-cell-card").waitFor({ timeout: 5000 });
  const cellText = await page.locator(".pg-cell-card").innerText();
  assert.match(cellText, /WorldCover/);
  assert.match(cellText, /FBFM40/);
  assert.match(cellText, /EMC proxy/);
  await shot(page, "04_risk_mudumalai_cell_inspect.png");
  await page.getByLabel("Close cell details").click();

  // Expand compatibility matrix
  await page.getByText("Show matrix").click();
  await page.locator("table tbody tr").first().waitFor();
  report.tests.test_a_default_mudumalai = {
    status: "PASS",
    bands: bandCnt,
    weather_temp_sample: tempText,
    cell_inspect_verified: true,
    compat_matrix_rows: await page.locator("table tbody tr").count(),
  };

  // === TEST B: Custom BBOX (Ooty / Nilgiris Ridge — distinct elevation, urban/water masks, weather) ===
  const inputs = page.locator(".pg-bbox-inputs input");
  await inputs.nth(0).fill("76.6800");
  await inputs.nth(1).fill("11.3800");
  await inputs.nth(2).fill("76.7450");
  await inputs.nth(3).fill("11.4400");
  await inputs.nth(3).blur();
  await page.waitForTimeout(600);
  // Stale overlay MUST be cleared automatically!
  assert.equal(await page.locator(".pg-raster-overlay").count(), 0);
  await page.getByText("Region updated — previous results cleared").waitFor();

  await page.locator("main .heading .primary").first().click();
  await page.locator(".pg-raster-overlay").waitFor({ timeout: 60000 });
  const customTemp = await page.locator(".weather b").first().innerText();
  assert.notEqual(customTemp, tempText, "Custom Ooty BBOX should return distinct real weather vs Mudumalai");
  await page.getByText("559 masked", { exact: false }).waitFor({ timeout: 10000 });
  await page.waitForTimeout(1000);
  await shot(page, "05_risk_custom_ooty_bbox.png");
  report.tests.test_b_custom_bbox = {
    status: "PASS",
    mudumalai_temp: tempText,
    ooty_temp: customTemp,
    stale_overlay_cleared: true,
    urban_water_masked_verified: true,
  };

  // === TEST C: Map interactions (zoom, fullscreen, clear, restore, draw toggle, offline grid) ===
  await page.getByLabel("Zoom in").click();
  await page.getByLabel("Zoom out").click();
  await page.getByLabel("Toggle full map").click();
  await page.waitForTimeout(250);
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Draw BBOX" }).click();
  await page.getByRole("button", { name: "Cancel draw" }).click();
  await page.getByRole("button", { name: "Clear" }).click();
  assert.equal(await page.locator(".pg-raster-overlay").count(), 0);
  await page.getByRole("button", { name: "Mudumalai", exact: true }).click();
  await page.waitForTimeout(500);
  report.tests.test_c_map_interactions = { status: "PASS" };

  // === TEST D: Error handling (invalid zero-area BBOX) ===
  await inputs.nth(0).fill("76.50");
  await inputs.nth(2).fill("76.50");
  await inputs.nth(2).blur();
  await page.getByRole("alert").waitFor({ timeout: 8000 });
  const errMsg = await page.getByRole("alert").innerText();
  assert.match(errMsg, /Zero-area|invalid/i);
  await shot(page, "06_risk_invalid_bbox_error.png");
  await page.getByRole("button", { name: "Mudumalai", exact: true }).click();
  await page.waitForTimeout(500);
  report.tests.test_d_error_handling = { status: "PASS", error_shown: errMsg.slice(0, 120) };

  // === TEST E: Offline execution (cached real Mudumalai data, PREVENT newly executed, Offline Grid basemap) ===
  await page.getByRole("button", { name: "Offline Grid" }).click();
  await page.getByText("Offline cache only").click();
  await page.locator("main .heading .primary").first().click();
  await page.locator(".pg-raster-overlay").waitFor({ timeout: 20000 });
  await page.getByText("Cached real data (newly executed)").waitFor({ timeout: 10000 });
  await page.waitForTimeout(600);
  await shot(page, "07_risk_mudumalai_offline_cached_run.png");
  report.tests.test_e_offline_execution = {
    status: "PASS",
    badge: "Cached real data (newly executed)",
  };

  // Responsive check (320px, 768px, 1440px)
  const overflow = {};
  for (const w of [320, 768, 1440]) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(200);
    overflow[String(w)] = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  }
  report.responsive_overflow = overflow;

  await page.close();
  writeFileSync(resolve(outDir, "browser_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log("=== ALL PHASE 10.2 BROWSER TESTS PASSED ===");
  console.log(JSON.stringify(report, null, 2));
  assert.deepEqual(report.page_errors, []);
} finally {
  await browser.close();
}
