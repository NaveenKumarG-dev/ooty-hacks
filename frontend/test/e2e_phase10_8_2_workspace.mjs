import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_3_navigation_simplification");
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
  // ===== 1. Fresh launch -> PREVENT (#risk), Current conditions (Mudumalai), 4-item sidebar =====
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await ctx.newPage();
  attach(page, report);

  await page.goto(base + "/", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.waitForTimeout(600);

  const navLabels = await page.locator("header nav a").allInnerTexts();
  assert.deepEqual(
    navLabels.map((s) => s.trim()),
    ["Risk analysis", "Forecast", "Containment", "BLACKOUT"],
    `Unexpected sidebar items: ${JSON.stringify(navLabels)}`,
  );
  assert.match(page.url(), /#risk/, `Fresh launch must land on #risk, got ${page.url()}`);
  assert.equal(await page.locator('[data-testid="pg-mode-current"]').getAttribute("aria-selected"), "true");
  assert.match(await page.locator(".heading .meta").innerText(), /Mudumalai/i);
  await checkOverflow(page, "prevent_default_1920x1080");
  await page.screenshot({ path: resolve(shotsDir, "01_prevent_default_mudumalai_1920x1080.png") });
  report.checks.fresh_launch_prevent_4_nav = "passed (4-item sidebar, #risk default, Mudumalai Current conditions)";

  // ===== 2. Diagnostics popover via bottom-left API connection indicator =====
  await page.locator('[data-testid="api-diagnostics-trigger"]').click();
  await page.locator('[data-testid="api-diagnostics-dialog"]').waitFor({ timeout: 5000 });
  const diagText = await page.locator('[data-testid="api-diagnostics-dialog"]').innerText();
  assert.match(diagText, /Backend API\s*Connected/);
  assert.match(diagText, /PREVENT \(CFFDRS v3\)\s*Available/);
  assert.match(diagText, /SegFormerWildfire v1\.1\s*Model loaded/);
  assert.match(diagText, /REACT Forecast\s*Available/);
  assert.match(diagText, /CONTAIN Planner\s*Available/);
  assert.match(diagText, /BLACKOUT \(PS 01\)\s*Mission ready/);
  assert.match(diagText, /Kelly offline source cache\s*Ready/);
  await page.screenshot({ path: resolve(shotsDir, "02_api_diagnostics_popover_1920x1080.png") });
  await page.getByRole("button", { name: "Close" }).click();
  report.checks.system_diagnostics_popover = "passed (connectivity, engines, model, cache readiness)";

  // ===== 3. All 4 compatibility redirects =====
  for (const [legacy, expected] of [
    ["", /#risk/],
    ["#overview", /#risk/],
    ["#mission-control", /#risk/],
    ["#simulation", /#contain/],
  ]) {
    await page.goto(base + "/" + legacy, { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(350);
    assert.match(page.url(), expected, `Route '${legacy}' must redirect to ${expected}, got ${page.url()}`);
  }
  report.checks.legacy_redirects = "passed ('', #overview, #mission-control -> #risk; #simulation -> #contain)";

  // ===== 4. Run Mudumalai current conditions + +24h horizon =====
  await page.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
  await page.locator('[data-testid="pg-mode-current"]').waitFor({ timeout: 15000 });
  await page.getByRole("button", { name: /Run risk analysis/i }).click();
  await page.waitForFunction(
    () => /\d+\.\d+/.test(document.querySelector(".pg-kpi.accent strong")?.textContent || ""),
    null,
    { timeout: 60000 },
  );
  const mudFwi = await page.locator(".pg-kpi.accent").innerText();
  const h24Btn = page.locator(".pg-horizon-tabs button", { hasText: "+24h" });
  const h24Enabled = await h24Btn.isEnabled();
  if (h24Enabled) {
    await h24Btn.click();
    await page.waitForTimeout(350);
    await page.waitForFunction(
      () => !(document.querySelector(".heading .primary")?.textContent || "").includes("Analyzing"),
      null,
      { timeout: 60000 },
    );
  }
  await page.screenshot({ path: resolve(shotsDir, "03_prevent_current_mudumalai_analyzed_1920x1080.png") });
  report.checks.prevent_current_mudumalai = `passed (${mudFwi.replace(/\s+/g, " ").trim()}, +24h=${h24Enabled})`;

  // ===== 5. Switch to Historical replay (Kelly 2023-08-14) & verify mode isolation =====
  await page.locator('[data-testid="pg-mode-historical"]').click();
  await page.waitForTimeout(350);
  assert.match(await page.locator(".heading .meta").innerText(), /Kelly Fire.*2023-08-14/i);
  assert.match(await page.locator(".pg-kpi.accent strong").innerText(), /—/);
  await page.getByRole("button", { name: /Run risk analysis/i }).click();
  await page.waitForFunction(
    () => (document.querySelector(".pg-kpi.accent strong")?.textContent || "").includes("57."),
    null,
    { timeout: 60000 },
  );
  assert.match(await page.locator(".pg-kpi.accent").innerText(), /57\.82.*Extreme/is);
  await page.screenshot({ path: resolve(shotsDir, "04_prevent_historical_kelly_1920x1080.png") });

  await page.locator('[data-testid="pg-mode-current"]').click();
  await page.waitForTimeout(250);
  assert.match(await page.locator(".heading .meta").innerText(), /Mudumalai/i);
  assert.doesNotMatch(await page.locator(".pg-kpi.accent").innerText(), /57\.82/);
  report.checks.prevent_mode_isolation = "passed (Mudumalai <-> Kelly zero bleed)";

  // ===== 6. Full Kelly PREVENT -> REACT -> CONTAIN lifecycle (T0 decoupled from playback) =====
  await page.locator('[data-testid="pg-mode-historical"]').click();
  await page.waitForTimeout(250);
  await page.getByRole("button", { name: /Continue to satellite detection/i }).click();
  await page.locator('[data-testid="sr-lifecycle-banner"]').waitFor({ timeout: 15000 });
  assert.match(await page.locator('[data-testid="sr-lifecycle-banner"]').innerText(), /Unified Kelly Fire Replay/i);

  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  const detText = await page.locator(".pg-side-body").innerText();
  assert.match(detText, /34/);
  assert.match(detText, /1\.36/);

  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });

  await page.locator(".sr-wrap .rf-plot button").nth(1).click(); // playback +12h
  assert.equal(await page.locator('[data-testid="sr-handover-checkpoint"]').inputValue(), "0");
  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  assert.match(await page.locator('[data-testid="ct-init-summary"]').innerText(), /0\.07 km² \(7 cells\)/);
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  const ctSide = await page.locator(".ct-side-body").innerText();
  assert.match(ctSide, /0\.30/);
  assert.match(ctSide, /0\.17/);
  assert.match(ctSide, /56\.5%/);
  assert.match(ctSide, /Violations(?:\s*\(run\))?\s*0/);
  await page.screenshot({ path: resolve(shotsDir, "05_contain_kelly_T0_1920x1080.png") });
  report.checks.kelly_lifecycle_and_decoupled_T0 = "passed (57.82 -> 34 px/1.36 ha -> +48h -> T0 0.30 vs 0.17 km2, 56.5%, viol=0)";

  // ===== 7. BLACKOUT check =====
  await page.locator('header nav a[href="#blackout"]').click();
  await page.waitForTimeout(700);
  assert.match(await page.locator("h1").innerText(), /BLACKOUT/i);
  await checkOverflow(page, "blackout_1920x1080");
  report.checks.blackout_workspace = "passed";

  // ===== 8. Desktop layout verification (1440×900 & 1366×768) =====
  for (const [w, h] of [[1440, 900], [1366, 768]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(450);
    await checkOverflow(page, `prevent_${w}x${h}`);
    await page.screenshot({ path: resolve(shotsDir, `06_prevent_${w}x${h}.png`) });
  }
  report.checks.desktop_viewports = "passed (1920x1080, 1440x900, 1366x768, zero overflow)";
  await ctx.close();

  // ===== 9. Strict Offline Historical Rehearsal =====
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
  assert.match(offPage.url(), /#risk/);
  await offPage.locator('[data-testid="pg-mode-historical"]').click();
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
  await offPage.screenshot({ path: resolve(shotsDir, "07_offline_contain_grid_1440x900.png") });
  await offCtx.close();

  assert.equal(report.page_errors.length, 0, `Page errors: ${JSON.stringify(report.page_errors)}`);
  assert.equal(report.console_errors.length, 0, `Console errors: ${JSON.stringify(report.console_errors)}`);
  assert.equal(report.failed_api_requests.length, 0, `Failed API: ${JSON.stringify(report.failed_api_requests)}`);
  assert.equal(offBucket.page_errors.length, 0, `Offline page errors: ${JSON.stringify(offBucket.page_errors)}`);
  assert.equal(offBucket.failed_api_requests.length, 0, `Offline failed API: ${JSON.stringify(offBucket.failed_api_requests)}`);
  report.checks.offline_historical_lifecycle = `passed (external_blocked=${report.offline_blocked})`;

  writeFileSync(resolve(outDir, "navigation_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log(`PHASE_10_8_3_NAV_E2E_OK (offline_blocked=${report.offline_blocked})`);
} finally {
  await browser.close();
}
