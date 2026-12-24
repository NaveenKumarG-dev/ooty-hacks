import { chromium } from "playwright-core";
import { copyFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const rootOut = process.env.AUDIT_OUT_DIR
  ? resolve(process.env.AUDIT_OUT_DIR)
  : resolve(here, "../../reports/phase_10_6_1_visual_audit");
const manifestName = process.env.MANIFEST_NAME || "screenshot_manifest.json";
const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";

const DIRS = [
  "01_overview/before",
  "01_overview/after",
  "02_prevent/before",
  "02_prevent/processing",
  "02_prevent/after",
  "03_react_historical/before",
  "03_react_historical/after",
  "03_react_historical/details",
  "04_react_satellite/before",
  "04_react_satellite/after",
  "04_react_satellite/details",
  "05_contain/before",
  "05_contain/after",
  "05_contain/details",
  "06_simulation/before",
  "06_simulation/after",
  "07_blackout/before",
  "07_blackout/after",
  "07_blackout/details",
  "08_global_components",
  "09_error_and_empty_states",
  "11_review_selection",
];
for (const d of DIRS) mkdirSync(resolve(rootOut, d), { recursive: true });

const manifest = {
  generated_at_utc: new Date().toISOString(),
  base_url: base,
  scope: "desktop_and_laptop_only (1920x1080 primary, 1440x900, 1366x768)",
  page_errors: [],
  console_errors: [],
  failed_api_requests: [],
  workflows: {},
  unavailable_states: [],
  screenshots: [],
};

const reviewCopies = [];
let curPageErrors = [];
let curConsoleErrors = [];
let curApiErrors = [];

function resetErrors() {
  curPageErrors = [];
  curConsoleErrors = [];
  curApiErrors = [];
}

async function measureLayout(page) {
  return page.evaluate(() => ({
    viewport_w: window.innerWidth,
    viewport_h: window.innerHeight,
    scroll_w: document.documentElement.scrollWidth,
    scroll_h: document.documentElement.scrollHeight,
    horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
    overflow_px: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
  }));
}

async function waitStable(page, ms = 600) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.waitForTimeout(ms);
}

async function capture(page, relPath, meta, opts = {}) {
  const fullPath = resolve(rootOut, relPath);
  await waitStable(page, opts.waitMs ?? 450);
  const layout = await measureLayout(page);
  await page.screenshot({ path: fullPath, fullPage: Boolean(opts.fullPage) });
  const entry = {
    filename: relPath,
    route: meta.route,
    module: meta.module,
    scenario: meta.scenario || "default",
    workflow_state: meta.state,
    viewport: `${layout.viewport_w}x${layout.viewport_h}`,
    capture_type: opts.fullPage ? "full_page" : "viewport",
    execution_status: meta.status || "ok",
    description: meta.description,
    layout,
    observed_defects: meta.defects || [],
    console_errors: [...curConsoleErrors],
    page_errors: [...curPageErrors],
    api_errors: [...curApiErrors],
  };
  manifest.screenshots.push(entry);
  if (meta.reviewName) {
    reviewCopies.push({ src: fullPath, dst: resolve(rootOut, "11_review_selection", meta.reviewName), from: relPath });
  }
  console.log(`  [SHOT] ${relPath} (${entry.viewport}${opts.fullPage ? " FULL" : ""}${layout.horizontal_overflow ? " OVERFLOW!" : ""})`);
  return entry;
}

const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });

