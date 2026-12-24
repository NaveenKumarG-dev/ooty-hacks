import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_unified_demo");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const summary = {
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  steps: {},
  metrics: {},
  offline_rehearsal: {},
};

function attachMonitors(page, bucket) {
  page.on("pageerror", (e) => bucket.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (
        !txt.includes("tile.") &&
        !txt.includes("ArcGIS") &&
        !txt.includes("openstreetmap") &&
        !txt.includes("ERR_FAILED")
      ) {
        bucket.console_errors.push(txt);
      }
    }
  });
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      bucket.failed_api_requests.push({ url: res.url(), status: res.status() });
    }
  });
}

try {
  // ===== PASS 1: FULL UNIFIED LIFECYCLE (1920x1080 + 1440x900 + 1366x768) =====
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  attachMonitors(page, summary);

  // 1. PREVENT default = Kelly Fire pre-fire 2023-08-14
  await page.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.locator(".pg-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.waitForTimeout(900);

  const metaPre = await page.locator(".heading .meta").innerText();
  assert.match(metaPre, /Kelly Fire — Historical Replay/i);
  assert.match(metaPre, /2023-08-14/);

  await page.getByRole("button", { name: /Run risk analysis/i }).click();
  await page.locator(".pg-seg-bar").waitFor({ timeout: 45000 });
  await page.waitForTimeout(900);

  const preventSide = await page.locator(".pg-side-body").innerText();
  const preventStrip = await page.locator(".pg-strip").innerText();
  const preventNotice = await page.locator(".pg-notice-bar").innerText();
  assert.match(preventStrip, /57\.82/, "Expected genuine FWI 57.82 on Kelly 2023-08-14");
  assert.match(preventStrip, /Extreme/i);
  assert.match(preventSide, /Unavailable \(null\)/i);
  assert.match(preventSide, /41\.97/);
  assert.doesNotMatch(preventNotice, /India/i);
  assert.match(preventNotice, /Retrospective ERA5/i);
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1),
    false,
    "Horizontal overflow on PREVENT 1920x1080"
  );
  await page.screenshot({ path: resolve(shotsDir, "01_prevent_kelly_1920x1080.png") });
  summary.steps.prevent_kelly_default = "passed";

  // Check Indices tab
  await page.getByRole("tab", { name: /Indices/i }).click();
  await page.waitForTimeout(300);
  const idxTxt = await page.locator(".pg-side-body").innerText();
  assert.match(idxTxt, /95\.7/); // FFMC
  assert.match(idxTxt, /762/);   // DC
  await page.screenshot({ path: resolve(shotsDir, "02_prevent_kelly_indices_1920x1080.png") });
  await page.getByRole("tab", { name: /Summary/i }).click();
  await page.waitForTimeout(200);

  // Viewport checks: 1440x900 and 1366x768
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(400);
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1),
    false,
    "Horizontal overflow on PREVENT 1440x900"
  );
  await page.screenshot({ path: resolve(shotsDir, "10_prevent_kelly_1440x900.png") });
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.waitForTimeout(400);
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1),
    false,
    "Horizontal overflow on PREVENT 1366x768"
  );
  await page.screenshot({ path: resolve(shotsDir, "03_prevent_kelly_1366x768.png") });
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.waitForTimeout(350);
  summary.steps.prevent_responsive_desktop = "passed";

  // 2. Click "Continue to satellite detection" -> verify seamless Kelly transfer
  await page.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await page.locator('[data-testid="sr-lifecycle-banner"]').waitFor({ timeout: 15000 });
  const bannerTxt = await page.locator('[data-testid="sr-lifecycle-banner"]').innerText();
  assert.match(bannerTxt, /2023-08-14/);
  assert.match(bannerTxt, /2023-08-15/);
  assert.match(bannerTxt, /S2B_10TDM_20230815_0_L2A/);
  assert.match(bannerTxt, /did not predict exact ignition timing/i);
  summary.steps.prevent_to_react_handover = "passed";

  // 3. Run genuine live SegFormerWildfire detection
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 15000 });
  await page.waitForTimeout(900);
  const detTxt = await page.locator(".pg-side-body").innerText();
  assert.match(detTxt, /34\s*\(1\.36 ha\)/);
  await page.screenshot({ path: resolve(shotsDir, "04_react_sat_lifecycle_1920x1080.png") });
  await page.locator("#sr-rgb-comparison").scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(shotsDir, "05_react_sat_rgb_compare_1920x1080.png") });
  await page.evaluate(() => window.scrollTo(0, 0));
  summary.steps.react_live_detection = "passed (34 px / 1.36 ha)";

  // 4. Env/Compat + hybrid +48h forecast
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  const envTxt = await page.locator(".pg-side-body").innerText();
  assert.match(envTxt, /validated_conus_fbfm40/);
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator(".sr-wrap .rf-chart").waitFor({ timeout: 60000 });
  await page.waitForTimeout(600);
  const fcTxt = await page.locator(".pg-side-body").innerText();
  assert.match(fcTxt, /logistic\+guided_net/);
  assert.match(fcTxt, /4\.62/);
  await page.locator(".sr-wrap .rf-plot button").last().click();
  await page.waitForTimeout(450);
  await page.screenshot({ path: resolve(shotsDir, "06_react_sat_forecast_48h_1920x1080.png") });
  summary.steps.react_hybrid_forecast_48h = "passed (0.07 -> 4.62 km2)";

  // 5. Verify T0 observed active-fire proxy is default handover mode even while viewing +48h!
  const t0Radio = page.locator('input[name="sr-ho-mode"]').first();
  assert.equal(await t0Radio.isChecked(), true, "T0 observed proxy must be default CONTAIN handover");

  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator(".ct-workspace").waitFor({ timeout: 20000 });
  await page.locator(".ct-sem-pill", { hasText: /Satellite handover/i }).waitFor({ timeout: 20000 });
  await page.locator(".ct-val-bar").waitFor({ timeout: 20000 });

  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(900);
  const ctOv = await page.locator(".ct-side-body").innerText();
  assert.match(ctOv, /0\.07/);
  assert.match(ctOv, /0\.30/);
  assert.match(ctOv, /0\.17/);
  assert.match(ctOv, /0\.13/);
  assert.match(ctOv, /56\.5%/);
  assert.match(ctOv, /18\s*\/\s*18/);
  assert.match(ctOv, /NOT declared contained/i);
  await page.screenshot({ path: resolve(shotsDir, "07_contain_side_by_side_1920x1080.png") });
  summary.metrics.contain_overview = ctOv.replace(/\n+/g, " | ").slice(0, 420);

  await page.getByRole("tab", { name: /Diff overlay/i }).click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(shotsDir, "08_contain_diff_1920x1080.png") });

  await page.getByRole("tab", { name: /Effect\./i }).click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: resolve(shotsDir, "09_contain_effect_1920x1080.png") });
  summary.steps.contain_matched_simulation = "passed (0.07 -> 0.30 vs 0.17, +0.13 km2, 56.5%, 18/18)";

  // 6. Test secondary Mudumalai preset -> generic BBOX-only handover (never infers future date!)
  await page.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 20000 });
  await page.locator(".pg-toolbar-left").getByRole("button", { name: /^Mudumalai$/i }).click();
  await page.waitForTimeout(600);
  const mudMeta = await page.locator(".heading .meta").innerText();
  assert.match(mudMeta, /Mudumalai/i);
  await page.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await page.locator('[data-testid="sr-lifecycle-banner"]').waitFor({ timeout: 15000 });
  const mudBanner = await page.locator('[data-testid="sr-lifecycle-banner"]').innerText();
  assert.match(mudBanner, /no future date inferred/i);
  assert.doesNotMatch(mudBanner, /Kelly Fire/i);
  summary.steps.mudumalai_generic_handover = "passed";

  await page.close();

  // ===== PASS 2: STRICT OFFLINE UNIFIED LIFECYCLE REHEARSAL =====
  const offErrors = { page_errors: [], console_errors: [], failed_api_requests: [], blocked_external: 0 };
  const offCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const offPage = await offCtx.newPage();
  await offPage.route("**/*", (route) => {
    const url = route.request().url();
    if (url.startsWith("http://127.0.0.1") || url.startsWith("http://localhost") || url.startsWith("data:") || url.startsWith("blob:")) {
      return route.continue();
    }
    offErrors.blocked_external += 1;
    return route.abort();
  });
  attachMonitors(offPage, offErrors);

  await offPage.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
  await offPage.locator(".status .connected").waitFor({ timeout: 20000 });
  await offPage.locator(".pg-basemap-tabs").getByRole("button", { name: "Grid" }).click();
  await offPage.getByRole("button", { name: /Run risk analysis/i }).click();
  await offPage.locator(".pg-seg-bar").waitFor({ timeout: 30000 });
  const offFwi = await offPage.locator(".pg-strip").innerText();
  assert.match(offFwi, /57\.82/);
  await offPage.screenshot({ path: resolve(shotsDir, "11_offline_prevent_grid_1440x900.png") });

  await offPage.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await offPage.locator('[data-testid="sr-lifecycle-banner"]').waitFor({ timeout: 15000 });
  await offPage.locator(".pg-basemap-tabs").getByRole("button", { name: "Grid" }).click();
  await offPage.getByRole("button", { name: /Run detection/i }).click();
  await offPage.locator(".sr-status-card.fire_detected").waitFor({ timeout: 45000 });
  await offPage.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await offPage.locator(".sr-fc-form").waitFor({ timeout: 30000 });
  await offPage.locator(".sr-fc-form select").nth(1).selectOption("48");
  await offPage.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await offPage.getByRole("button", { name: /Open in CONTAIN/i }).waitFor({ timeout: 45000 });
  await offPage.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await offPage.locator(".ct-workspace").waitFor({ timeout: 20000 });
  await offPage.locator(".ct-sem-pill", { hasText: /Satellite handover/i }).waitFor({ timeout: 20000 });
  await offPage.getByRole("button", { name: "Grid" }).click();
  await offPage.getByRole("button", { name: /Run simulation/i }).click();
  await offPage.locator(".ct-stage-badge.ok").waitFor({ timeout: 45000 });
  const offCt = await offPage.locator(".ct-side-body").innerText();
  assert.match(offCt, /56\.5%/);
  await offPage.screenshot({ path: resolve(shotsDir, "12_offline_contain_grid_1440x900.png") });
  await offCtx.close();

  summary.offline_rehearsal = offErrors;
  assert.equal(summary.page_errors.length, 0, `Page errors: ${summary.page_errors}`);
  assert.equal(summary.console_errors.length, 0, `Console errors: ${summary.console_errors}`);
  assert.equal(summary.failed_api_requests.length, 0, `Failed APIs: ${JSON.stringify(summary.failed_api_requests)}`);
  assert.equal(offErrors.page_errors.length, 0, `Offline page errors: ${offErrors.page_errors}`);
  assert.equal(offErrors.failed_api_requests.length, 0, `Offline failed APIs: ${JSON.stringify(offErrors.failed_api_requests)}`);
  assert.ok(offErrors.blocked_external > 0, "Expected external requests to be blocked in offline rehearsal");

  writeFileSync(resolve(outDir, "unified_e2e_results.json"), JSON.stringify(summary, null, 2));
  console.log(`PHASE_10_8_UNIFIED_E2E_OK (offline_blocked=${offErrors.blocked_external})`);
} finally {
  await browser.close();
}
