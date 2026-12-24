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

const report = {
  base_url: base,
  timestamp_utc: new Date().toISOString(),
  workflows: {},
  layout_metrics: {},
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

  // 1. Open Forecast (Historical mode refined layout!)
  console.log("1. Opening refined Historical Forecast mode...");
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 20000 });
  await page.locator(".rf-map-shell .leaflet-container").waitFor({ timeout: 20000 });
  await page.waitForSelector('select[aria-label="Select historical incident example"] option', { state: "attached", timeout: 20000 });
  await page.waitForFunction(() => {
    const sel = document.querySelector('select[aria-label="Select historical incident example"]');
    return sel && !sel.disabled && sel.options.length > 0;
  }, null, { timeout: 20000 });
  // Wait for auto-selected incident's causal environment button to enable Run forecast
  await page.waitForFunction(() => {
    const btn = [...document.querySelectorAll("main button")].find((b) => /Run forecast/i.test(b.innerText));
    return btn && !btn.disabled;
  }, null, { timeout: 25000 });
  await page.waitForTimeout(1200);
  report.layout_metrics.historical_1440 = await page.evaluate(() => {
    const m = document.querySelector(".rf-map-shell")?.getBoundingClientRect();
    const h = document.querySelector(".heading")?.getBoundingClientRect();
    return {
      headingH: h ? Math.round(h.height) : 0,
      mapH: m ? Math.round(m.height) : 0,
      mapW: m ? Math.round(m.width) : 0,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      emptyKpiVisible: Boolean(document.querySelector(".rf-kpi-strip")),
    };
  });
  assert.ok(report.layout_metrics.historical_1440.mapH >= 480, "Map viewport should be generous (>=480px)");
  assert.equal(report.layout_metrics.historical_1440.emptyKpiVisible, false, "Empty KPI strip must be hidden before run");
  await shot(page, "01_historical_refined_1440x900.png");
  report.workflows.historical_refined_layout = "passed";

  // 2. Run real historical forecast to confirm regression intact
  console.log("2. Running historical REACT forecast regression check...");
  await page.locator("main").getByRole("button", { name: "Run forecast" }).click();
  await page.locator(".rf-chart").waitFor({ timeout: 45000 });
  await page.waitForTimeout(600);
  await shot(page, "02_historical_predicted_1440x900.png");
  report.workflows.historical_forecast_regression = "passed";

  // 3. Switch to Satellite wildfire detection mode
  console.log("3. Switching to Satellite wildfire detection mode...");
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.waitForTimeout(1000);
  report.layout_metrics.satellite_1440 = await page.evaluate(() => {
    const m = document.querySelector(".sr-map-shell")?.getBoundingClientRect();
    return {
      mapH: m ? Math.round(m.height) : 0,
      mapW: m ? Math.round(m.width) : 0,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    };
  });
  assert.ok(report.layout_metrics.satellite_1440.mapH >= 500, "Satellite map height >= 500px");
  await shot(page, "03_satellite_mode_initial_1440x900.png");
  report.workflows.switch_to_satellite_mode = "passed";

  // 4. Test preset + live STAC Sentinel-2 search (Bandipur/Mudumalai India 2023-03-10)
  console.log("4. Searching live Sentinel-2 L2A imagery...");
  await page.locator('select[aria-label="Region preset"]').selectOption("1");
  await page.getByRole("button", { name: /Search S2/i }).click();
  await page.locator(".sr-avail-box").waitFor({ timeout: 30000 });
  const availTxt = await page.locator(".sr-avail-box").innerText();
  assert.match(availTxt, /available/i);
  await shot(page, "04_satellite_stac_search_1440x900.png");
  report.workflows.live_stac_search = { status: "passed", excerpt: availTxt.replace(/\s+/g, " ").slice(0, 180) };

  // 5. Run detection on read-only local Indian 12x12 km wildfire (433 px, 16 regions, > 6.4 km!)
  console.log("5. Executing extracted Pyro Gaurd SegFormer-B0 detection on Indian 12x12 km scene...");
  await page.locator('select[aria-label="Local Indian Sentinel-2 scene"]').selectOption("EVT_IND_2021_22b3878183_during_12km");
  await page.getByRole("button", { name: /Detect on local subset/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.waitForTimeout(1000);
  const detCard = await page.locator(".sr-status-card").innerText();
  assert.match(detCard, /FIRE DETECTED/i);
  await shot(page, "05_satellite_detection_india_1440x900.png");
  report.workflows.active_fire_detection_india = { status: "passed", excerpt: detCard.replace(/\s+/g, " ") };

  // 6. Inspect Env / Compatibility panel (blocks hybrid, offers Rothermel!)
  console.log("6. Waiting for live terrain/fuel/weather + compatibility check...");
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 90000 });
  await page.waitForTimeout(600);
  const envText = await page.locator(".pg-side-body").innerText();
  assert.match(envText, /provisional_worldcover_fbfm40/i);
  await shot(page, "06_satellite_env_compat_1440x900.png");
  report.workflows.env_acquisition_and_compat = "passed";

  // 7. Run spread forecast (Rothermel physics-only, experimental active-fire proxy!)
  console.log("7. Executing Rothermel spread forecast from satellite active fire...");
  await page.getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator(".sr-wrap .rf-chart").waitFor({ timeout: 90000 });
  await page.waitForTimeout(800);
  await shot(page, "07_satellite_forecast_india_1440x900.png");
  report.workflows.satellite_spread_forecast = "passed";

  // 8. Scrub timeline frame
  console.log("8. Scrubbing discrete forecast frames...");
  const tl0 = await page.locator(".sr-wrap .rf-tl-info").innerText();
  await page.locator(".sr-wrap").getByLabel("Next frame").click();
  await page.waitForTimeout(300);
  const tl1 = await page.locator(".sr-wrap .rf-tl-info").innerText();
  assert.notEqual(tl0, tl1, "Timeline frame should advance");
  report.workflows.timeline_playback_scrub = "passed";

  // 9. Inspect Layer Menu & dynamic legend
  console.log("9. Opening layer toggles & verifying dynamic legend...");
  await page.locator(".sr-wrap").getByRole("button", { name: /Layers/i }).click();
  await page.locator(".sr-wrap .rf-overlay-menu").waitFor({ timeout: 5000 });
  const legTxt = await page.locator(".sr-wrap .rf-map-legend").innerText();
  assert.match(legTxt, /Active fire/i);
  assert.match(legTxt, /6\.4×6\.4 km/i);
  await shot(page, "08_satellite_layers_legend_1440x900.png");
  report.workflows.layers_and_legend = "passed";

  // 10. Transfer validated forecast to CONTAIN
  console.log("10. Transferring validated satellite forecast to CONTAIN...");
  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator(".rf-ho-banner").waitFor({ timeout: 15000 });
  const hoTxt = await page.locator(".rf-ho-banner").innerText();
  assert.match(hoTxt, /sho-/);
  assert.match(hoTxt, /Excluded/i);
  await shot(page, "09_contain_satellite_handover_1440x900.png");
  report.workflows.contain_handover = "passed";

  // 11. Check responsive mobile viewport (390x844) + zero horizontal overflow
  console.log("11. Checking responsive layout (390x844)...");
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(600);
  const mob = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  assert.ok(mob.scrollWidth <= mob.innerWidth + 1, `Mobile overflow: ${mob.scrollWidth} > ${mob.innerWidth}`);
  await shot(page, "10_satellite_mobile_390x844.png");
  report.workflows.responsive_mobile_390 = "passed";

  // 12. Verify other FIRELINE modules still render cleanly
  console.log("12. Checking Risk (PREVENT) and Blackout routes...");
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const hash of ["#risk", "#blackout", "#overview"]) {
    await page.goto(base + "/" + hash, { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(500);
    const bodyLen = await page.evaluate(() => document.body.innerText.trim().length);
    assert.ok(bodyLen > 40, `Empty page at ${hash}`);
  }
  report.workflows.other_modules_smoke = "passed";

  assert.equal(report.page_errors.length, 0, `Page errors: ${report.page_errors.join("; ")}`);
  assert.equal(report.console_errors.length, 0, `Console errors: ${report.console_errors.join("; ")}`);
  assert.equal(report.failed_api_requests.length, 0, `Failed APIs: ${JSON.stringify(report.failed_api_requests)}`);

  writeFileSync(resolve(outDir, "browser_verification.json"), JSON.stringify(report, null, 2));
  console.log("ALL BROWSER E2E WORKFLOWS PASSED!");
} catch (err) {
  report.error = String(err);
  writeFileSync(resolve(outDir, "browser_verification.json"), JSON.stringify(report, null, 2));
  console.error("E2E FAILED:", err);
  process.exitCode = 1;
} finally {
  await browser.close();
}
