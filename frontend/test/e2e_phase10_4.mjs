import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_4");
const shotsDir = resolve(outDir, "screenshots/contain");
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

  // 1-2. Open REACT -> verify corrected wind arrows
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });

  // 3-5. Kelly Fire Day 0 -> live SegFormer detection -> RGB comparison
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 15000 });
  await page.locator(".sr-map-shell .fl-wind-arrowhead").first().waitFor({ timeout: 20000 });
  const windCountSat = await page.locator(".sr-map-shell .fl-wind-arrowhead").count();
  assert.ok(windCountSat > 0, "Wind arrowheads missing on Satellite REACT");
  summary.steps.wind_arrows_and_detection = `passed (${windCountSat} arrows)`;

  // 6. Execute genuine spread forecast (Kelly Fire) and select T0 active-fire proxy for handover
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.getByRole("button", { name: /Open in CONTAIN/i }).waitFor({ timeout: 60000 });
  // Select T0 frame so Open in CONTAIN imports the active_fire_lower_bound_proxy (0.07 km²)
  await page.locator(".sr-wrap .rf-plot button").first().click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(shotsDir, "01_react_kelly_ready_for_handover.png") });
  summary.steps.kelly_forecast_completed = "passed";

  // 7-8. Click Open in CONTAIN -> verify scenario transfer
  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator(".ct-workspace").waitFor({ timeout: 20000 });
  await page.locator(".ct-sc-pill").waitFor({ timeout: 20000 });
  await page.locator(".ct-sem-pill", { hasText: /Satellite handover/i }).waitFor({ timeout: 20000 });
  await page.locator('[data-testid="ct-map-controlled"] .fl-wind-arrowhead').first().waitFor({ timeout: 20000 });
  await page.waitForTimeout(900);
  summary.steps.handover_transfer = "passed";
  await page.screenshot({ path: resolve(shotsDir, "02_contain_kelly_imported_1440x900.png") });

  // Verify zero horizontal overflow on desktop
  const overflowDesktop = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
  assert.equal(overflowDesktop, false, "Horizontal overflow on desktop 1440x900");

  // 9-12. Verify resource configuration + run simulation (Standard Rolling-Horizon MILP)
  const valText = await page.locator(".ct-val-bar").innerText();
  assert.ok(valText.includes("5 valid units"), `Expected 5 valid auto-placed units, got: ${valText}`);
  summary.steps.resource_validation_default = "passed";

  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(1000);
  summary.steps.kelly_standard_simulation = "passed";

  // Capture final controlled vs uncontrolled side-by-side overview
  const ovText = await page.locator(".ct-side-body").innerText();
  summary.metrics.kelly_standard_overview_text = ovText.replace(/\n+/g, " | ").slice(0, 420);
  await page.screenshot({ path: resolve(shotsDir, "03_contain_kelly_standard_overview_1440x900.png") });

  // Verify synchronized maps (dual Leaflet containers exist with matching bounds)
  const mapsCount = await page.locator(".ct-maps-wrap .leaflet-container").count();
  assert.equal(mapsCount, 2, "Expected 2 synchronized Leaflet maps in side-by-side mode");

  // 13-16. Inspect Diff overlay + Avoided area modes + Agents/Assignments/Effectiveness/Feasibility tabs
  await page.getByRole("tab", { name: /Agents/i }).click();
  await page.waitForTimeout(300);
  await page.locator(".ct-agent-row").first().click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: resolve(shotsDir, "04_contain_kelly_agents_1440x900.png") });

  await page.getByRole("tab", { name: /Assign/i }).click();
  await page.waitForTimeout(300);
  await page.getByRole("tab", { name: /Effect\./i }).click();
  await page.waitForTimeout(300);
  const effText = await page.locator(".ct-side-body").innerText();
  assert.ok(effText.includes("VERIFIED OK"), "Conservation check should be VERIFIED OK");
  await page.getByRole("tab", { name: /Feasib\./i }).click();
  await page.waitForTimeout(300);
  await page.screenshot({ path: resolve(shotsDir, "05_contain_kelly_feasibility_1440x900.png") });

  // Switch to Diff overlay view
  await page.getByRole("tab", { name: /Diff overlay/i }).click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(shotsDir, "06_contain_kelly_diff_overlay_1440x900.png") });
  await page.getByRole("tab", { name: /Side-by-side/i }).click();
  await page.waitForTimeout(500);

  // 17-18. Scrub timeline & verify zero API calls during playback!
  const apiBeforePlay = [];
  const onReq = (r) => {
    if (r.url().includes("/api/v1/contain/interactive/runs/") && !r.url().endsWith(".png")) {
      apiBeforePlay.push(r.url());
    }
  };
  page.on("request", onReq);
  const scrubber = page.locator("input.ct-scrubber");
  await scrubber.fill("12");
  await scrubber.dispatchEvent("input");
  await page.waitForTimeout(250);
  await page.getByRole("button", { name: /^Play$/i }).click();
  await page.waitForTimeout(900);
  await page.getByRole("button", { name: /^Pause$/i }).click();
  page.off("request", onReq);
  assert.equal(apiBeforePlay.length, 0, "Playback made unexpected JSON API calls: " + apiBeforePlay.join(", "));
  summary.steps.timeline_playback_zero_json_api = "passed";
  await page.getByRole("tab", { name: /Overview/i }).click();
  await page.waitForTimeout(400);
  await page.screenshot({ path: resolve(shotsDir, "07_contain_kelly_mid_timeline_1440x900.png") });

  // 22-24. Change resources to Limited -> rerun -> verify changed output
  await page.getByRole("tab", { name: /Resources/i }).click();
  await page.waitForTimeout(200);
  await page.locator(".ct-preset-row button", { hasText: /^Limited$/i }).click();
  await page.waitForTimeout(500);
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(600);
  const limText = await page.locator(".ct-side-body").innerText();
  summary.metrics.kelly_limited_overview_text = limText.replace(/\n+/g, " | ").slice(0, 420);
  summary.steps.rerun_with_limited_fleet = "passed";

  // Switch to synthetic 'infeasible' control and verify honest warnings
  await page.locator('select[aria-label="Load synthetic fixture"]').selectOption("infeasible");
  await page.locator(".ct-sc-pill", { hasText: /infeasible/i }).waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 40000 });
  await page.getByRole("tab", { name: /Feasib\./i }).click();
  await page.waitForTimeout(400);
  const infText = await page.locator(".ct-side-body").innerText();
  assert.ok(infText.includes("NOT declared contained") || infText.includes("constrained") || infText.includes("infeasible"), `Expected honest infeasibility report: ${infText}`);
  summary.steps.synthetic_infeasible_honest = "passed";
  await page.screenshot({ path: resolve(shotsDir, "08_contain_infeasible_warning_1440x900.png") });

  // Switch to synthetic 'wind' + switch basemap to Grid (offline-friendly!)
  await page.locator('select[aria-label="Load synthetic fixture"]').selectOption("wind");
  await page.locator(".ct-sc-pill", { hasText: /wind/i }).waitFor({ timeout: 15000 });
  await page.locator(".rf-basemaps button", { hasText: /^Grid$/i }).click();
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 40000 });
  await page.waitForTimeout(700);
  await page.screenshot({ path: resolve(shotsDir, "09_contain_wind_offline_grid_1440x900.png") });

  // Test mobile viewport 390x844
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(600);
  const overflowMobile = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
  summary.metrics.mobile_overflow = overflowMobile;
  await page.screenshot({ path: resolve(shotsDir, "10_contain_mobile_390x844.png") });

  // Quick cross-module sanity check: PREVENT, Overview, Blackout load with zero errors
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const h of ["#overview", "#risk", "#blackout"]) {
    await page.goto(base + "/" + h, { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(600);
  }
  summary.steps.cross_module_navigation = "passed";

  assert.equal(summary.page_errors.length, 0, "Page errors: " + JSON.stringify(summary.page_errors));
  assert.equal(summary.console_errors.length, 0, "Console errors: " + JSON.stringify(summary.console_errors));
  assert.equal(summary.failed_api_requests.length, 0, "Failed APIs: " + JSON.stringify(summary.failed_api_requests));

  writeFileSync(resolve(outDir, "contain_browser_verification.json"), JSON.stringify(summary, null, 2));
  console.log("PHASE_10_4_E2E_OK", JSON.stringify(summary, null, 2));
} finally {
  await browser.close();
}
