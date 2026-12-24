import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const BASE = "http://127.0.0.1:5175";
const OUT_DIR = path.resolve("reports/phase_10_2_2_prevent_v3/screenshots");
const JSON_OUT = path.resolve("reports/phase_10_2_2_prevent_v3/browser_e2e_results.json");
fs.mkdirSync(OUT_DIR, { recursive: true });

const results = {
  timestamp_utc: new Date().toISOString(),
  base_url: BASE,
  checks: {},
  horizons: {},
  layers_tested: [],
  regions: {},
  historical: {},
  responsive_overflow: {},
  page_errors: [],
  console_errors: [],
};

function assert(cond, msg) {
  if (!cond) throw new Error(`ASSERTION FAILED: ${msg}`);
}

async function waitForAnalysisComplete(page, timeoutMs = 120000) {
  await page.waitForFunction(
    () => {
      const btn = [...document.querySelectorAll("button")].find((b) =>
        /Run risk analysis|Analyzing…/i.test(b.textContent || ""),
      );
      const pill = document.querySelector(".pg-progress-pill");
      const hasIdx = !!document.querySelector(".pg-index-grid");
      const hasAlert = !!document.querySelector(".pg-alert");
      return (!pill && (!btn || /Run risk analysis/i.test(btn.textContent || ""))) && (hasIdx || hasAlert);
    },
    null,
    { timeout: timeoutMs },
  );
  const alertEl = await page.$(".pg-alert");
  if (alertEl) {
    const txt = (await alertEl.textContent())?.trim();
    throw new Error(`Analysis displayed alert: ${txt}`);
  }
}

async function readSeverityBars(page) {
  return page.evaluate(() => {
    const out = {};
    for (const el of document.querySelectorAll(".band")) {
      const label = el.childNodes[0]?.textContent?.trim() || "";
      const val = el.querySelector("b")?.textContent?.trim() || "";
      if (label) out[label] = val;
    }
    return out;
  });
}

async function readIndexChips(page) {
  return page.evaluate(() => {
    const out = {};
    for (const el of document.querySelectorAll(".pg-index-chip")) {
      const k = el.querySelector("small")?.textContent?.trim() || "";
      const v = el.querySelector("b")?.textContent?.trim() || "";
      const s = el.querySelector("span")?.textContent?.trim() || "";
      if (k) out[k] = { value: v, label: s };
    }
    return out;
  });
}

async function setBboxInputs(page, bbox) {
  const loc = page.locator(".pg-bbox-inputs input[type='number']");
  const count = await loc.count();
  assert(count === 4, "Expected 4 BBOX numeric inputs");
  for (let i = 0; i < 4; i++) {
    await loc.nth(i).fill(String(bbox[i]));
    await loc.nth(i).blur();
  }
  await page.waitForTimeout(450);
}

const browser = await chromium.launch({ channel: "chrome", headless: true });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();

page.on("pageerror", (e) => results.page_errors.push(String(e)));
page.on("console", (msg) => {
  if (msg.type() === "error") {
    const txt = msg.text();
    if (!txt.includes("tile.") && !txt.includes("arcgisonline") && !txt.includes("opentopomap")) {
      results.console_errors.push(txt);
    }
  }
});

