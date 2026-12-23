import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_3_7");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});

const report = {
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  measurements: {},
  workflows: {},
};

try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    acceptDownloads: true,
  });
  let apiCalls = 0;
  page.on("pageerror", (e) => report.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (!txt.includes("tile.") && !txt.includes("ArcGIS") && !txt.includes("openstreetmap")) {
        report.console_errors.push(txt);
      }
    }
  });
  page.on("request", (req) => {
    if (req.url().includes("/api/")) apiCalls += 1;
  });
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      report.failed_api_requests.push({ url: res.url(), status: res.status() });
    }
  });

  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 20000 });
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.waitForTimeout(1000);

  // 1. Run LIVE detection on Kelly Fire Day 0 (default cached source)
  const tDet0 = Date.now();
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 45000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 15000 });
  await page.locator('[data-testid="sc-panel-annotated"] img.sc-overlay-img').waitFor({ timeout: 15000 });
  report.measurements.day0_ui_detect_plus_render_ms = Date.now() - tDet0;
  await page.waitForTimeout(600);

  // Verify live pixel count matches between Detect panel and Comparison badge/metadata (NO hardcoding!)
  const detText = await page.locator(".pg-side-body").innerText();
  const pxMatch = detText.match(/Confirmed fire px \(20 m\)\s*(\d+)\s*\(([\d.]+) ha\)/);
  assert.ok(pxMatch, "Could not parse live detected fire px from sidebar: " + detText);
  const livePx = pxMatch[1];
  const liveHa = pxMatch[2];
  report.measurements.day0_fire_pixels = Number(livePx);
  report.measurements.day0_fire_area_ha = Number(liveHa);

  const compSection = page.locator("section.sc-section");
  const compTitle = await compSection.locator("h3").innerText();
  assert.equal(compTitle.trim(), "Satellite imagery & fire detection");
  const badgeText = await compSection.locator(".sc-badge.fire").innerText();
  assert.ok(badgeText.includes(`${livePx} px`), `Badge mismatch: ${badgeText}`);
  assert.ok(badgeText.includes(`${liveHa} ha`), `Badge area mismatch: ${badgeText}`);

  // Verify equal panel dimensions, authentic non-black natural-colour RGB, zero overlay on left panel
  const geoCheck = await page.evaluate(() => {
    const origEl = document.querySelector('[data-testid="sc-panel-original"]');
    const annEl = document.querySelector('[data-testid="sc-panel-annotated"]');
    const origImg = origEl.querySelector("img.sc-img");
    const annBase = annEl.querySelector("img.sc-img:not(.sc-overlay-img)");
    const annOv = annEl.querySelector("img.sc-overlay-img");
    const rOrig = origEl.getBoundingClientRect();
    const rAnn = annEl.getBoundingClientRect();
    // Sample brightness of original RGB via canvas to prove NOT black / NOT missing
    const cv = document.createElement("canvas");
    cv.width = origImg.naturalWidth;
    cv.height = origImg.naturalHeight;
    const ctx = cv.getContext("2d");
    ctx.drawImage(origImg, 0, 0);
    const data = ctx.getImageData(0, 0, cv.width, cv.height).data;
    let sumG = 0, cnt = 0;
    for (let i = 0; i < data.length; i += 4) {
      if (data[i + 3] > 0) { sumG += data[i + 1]; cnt++; }
    }
    return {
      origSize: [Math.round(rOrig.width), Math.round(rOrig.height)],
      annSize: [Math.round(rAnn.width), Math.round(rAnn.height)],
      origNat: [origImg.naturalWidth, origImg.naturalHeight],
      annBaseNat: [annBase.naturalWidth, annBase.naturalHeight],
      sameSrc: origImg.src === annBase.src,
      leftHasOverlay: Boolean(origEl.querySelector(".sc-overlay-img")),
      rightHasOverlay: Boolean(annOv && annOv.naturalWidth === origImg.naturalWidth),
      meanGreen: cnt ? sumG / cnt : 0,
    };
  });
  report.measurements.day0_geometry = geoCheck;
  assert.ok(Math.abs(geoCheck.origSize[0] - geoCheck.annSize[0]) <= 1, "Panel widths differ");
  assert.ok(Math.abs(geoCheck.origSize[1] - geoCheck.annSize[1]) <= 1, "Panel heights differ");
  assert.equal(geoCheck.sameSrc, true, "Both panels must use the exact same RGB blob");
  assert.equal(geoCheck.leftHasOverlay, false, "Left panel must have zero segmentation markings");
  assert.equal(geoCheck.rightHasOverlay, true, "Right panel must have aligned overlay");
  assert.ok(geoCheck.meanGreen > 60, `Original RGB appears crushed/dark: meanGreen=${geoCheck.meanGreen}`);
  report.workflows.day0_alignment_and_authenticity = "passed";

  // Verify ALL 13 metadata fields exist and match backend values
  const metaText = await compSection.locator(".sc-meta-grid").innerText();
  for (const needle of [
    "S2B_10TDM_20230815_0_L2A",
    "2023-08-15",
    "UTC",
    "sentinel-2b",
    "Sentinel-2 L2A",
    "B04/B03/B02",
    "10 m (20 m stack)",
    "20 m native",
    "100.0%",
    "0.0%",
    livePx,
    `${liveHa} ha`,
    "SegFormerWildfire",
    "Cached raw source",
  ]) {
    assert.ok(metaText.includes(needle), `Missing metadata field ${needle} in:\n${metaText}`);
  }
  report.workflows.metadata_row_13_fields = "passed";

  // Screenshot 1: desktop comparison scrolled into view
  await compSection.scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await page.screenshot({ path: resolve(shotsDir, "01_kelly_day0_comparison_1440x900.png") });
  await page.screenshot({ path: resolve(shotsDir, "08_kelly_day0_fullpage_1440x900.png"), fullPage: true });

  // 2. Test client-side opacity, toggle, synchronized zoom/pan & reset — ZERO extra /api/ calls!
  const callsBeforeCtrl = apiCalls;
  await compSection.locator('input[aria-label="Fire overlay opacity"]').fill("0.4");
  await page.waitForTimeout(100);
  const ovOp = await page.locator('[data-testid="sc-panel-annotated"] img.sc-overlay-img').evaluate((el) => Number(getComputedStyle(el).opacity));
  assert.ok(Math.abs(ovOp - 0.4) < 0.05, `Expected overlay opacity ~0.40, got ${ovOp}`);
  await compSection.getByRole("button", { name: /Mask on/i }).click();
  assert.equal(await page.locator('[data-testid="sc-panel-annotated"] img.sc-overlay-img').count(), 0);
  await compSection.getByRole("button", { name: /Mask off/i }).click();
  assert.equal(await page.locator('[data-testid="sc-panel-annotated"] img.sc-overlay-img').count(), 1);

  for (let i = 0; i < 4; i++) {
    await compSection.getByRole("button", { name: "Zoom in comparison" }).click();
  }
  await page.waitForTimeout(150);
  const trPair = await page.evaluate(() => {
    const a = document.querySelector('[data-testid="sc-panel-original"] .sc-stage-layer').style.transform;
    const b = document.querySelector('[data-testid="sc-panel-annotated"] .sc-stage-layer').style.transform;
    return [a, b];
  });
  assert.equal(trPair[0], trPair[1], "Zoom/pan transforms must be synchronized identically");
  assert.match(trPair[0], /scale\((?!1\))/);
  assert.equal(apiCalls, callsBeforeCtrl, "Client-side overlay/zoom controls must make ZERO /api/ requests");
  await page.screenshot({ path: resolve(shotsDir, "02_kelly_day0_zoomed_in_1440x900.png") });
  report.workflows.client_controls_zero_refetch = "passed";

  // 3. Test Expand fullscreen modal
  await compSection.getByRole("button", { name: /Expand comparison fullscreen/i }).click();
  await page.locator(".sc-modal").waitFor({ timeout: 5000 });
  await page.waitForTimeout(250);
  await page.screenshot({ path: resolve(shotsDir, "03_kelly_day0_fullscreen_1440x900.png") });
  await page.keyboard.press("Escape");
  await page.locator(".sc-modal").waitFor({ state: "detached", timeout: 5000 });
  await compSection.getByRole("button", { name: "Reset comparison view" }).click();
  report.workflows.fullscreen_and_reset = "passed";

  // 4. Test downloads (both original RGB & annotated RGB)
  const [dlOrig] = await Promise.all([
    page.waitForEvent("download"),
    compSection.getByRole("button", { name: /^RGB$/i }).click(),
  ]);
  assert.match(dlOrig.suggestedFilename(), /S2B_10TDM_20230815_0_L2A_original_rgb\.png/);
  const [dlAnn] = await Promise.all([
    page.waitForEvent("download"),
    compSection.getByRole("button", { name: /^Annotated$/i }).click(),
  ]);
  assert.match(dlAnn.suggestedFilename(), /S2B_10TDM_20230815_0_L2A_fire_detected_rgb\.png/);
  report.workflows.downloads = "passed";

  // 5. Run live logistic+guided_net +48h forecast and verify workspace + chart right-padding
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator(".sr-wrap .rf-chart").waitFor({ timeout: 60000 });
  await page.locator(".sr-wrap .rf-plot button").last().click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: resolve(shotsDir, "04_kelly_day0_forecast_48h_1440x900.png") });
  report.workflows.day0_hybrid_forecast_48h = "passed";

  // 6. Switch preset to 2023-08-30 (stale-image guard + updated detection!)
  await page.locator("select.sr-preset").selectOption("2");
  await page.waitForTimeout(200);
  // Stale image must be cleared immediately!
  assert.equal(await page.locator('[data-testid="sc-panel-original"] img.sc-img').count(), 0, "Stale image remained after changing preset!");
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 45000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 15000 });
  await page.waitForTimeout(400);
  const meta30 = await page.locator("section.sc-section .sc-meta-grid").innerText();
  assert.ok(meta30.includes("S2A_10TDM_20230830_0_L2A"));
  await page.locator("section.sc-section").scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  await page.screenshot({ path: resolve(shotsDir, "05_kelly_day15_20230830_1440x900.png") });
  report.workflows.switch_to_20230830_no_stale = "passed";

  // 7. Switch preset to cloud-obscured 2023-08-18
  await page.locator("select.sr-preset").selectOption("3");
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.insufficient_usable_imagery").waitFor({ timeout: 45000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 15000 });
  await page.waitForTimeout(400);
  const cldMeta = await page.locator("section.sc-section .sc-meta-grid").innerText();
  assert.ok(cldMeta.includes("S2B_10TDM_20230818_0_L2A"));
  assert.ok(cldMeta.includes("100.0%"));
  await page.locator("section.sc-section").scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  await page.screenshot({ path: resolve(shotsDir, "06_kelly_cloud_20230818_1440x900.png") });
  report.workflows.cloud_obscured_20230818 = "passed";

  // 8. Responsive check at 390x844 (mobile stacked vertically, zero horizontal overflow!)
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.locator("select.sr-preset").selectOption("0");
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 45000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 15000 });
  await page.waitForTimeout(400);
  const mobileCheck = await page.evaluate(() => {
    const a = document.querySelector('[data-testid="sc-panel-original"]').getBoundingClientRect();
    const b = document.querySelector('[data-testid="sc-panel-annotated"]').getBoundingClientRect();
    return {
      stackedVertically: b.top > a.bottom,
      overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    };
  });
  report.measurements.mobile_layout = mobileCheck;
  assert.equal(mobileCheck.stackedVertically, true, "Panels must stack vertically on 390px mobile viewport");
  assert.equal(mobileCheck.overflowX, false, `Horizontal overflow on mobile: ${JSON.stringify(mobileCheck)}`);
  await page.locator("section.sc-section").scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  await page.screenshot({ path: resolve(shotsDir, "07_kelly_day0_comparison_390x844.png") });
  report.workflows.mobile_responsive_390x844 = "passed";

  assert.equal(report.page_errors.length, 0, "Page errors: " + JSON.stringify(report.page_errors));
  assert.equal(report.console_errors.length, 0, "Console errors: " + JSON.stringify(report.console_errors));
  assert.equal(report.failed_api_requests.length, 0, "Failed APIs: " + JSON.stringify(report.failed_api_requests));

  writeFileSync(resolve(outDir, "browser_verification.json"), JSON.stringify(report, null, 2));
  console.log("ALL PHASE 10.3.7 BROWSER E2E WORKFLOWS PASSED!");
  console.log(JSON.stringify(report.measurements, null, 2));
} finally {
  await browser.close();
}
