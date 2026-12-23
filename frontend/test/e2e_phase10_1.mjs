import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const shotsDir = resolve("../reports/final_integration/screenshots");
mkdirSync(shotsDir, { recursive: true });

const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const report = {
  base_url: base,
  workflows: {},
  console_errors: [],
  page_errors: [],
  external_requests_offline: [],
  responsive_overflow: {},
  screenshots: [],
};

async function shot(page, name) {
  const full = resolve(shotsDir, name);
  await page.screenshot({ path: full, fullPage: true });
  report.screenshots.push(name);
  console.log("  [SHOT]", name);
}

try {
  // === PART A: LIVE FULL-STACK WORKFLOWS ===
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const extReqs = [];
  page.on("pageerror", (e) => report.page_errors.push(e.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") report.console_errors.push(msg.text());
  });
  page.on("request", (req) => {
    const url = req.url();
    if (/^https?:\/\//.test(url) && !url.startsWith(base) && !url.startsWith("http://127.0.0.1") && !url.startsWith("http://localhost")) {
      extReqs.push(url);
    }
  });

  // 0. Overview connected live
  await page.goto(base, { waitUntil: "networkidle" });
  await page.locator(".land").waitFor({ timeout: 30000 });
  const connText = await page.locator(".status").innerText();
  assert.equal(connText, "API connected");
  await shot(page, "01_overview_live.png");
  report.workflows.overview_live = { status: "PASS", connection_badge: connText };

  // 1. PREVENT risk assessment
  await page.locator("nav a").nth(1).click();
  await page.locator(".band").first().waitFor({ timeout: 15000 });
  const bandCount = await page.locator(".band").count();
  assert.equal(bandCount, 5);
  await page.getByText("Absolute ignition probability is unavailable", { exact: false }).waitFor();
  await shot(page, "02_prevent_risk_analysis.png");
  report.workflows.prevent = { status: "PASS", susceptibility_bands: bandCount, ignition_prob_notice: true };

  // 2. REACT forecast
  await page.locator("nav a").nth(2).click();
  await page.locator("tbody tr").first().waitFor({ timeout: 15000 });
  const rowCount = await page.locator("tbody tr").count();
  assert.equal(rowCount, 4);
  await page.locator(".tabs button").nth(2).click();
  assert.match(await page.locator(".metric").nth(1).innerText(), /24h/);
  await shot(page, "03_react_forecast.png");
  report.workflows.react_forecast = { status: "PASS", horizons_rows: rowCount };

  // 3. CONTAIN heterogeneous resource deployment
  await page.locator("nav a").nth(3).click();
  await page.getByText("Optimize plan").click();
  await page.locator(".unit").first().waitFor({ timeout: 30000 });
  const unitCount = await page.locator(".unit").count();
  const avoidedText = await page.getByText("Area avoided", { exact: false }).innerText();
  await shot(page, "04_contain_heterogeneous.png");
  report.workflows.contain_core = { status: "PASS", units_rendered: unitCount, avoided_summary: avoidedText };

  // 4. Simulation playback (start -> step -> rewind)
  await page.locator("nav a").nth(4).click();
  await page.getByText("Step 0 / 72").waitFor({ timeout: 20000 });
  await page.getByLabel("Next step").click();
  await page.getByText("Step 1 / 72").waitFor({ timeout: 15000 });
  await page.getByLabel("Next step").click();
  await page.getByText("Step 2 / 72").waitFor({ timeout: 15000 });
  await page.getByLabel("Rewind").click();
  await page.getByText("Step 0 / 72").waitFor();
  await shot(page, "05_simulation_playback.png");
  report.workflows.simulation_playback = { status: "PASS", stepped_to: 2, rewound_to: 0 };

  // 5. BLACKOUT: BLIND01 ck42 (delayed obs, conflicts, wind shift, parity vs backend)
  await page.locator("nav a").nth(5).click();
  await page.locator(".bo-map").waitFor({ timeout: 30000 });
  const badgeText = await page.locator(".bo-badges").innerText();
  assert.match(badgeText, /mission_calibrated_blackout/);
  assert.match(badgeText, /phase1_F_full_uncertainty/);
  // Fetch backend API directly via same proxy to assert UI parity
  const boStateApi = await page.evaluate(async () => {
    const r = await fetch("/api/v1/blackout/state/BLIND01/42");
    return r.json();
  });
  const eAffApi = boStateApi.affected_now.flat().reduce((a, b) => a + b, 0);
  const eAffUiText = await page.locator(".metric.orange strong").innerText();
  const eAffUi = parseFloat(eAffUiText);
  assert.ok(Math.abs(eAffUi - eAffApi) < 0.2, `UI ${eAffUi} vs API ${eAffApi}`);
  await page.getByText("Shift @ step 26", { exact: false }).waitFor();
  await shot(page, "06_blackout_blind01_ck42_affected.png");

  // Switch to conflicts layer
  await page.locator(".bo-layer-tabs button", { hasText: "Sensor conflicts" }).click();
  await shot(page, "07_blackout_conflicts_layer.png");

  // Switch to Forecast +60 min layer
  await page.locator(".bo-layer-tabs button", { hasText: "Forecast +60 min" }).click();
  await shot(page, "08_blackout_forecast_60m.png");

  // Run fast fixed-6 containment (v2_candidate_gen_only)
  await page.getByText("Run simulated plan").click();
  await page.locator(".item b", { hasText: "v2_candidate_gen_only" }).waitFor({ timeout: 30000 });
  await page.getByText("Constraint violations", { exact: false }).waitFor();
  await page.locator(".bo-target").first().waitFor({ timeout: 10000 });
  const fastTargetCount = await page.locator(".bo-target").count();
  await shot(page, "09_blackout_fast_v2_fixed6.png");

  // Switch to CAL01 ck18 and run optional strategic 12-tick planner
  await page.locator(".bo-toolbar .tabs").nth(0).getByText("CAL01", { exact: false }).click();
  await page.locator(".bo-toolbar .tabs").nth(1).getByText("ck18", { exact: false }).click();
  await page.locator(".bo-map").waitFor({ timeout: 30000 });
  await page.getByLabel("BLACKOUT planner").selectOption("strategic_v2");
  await page.getByText("Run simulated plan").click();
  await page.locator(".item b", { hasText: "v2_marginal_expected" }).waitFor({ timeout: 60000 });
  await shot(page, "10_blackout_strategic_12tick.png");

  // Check BLIND02 ck66 wind shifts & sensor coverage
  await page.locator(".bo-toolbar .tabs").nth(0).getByText("BLIND02", { exact: false }).click();
  await page.locator(".bo-toolbar .tabs").nth(1).getByText("ck66", { exact: false }).click();
  await page.locator(".bo-map").waitFor({ timeout: 30000 });
  await page.getByText("Shift @ step 20", { exact: false }).waitFor();
  await page.locator(".bo-layer-tabs button", { hasText: "Sensor coverage" }).click();
  await shot(page, "11_blackout_blind02_ck66_coverage.png");

  // Responsive overflow check on BLACKOUT page
  for (const width of [320, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    report.responsive_overflow[String(width)] = overflow;
  }

  report.workflows.blackout_live = {
    status: "PASS",
    ui_e_affected: eAffUi,
    api_e_affected: Number(eAffApi.toFixed(2)),
    fast_v2_targets_plotted: fastTargetCount,
    strategic_12tick_ran: true,
    blind02_ck66_wind_shift_visible: true,
    external_requests_live: extReqs,
  };
  await page.close();

  // === PART B: OFFLINE / RECORDED MODE (ALL /api AND ALL EXTERNAL BLOCKED) ===
  const offPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const offErrors = [];
  offPage.on("pageerror", (e) => offErrors.push(e.message));
  await offPage.route("**/*", (route) => {
    const url = route.request().url();
    if (url.includes("/api/")) return route.abort();
    if (/^https?:\/\//.test(url) && !url.startsWith(base) && !url.startsWith("http://127.0.0.1") && !url.startsWith("http://localhost")) {
      report.external_requests_offline.push(url);
      return route.abort();
    }
    return route.continue();
  });
  await offPage.goto(base, { waitUntil: "networkidle" });
  await offPage.locator(".land").waitFor({ timeout: 15000 });
  const offStatus = await offPage.locator(".status").innerText();
  assert.equal(offStatus, "Recorded data");
  await offPage.locator("nav a").nth(5).click();
  await offPage.getByText("BLACKOUT live backend required").waitFor();
  await shot(offPage, "12_offline_recorded_mode.png");
  report.workflows.offline_mode = {
    status: "PASS",
    badge: offStatus,
    external_requests_attempted: report.external_requests_offline.length,
    page_errors: offErrors,
    blackout_honest_offline_message: true,
  };
  await offPage.close();

  writeFileSync(resolve("../reports/final_integration/browser_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log("=== ALL BROWSER E2E WORKFLOWS PASSED ===");
  console.log(JSON.stringify(report, null, 2));
  assert.deepEqual(report.page_errors, []);
  assert.deepEqual(report.external_requests_offline, []);
} finally {
  await browser.close();
}