try {
  // 1. Navigate to Risk analysis page & wait for API connected
  await page.goto(`${BASE}/#risk`, { waitUntil: "domcontentloaded", timeout: 30000 });
  await page.waitForFunction(() => /API connected/i.test(document.body.innerText), null, { timeout: 20000 });
  await page.waitForSelector("button:has-text('Run risk analysis')", { timeout: 10000 });
  results.checks.button_renamed = true;

  // Switch to Offline Grid first or keep satellite? Let's keep Satellite for real visual map!
  await page.click("button:has-text('Run risk analysis')");
  await waitForAnalysisComplete(page, 120000);
  await page.waitForTimeout(800);

  const mudSub = (await page.textContent(".heading .meta"))?.trim() || "";
  const mudIgn = await page.textContent(".pg-ign-box");
  assert(mudIgn && mudIgn.includes("Calibrated ignition probability is not available for this region."), "Missing honest ignition notice");
  assert(/Mudumalai/i.test(mudSub), `Expected Mudumalai subtitle on default region, got: ${mudSub}`);
  results.regions.mudumalai = {
    subtitle: mudSub,
    indices: await readIndexChips(page),
    severity_bars: await readSeverityBars(page),
    ignition_notice: mudIgn.trim(),
  };
  await page.screenshot({ path: path.join(OUT_DIR, "01_mudumalai_fwi_default.png"), fullPage: true });
  results.checks.mudumalai_default_ok = true;

  // 2. Verify NO forced ~20% distribution (at least one class is 0% or max > 50% on uniform EFFIS FWI)
  const mudBarTexts = Object.values(results.regions.mudumalai.severity_bars);
  const mudPcts = mudBarTexts.map((t) => {
    const m = t.match(/\(([\d.]+)%/);
    return m ? Number(m[1]) : 0;
  });
  results.checks.not_forced_20pct = mudPcts.some((p) => p === 0 || p > 50);
  assert(results.checks.not_forced_20pct, `Expected non-percentile distribution, got pcts=${JSON.stringify(mudPcts)}`);

  // 3. Forecast horizon switching (Current, 24h, 48h, 72h, 96h)
  for (const hLbl of ["Current", "24h", "48h", "72h", "96h"]) {
    const btn = page.locator(".pg-horizon-row button", { hasText: new RegExp(`^${hLbl}$`) });
    const disabled = await btn.isDisabled();
    if (disabled) {
      results.horizons[hLbl] = { enabled: false };
      continue;
    }
    await btn.click();
    await waitForAnalysisComplete(page, 60000);
    await page.waitForTimeout(300);
    const chips = await readIndexChips(page);
    results.horizons[hLbl] = { enabled: true, fwi: chips["FWI (12:00 LST)"] };
    if (hLbl === "72h") {
      await page.screenshot({ path: path.join(OUT_DIR, "02_mudumalai_72h.png"), fullPage: true });
    }
  }
  // Return to Current
  await page.locator(".pg-horizon-row button", { hasText: /^Current$/ }).click();
  await waitForAnalysisComplete(page, 60000);

  // 4. Switch across all 7 primary layers
  const layerLabels = [
    ["Fire weather danger", null],
    ["FFMC", null],
    ["Drought (DC)", null],
    ["ISI", null],
    ["Veg. moisture (NDMI)", "04_mudumalai_ndmi.png"],
    ["Local landscape", "03_mudumalai_landscape.png"],
    ["Relative (legacy)", "05_mudumalai_legacy_relative.png"],
  ];
  for (const [lbl, shot] of layerLabels) {
    const btn = page.locator(".pg-layer-row button", { hasText: lbl });
    const isDisabled = await btn.isDisabled();
    results.layers_tested.push({ label: lbl, enabled: !isDisabled });
    if (isDisabled) continue;
    await btn.click();
    await page.waitForTimeout(350);
    if (lbl === "Relative (legacy)") {
      const txt = await page.textContent(".panel:has-text('Relative susceptibility (legacy)')");
      assert(txt && /NOT/i.test(txt) && /20%/.test(txt), "Legacy warning missing");
      results.checks.legacy_warning_visible = true;
    }
    if (shot) {
      await page.screenshot({ path: path.join(OUT_DIR, shot), fullPage: true });
    }
  }
  // Switch back to default Fire weather danger
  await page.locator(".pg-layer-row button", { hasText: "Fire weather danger" }).click();
  await page.waitForTimeout(300);

  // 5. Cell inspection & zoom/pan controls
  await page.click("button[aria-label='Zoom in']");
  await page.waitForTimeout(400);
  await page.click("button[aria-label='Center map']");
  await page.waitForTimeout(700);
  const mapEl = page.locator(".pg-leaflet");
  await mapEl.scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  const mapBox = await mapEl.boundingBox();
  assert(mapBox, "Map container missing");
  console.log("Clicking map for cell inspection:", mapBox);
  await mapEl.click({ position: { x: Math.round(mapBox.width * 0.40), y: Math.round(mapBox.height * 0.42) } });
  await page.waitForSelector(".pg-cell-card", { timeout: 8000 });
  const cellTxt = (await page.textContent(".pg-cell-card")) || "";
  assert(/Fire weather/i.test(cellTxt) && /Local landscape/i.test(cellTxt), "Cell card missing separate resolution sections");
  results.checks.cell_inspection_separated = true;
  await page.screenshot({ path: path.join(OUT_DIR, "06_cell_inspection.png"), fullPage: true });
  await page.click("button[aria-label='Close cell details']");

  // 6. Custom Ooty BBOX — verify subtitle replaces Mudumalai!
  await setBboxInputs(page, [76.68, 11.38, 76.745, 11.44]);
  await page.waitForTimeout(300);
  const ootySub = (await page.textContent(".heading .meta"))?.trim() || "";
  assert(!/Mudumalai/i.test(ootySub) && /Custom region/i.test(ootySub), `Mudumalai subtitle persisted! Got: ${ootySub}`);
  results.checks.dynamic_subtitle_ooty = true;
  await page.click("button:has-text('Run risk analysis')");
  await waitForAnalysisComplete(page, 120000);
  await page.waitForTimeout(500);
  results.regions.ooty = {
    subtitle: ootySub,
    indices: await readIndexChips(page),
    severity_bars: await readSeverityBars(page),
  };
  await page.screenshot({ path: path.join(OUT_DIR, "07_ooty_custom.png"), fullPage: true });

  // 7. Distinct 3rd region: Gadchiroli deciduous forest
  await setBboxInputs(page, [80.22, 19.95, 80.285, 20.01]);
  await page.click("button:has-text('Run risk analysis')");
  await waitForAnalysisComplete(page, 120000);
  await page.waitForTimeout(500);
  results.regions.gadchiroli = {
    subtitle: (await page.textContent(".heading .meta"))?.trim() || "",
    indices: await readIndexChips(page),
    severity_bars: await readSeverityBars(page),
  };
  await page.screenshot({ path: path.join(OUT_DIR, "08_gadchiroli_distinct.png"), fullPage: true });

  // 8. Historical Wet (2026-06-03 peak monsoon, FWI=0.04 Low) vs Dry (2026-03-15 dry peak, FWI=58.63 Extreme) on Mudumalai
  await page.click("button:has-text('Mudumalai')");
  await page.waitForTimeout(400);
  for (const [key, dt, shot] of [
    ["monsoon_peak_2026_06_03", "2026-06-03", "09_mudumalai_monsoon_20260603.png"],
    ["dry_peak_2026_03_15", "2026-03-15", "10_mudumalai_dry_20260315.png"],
  ]) {
    await page.fill("input[aria-label='Historical analysis date']", dt);
    await page.waitForTimeout(200);
    await page.click("button:has-text('Run risk analysis')");
    await waitForAnalysisComplete(page, 120000);
    await page.waitForTimeout(400);
    const h72Disabled = await page.locator(".pg-horizon-row button", { hasText: /^72h$/ }).isDisabled();
    assert(h72Disabled, `Expected 72h disabled on historical date ${dt}`);
    results.historical[key] = {
      date: dt,
      indices: await readIndexChips(page),
      severity_bars: await readSeverityBars(page),
      future_72h_disabled: h72Disabled,
    };
    await page.screenshot({ path: path.join(OUT_DIR, shot), fullPage: true });
  }
  // Return to Live mode
  await page.click(".pg-date-row button:has-text('Live')");
  await page.waitForTimeout(200);

  // 9. Offline Grid basemap + offline cache recomputation on Mudumalai
  await page.click(".bo-layer-tabs button:has-text('Offline Grid')");
  await page.check(".pg-check input[type='checkbox']");
  await page.click("button:has-text('Run risk analysis')");
  await waitForAnalysisComplete(page, 60000);
  const offBadge = (await page.textContent(".bo-badges")) || "";
  assert(/Cached real inputs/i.test(offBadge), `Expected cached origin badge, got: ${offBadge}`);
  results.checks.offline_recompute_ok = true;

  // 10. Provider failure / uncached offline 404
  await setBboxInputs(page, [78.0, 12.0, 78.06, 12.06]);
  await page.click("button:has-text('Run risk analysis')");
  await page.waitForSelector(".pg-alert", { timeout: 20000 });
  results.checks.offline_miss_alert = (await page.textContent(".pg-alert"))?.trim() || "";
  await page.screenshot({ path: path.join(OUT_DIR, "11_offline_miss_error.png"), fullPage: true });

  // 11. Responsive horizontal overflow checks
  await page.click("button:has-text('Mudumalai')");
  await page.uncheck(".pg-check input[type='checkbox']");
  for (const vp of [
    [1440, 900],
    [768, 1024],
    [320, 568],
  ]) {
    await page.setViewportSize({ width: vp[0], height: vp[1] });
    await page.waitForTimeout(300);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    results.responsive_overflow[`${vp[0]}x${vp[1]}`] = overflow;
  }

  // 12. Backend disconnection test in isolated context
  const ctxOff = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const pageOff = await ctxOff.newPage();
  await pageOff.route("**/api/v1/**", (route) => route.abort("failed"));
  await pageOff.goto(`${BASE}/#risk`, { waitUntil: "domcontentloaded", timeout: 20000 });
  await pageOff.waitForFunction(() => /Recorded data/i.test(document.body.innerText), null, { timeout: 15000 });
  const runBtnDisabled = await pageOff.locator("button:has-text('Run risk analysis')").isDisabled();
  assert(runBtnDisabled, "Run risk analysis button must be disabled when backend disconnected");
  results.checks.backend_disconnect_handled = true;
  await pageOff.screenshot({ path: path.join(OUT_DIR, "12_backend_disconnected.png"), fullPage: true });
  await ctxOff.close();

  assert(results.page_errors.length === 0, `Page errors occurred: ${JSON.stringify(results.page_errors)}`);
  fs.writeFileSync(JSON_OUT, JSON.stringify(results, null, 2));
  console.log("E2E Phase 10.2.2 PASSED! Saved:", JSON_OUT);
} finally {
  await browser.close();
}
