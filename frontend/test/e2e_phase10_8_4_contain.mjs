import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_4_contain_visualization");
const afterDir = resolve(outDir, "screenshots/after");
mkdirSync(afterDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });

const report = {
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  scenarios: {},
  layout_overflow: {},
  checks: {},
  offline_blocked: 0,
};

function attach(page, bucket) {
  page.on("pageerror", (e) => {
    console.error("PAGEERROR:", page.url(), e.stack || e);
    bucket.page_errors.push(String(e));
  });
  page.on("console", (m) => {
    if (m.type() === "error") {
      const t = m.text();
      if (!t.includes("tile.") && !t.includes("ArcGIS") && !t.includes("openstreetmap") && !t.includes("opentopomap") && !t.includes("ERR_FAILED")) {
        bucket.console_errors.push(t);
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
  assert.ok(ov.scrollW <= ov.clientW + 2, `Overflow at ${label}: ${ov.scrollW} > ${ov.clientW}`);
}

try {
  // ===== 1. Synthetic high-wind (21 m/s) default clean view + wind pill + sparse toggle + 3 desktop sizes =====
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await ctx.newPage();
  attach(page, report);

  await page.goto(base + "/#contain", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.locator(".ct-leaflet").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);

  // Confirm compact wind pill visible & dense wind arrows OFF by default
  const windPillTxt = await page.locator('[data-testid="ct-wind-pill"]').innerText();
  assert.match(windPillTxt, /21\.0 m\/s.*Toward E/);
  assert.equal(await page.locator('[data-testid="ct-map-controlled"] .fl-wind-arrowhead').count(), 0, "Wind arrows must be OFF by default in CONTAIN");
  report.checks.wind_pill_default_off = windPillTxt.trim();

  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(800);

  const windSide = await page.locator(".ct-side-body").innerText();
  assert.match(windSide, /\+0\.65/);
  assert.match(windSide, /86\.7%/);
  assert.match(windSide, /0\.76/);
  assert.match(windSide, /0\.11/);
  report.scenarios.synth_wind = "0.76 vs 0.11 km2 (+0.65 km2, 86.7%)";

  await checkOverflow(page, "wind_split_1920x1080");
  await page.screenshot({ path: resolve(afterDir, "01_wind_split_1920x1080.png") });

  // Toggle optional sparse wind arrows ON & verify clamped count <= 8
  await page.locator('[data-testid="ct-wind-pill"]').click();
  await page.waitForTimeout(400);
  const sparseCount = await page.locator('[data-testid="ct-map-controlled"] .fl-wind-arrowhead').count();
  assert.ok(sparseCount > 0 && sparseCount <= 8, `Expected sparse wind arrows (1..8), got ${sparseCount}`);
  await page.screenshot({ path: resolve(afterDir, "02_wind_sparse_arrows_on_1920x1080.png") });
  // Turn back OFF & confirm frame preserved
  const stepBeforeToggle = await page.locator(".ct-time-readout").innerText();
  await page.locator('[data-testid="ct-wind-pill"]').click();
  await page.waitForTimeout(250);
  assert.equal(await page.locator(".ct-time-readout").innerText(), stepBeforeToggle);
  report.checks.sparse_wind_toggle = `passed (count=${sparseCount}, step preserved)`;

  // Difference view & Avoided-area view (preserving timeline step!)
  await page.getByRole("tab", { name: "Difference" }).click();
  await page.waitForTimeout(600);
  assert.equal(await page.locator(".ct-time-readout").innerText(), stepBeforeToggle);
  await page.screenshot({ path: resolve(afterDir, "03_wind_difference_1920x1080.png") });

  await page.getByRole("tab", { name: "Avoided area" }).click();
  await page.waitForTimeout(600);
  const avoidStrip = await page.locator('[data-testid="ct-avoided-strip"]').innerText();
  assert.match(avoidStrip, /0\.65 km²/);
  await page.screenshot({ path: resolve(afterDir, "04_wind_avoided_area_1920x1080.png") });
  report.checks.comparison_modes = "passed (split/difference/avoided preserve step, strip verified)";

  // Back to Side-by-side -> Select an agent -> verify route highlight & telemetry card
  await page.getByRole("tab", { name: "Side-by-side" }).click();
  await page.waitForTimeout(450);
  await page.getByRole("tab", { name: /Agents/i }).click();
  await page.locator(".ct-agent-row").first().click();
  await page.locator('[data-testid="ct-selected-agent"]').waitFor({ timeout: 5000 });
  await page.waitForTimeout(300);
  assert.ok((await page.locator(".ct-agent-id-tag").count()) >= 1, "Selected agent ID pill must appear on map");
  await page.screenshot({ path: resolve(afterDir, "05_wind_selected_agent_1920x1080.png") });
  report.checks.agent_selection = "passed (telemetry card + map ID badge + highlighted path)";

  // Playback zero-JSON API verification
  const apiBefore = [];
  const onReq = (r) => {
    if (r.url().includes("/api/v1/contain/interactive/runs/") && !r.url().endsWith(".png")) apiBefore.push(r.url());
  };
  page.on("request", onReq);
  const scrub = page.locator("input.ct-scrubber");
  await scrub.fill("20");
  await scrub.dispatchEvent("input");
  await page.getByRole("button", { name: /^Play$/i }).click();
  await page.waitForTimeout(800);
  await page.getByRole("button", { name: /^Pause$/i }).click();
  page.off("request", onReq);
  assert.equal(apiBefore.length, 0, `Unexpected playback JSON calls: ${apiBefore.join(", ")}`);
  report.checks.playback_zero_json_api = "passed";

  // 1440×900 & 1366×768 captures
  await page.getByRole("tab", { name: /Overview/i }).click();
  await scrub.fill("72");
  await scrub.dispatchEvent("input");
  await page.waitForTimeout(300);
  for (const [w, h] of [[1440, 900], [1366, 768]]) {
    await page.setViewportSize({ width: w, height: h });
    await page.waitForTimeout(450);
    await checkOverflow(page, `wind_split_${w}x${h}`);
    await page.screenshot({ path: resolve(afterDir, `06_wind_split_${w}x${h}.png`) });
  }

  // Test No-intervention & Limited scenarios
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.locator('select[aria-label="Resource preset"]').selectOption("no_intervention");
  await page.waitForTimeout(300);
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  const noneSide = await page.locator(".ct-side-body").innerText();
  assert.match(noneSide, /0\.76/);
  assert.match(noneSide, /0\.0%/);
  report.scenarios.synth_no_intervention = "0.76 vs 0.76 km2 (0.0%)";

  await page.locator('select[aria-label="Synthetic scenario"]').selectOption("limited");
  await page.waitForTimeout(450);
  await page.locator('select[aria-label="Optimization strategy"]').selectOption("rolling");
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  const limSide = await page.locator(".ct-side-body").innerText();
  assert.match(limSide, /0\.21/);
  assert.match(limSide, /0\.08/);
  assert.match(limSide, /65\.0%/);
  report.scenarios.synth_limited = "0.21 vs 0.08 km2 (+0.13 km2, 65.0%)";

  // Check Effectiveness tab layout
  await page.getByRole("tab", { name: /Effect\./i }).click();
  await page.waitForTimeout(300);
  const effText = await page.locator(".ct-side-body").innerText();
  assert.match(effText, /VERIFIED OK/);
  assert.match(effText, /Gross avoided/);
  await page.screenshot({ path: resolve(afterDir, "07_effectiveness_tab_1440x900.png") });
  await ctx.close();

  // ===== 2. Kelly Fire T0 early (0.30 vs 0.17) AND +12h delayed (3.56 vs 3.52, viol=1) =====
  const ctx2 = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const p2 = await ctx2.newPage();
  attach(p2, report);

  const runKellyHandover = async (checkpointVal) => {
    await p2.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
    await p2.locator(".status .connected").waitFor({ timeout: 25000 });
    await p2.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
    await p2.getByRole("button", { name: /Run detection/i }).click();
    await p2.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
    await p2.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
    await p2.locator(".sr-fc-form").waitFor({ timeout: 45000 });
    await p2.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
    await p2.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });
    await p2.locator('[data-testid="sr-handover-checkpoint"]').selectOption(checkpointVal);
    await p2.getByRole("button", { name: /Open in CONTAIN/i }).click();
    await p2.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
    await p2.getByRole("button", { name: /Run simulation/i }).click();
    await p2.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
    await p2.waitForTimeout(700);
    return p2.locator(".ct-side-body").innerText();
  };

  const t0Text = await runKellyHandover("0");
  assert.match(t0Text, /0\.30/);
  assert.match(t0Text, /0\.17/);
  assert.match(t0Text, /56\.5%/);
  assert.match(t0Text, /Violations(?:\s*\(run\))?\s*0/);
  await p2.screenshot({ path: resolve(afterDir, "08_kelly_T0_split_1920x1080.png") });
  report.scenarios.kelly_T0 = "0.30 vs 0.17 km2 (+0.13 km2, 56.5%, viol=0)";

  const d12Text = await runKellyHandover("1");
  assert.match(d12Text, /3\.56/);
  assert.match(d12Text, /3\.52/);
  assert.match(d12Text, /3\.0%/);
  assert.match(d12Text, /Violations(?:\s*\(run\))?\s*1/);
  await p2.screenshot({ path: resolve(afterDir, "09_kelly_12h_delayed_viol1_1920x1080.png") });
  report.scenarios.kelly_12h_delayed = "3.56 vs 3.52 km2 (+0.04 km2, 3.0%, viol=1)";
  await ctx2.close();

  // ===== 3. Offline Kelly T0 rehearsal (Grid basemap) =====
  const offCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const op = await offCtx.newPage();
  const offBucket = { page_errors: [], console_errors: [], failed_api_requests: [] };
  await op.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("http://127.0.0.1") || u.startsWith("http://localhost") || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    report.offline_blocked += 1;
    return route.abort();
  });
  attach(op, offBucket);
  await op.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await op.locator(".status .connected").waitFor({ timeout: 25000 });
  await op.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await op.getByRole("button", { name: /Run detection/i }).click();
  await op.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await op.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await op.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await op.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await op.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });
  await op.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await op.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  await op.getByRole("button", { name: "Grid", exact: true }).click();
  await op.getByRole("button", { name: /Run simulation/i }).click();
  await op.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  assert.match(await op.locator(".ct-side-body").innerText(), /56\.5%/);
  await op.screenshot({ path: resolve(afterDir, "10_offline_kelly_T0_grid_1440x900.png") });
  await offCtx.close();

  assert.equal(report.page_errors.length, 0);
  assert.equal(report.console_errors.length, 0);
  assert.equal(report.failed_api_requests.length, 0);
  assert.equal(offBucket.page_errors.length, 0);
  assert.equal(offBucket.failed_api_requests.length, 0);

  writeFileSync(resolve(outDir, "phase_10_8_4_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log(`PHASE_10_8_4_CONTAIN_E2E_OK (offline_blocked=${report.offline_blocked})`);
} finally {
  await browser.close();
}