try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on("pageerror", (e) => {
    const s = String(e);
    manifest.page_errors.push(s);
    curPageErrors.push(s);
  });
  page.on("console", (m) => {
    if (m.type() === "error") {
      const txt = m.text();
      if (!txt.includes("tile.") && !txt.includes("ArcGIS") && !txt.includes("openstreetmap") && !txt.includes("opentopomap")) {
        manifest.console_errors.push(txt);
        curConsoleErrors.push(txt);
      }
    }
  });
  page.on("response", (res) => {
    if (res.url().includes("/api/") && res.status() >= 400) {
      const item = { url: res.url(), status: res.status() };
      manifest.failed_api_requests.push(item);
      curApiErrors.push(item);
    }
  });

  // =========================================================================
  // 1. OVERVIEW DASHBOARD
  // =========================================================================
  console.log("==> 01 Overview");
  resetErrors();
  await page.goto(base + "/#overview", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 25000 });
  await page.locator(".land").waitFor({ timeout: 20000 });
  await capture(page, "01_overview/before/overview_01_default_1920x1080.png", {
    route: "#overview", module: "overview", scenario: "model_ar35846_2019", state: "initial_default",
    description: "Operations overview default dashboard at 1920x1080 with sidebar, KPI cards, map, forecast chart, and weather.",
    reviewName: "01_overview_default_1920x1080.png",
  }, { waitMs: 900 });
  await capture(page, "01_overview/after/overview_02_fullpage_1920x1080.png", {
    route: "#overview", module: "overview", scenario: "model_ar35846_2019", state: "full_page",
    description: "Overview full-page view including lower quick-links and footer.",
  }, { fullPage: true, waitMs: 300 });
  // Switch horizon tab to +24h
  if ((await page.locator(".tabs button").count()) >= 3) {
    await page.locator(".tabs button").nth(2).click();
    await capture(page, "01_overview/after/overview_03_horizon_24h_1920x1080.png", {
      route: "#overview", module: "overview", scenario: "model_ar35846_2019", state: "after_horizon_select",
      description: "Overview after selecting +24h forecast horizon tab.",
    }, { waitMs: 400 });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await capture(page, "01_overview/after/overview_04_1440x900.png", {
    route: "#overview", module: "overview", scenario: "model_ar35846_2019", state: "laptop_1440x900",
    description: "Overview layout check at 1440x900.",
  });
  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "01_overview/after/overview_05_1366x768.png", {
    route: "#overview", module: "overview", scenario: "model_ar35846_2019", state: "laptop_1366x768",
    description: "Overview layout check at 1366x768.",
    reviewName: "02_overview_1366x768.png",
  });
  manifest.workflows.overview = "completed";

  // =========================================================================
  // 2. PREVENT — RISK ANALYSIS
  // =========================================================================
  console.log("==> 02 PREVENT");
  await page.setViewportSize({ width: 1920, height: 1080 });
  resetErrors();
  await page.goto(base + "/#risk", { waitUntil: "domcontentloaded" });
  await page.locator(".pg-leaflet-v3").waitFor({ timeout: 25000 });
  await page.waitForTimeout(1500);
  await capture(page, "02_prevent/before/prevent_01_before_analysis_1920x1080.png", {
    route: "#risk", module: "prevent", scenario: "Mudumalai (default BBOX)", state: "before_execution",
    description: "PREVENT Risk Analysis initial state with default Mudumalai BBOX before running analysis.",
    reviewName: "03_prevent_before_1920x1080.png",
  });

  // Trigger real analysis and try capturing processing state
  const runRiskBtn = page.locator("main .heading .primary").first();
  await runRiskBtn.click();
  await page.waitForTimeout(250);
  const busyTxt = await runRiskBtn.innerText().catch(() => "");
  if (/analyz/i.test(busyTxt)) {
    await capture(page, "02_prevent/processing/prevent_02_processing_1920x1080.png", {
      route: "#risk", module: "prevent", scenario: "Mudumalai", state: "processing",
      description: "PREVENT processing state while analyzing live weather and terrain.",
    }, { waitMs: 100 });
  } else {
    manifest.unavailable_states.push("prevent_processing_state: analysis finished faster than capture window or button already reset.");
  }

  await page.locator(".pg-raster-overlay").waitFor({ timeout: 60000 });
  await page.waitForTimeout(1400);
  await capture(page, "02_prevent/after/prevent_03_after_analysis_1920x1080.png", {
    route: "#risk", module: "prevent", scenario: "Mudumalai", state: "after_execution",
    description: "PREVENT completed FWI danger risk analysis at 1920x1080 with raster overlay, legend, and summary.",
    reviewName: "04_prevent_after_1920x1080.png",
  });
  await capture(page, "02_prevent/after/prevent_04_fullpage_1920x1080.png", {
    route: "#risk", module: "prevent", scenario: "Mudumalai", state: "full_page",
    description: "PREVENT full-page view covering methodology and lower content.",
    reviewName: "05_prevent_fullpage_1920x1080.png",
  }, { fullPage: true });

  // Switch layers & tabs
  const layerSelect = page.getByLabel("Analysis layer");
  if (await layerSelect.count()) {
    await layerSelect.selectOption("isi");
    await capture(page, "02_prevent/after/prevent_05_layer_isi_1920x1080.png", {
      route: "#risk", module: "prevent", scenario: "Mudumalai", state: "layer_isi",
      description: "PREVENT Initial Spread Index (ISI) layer visualization.",
    }, { waitMs: 400 });
    await layerSelect.selectOption("landscape");
    await capture(page, "02_prevent/after/prevent_06_layer_landscape_1920x1080.png", {
      route: "#risk", module: "prevent", scenario: "Mudumalai", state: "layer_landscape",
      description: "PREVENT landscape/terrain overlay visualization.",
    }, { waitMs: 400 });
    await layerSelect.selectOption("fwi_danger");
  }
  for (const tName of ["Indices", "Weather", "Region"]) {
    const tBtn = page.getByRole("tab", { name: tName });
    if (await tBtn.count()) {
      await tBtn.click();
      await capture(page, `02_prevent/after/prevent_07_tab_${tName.toLowerCase()}_1920x1080.png`, {
        route: "#risk", module: "prevent", scenario: "Mudumalai", state: `tab_${tName.toLowerCase()}`,
        description: `PREVENT ${tName} result tab.`,
      }, { waitMs: 300 });
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await capture(page, "02_prevent/after/prevent_08_1440x900.png", {
    route: "#risk", module: "prevent", scenario: "Mudumalai", state: "laptop_1440x900",
    description: "PREVENT completed workspace at 1440x900.",
  });
  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "02_prevent/after/prevent_09_1366x768.png", {
    route: "#risk", module: "prevent", scenario: "Mudumalai", state: "laptop_1366x768",
    description: "PREVENT completed workspace at 1366x768.",
    reviewName: "06_prevent_1366x768.png",
  });
  manifest.workflows.prevent = "completed";

  // =========================================================================
  // 3. REACT — HISTORICAL INCIDENT FORECASTING
  // =========================================================================
  console.log("==> 03 REACT Historical");
  await page.setViewportSize({ width: 1920, height: 1080 });
  resetErrors();
  await page.goto(base + "/#forecast", { waitUntil: "domcontentloaded" });
  await page.locator(".rf-map-shell .leaflet-container").waitFor({ timeout: 25000 });
  await page.locator(".rf-map-shell .fl-wind-arrowhead").first().waitFor({ timeout: 25000 });
  await page.waitForTimeout(1200);
  await capture(page, "03_react_historical/before/react_hist_01_before_forecast_1920x1080.png", {
    route: "#forecast", module: "react_historical", scenario: "BEEHIVE (default)", state: "before_execution",
    description: "Historical REACT initial workspace with directional wind arrows before running forecast.",
    reviewName: "07_react_hist_before_1920x1080.png",
  });

  // Select Kelly Fire chip if available
  const kellyChip = page.locator(".rf-inc-chip", { hasText: /KELLY/i }).first();
  if (await kellyChip.count()) {
    await kellyChip.click();
    await page.waitForTimeout(1500);
  } else {
    const selInc = page.locator("select").first();
    if (await selInc.count()) {
      const opts = await selInc.locator("option").allTextContents();
      const idx = opts.findIndex((t) => /KELLY/i.test(t));
      if (idx >= 0) await selInc.selectOption({ index: idx });
      await page.waitForTimeout(1500);
    }
  }
  await capture(page, "03_react_historical/before/react_hist_02_kelly_selected_1920x1080.png", {
    route: "#forecast", module: "react_historical", scenario: "KELLY", state: "configured_before_run",
    description: "Historical REACT configured on Kelly Fire before forecast execution.",
  }, { waitMs: 800 });

  // Open Layers popover
  const ovBtn = page.getByRole("button", { name: /Overlays|Layers/i }).first();
  if (await ovBtn.count()) {
    await ovBtn.click();
    await capture(page, "03_react_historical/details/react_hist_03_layers_popover_1920x1080.png", {
      route: "#forecast", module: "react_historical", scenario: "KELLY", state: "layers_popover_open",
      description: "Historical REACT layer visibility popover open over map.",
    }, { waitMs: 250 });
    await ovBtn.click();
  }

  // Run forecast
  await page.locator("header, main").getByRole("button", { name: "Run forecast" }).click();
  await page.locator(".rf-chart").waitFor({ timeout: 60000 });
  await page.waitForTimeout(1000);
  await capture(page, "03_react_historical/after/react_hist_04_after_forecast_1920x1080.png", {
    route: "#forecast", module: "react_historical", scenario: "KELLY", state: "after_execution",
    description: "Historical REACT completed forecast summary and trajectory chart at 1920x1080.",
    reviewName: "08_react_hist_after_1920x1080.png",
  });

  // Final +48h frame
  const plotBtns = page.locator(".rf-plot button");
  if ((await plotBtns.count()) >= 2) {
    await plotBtns.last().click();
    await capture(page, "03_react_historical/after/react_hist_05_frame_48h_1920x1080.png", {
      route: "#forecast", module: "react_historical", scenario: "KELLY", state: "final_48h_frame",
      description: "Historical REACT final +48h predicted spread frame with CONTAIN handover card.",
      reviewName: "09_react_hist_48h_1920x1080.png",
    }, { waitMs: 600 });
    await capture(page, "03_react_historical/after/react_hist_06_fullpage_1920x1080.png", {
      route: "#forecast", module: "react_historical", scenario: "KELLY", state: "full_page",
      description: "Historical REACT full-page view including methodology below the fold.",
    }, { fullPage: true });
  }

  // Result tabs: Env, Model, Eval
  for (const tName of ["Env", "Model", "Eval"]) {
    const tBtn = page.locator(".pg-side-tabs button", { hasText: tName }).first();
    if (await tBtn.count()) {
      await tBtn.click();
      await capture(page, `03_react_historical/details/react_hist_07_tab_${tName.toLowerCase()}_1920x1080.png`, {
        route: "#forecast", module: "react_historical", scenario: "KELLY", state: `tab_${tName.toLowerCase()}`,
        description: `Historical REACT ${tName} tab.`,
        reviewName: tName === "Eval" ? "10_react_hist_eval_tab_1920x1080.png" : undefined,
      }, { waitMs: 450 });
    }
  }
  // Basemap Topo & Grid
  for (const bm of ["Topo", "Grid"]) {
    const bmBtn = page.locator(".rf-basemaps button", { hasText: bm }).first();
    if (await bmBtn.count()) {
      await bmBtn.click();
      await capture(page, `03_react_historical/details/react_hist_08_basemap_${bm.toLowerCase()}_1920x1080.png`, {
        route: "#forecast", module: "react_historical", scenario: "KELLY", state: `basemap_${bm.toLowerCase()}`,
        description: `Historical REACT map rendered with ${bm} basemap.`,
      }, { waitMs: 700 });
    }
  }
  await page.locator(".rf-basemaps button", { hasText: "Sat" }).first().click().catch(() => {});
  await page.setViewportSize({ width: 1440, height: 900 });
  await capture(page, "03_react_historical/after/react_hist_09_1440x900.png", {
    route: "#forecast", module: "react_historical", scenario: "KELLY", state: "laptop_1440x900",
    description: "Historical REACT at 1440x900.",
  });
  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "03_react_historical/after/react_hist_10_1366x768.png", {
    route: "#forecast", module: "react_historical", scenario: "KELLY", state: "laptop_1366x768",
    description: "Historical REACT at 1366x768.",
    reviewName: "11_react_hist_1366x768.png",
  });
  manifest.workflows.react_historical = "completed";

  // =========================================================================
  // 4. REACT — SATELLITE WILDFIRE DETECTION (Kelly Fire Day 0)
  // =========================================================================
  console.log("==> 04 REACT Satellite");
  await page.setViewportSize({ width: 1920, height: 1080 });
  resetErrors();
  await page.getByRole("tab", { name: /Satellite wildfire detection/i }).click();
  await page.locator(".sr-map-shell .leaflet-container").waitFor({ timeout: 20000 });
  await page.waitForTimeout(1000);
  await capture(page, "04_react_satellite/before/react_sat_01_before_detection_1920x1080.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "Kelly Fire 2023-08-15", state: "before_detection",
    description: "Satellite REACT default Kelly Fire Day 0 workspace before running detection.",
    reviewName: "12_react_sat_before_1920x1080.png",
  });

  // Run live SegFormer detection
  await page.getByRole("button", { name: /Run detection/i }).click();
  await page.locator(".sr-status-card.fire_detected").waitFor({ timeout: 60000 });
  await page.locator('[data-testid="sc-panel-original"] img.sc-img').waitFor({ timeout: 20000 });
  await page.locator(".sr-map-shell .fl-wind-arrowhead").first().waitFor({ timeout: 25000 });
  await page.waitForTimeout(900);
  await capture(page, "04_react_satellite/after/react_sat_02_after_detection_1920x1080.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "after_detection",
    description: "Kelly Fire active-fire detection complete with directional wind arrows and fire region table.",
    reviewName: "13_react_sat_after_detect_1920x1080.png",
  });
  await capture(page, "04_react_satellite/after/react_sat_03_rgb_comparison_fullpage_1920x1080.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "full_page_with_rgb",
    description: "Full-page Satellite REACT showing top map workspace plus authentic Sentinel-2 RGB and segmentation comparison below.",
    reviewName: "14_react_sat_rgb_fullpage_1920x1080.png",
  }, { fullPage: true });

  // Scroll to RGB comparison section directly
  await page.locator("section.sc-section").scrollIntoViewIfNeeded();
  await capture(page, "04_react_satellite/details/react_sat_04_rgb_comparison_focus_1920x1080.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "rgb_comparison_section",
    description: "Close-up of original Sentinel-2 RGB (left) vs active-fire segmentation overlay (right).",
    reviewName: "15_react_sat_rgb_close_1920x1080.png",
  }, { waitMs: 400 });

  // Fullscreen RGB modal
  const expRgbBtn = page.locator("section.sc-section").getByRole("button", { name: /Expand/i }).first();
  if (await expRgbBtn.count()) {
    await expRgbBtn.click();
    await page.locator(".sc-modal").waitFor({ timeout: 5000 }).catch(() => {});
    await capture(page, "04_react_satellite/details/react_sat_05_rgb_fullscreen_1920x1080.png", {
      route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "rgb_fullscreen_modal",
      description: "Expanded fullscreen Sentinel-2 RGB & active-fire comparison modal.",
    }, { waitMs: 350 });
    await page.keyboard.press("Escape");
    await page.waitForTimeout(250);
  }

  // Env/Compat + run +48h hybrid forecast
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.locator(".pg-side-tabs button", { hasText: "Env/Compat" }).click();
  await page.locator(".sr-fc-form").waitFor({ timeout: 45000 });
  await capture(page, "04_react_satellite/details/react_sat_06_env_compat_1920x1080.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "env_compat_tab",
    description: "Satellite REACT Environment & Compatibility inspection tab.",
    reviewName: "16_react_sat_env_compat_1920x1080.png",
  }, { waitMs: 400 });

  await page.locator(".sr-fc-form select").nth(1).selectOption("48");
  await page.locator(".sr-fc-form").getByRole("button", { name: /Run spread forecast/i }).click();
  await page.getByRole("button", { name: /Open in CONTAIN/i }).waitFor({ timeout: 60000 });
  await page.locator(".sr-wrap .rf-plot button").last().click();
  await capture(page, "04_react_satellite/after/react_sat_07_after_forecast_48h_1920x1080.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "after_forecast_48h",
    description: "Satellite REACT completed +48h hybrid spread forecast with CONTAIN handover button.",
    reviewName: "17_react_sat_forecast_48h_1920x1080.png",
  }, { waitMs: 700 });

  await page.setViewportSize({ width: 1440, height: 900 });
  await capture(page, "04_react_satellite/after/react_sat_08_1440x900.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "laptop_1440x900",
    description: "Satellite REACT +48h forecast at 1440x900.",
  });
  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "04_react_satellite/after/react_sat_09_1366x768.png", {
    route: "#forecast (satellite)", module: "react_satellite", scenario: "S2B_10TDM_20230815_0_L2A", state: "laptop_1366x768",
    description: "Satellite REACT +48h forecast at 1366x768.",
    reviewName: "18_react_sat_1366x768.png",
  });

  // Return to 1920x1080 and select T0 for authentic CONTAIN handover
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.locator(".sr-wrap .rf-plot button").first().click();
  await page.waitForTimeout(300);
  manifest.workflows.react_satellite = "completed";

  // =========================================================================
  // 5. CONTAIN — AUTONOMOUS WILDFIRE CONTAINMENT
  // =========================================================================
  console.log("==> 05 CONTAIN");
  resetErrors();
  await page.getByRole("button", { name: /Open in CONTAIN/i }).click();
  await page.locator(".ct-workspace").waitFor({ timeout: 25000 });
  await page.locator(".ct-sem-pill", { hasText: /Satellite handover/i }).waitFor({ timeout: 25000 });
  await page.locator('[data-testid="ct-map-controlled"] .fl-wind-arrowhead').first().waitFor({ timeout: 20000 });
  await waitStable(page, 900);
  await capture(page, "05_contain/before/contain_01_handover_before_run_1920x1080.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-* handover", state: "before_execution",
    description: "CONTAIN populated from genuine Kelly Fire T0 satellite handover before running simulation.",
    reviewName: "19_contain_before_1920x1080.png",
  });

  // Expand Depot reserves & Advanced planner settings to show full controls
  await page.locator(".ct-accordion", { hasText: "Depot reserves" }).click();
  await page.locator(".ct-accordion", { hasText: "Advanced planner settings" }).click();
  await capture(page, "05_contain/details/contain_02_expanded_resources_1920x1080.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-*", state: "expanded_resource_settings",
    description: "CONTAIN resource panel with depot reserves and advanced planner settings expanded.",
  }, { waitMs: 300 });

  // Run standard Rolling-Horizon MILP simulation
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 60000 });
  await waitStable(page, 900);
  await capture(page, "05_contain/after/contain_03_after_overview_1920x1080.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-* (standard rolling)", state: "after_execution_overview",
    description: "CONTAIN matched uncontrolled vs controlled simulation at +12h with synchronized charts and agent paths.",
    reviewName: "20_contain_after_overview_1920x1080.png",
  });

  // Mid-timeline frame (+6h = step 36)
  const scrub = page.locator("input.ct-scrubber");
  await scrub.fill("36");
  await scrub.dispatchEvent("input");
  await capture(page, "05_contain/after/contain_04_mid_timeline_6h_1920x1080.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-*", state: "mid_timeline_6h",
    description: "CONTAIN synchronized dual maps and charts scrubbed to mid-run (+6h).",
  }, { waitMs: 600 });
  await scrub.fill("72");
  await scrub.dispatchEvent("input");
  await waitStable(page, 400);

  // Diff overlay & Avoided area modes
  await page.getByRole("tab", { name: "Diff overlay" }).click();
  await capture(page, "05_contain/after/contain_05_diff_overlay_1920x1080.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-*", state: "diff_overlay",
    description: "CONTAIN single-map difference overlay highlighting avoided cells.",
    reviewName: "21_contain_diff_1920x1080.png",
  }, { waitMs: 600 });
  await page.getByRole("tab", { name: "Side-by-side" }).click();
  await waitStable(page, 400);

  // All result tabs
  for (const [label, slug, rName] of [
    ["Agents", "agents", "22_contain_agents_1920x1080.png"],
    ["Assign", "assignments", undefined],
    ["Effect.", "effectiveness", "23_contain_effect_1920x1080.png"],
    ["Feasib.", "feasibility", undefined],
  ]) {
    await page.getByRole("tab", { name: label }).click();
    if (slug === "agents") await page.locator(".ct-agent-row").first().click().catch(() => {});
    await capture(page, `05_contain/details/contain_06_tab_${slug}_1920x1080.png`, {
      route: "#contain", module: "contain", scenario: "Kelly Fire sho-*", state: `tab_${slug}`,
      description: `CONTAIN ${label} analytical tab.`,
      reviewName: rName,
    }, { waitMs: 350 });
  }

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("tab", { name: "Overview" }).click();
  await capture(page, "05_contain/after/contain_07_1440x900.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-*", state: "laptop_1440x900",
    description: "CONTAIN workspace at 1440x900.",
  });
  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "05_contain/after/contain_08_1366x768.png", {
    route: "#contain", module: "contain", scenario: "Kelly Fire sho-*", state: "laptop_1366x768",
    description: "CONTAIN workspace at 1366x768.",
    reviewName: "24_contain_1366x768.png",
  });

  // Synthetic infeasible warning + offline Grid basemap
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.locator('select[aria-label="Load synthetic fixture"]').selectOption("wind");
  await page.locator(".ct-sc-pill", { hasText: /wind/i }).waitFor({ timeout: 15000 });
  await page.locator(".rf-basemaps button", { hasText: /^Grid$/i }).click();
  await page.getByRole("button", { name: /Run simulation/i }).click();
  await page.locator(".ct-stage-badge.ok").waitFor({ timeout: 40000 });
  await capture(page, "05_contain/after/contain_09_synthetic_wind_grid_1920x1080.png", {
    route: "#contain", module: "contain", scenario: "synthetic_wind", state: "after_execution_grid",
    description: "CONTAIN synthetic wind control with offline Grid basemap (+0.65 km2 avoided).",
  }, { waitMs: 700 });
  manifest.workflows.contain = "completed";

  // =========================================================================
  // 6. SIMULATION WORKSPACE
  // =========================================================================
  console.log("==> 06 Simulation");
  resetErrors();
  await page.goto(base + "/#simulation", { waitUntil: "domcontentloaded" });
  await page.locator(".land").waitFor({ timeout: 25000 });
  await waitStable(page, 800);
  await capture(page, "06_simulation/before/simulation_01_initial_1920x1080.png", {
    route: "#simulation", module: "simulation", scenario: "model_ar35846_2019", state: "initial_before_step",
    description: "Simulation workspace initial state before stepping.",
    reviewName: "25_simulation_before_1920x1080.png",
  });
  const nextStepBtn = page.getByLabel("Next step");
  if (await nextStepBtn.count()) {
    for (let i = 0; i < 6; i++) {
      await nextStepBtn.click();
      await page.waitForTimeout(220);
    }
    await capture(page, "06_simulation/after/simulation_02_stepped_1920x1080.png", {
      route: "#simulation", module: "simulation", scenario: "model_ar35846_2019", state: "after_6_steps",
      description: "Simulation workspace after advancing 6 ten-minute steps (+1h).",
      reviewName: "26_simulation_after_1920x1080.png",
    }, { waitMs: 500 });
  }
  await capture(page, "06_simulation/after/simulation_03_fullpage_1920x1080.png", {
    route: "#simulation", module: "simulation", scenario: "model_ar35846_2019", state: "full_page",
    description: "Simulation full-page layout at 1920x1080.",
  }, { fullPage: true });
  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "06_simulation/after/simulation_04_1366x768.png", {
    route: "#simulation", module: "simulation", scenario: "model_ar35846_2019", state: "laptop_1366x768",
    description: "Simulation workspace at 1366x768.",
  });
  manifest.workflows.simulation = "completed";

  // =========================================================================
  // 7. BLACKOUT WORKSPACE
  // =========================================================================
  console.log("==> 07 BLACKOUT");
  await page.setViewportSize({ width: 1920, height: 1080 });
  resetErrors();
  await page.goto(base + "/#blackout", { waitUntil: "domcontentloaded" });
  await page.locator(".bo-land svg").waitFor({ timeout: 30000 });
  await waitStable(page, 800);
  await capture(page, "07_blackout/before/blackout_01_cal01_initial_1920x1080.png", {
    route: "#blackout", module: "blackout", scenario: "CAL01 ck42", state: "before_plan",
    description: "BLACKOUT CAL01 ck42 workspace with wind arrows, KPIs, evaluation card, and sensor panel.",
    reviewName: "27_blackout_cal01_1920x1080.png",
  });
  await capture(page, "07_blackout/after/blackout_02_cal01_fullpage_1920x1080.png", {
    route: "#blackout", module: "blackout", scenario: "CAL01 ck42", state: "full_page",
    description: "BLACKOUT CAL01 full-page view including sensor reliability, U1-U6 fleet, and release profile tables.",
    reviewName: "28_blackout_fullpage_1920x1080.png",
  }, { fullPage: true });

  // Tactical plan
  await page.getByRole("button", { name: /Run simulated plan/i }).click();
  await page.locator(".bo-target").first().waitFor({ timeout: 30000 });
  await capture(page, "07_blackout/after/blackout_03_tactical_plan_1920x1080.png", {
    route: "#blackout", module: "blackout", scenario: "CAL01 ck42 (tactical)", state: "after_tactical_plan",
    description: "BLACKOUT Tactical 60-min plan with origin-to-target routes for U1-U6.",
    reviewName: "29_blackout_tactical_1920x1080.png",
  }, { waitMs: 500 });

  // Key layers
  for (const [label, slug, rName] of [
    ["New +30m", "new30", undefined],
    ["New +60m", "new60", undefined],
    ["Unobserved", "unobserved", "30_blackout_unobserved_1920x1080.png"],
    ["Entropy", "entropy", undefined],
    ["Conflicts", "conflicts", undefined],
  ]) {
    await page.locator(".bo-layer-tabs button", { hasText: label }).click();
    await capture(page, `07_blackout/details/blackout_04_layer_${slug}_1920x1080.png`, {
      route: "#blackout", module: "blackout", scenario: "CAL01 ck42", state: `layer_${slug}`,
      description: `BLACKOUT ${label} overlay visualization.`,
      reviewName: rName,
    }, { waitMs: 350 });
  }
  await page.locator(".bo-layer-tabs button", { hasText: "Affected" }).click();

  // BLIND01
  await page.locator(".bo-toolbar button", { hasText: /BLIND01/i }).click();
  await page.locator(".bo-eval-card", { hasText: /Evaluation unavailable/i }).waitFor({ timeout: 25000 });
  await page.locator(".bo-land svg").waitFor({ timeout: 25000 });
  await capture(page, "07_blackout/after/blackout_05_blind01_ck42_1920x1080.png", {
    route: "#blackout", module: "blackout", scenario: "BLIND01 ck42", state: "blind_causal_inference",
    description: "BLACKOUT BLIND01 causal inference with hidden-label Evaluation unavailable card.",
    reviewName: "31_blackout_blind01_1920x1080.png",
  }, { waitMs: 500 });

  // Strategic 120m on CAL01 ck30
  await page.locator(".bo-toolbar button", { hasText: /CAL01/i }).click();
  await page.locator(".bo-eval-card", { hasText: /0.9199/i }).waitFor({ timeout: 25000 });
  await page.locator(".bo-toolbar .tabs button", { hasText: "ck30" }).click();
  await page.locator(".bo-land svg").waitFor({ timeout: 25000 });
  await page.locator('select[aria-label="BLACKOUT planner"]').selectOption("strategic_v2");
  await page.getByRole("button", { name: /Run simulated plan/i }).click();
  await page.locator(".bo-target").first().waitFor({ timeout: 45000 });
  await capture(page, "07_blackout/after/blackout_06_strategic_120m_1920x1080.png", {
    route: "#blackout", module: "blackout", scenario: "CAL01 ck30 (strategic)", state: "after_strategic_plan",
    description: "BLACKOUT Strategic 120-min multi-period plan on CAL01 ck30.",
  }, { waitMs: 500 });

  await page.setViewportSize({ width: 1366, height: 768 });
  await capture(page, "07_blackout/after/blackout_07_1366x768.png", {
    route: "#blackout", module: "blackout", scenario: "CAL01 ck30", state: "laptop_1366x768",
    description: "BLACKOUT workspace at 1366x768.",
    reviewName: "32_blackout_1366x768.png",
  });
  manifest.workflows.blackout = "completed";

  // =========================================================================
  // 8. GLOBAL COMPONENTS (Settings dialog, sidebar)
  // =========================================================================
  console.log("==> 08 Global Components");
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.goto(base + "/#overview", { waitUntil: "domcontentloaded" });
  await page.locator(".status .connected").waitFor({ timeout: 20000 });
  const settingsBtn = page.locator("header button[aria-label*='setting' i], header .bar button").last();
  if (await settingsBtn.count()) {
    await settingsBtn.click();
    await waitStable(page, 300);
    if (await page.locator('[role="dialog"]').count()) {
      await capture(page, "08_global_components/global_01_settings_dialog_1920x1080.png", {
        route: "#overview", module: "global", scenario: "settings_dialog", state: "modal_open",
        description: "Global settings dialog modal.",
      });
      await page.keyboard.press("Escape");
    }
  }

  // =========================================================================
  // 9. ERROR / EMPTY STATES (naturally reproducible offline route abort)
  // =========================================================================
  console.log("==> 09 Error & Empty States");
  const offPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await offPage.route("**/api/**", (route) => route.abort());
  await offPage.goto(base + "/#contain", { waitUntil: "domcontentloaded" });
  await waitStable(offPage, 1000);
  await capture(offPage, "09_error_and_empty_states/state_01_contain_offline_1440x900.png", {
    route: "#contain", module: "contain", scenario: "api_disconnected", state: "offline_empty_state",
    description: "CONTAIN honest API-required fallback notice when backend is unreachable.",
    reviewName: "33_contain_offline_notice_1440x900.png",
  });
  await offPage.goto(base + "/#blackout", { waitUntil: "domcontentloaded" });
  await waitStable(offPage, 800);
  await capture(offPage, "09_error_and_empty_states/state_02_blackout_offline_1440x900.png", {
    route: "#blackout", module: "blackout", scenario: "api_disconnected", state: "offline_empty_state",
    description: "BLACKOUT honest API-required fallback notice when backend is unreachable.",
  });
  await offPage.close();

  // Copy curated review selection
  let copied = 0;
  for (const c of reviewCopies) {
    if (existsSync(c.src)) {
      copyFileSync(c.src, c.dst);
      copied += 1;
    }
  }
  manifest.summary = {
    total_screenshots: manifest.screenshots.length,
    curated_review_count: copied,
    horizontal_overflow_count: manifest.screenshots.filter((s) => s.layout.horizontal_overflow).length,
    total_page_errors: manifest.page_errors.length,
    total_console_errors: manifest.console_errors.length,
    total_failed_api_requests: manifest.failed_api_requests.length,
  };

  writeFileSync(resolve(rootOut, manifestName), JSON.stringify(manifest, null, 2));
  console.log("VISUAL_AUDIT_CAPTURE_OK", JSON.stringify(manifest.summary, null, 2));
} finally {
  await browser.close();
}
