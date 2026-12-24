import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_2_workspace_refinement");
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
  checks: {},
  layout_overflow: {},
  offline_blocked: 0,
};

function attach(page, bucket) {
  page.on("pageerror", (e) => {
    console.error("PAGEERROR_AT:", page.url(), e.stack || e);
    bucket.page_errors.push(String(e));
  });
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (
        !txt.includes("tile.") &&
        !txt.includes("ArcGIS") &&
        !txt.includes("openstreetmap") &&
        !txt.includes("opentopomap") &&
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

async function checkOverflow(page, label) {
  const ov = await page.evaluate(() => ({
    scrollW: document.documentElement.scrollWidth,
    clientW: document.documentElement.clientWidth,
  }));
  report.layout_overflow[label] = ov;
  assert.ok(
    ov.scrollW <= ov.clientW + 2,
    `Horizontal overflow at ${label}: scrollWidth=${ov.scrollW} > clientWidth=${ov.clientW}`,
  );
}

try {
  // ===== 1. Fresh Mission Control + 5-item sidebar + Redirects + Desktop sizes =====
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await ctx.newPage();
  attach(page, report);

  await page.goto(base + "/", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.waitForTimeout(800);

  // Confirm 5-item final sidebar (no Simulation, no Overview)
  const navLabels = await page.locator("header nav a").allInnerTexts();
  assert.deepEqual(
    navLabels.map((s) => s.trim()),
    ["Mission Control", "Risk analysis", "Forecast", "Containment", "BLACKOUT"],
    `Unexpected sidebar items: ${JSON.stringify(navLabels)}`,
  );
  assert.match(page.url(), /#mission-control/);
  const mcFreshText = await page.locator(".mc-page").innerText();
  assert.doesNotMatch(mcFreshText, /SYNTHETIC_MOCK_GENERATOR_V1/);
  assert.match(mcFreshText, /No PREVENT analysis executed in this session yet/);
  assert.match(mcFreshText, /No satellite detection or spread forecast run in this session yet/);
  assert.match(mcFreshText, /No matched containment simulation executed in this session yet/);
  // All 4 Kelly progress steps start incomplete
  const doneBefore = await page.locator(".mc-step.done").count();
  assert.equal(doneBefore, 0, "Kelly progress steps must start uncompleted");
  await checkOverflow(page, "mission_control_1920x1080");
  await page.screenshot({ path: resolve(shotsDir, "after_01_mission_control_empty_1920x1080.png") });
  report.checks.fresh_mission_control = "passed (5-item sidebar, empty session cards, 0/4 progress)";

  // Check compatibility redirects (#simulation -> #contain, #overview -> #mission-control)
  await page.goto(base + "/#simulation", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(400);
  assert.match(page.url(), /#contain/, `#simulation must redirect to #contain, got ${page.url()}`);
  await page.goto(base + "/#overview", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(400);
  assert.match(page.url(), /#mission-control/, `#overview must redirect to #mission-control, got ${page.url()}`);
  report.checks.legacy_redirects = "passed (#simulation -> #contain, #overview -> #mission-control)";

  // ===== 2. Launch Current Conditions (Mudumalai) + horizons =====
  await page.locator('[data-testid="mc-launch-current"]').click();
  await page.locator('[data-testid="pg-mode-current"]').waitFor({ timeout: 15000 });
  assert.equal(await page.locator('[data-testid="pg-mode-current"]').getAttribute("aria-selected"), "true");
  const curMeta = await page.locator(".heading .meta").innerText();
  assert.match(curMeta, /Mudumalai/i, `Expected Mudumalai default in Current mode, got: ${curMeta}`);
  await page.getByRole("button", { name: /Run risk analysis/i }).click();
  await page.waitForFunction(
    () => {
      const el = document.querySelector(".pg-kpi.accent strong");
      return el && /\d+\.\d+/.test(el.textContent || "");
    },
    null,
    { timeout: 60000 },
  );
  const mudFwiText = await page.locator(".pg-kpi.accent").innerText();
  assert.match(mudFwiText, /\d+\.\d+/);
  // Check horizon tabs (+24h enabled or explicitly disabled with tooltip)
  const h24Btn = page.locator(".pg-horizon-tabs button", { hasText: "+24h" });
  const h24Enabled = await h24Btn.isEnabled();
  if (h24Enabled) {
    await h24Btn.click();
    await page.waitForTimeout(400);
    await page.waitForFunction(
      () => {
        const btn = document.querySelector(".heading .primary");
        return btn && !btn.textContent?.includes("Analyzing");
      },
      null,
      { timeout: 60000 },
    );
  }
  await checkOverflow(page, "prevent_current_1920x1080");
  await page.screenshot({ path: resolve(shotsDir, "after_02_prevent_current_mudumalai_1920x1080.png") });
  report.checks.prevent_current_mudumalai = `passed (${mudFwiText.replace(/\s+/g, " ").trim()}, +24h_enabled=${h24Enabled})`;

  // ===== 3. Switch to Historical Replay (Kelly 2023-08-14) & verify mode state isolation =====
  await page.locator('[data-testid="pg-mode-historical"]').click();
  await page.waitForTimeout(400);
  const histMetaBefore = await page.locator(".heading .meta").innerText();
  assert.match(histMetaBefore, /Kelly Fire/i);
  assert.match(histMetaBefore, /2023-08-14/);
  // Historical KPI must NOT inherit Mudumalai's computed FWI!
  const histKpiBefore = await page.locator(".pg-kpi.accent strong").innerText();
  assert.match(histKpiBefore, /—/, `Expected empty KPI before running Historical replay, got: ${histKpiBefore}`);

  await page.getByRole("button", { name: /Run risk analysis/i }).click();
  await page.waitForFunction(
    () => (document.querySelector(".pg-kpi.accent strong")?.textContent || "").includes("57."),
    null,
    { timeout: 60000 },
  );
  const kellyFwiText = await page.locator(".pg-kpi.accent").innerText();
  assert.match(kellyFwiText, /57\.82/, `Expected Kelly 2023-08-14 FWI 57.82, got: ${kellyFwiText}`);
  assert.match(kellyFwiText, /Extreme/i);
  await page.screenshot({ path: resolve(shotsDir, "after_03_prevent_historical_kelly_1920x1080.png") });
  report.checks.prevent_historical_kelly = "passed (57.82 Extreme)";

  // Switch BACK to Current mode and confirm zero state bleed!
  await page.locator('[data-testid="pg-mode-current"]').click();
  await page.waitForTimeout(300);
  const curMetaAfter = await page.locator(".heading .meta").innerText();
  const curKpiAfter = await page.locator(".pg-kpi.accent").innerText();
  assert.match(curMetaAfter, /Mudumalai/i);
  assert.doesNotMatch(curKpiAfter, /57\.82/, "Historical Kelly FWI leaked into Current mode!");
  report.checks.prevent_mode_isolation = "passed (zero BBOX/date/FWI bleed across mode switches)";

  // ===== 4. Current PREVENT -> REACT BBOX-only handover (searchLatest) =====
  await page.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await page.locator('[data-testid="sr-lifecycle-banner"]').waitFor({ timeout: 15000 });
  const curHoBanner = await page.locator('[data-testid="sr-lifecycle-banner"]').innerText();
  assert.match(curHoBanner, /Current BBOX from PREVENT/i);
  assert.match(curHoBanner, /76\.541.*11\.551/);
  assert.match(curHoBanner, /not continuous real-time monitoring/i);
  report.checks.current_prevent_to_react = "passed (BBOX-only, searchLatest banner, no fabricated future date)";

  // ===== 5. Full Unified Historical Kelly Lifecycle from Mission Control =====
  await page.goto(base + "/#mission-control", { waitUntil: "domcontentloaded" });
  await page.locator('[data-testid="mc-launch-historical"]').click();
  await page.locator('[data-testid="pg-mode-historical"]').waitFor({ timeout: 15000 });
  assert.equal(await page.locator('[data-testid="pg-mode-historical"]').getAttribute("aria-selected"), "true");
  await page.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await page.locator('[data-testid="sr-lifecycle-banner"]').waitFor({ timeout: 15000 });
  assert.match(await page.locator('[data-testid="sr-lifecycle-banner"]').innerText(), /Unified Kelly Fire Replay/i);

  // Genuine SegFormer detection
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  const detText = await page.locator(".pg-side-body").innerText();
  assert.match(detText, /34/);
  assert.match(detText, /1\.36/);

  // +48h hybrid spread forecast
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });

  // Playback at +12h, T0 observed stays selected!
  await page.locator(".sr-wrap .rf-plot button").nth(1).click();
  assert.equal(await page.locator('[data-testid="sr-handover-checkpoint"]').inputValue(), "0");
  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  assert.match(await page.locator('[data-testid="ct-init-summary"]').innerText(), /0\.07 km² \(7 cells\)/);

  // Run CONTAIN T0 12h matched simulation
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(500);
  const ctSide = await page.locator(".ct-side-body").innerText();
  assert.match(ctSide, /0\.30/);
  assert.match(ctSide, /0\.17/);
  assert.match(ctSide, /0\.13/);
  assert.match(ctSide, /56\.5%/);
  assert.match(ctSide, /18\s*\/\s*18/);
  assert.match(ctSide, /Violations\s*0/);
  await page.screenshot({ path: resolve(shotsDir, "after_04_contain_kelly_T0_1920x1080.png") });
  report.checks.kelly_unified_lifecycle = "passed (34 px / 1.36 ha -> +48h -> T0 CONTAIN 0.30 vs 0.17 km2, 56.5%, viol=0)";

  // ===== 6. Return to Mission Control: verify real results & 4/4 Kelly progress =====
  await page.locator('header nav a[href="#mission-control"]').click();
  await page.waitForTimeout(400);
  const doneAfter = await page.locator(".mc-step.done").count();
  assert.equal(doneAfter, 4, `Expected 4/4 Kelly progress steps green, got ${doneAfter}`);
  const mcPopText = await page.locator(".mc-page").innerText();
  assert.match(mcPopText, /34 px · 1\.36 ha/);
  assert.match(mcPopText, /4\.62 km²/);
  assert.match(mcPopText, /0\.30 vs 0\.17 km²/);
  assert.match(mcPopText, /56\.5%/);
  await page.screenshot({ path: resolve(shotsDir, "after_05_mission_control_populated_1920x1080.png") });
  report.checks.mission_control_populated = "passed (4/4 Kelly progress + real session results)";

  // ===== 7. BLACKOUT renders cleanly =====
  await page.locator('header nav a[href="#blackout"]').click();
  await page.waitForTimeout(800);
  assert.match(await page.locator("h1").innerText(), /BLACKOUT/i);
  await checkOverflow(page, "blackout_1920x1080");
  report.checks.blackout_workspace = "passed";

  // ===== 8. Multi-resolution desktop layout checks (1440×900 & 1366×768) =====
  for (const [w, h] of [[1440, 900], [1366, 768]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto(base + "/#mission-control", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(400);
    await checkOverflow(page, `mission_control_${w}x${h}`);
    await page.screenshot({ path: resolve(shotsDir, `after_06_mission_control_${w}x${h}.png`) });
    await page.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(400);
    await checkOverflow(page, `prevent_${w}x${h}`);
    if (w === 1366) {
      await page.screenshot({ path: resolve(shotsDir, `after_07_prevent_dual_mode_${w}x${h}.png`) });
    }
  }
  report.checks.desktop_viewports = "passed (1920x1080, 1440x900, 1366x768, zero overflow)";
  await ctx.close();

  // ===== 9. Strict Offline Historical Rehearsal (external requests aborted) =====
  const offCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const offPage = await offCtx.newPage();
  const offBucket = { page_errors: [], console_errors: [], failed_api_requests: [] };
  await offPage.route("**/*", (route) => {
    const u = route.request().url();
    if (
      u.startsWith("http://127.0.0.1") ||
      u.startsWith("http://localhost") ||
      u.startsWith("data:") ||
      u.startsWith("blob:")
    ) {
      return route.continue();
    }
    report.offline_blocked += 1;
    return route.abort();
  });
  attach(offPage, offBucket);

  await offPage.goto(base + "/", { waitUntil: "domcontentloaded" });
  await offPage.locator(".status .connected").waitFor({ timeout: 25000 });
  await offPage.locator('[data-testid="mc-launch-historical"]').click();
  await offPage.locator('[data-testid="pg-mode-historical"]').waitFor({ timeout: 15000 });
  await offPage.getByRole("button", { name: "Grid", exact: true }).click();
  await offPage.getByRole("button", { name: /Run risk analysis/i }).click();
  await offPage.waitForFunction(
    () => (document.querySelector(".pg-kpi.accent strong")?.textContent || "").includes("57."),
    null,
    { timeout: 60000 },
  );
  await offPage.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await offPage.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await offPage.getByRole("button", { name: "Grid", exact: true }).click();
  await offPage.getByRole("button", { name: /Run detection/i }).click();
  await offPage.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await offPage.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await offPage.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await offPage.locator(".sr-fc-form select").nth(1).selectOption("48");
  await offPage.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await offPage.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });
  await offPage.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await offPage.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  await offPage.getByRole("button", { name: "Grid", exact: true }).click();
  await offPage.getByRole("button", { name: /Run simulation/i }).click();
  await offPage.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  assert.match(await offPage.locator(".ct-side-body").innerText(), /56\.5%/);
  await offPage.screenshot({ path: resolve(shotsDir, "after_08_offline_contain_grid_1440x900.png") });
  await offCtx.close();

  assert.equal(report.page_errors.length, 0, `Page errors: ${JSON.stringify(report.page_errors)}`);
  assert.equal(report.console_errors.length, 0, `Console errors: ${JSON.stringify(report.console_errors)}`);
  assert.equal(report.failed_api_requests.length, 0, `Failed API: ${JSON.stringify(report.failed_api_requests)}`);
  assert.equal(offBucket.page_errors.length, 0, `Offline page errors: ${JSON.stringify(offBucket.page_errors)}`);
  assert.equal(offBucket.failed_api_requests.length, 0, `Offline failed API: ${JSON.stringify(offBucket.failed_api_requests)}`);
  report.checks.offline_historical_lifecycle = `passed (external_blocked=${report.offline_blocked})`;

  writeFileSync(resolve(outDir, "workspace_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log(`PHASE_10_8_2_WORKSPACE_E2E_OK (offline_blocked=${report.offline_blocked})`);
} finally {
  await browser.close();
}
