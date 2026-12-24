import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_3");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const report = {
  base_url: base,
  timestamp_utc: new Date().toISOString(),
  workflows: {},
  layout_metrics: {},
  responsive: {},
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  screenshots: [],
};

async function shot(page, name, fullPage = false) {
  await page.screenshot({ path: resolve(shotsDir, name), fullPage });
  report.screenshots.push(name);
  console.log("  [SHOT]", name);
}

try {
  // ---------------- LIVE E2E ----------------
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => report.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      // Ignore external basemap tile network flakiness (explicitly tested via Grid fallback)
      if (!txt.includes("tile.") && !txt.includes("ArcGIS")) {
        report.console_errors.push(txt);
      }
    }
  });
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      report.failed_api_requests.push({ url: res.url(), status: res.status() });
    }
  });

  console.log("1. Opening Forecast workspace...");
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 15000 });
  await page.locator(".rf-inc-chip").first().waitFor({ timeout: 15000 });
  // Wait for auto-selected incident environment + Leaflet map
  await page.locator(".rf-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.waitForFunction(() => {
    const txt = document.querySelector(".rf-kpi-strip")?.innerText || "";
    return txt.includes("cells (100 m)");
  }, null, { timeout: 25000 });
  await page.waitForTimeout(1200); // let initial tiles settle

  report.layout_metrics["1440x900"] = await page.evaluate(() => {
    const m = document.querySelector(".rf-map-shell")?.getBoundingClientRect();
    return {
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      scrollHeight: document.documentElement.scrollHeight,
      mapW: m ? Math.round(m.width) : 0,
      mapH: m ? Math.round(m.height) : 0,
    };
  });
  assert.ok(report.layout_metrics["1440x900"].mapH >= 380, "Map height collapsed");
  await shot(page, "01_forecast_loaded_1440x900.png", false);
  report.workflows.load_and_auto_select = "passed";

  // 1280x720 fold screenshot
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.waitForTimeout(400);
  report.layout_metrics["1280x720"] = await page.evaluate(() => {
    const m = document.querySelector(".rf-map-shell")?.getBoundingClientRect();
    return {
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      scrollHeight: document.documentElement.scrollHeight,
      mapW: m ? Math.round(m.width) : 0,
      mapH: m ? Math.round(m.height) : 0,
    };
  });
  await shot(page, "02_forecast_1280x720_fold.png", false);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(400);

  // Inspect Env tab
  console.log("2. Inspecting Environment tab...");
  await page.locator(".pg-side-tabs button", { hasText: "Env" }).click();
  await page.locator(".rf-audit-box").waitFor({ timeout: 5000 });
  const auditTxt = await page.locator(".rf-audit-box").innerText();
  assert.match(auditTxt, /future_fire_bands_read|Future fire bands read:\s*false/i);
  report.workflows.environment_causal_audit = "passed";

  // Run actual REACT inference
  console.log("3. Executing live production REACT inference...");
  await page.locator("header, main").getByRole("button", { name: "Run forecast" }).click();
  await page.locator(".rf-chart").waitFor({ timeout: 45000 });
  await page.waitForTimeout(800);
  const kpiAfter = await page.locator(".rf-kpi-strip").innerText();
  assert.match(kpiAfter, /km²/);
  assert.match(kpiAfter, /ms/);
  report.workflows.live_react_inference = { status: "passed", kpi_excerpt: kpiAfter.replace(/\s+/g, " ").slice(0, 220) };
  await shot(page, "03_forecast_predicted_1440x900.png", false);

  // Timeline scrub & play/pause
  console.log("4. Verifying timeline play/pause/scrub synchronization...");
  const tlTextBefore = await page.locator(".rf-tl-info").innerText();
  await page.getByLabel("Next frame").click();
  await page.waitForTimeout(250);
  const tlTextNext = await page.locator(".rf-tl-info").innerText();
  assert.notEqual(tlTextBefore, tlTextNext, "Timeline frame did not advance");
  await page.getByLabel("Scrub forecast frames").fill("4");
  await page.getByLabel("Scrub forecast frames").dispatchEvent("change");
  await page.waitForTimeout(250);
  const tlText48 = await page.locator(".rf-tl-info").innerText();
  assert.match(tlText48, /\+48h/);
  // Test Play/Pause briefly
  await page.getByLabel("Restart timeline").click();
  await page.locator(".rf-play-btn").click();
  await page.waitForTimeout(1300);
  await page.locator(".rf-play-btn").click();
  const tlAfterPlay = await page.locator(".rf-tl-info").innerText();
  assert.match(tlAfterPlay, /\+(12|24|36|48)h/);
  // Jump to +48h for eval
  await page.getByLabel("Scrub forecast frames").fill("4");
  await page.waitForTimeout(200);
  report.workflows.timeline_playback_scrub = "passed";

  // Switch environmental underlay & probability overlay
  console.log("5. Toggling fuel underlay & probability overlay...");
  await page.getByLabel("Environmental underlay").selectOption("fuel_group");
  await page.locator(".rf-tool-btn", { hasText: "Overlays" }).click();
  await page.locator(".rf-overlay-menu label", { hasText: "New-burn probability" }).click();
  await page.locator(".rf-om-head button").click();
  await page.waitForTimeout(600);
  await shot(page, "04_forecast_prob_fuel_1440x900.png", false);
  report.workflows.layers_and_underlay = "passed";

  // Reset underlay & load Evaluation
  console.log("6. Loading isolated retrospective evaluation...");
  await page.getByLabel("Environmental underlay").selectOption("none");
  await page.locator(".rf-tool-btn", { hasText: "Overlays" }).click();
  await page.locator(".rf-overlay-menu label", { hasText: "New-burn probability" }).click();
  await page.locator(".rf-om-head button").click();
  await page.locator(".pg-side-tabs button", { hasText: "Eval" }).click();
  await page.getByRole("button", { name: "Load retrospective evaluation" }).click();
  await page.locator(".rf-eval-notice").waitFor({ timeout: 25000 });
  const evalTxt = await page.locator(".rf-side-panel").innerText();
  assert.match(evalTxt, /Cumulative IoU/);
  await page.waitForTimeout(600);
  await shot(page, "05_forecast_evaluation_1440x900.png", false);
  report.workflows.retrospective_evaluation = "passed";

  // Transfer handover to CONTAIN
  console.log("7. Verifying REACT -> CONTAIN handover...");
  await page.locator(".pg-side-tabs button", { hasText: "Summary" }).click();
  await page.getByRole("button", { name: "Open in CONTAIN" }).click();
  await page.locator(".rf-ho-banner").waitFor({ timeout: 10000 });
  const hoTxt = await page.locator(".rf-ho-banner").innerText();
  assert.match(hoTxt, /ho-[0-9a-f]+/);
  assert.match(hoTxt, /Excluded/);
  await page.waitForTimeout(600);
  await shot(page, "06_contain_handover_1440x900.png", false);
  report.workflows.contain_handover = "passed";

  // Return to Forecast, browse catalogue, select California 120x90 incident
  console.log("8. Browsing full catalogue & forecasting large CA 120x90 incident...");
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".rf-browse-btn").waitFor({ timeout: 15000 });
  await page.locator(".rf-browse-btn").click();
  await page.getByLabel("Search historical incidents").fill("KELLY");
  await page.locator(".rf-apply-btn").click();
  await page.locator(".rf-cat-table tbody tr", { hasText: "CA4185912384020230815" }).waitFor({ timeout: 10000 });
  await page.locator(".rf-cat-table tbody tr", { hasText: "CA4185912384020230815" }).click();
  await page.waitForFunction(() => {
    const txt = document.querySelector(".rf-kpi-strip")?.innerText || "";
    return txt.includes("cells (100 m)");
  }, null, { timeout: 25000 });
  await page.getByRole("button", { name: "Run forecast" }).click();
  await page.locator(".rf-chart").waitFor({ timeout: 45000 });
  await page.waitForTimeout(900);
  await shot(page, "07_forecast_ca_large_1440x900.png", false);
  report.workflows.catalogue_search_and_large_ca_incident = "passed";

  // Switch basemap to offline Grid
  console.log("9. Switching basemap to offline Grid...");
  await page.locator(".pg-basemap-tabs button", { hasText: "Grid" }).click();
  await page.waitForTimeout(400);
  await shot(page, "08_forecast_offline_grid.png", false);
  report.workflows.offline_grid_basemap = "passed";

  // Check responsive overflow across desktop & mobile
  for (const [w, h] of [[1440, 900], [1280, 720], [1024, 768], [768, 1024], [390, 844]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.waitForTimeout(200);
    const over = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 2,
    );
    report.responsive[`${w}x${h}`] = { overflow: over };
    if (w === 390) await shot(page, "09_forecast_mobile_390x844.png", false);
  }
  await page.setViewportSize({ width: 1440, height: 900 });

  // Verify cross-module navigation doesn't break
  console.log("10. Checking cross-module regression navigation...");
  for (const [slug, label] of [
    ["overview", "Overview"],
    ["risk", "Risk analysis"],
    ["contain", "Containment"],
    ["simulation", "Simulation"],
    ["blackout", "Blackout"],
  ]) {
    await page.locator(`nav a[href="#${slug}"]`).click();
    await page.waitForTimeout(700);
    const h1 = await page.locator("h1").innerText();
    assert.ok(h1.length > 0, `Empty h1 on ${label}`);
  }
  report.workflows.cross_module_navigation = "passed";
  await page.close();

  // ---------------- DISCONNECTED API CHECK ----------------
  console.log("11. Verifying honest offline API banner...");
  const offPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await offPage.route("**/api/**", (r) => r.abort());
  await offPage.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await offPage.locator(".pg-notice-bar", { hasText: "Backend API offline" }).waitFor({ timeout: 10000 });
  const runDisabled = await offPage.getByRole("button", { name: "Run forecast" }).isDisabled();
  assert.equal(runDisabled, true, "Run forecast must be disabled when API is offline");
  report.workflows.offline_api_honest_banner = "passed";
  await offPage.close();

  assert.deepEqual(report.page_errors, [], `Page errors: ${report.page_errors.join("; ")}`);
  assert.deepEqual(report.failed_api_requests, [], `Failed API requests: ${JSON.stringify(report.failed_api_requests)}`);
  for (const [vp, r] of Object.entries(report.responsive)) {
    assert.equal(r.overflow, false, `Horizontal overflow detected at ${vp}`);
  }

  writeFileSync(resolve(outDir, "browser_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log("E2E PASSED! Report written to reports/phase_10_3/browser_e2e_results.json");
} catch (err) {
  report.fatal_error = String(err?.stack || err);
  writeFileSync(resolve(outDir, "browser_e2e_results.json"), JSON.stringify(report, null, 2));
  console.error("E2E FAILED:", err);
  process.exitCode = 1;
} finally {
  await browser.close();
}
