import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_5");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });

const summary = {
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  steps: {},
  metrics: {},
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
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      summary.failed_api_requests.push({ url: res.url(), status: res.status() });
    }
  });

  // 1. Open BLACKOUT (defaults to CAL01 ck42)
  await page.goto(base + "/#blackout", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.locator(".bo-land svg").waitFor({ timeout: 30000 });
  await page.waitForTimeout(800);

  // Verify wind arrows, legend SVG arrow, CAL01 calibration metrics card
  const windArrowCount = await page.locator(".bo-wind-arrow").count();
  const hasLegendArrow = await page.locator(".bo-map .fl-wind-legend-icon").count();
  assert.equal(windArrowCount, 16, `Expected 16 directional wind arrows, got ${windArrowCount}`);
  assert.ok(hasLegendArrow >= 1, "Expected wind arrow SVG in BLACKOUT legend");
  const evalText = await page.locator(".bo-eval-card").innerText();
  assert.ok(evalText.includes("0.9199") && evalText.includes("0.0512") && evalText.includes("0.2017"), "Missing CAL01 calibration metrics");
  assert.ok(evalText.includes("Not a live run score"), "CAL01 historical disclaimer missing");
  summary.steps.cal01_loaded_with_wind_arrows = `passed (${windArrowCount} arrows)`;
  await page.screenshot({ path: resolve(shotsDir, "01_blackout_cal01_ck42_1440x900.png"), fullPage: true });

  // 2. Run Tactical planner (`v2_candidate_gen_only`, 60 min)
  await page.getByRole("button", { name: /Run simulated plan/i }).click();
  await page.locator(".bo-target").first().waitFor({ timeout: 30000 });
  const tacTargets = await page.locator(".bo-target").count();
  assert.ok(tacTargets > 0 && tacTargets <= 6, `Unexpected tactical target count: ${tacTargets}`);
  const routeLines = await page.locator('line[stroke="#6ae7d6"]').count();
  assert.equal(routeLines, tacTargets, "Each target must have an origin->target route line");
  summary.steps.tactical_planner = `passed (${tacTargets} targets, ${routeLines} routes)`;
  await page.screenshot({ path: resolve(shotsDir, "02_blackout_cal01_tactical_1440x900.png") });

  // 3. Switch layers: +30m, +60m, Unobserved / stale, Entropy (bits), Conflicts
  await page.locator(".bo-layer-tabs button", { hasText: "New spread +60m" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: resolve(shotsDir, "03_blackout_cal01_new60_1440x900.png") });

  await page.locator(".bo-layer-tabs button", { hasText: "Unobserved / stale" }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: resolve(shotsDir, "04_blackout_cal01_unobserved_1440x900.png") });

  await page.locator(".bo-layer-tabs button", { hasText: "Entropy (bits)" }).click();
  await page.waitForTimeout(300);
  summary.steps.layers_verified = "passed";

  // 4. Switch to BLIND01 -> verify hidden-label warning (NO CAL01 metrics shown!)
  await page.locator('.bo-toolbar button', { hasText: /BLIND01/i }).click();
  await page.locator(".bo-eval-card", { hasText: /Evaluation unavailable/i }).waitFor({ timeout: 25000 });
  await page.locator(".bo-land svg").waitFor({ timeout: 25000 });
  const blindEval = await page.locator(".bo-eval-card").innerText();
  assert.ok(!blindEval.includes("0.9199"), "CAL01 metrics leaked onto BLIND01!");
  await page.locator(".bo-layer-tabs button", { hasText: "Inferred affected" }).click();
  await page.waitForTimeout(400);
  summary.steps.blind01_hidden_label_isolation = "passed";
  await page.screenshot({ path: resolve(shotsDir, "05_blackout_blind01_ck42_1440x900.png"), fullPage: true });

  // 5. Verify checkpoint playback step (Next checkpoint -> ck54)
  await page.getByRole("button", { name: "Next checkpoint" }).click();
  await page.locator(".bo-toolbar .tabs button.active", { hasText: "ck54" }).waitFor({ timeout: 25000 });
  await page.waitForTimeout(500);
  summary.steps.checkpoint_navigation = "passed";

  // 6. Test Strategic planner (`v2_marginal_expected`, 120 min) on CAL01 ck30
  await page.locator('.bo-toolbar button', { hasText: /CAL01/i }).click();
  await page.locator(".bo-eval-card", { hasText: /0.9199/i }).waitFor({ timeout: 25000 });
  await page.locator(".bo-toolbar .tabs button", { hasText: "ck30" }).click();
  await page.locator(".bo-land svg").waitFor({ timeout: 25000 });
  await page.waitForTimeout(500);
  await page.locator('select[aria-label="BLACKOUT planner"]').selectOption("strategic_v2");
  await page.getByRole("button", { name: /Run simulated plan/i }).click();
  await page.locator(".bo-target").first().waitFor({ timeout: 45000 });
  summary.steps.strategic_planner_120m = "passed";
  await page.screenshot({ path: resolve(shotsDir, "06_blackout_cal01_strategic_ck30_1440x900.png") });

  // 7. Toggle wind off/on
  await page.getByRole("button", { name: /Hide wind/i }).click();
  assert.equal(await page.locator(".bo-wind-arrow").count(), 0);
  await page.getByRole("button", { name: /Show wind/i }).click();
  assert.equal(await page.locator(".bo-wind-arrow").count(), 16);
  summary.steps.wind_toggle = "passed";

  // 8. Mobile 390x844 check
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(500);
  const mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
  summary.metrics.mobile_overflow = mobileOverflow;
  await page.screenshot({ path: resolve(shotsDir, "07_blackout_mobile_390x844.png") });

  // 9. Cross-module sanity check (Risk, Forecast, Containment)
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const h of ["#risk", "#forecast", "#contain"]) {
    await page.goto(base + "/" + h, { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(500);
  }
  summary.steps.cross_module_navigation = "passed";

  assert.equal(summary.page_errors.length, 0, "Page errors: " + JSON.stringify(summary.page_errors));
  assert.equal(summary.console_errors.length, 0, "Console errors: " + JSON.stringify(summary.console_errors));
  assert.equal(summary.failed_api_requests.length, 0, "Failed APIs: " + JSON.stringify(summary.failed_api_requests));

  writeFileSync(resolve(outDir, "blackout_browser_verification.json"), JSON.stringify(summary, null, 2));
  console.log("PHASE_10_5_E2E_OK", JSON.stringify(summary, null, 2));
} finally {
  await browser.close();
}
