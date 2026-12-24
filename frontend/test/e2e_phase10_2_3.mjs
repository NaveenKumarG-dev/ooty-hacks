import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_2_3_prevent_final_refinement");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });

const report = {
  base_url: base,
  tests: {},
  layout_metrics: {},
  responsive: {},
  api_timestamp_audit: {},
  page_errors: [],
  console_errors: [],
  screenshots: [],
};

async function shot(page, name, fullPage = false) {
  await page.screenshot({ path: resolve(shotsDir, name), fullPage });
  report.screenshots.push(name);
  console.log("  [SHOT]", name);
}

async function measure(page) {
  return page.evaluate(() => {
    const pick = (sel) => {
      const el = document.querySelector(sel);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      return { w: Math.round(r.width), h: Math.round(r.height) };
    };
    return {
      viewport: { w: innerWidth, h: innerHeight },
      scroll: { w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight },
      overflowX: document.documentElement.scrollWidth > innerWidth,
      workspace: pick(".pg-workspace"),
      mapShell: pick(".pg-map-shell"),
      leaflet: pick(".pg-leaflet-v3"),
      sidePanel: pick(".pg-side-panel"),
    };
  });
}

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.on("pageerror", (e) => report.page_errors.push(e.message));
  page.on("console", (m) => { if (m.type() === "error") report.console_errors.push(m.text()); });

  // 1. Default Mudumalai load + Run risk analysis (offline-cached real inputs for speed/determinism)
  await page.goto(base + "/#risk", { waitUntil: "networkidle" });
  await page.locator(".pg-leaflet-v3").waitFor({ timeout: 25000 });
  await page.getByText("API connected").waitFor({ timeout: 20000 });
  await page.waitForTimeout(1200);
  await shot(page, "after_1440x900_empty.png", false);

  await page.locator("main .heading .primary").first().click();
  await page.locator(".pg-raster-overlay").waitFor({ timeout: 60000 });
  await page.waitForTimeout(1800);

  report.layout_metrics.after_1440x900 = await measure(page);
  assert.ok(report.layout_metrics.after_1440x900.mapShell.h <= 570, "Map must stay viewport-bounded <= 570px");
  assert.ok(report.layout_metrics.after_1440x900.scroll.h < 1200, "Page scrollHeight must be compact < 1200px");
  await shot(page, "after_1440x900_fold.png", false);
  await shot(page, "after_1440x900_full.png", true);
  report.tests.default_mudumalai = { status: "PASS", map_h: report.layout_metrics.after_1440x900.mapShell.h, scroll_h: report.layout_metrics.after_1440x900.scroll.h };

  // 2. Verify backend timestamp & area-rounding scientific fixes directly
  const apiAudit = await page.evaluate(async () => {
    const r = await fetch("/api/v1/prevent/region/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bbox: [76.5407, 11.5512, 76.5993, 11.6088], grid_size: 64, horizon_hours: 0, offline_only: true, sync: true }),
    });
    const d = await r.json();
    const sumArea = Object.values(d.severity_class_areas_km2 || {}).reduce((a, b) => a + b, 0);
    return {
      status: r.status,
      forecast_issue_time_utc: d.sources?.weather?.forecast_issue_time_utc,
      forecast_issue_time_note: d.sources?.weather?.forecast_issue_time_note,
      retrieved_utc: d.sources?.weather?.retrieved_utc,
      valid_time_utc: d.sources?.weather?.valid_time_utc,
      valid_time_status: d.sources?.weather?.valid_time_status,
      fwi_stats: {
        center: d.raw_fwi_indices?.fwi,
        min: d.raw_fwi_indices?.fwi_min,
        max: d.raw_fwi_indices?.fwi_max,
        mean: d.raw_fwi_indices?.fwi_mean,
      },
      geom_area_km2: d.geometry?.area_km2,
      sum_severity_area_km2: Number(sumArea.toFixed(4)),
      warning_mentions_nearest_cell: (d.warnings || []).some((w) => w.includes("nearest native")),
      native_cells_count: (d.native_cells || []).length,
    };
  });
  assert.equal(apiAudit.forecast_issue_time_utc, null, "Must NEVER fake retrieved_utc as forecast_issue_time_utc");
  assert.ok(apiAudit.warning_mentions_nearest_cell, "Warning must accurately say nearest native cell");
  assert.ok(Math.abs(apiAudit.geom_area_km2 - apiAudit.sum_severity_area_km2) < 0.001, "Area sum must match BBOX area");
  report.api_timestamp_audit = apiAudit;

  // 3. Switch every supported layer via compact dropdown
  const layerSelect = page.getByLabel("Analysis layer");
  for (const val of ["ffmc", "drought_dc", "isi", "landscape", "legacy_relative", "fwi_danger"]) {
    await layerSelect.selectOption(val);
    await page.waitForTimeout(150);
  }
  report.tests.layer_switching = { status: "PASS" };

  // 4. Switch analysis details tabs (Indices + tooltip, Weather, Region) + expand methodology
  await page.getByRole("tab", { name: "Indices" }).click();
  await page.getByLabel("Explain FWI").click();
  await page.getByText("does not predict the probability of ignition", { exact: false }).waitFor();
  await shot(page, "after_1440x900_indices_tab.png", false);

  await page.getByRole("tab", { name: "Weather" }).click();
  await page.getByText("Not supplied", { exact: true }).waitFor();
  await shot(page, "after_1440x900_weather_tab.png", false);

  // 5. Cell inspection showing native weather cell ID
  const box = await page.locator(".pg-leaflet-v3").boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await page.locator(".pg-cell-card").waitFor({ timeout: 5000 });
  const ctext = await page.locator(".pg-cell-card").innerText();
  assert.match(ctext, /Native wx cell/);
  assert.match(ctext, /DFMC est/);
  await shot(page, "after_1440x900_cell_inspect.png", false);
  await page.getByLabel("Close cell details").click();
  report.tests.cell_inspection = { status: "PASS" };

  // 6. Expand provenance & scientific methodology accordion
  await page.getByRole("button", { name: /Data provenance/i }).click();
  await page.locator(".pg-glossary").waitFor();
  await page.locator(".pg-compat-table").waitFor();
  report.tests.methodology_accordion = { status: "PASS" };
  await page.getByRole("button", { name: /Data provenance/i }).click(); // collapse back

  // 7. Fullscreen toggle + Escape + Draw BBOX toggle + Layers popover
  await page.getByRole("button", { name: "Layers" }).click();
  await page.locator(".pg-layer-menu").waitFor();
  await page.getByRole("button", { name: "Layers" }).click();
  await page.getByLabel("Toggle full map").click();
  await page.waitForTimeout(300);
  const fsH = await page.evaluate(() => Math.round(document.querySelector(".pg-map-shell").getBoundingClientRect().height));
  assert.ok(fsH > 750, "Fullscreen map should fill viewport");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  const postFsH = await page.evaluate(() => Math.round(document.querySelector(".pg-map-shell").getBoundingClientRect().height));
  assert.ok(postFsH <= 570, "Map must return cleanly to bounded height after Escape");
  report.tests.fullscreen_resize = { status: "PASS", fullscreen_h: fsH, restored_h: postFsH };

  // 8. Forecast horizon button check (24h)
  await page.getByRole("button", { name: "24h", exact: true }).click();
  await page.locator(".pg-raster-overlay").waitFor({ timeout: 30000 });
  await page.waitForTimeout(500);
  report.tests.forecast_horizon_24h = { status: "PASS" };

  // 9. Switch back to Current + Summary tab & test representative responsive viewports
  await page.getByRole("button", { name: "Current", exact: true }).click();
  await page.locator(".pg-raster-overlay").waitFor({ timeout: 30000 });
  await page.getByRole("tab", { name: "Summary" }).click();

  for (const [w, h] of [[1920, 1080], [1536, 864], [1440, 900], [1366, 768], [1280, 720], [1024, 768], [768, 1024], [390, 844], [320, 700]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.waitForTimeout(250);
    const m = await measure(page);
    report.responsive[`${w}x${h}`] = m;
    if (w === 1280 && h === 720) await shot(page, "after_1280x720_fold.png", false);
    if (w === 390 && h === 844) await shot(page, "after_390x844_mobile.png", false);
  }
  await page.close();

  // 10. External tile provider failure test (block arcgisonline -> honest error banner!)
  const tilePage = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await tilePage.route("**/*arcgisonline.com/**", (r) => r.abort());
  await tilePage.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
  await tilePage.locator(".pg-leaflet-v3").waitFor({ timeout: 15000 });
  await tilePage.getByText("Map tiles unavailable", { exact: false }).waitFor({ timeout: 12000 });
  await shot(tilePage, "after_tile_failure_notice.png", false);
  report.tests.tile_provider_failure = { status: "PASS", honest_banner_shown: true };
  await tilePage.close();

  writeFileSync(resolve(outDir, "browser_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log("=== ALL PHASE 10.2.3 BROWSER TESTS PASSED ===");
  console.log(JSON.stringify({
    tests: report.tests,
    layout_1440: report.layout_metrics.after_1440x900,
    api_timestamp_audit: report.api_timestamp_audit,
    page_errors: report.page_errors,
    overflow_any: Object.entries(report.responsive).filter(([, v]) => v.overflowX).map(([k]) => k),
  }, null, 2));
  assert.deepEqual(report.page_errors, []);
} finally {
  await browser.close();
}
