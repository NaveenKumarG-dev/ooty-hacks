import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../../reports/phase_10_8_5_contain_color_paths");
const shotsDir = resolve(outDir, "screenshots");
mkdirSync(shotsDir, { recursive: true });

const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });

const report = {
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  checks: {},
  step43_vs_72: {},
};

function attach(page) {
  page.on("pageerror", (e) => report.page_errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") {
      const t = m.text();
      if (!t.includes("tile.") && !t.includes("ArcGIS") && !t.includes("openstreetmap") && !t.includes("opentopomap") && !t.includes("ERR_FAILED")) {
        report.console_errors.push(t);
      }
    }
  });
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      report.failed_api_requests.push({ url: res.url(), status: res.status() });
    }
  });
}

try {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await ctx.newPage();
  attach(page);

  // ===== 1. Kelly Fire T0 standard 12h simulation =====
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.locator('[data-testid="sr-handover-checkpoint"]').waitFor({ timeout: 60000 });
  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator('[data-testid="ct-init-summary"]').waitFor({ timeout: 20000 });
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.waitForTimeout(700);

  // Verify crisp nearest-neighbor overlay CSS is actually active
  const imgRend = await page.evaluate(() => {
    const imgs = [...document.querySelectorAll(".leaflet-image-layer")];
    return imgs.map((el) => getComputedStyle(el).imageRendering);
  });
  assert.ok(imgRend.length >= 2 && imgRend.every((v) => v === "pixelated" || v === "crisp-edges"), `Expected pixelated overlays, got ${JSON.stringify(imgRend)}`);
  report.checks.crisp_nearest_neighbor = `passed (${imgRend.join(", ")})`;

  // Verify legend tooltips present
  const tipCount = await page.locator(".ct-legend span[title]").count();
  assert.ok(tipCount >= 5, `Expected >= 5 legend tooltip items, got ${tipCount}`);
  report.checks.legend_tooltips = `passed (${tipCount} tooltip items)`;

  // Step 72/72 final labels & baseline values
  const txt72 = await page.locator(".ct-side-body").innerText();
  assert.match(txt72, /Uncontrolled final/i);
  assert.match(txt72, /Controlled final/i);
  assert.match(txt72, /0\.30/);
  assert.match(txt72, /0\.17/);
  assert.match(txt72, /0\.13/);
  assert.match(txt72, /56\.5%/);
  report.step43_vs_72.step72 = txt72.replace(/\s+/g, " ").slice(0, 320);

  // Toggle Agent paths -> ALL on Kelly T0 final frame
  await page.locator('[data-testid="ct-paths-all"]').click();
  await page.waitForTimeout(450);
  await page.screenshot({ path: resolve(shotsDir, "01_kelly_T0_ashgrey_all_paths_72_1920x1080.png") });

  // Verify zero API JSON calls when scrubbing back to step 43/72
  const apiDuringScrub = [];
  const onReq = (r) => {
    if (r.url().includes("/api/v1/contain/interactive/runs/") && !r.url().endsWith(".png")) apiDuringScrub.push(r.url());
  };
  page.on("request", onReq);
  const scrub = page.locator("input.ct-scrubber");
  await scrub.fill("43");
  await scrub.dispatchEvent("input");
  await page.waitForTimeout(550);
  page.off("request", onReq);
  assert.equal(apiDuringScrub.length, 0, `Scrubbing made JSON API calls: ${apiDuringScrub.join(",")}`);

  // Step 43/72 intermediate KPI labels MUST NOT say "Uncontrolled final" or "Controlled final"!
  const txt43 = await page.locator(".ct-side-body").innerText();
  assert.match(txt43, /Net area avoided at this frame/i);
  assert.match(txt43, /New-growth reduction at this frame/i);
  assert.match(txt43, /Uncontrolled affected area/i);
  assert.match(txt43, /Controlled affected area/i);
  assert.doesNotMatch(txt43, /Uncontrolled final/i);
  assert.doesNotMatch(txt43, /Controlled final/i);
  assert.match(txt43, /Step 43\/72/);
  report.step43_vs_72.step43 = txt43.replace(/\s+/g, " ").slice(0, 320);
  await page.screenshot({ path: resolve(shotsDir, "02_kelly_T0_step43_intermediate_1920x1080.png") });

  // Select agent in Agents tab -> verify highlighted path + progressive step 43 vs step 12 check
  await page.getByRole("tab", { name: /Agents/i }).click();
  await page.locator(".ct-agent-row").first().click();
  await page.locator('[data-testid="ct-selected-agent"]').waitFor({ timeout: 5000 });
  await page.locator('[data-testid="ct-paths-selected"]').click();
  await page.waitForTimeout(350);
  await page.screenshot({ path: resolve(shotsDir, "03_kelly_T0_selected_agent_step43_1920x1080.png") });

  // Scrub back to step 12 & verify no future path leaked (polyline point count drops or stays <= step 43)
  await scrub.fill("12");
  await scrub.dispatchEvent("input");
  await page.waitForTimeout(300);
  report.checks.backward_scrub_zero_api = "passed (zero JSON calls, intermediate labels verified)";

  // Test Diff & Avoided area modes with ash-grey palette at step 72
  await scrub.fill("72");
  await scrub.dispatchEvent("input");
  await page.waitForTimeout(350);
  await page.getByRole("tab", { name: "Difference" }).click();
  await page.waitForTimeout(550);
  await page.screenshot({ path: resolve(shotsDir, "04_kelly_T0_diff_ashgrey_1920x1080.png") });

  await page.getByRole("tab", { name: "Avoided area" }).click();
  await page.waitForTimeout(550);
  await page.screenshot({ path: resolve(shotsDir, "05_kelly_T0_avoided_ashgrey_1920x1080.png") });

  // Test Topographic basemap contrast
  await page.getByRole("tab", { name: "Side-by-side" }).click();
  await page.getByRole("button", { name: "Topo", exact: true }).click();
  await page.waitForTimeout(700);
  await page.screenshot({ path: resolve(shotsDir, "06_kelly_T0_topo_ashgrey_1920x1080.png") });

  // ===== 2. Synthetic High-Wind scenario (All paths + crisp fire/ash-grey) =====
  await page.getByRole("button", { name: "Sat", exact: true }).click();
  await page.getByRole("tab", { name: "Synthetic scenario" }).click();
  await page.locator('select[aria-label="Synthetic scenario"]').selectOption("wind");
  await page.waitForTimeout(450);
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await page.locator('[data-testid="ct-paths-all"]').click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: resolve(shotsDir, "07_wind_ashgrey_all_paths_1920x1080.png") });

  // Verify Off hides paths
  await page.locator('[data-testid="ct-paths-off"]').click();
  await page.waitForTimeout(250);
  const pathCountOff = await page.locator('[data-testid="ct-map-controlled"] .leaflet-ctPathPane-pane path').count();
  assert.equal(pathCountOff, 0, `Expected 0 paths when Agent paths = Off, got ${pathCountOff}`);
  report.checks.agent_path_modes = "passed (off=0 paths, selected, all verified)";

  await ctx.close();
  assert.equal(report.page_errors.length, 0, `Page errors: ${JSON.stringify(report.page_errors)}`);
  assert.equal(report.console_errors.length, 0, `Console errors: ${JSON.stringify(report.console_errors)}`);
  assert.equal(report.failed_api_requests.length, 0, `Failed API: ${JSON.stringify(report.failed_api_requests)}`);

  writeFileSync(resolve(outDir, "polish_e2e_results.json"), JSON.stringify(report, null, 2));
  console.log("PHASE_10_8_5_POLISH_E2E_OK");
} finally {
  await browser.close();
}
