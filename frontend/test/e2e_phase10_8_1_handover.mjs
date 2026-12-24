import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_1_contain_verification");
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
  cases: {},
  offline_blocked: 0,
};

function attach(page, bucket) {
  page.on("pageerror", (e) => bucket.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (!txt.includes("tile.") && !txt.includes("ArcGIS") && !txt.includes("openstreetmap") && !txt.includes("ERR_FAILED")) {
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

async function runKellyForecast(page) {
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 15000 });
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });
}

try {
  // ===== CASE 1: Playback at +12h, T0 observed explicitly selected =====
  const ctx1 = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const p1 = await ctx1.newPage();
  attach(p1, report);
  await runKellyForecast(p1);

  // Confirm playback is at +12h (frame 1) while checkpoint dropdown is 0 (T0)
  await p1.locator(".sr-wrap .rf-plot button").nth(1).click();
  await p1.waitForTimeout(300);
  const ckVal1 = await p1.locator('[data-testid="sr-handover-checkpoint"]').inputValue();
  assert.equal(ckVal1, "0", "Default handover checkpoint must be T0 (0)");
  await p1.screenshot({ path: resolve(shotsDir, "01_react_playback_12h_checkpoint_T0_1920x1080.png") });

  await p1.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await p1.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  const init1 = await p1.locator('[data-testid="ct-init-summary"]').innerText();
  assert.match(init1, /0\.07 km² \(7 cells\)/, `Expected 0.07 km2 (7 cells), got ${init1}`);
  const meta1 = await p1.locator(".ct-src-detail").innerText();
  assert.match(meta1, /2023-08-15 19:13 UTC/);

  await p1.getByRole("button", { name: /Run simulation/i }).click();
  await p1.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await p1.waitForTimeout(600);
  const side1 = await p1.locator(".ct-side-body").innerText();
  assert.match(side1, /0\.07/);
  assert.match(side1, /0\.30/);
  assert.match(side1, /0\.17/);
  assert.match(side1, /0\.13/);
  assert.match(side1, /56\.5%/);
  assert.match(side1, /18\s*\/\s*18/);
  assert.match(side1, /Violations(?:\s*\(run\))?\s*0/);
  await p1.screenshot({ path: resolve(shotsDir, "02_contain_T0_from_12h_playback_1920x1080.png") });
  report.cases.playback_12h_checkpoint_T0 = "passed (0.07 -> 0.30 vs 0.17, +0.13 km2, 56.5%, 18/18, viol=0)";

  // ===== CASE 2: Playback at +24h, T0 observed stays selected =====
  await runKellyForecast(p1);
  await p1.locator(".sr-wrap .rf-plot button").nth(2).click();
  await p1.waitForTimeout(300);
  assert.equal(await p1.locator('[data-testid="sr-handover-checkpoint"]').inputValue(), "0");
  await p1.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await p1.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  assert.match(await p1.locator('[data-testid="ct-init-summary"]').innerText(), /0\.07 km² \(7 cells\)/);
  report.cases.playback_24h_checkpoint_T0 = "passed (0.07 km2, 7 cells)";

  // ===== CASE 3: Playback at T0, +12h simulated explicitly selected =====
  await runKellyForecast(p1);
  await p1.locator(".sr-wrap .rf-plot button").nth(0).click();
  await p1.locator('[data-testid="sr-handover-checkpoint"]').selectOption("1");
  await p1.waitForTimeout(300);
  await p1.screenshot({ path: resolve(shotsDir, "03_react_playback_T0_checkpoint_12h_1920x1080.png") });
  await p1.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await p1.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  const init3 = await p1.locator('[data-testid="ct-init-summary"]').innerText();
  assert.match(init3, /2\.24 km² \(224 cells\)/, `Expected 2.24 km2 (224 cells), got ${init3}`);
  const meta3 = await p1.locator(".ct-src-detail").innerText();
  assert.match(meta3, /Simulated \+12h/, `Missing +12h simulated badge in: ${meta3}`);
  assert.match(meta3, /2023-08-16 07:13 UTC/, `Missing effective +12h start time in: ${meta3}`);

  await p1.getByRole("button", { name: /Run simulation/i }).click();
  await p1.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await p1.waitForTimeout(600);
  const side3 = await p1.locator(".ct-side-body").innerText();
  assert.match(side3, /2\.24/);
  assert.match(side3, /3\.56/);
  assert.match(side3, /3\.52/);
  assert.match(side3, /0\.04/);
  assert.match(side3, /3\.0%/);
  await p1.screenshot({ path: resolve(shotsDir, "04_contain_12h_from_T0_playback_1920x1080.png") });
  report.cases.playback_T0_checkpoint_12h = "passed (2.24 -> 3.56 vs 3.52, +0.04 km2, 3.0%, start=2023-08-16 07:13 UTC)";

  // ===== CASE 4: Refresh preserves exact handover + Clear handover switches cleanly =====
  await p1.reload({ waitUntil: "domcontentloaded" });
  await p1.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  assert.match(await p1.locator('[data-testid="ct-init-summary"]').innerText(), /2\.24 km² \(224 cells\)/);
  await p1.getByRole("button", { name: /Clear handover/i }).click();
  await p1.getByRole("tab", { name: "Synthetic scenario" }).click();
  await p1.locator('select[aria-label="Synthetic scenario"]').selectOption("wind");
  await p1.waitForTimeout(500);
  assert.doesNotMatch(await p1.locator(".ct-src-detail").innerText(), /Observed T0 proxy|Simulated \+12h/);
  report.cases.refresh_and_clear_handover = "passed";
  await ctx1.close();

  // ===== CASE 5: Offline strict external-block check (T0 handover!) =====
  const ctx2 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const p2 = await ctx2.newPage();
  const offBucket = { page_errors: [], console_errors: [], failed_api_requests: [] };
  await p2.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith("http://127.0.0.1") || u.startsWith("http://localhost") || u.startsWith("data:") || u.startsWith("blob:")) {
      return route.continue();
    }
    report.offline_blocked += 1;
    return route.abort();
  });
  attach(p2, offBucket);
  await runKellyForecast(p2);
  await p2.locator(".sr-wrap .rf-plot button").nth(1).click(); // playback +12h
  await p2.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await p2.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  assert.match(await p2.locator('[data-testid="ct-init-summary"]').innerText(), /0\.07 km² \(7 cells\)/);
  await p2.getByRole("button", { name: "Grid" }).click();
  await p2.getByRole("button", { name: /Run simulation/i }).click();
  await p2.locator(".ct-stage-badge.ok").waitFor({ timeout: 45000 });
  assert.match(await p2.locator(".ct-side-body").innerText(), /56\.5%/);
  await p2.screenshot({ path: resolve(shotsDir, "05_offline_contain_T0_grid_1440x900.png") });
  await ctx2.close();

  assert.equal(report.page_errors.length, 0);
  assert.equal(report.console_errors.length, 0);
  assert.equal(report.failed_api_requests.length, 0);
  assert.equal(offBucket.page_errors.length, 0);
  assert.equal(offBucket.failed_api_requests.length, 0);
  report.cases.offline_T0_from_12h_playback = "passed";

  writeFileSync(resolve(outDir, "handover_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log(`PHASE_10_8_1_HANDOVER_E2E_OK (offline_blocked=${report.offline_blocked})`);
} finally {
  await browser.close();
}
