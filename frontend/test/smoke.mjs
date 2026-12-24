import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});
const base = process.env.FRONTEND_URL || "http://127.0.0.1:5173";
async function verify(live) {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  if (!live) await page.route("**/api/**", (route) => route.abort());
  await page.goto(base);
  await page.locator(".land").waitFor();
  assert.equal(
    await page.locator(".status").innerText(),
    live ? "API connected" : "Recorded data",
  );
  const visit = async (route, target = ".land") => {
    await page.locator(`nav a[href="#${route}"]`).click();
    await page.locator(target).first().waitFor();
  };
  for (const width of [320, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 850 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "overflow at " + width,
    );
  }
  await page.locator(".tabs button").nth(2).click();
  assert.match(await page.locator(".metric").nth(1).innerText(), /24h/);
  await page.getByLabel("Zoom in").click();
  await page.getByLabel("Center map").click();
  await visit("risk", live ? ".pg-leaflet-v3" : ".band");
  if (live) {
    await page.getByRole("button", { name: "Scenario risk" }).click();
    await page.locator(".band").first().waitFor();
  }
  assert.equal(await page.locator(".band").count(), 5);
  await visit("forecast");
  assert.equal(await page.locator("tbody tr").count(), 4);
  await visit("contain");
  if (live) await page.getByText("Optimize plan").click();
  await page.locator(".unit").first().waitFor();
  await visit("simulation");
  await page.getByLabel("Next step").click();
  await page.getByText("Step 1 / 72").waitFor();
  await visit("blackout", ".bo-land");
  if (await page.locator(".mission-recording").count()) {
    for (const scenario of ["BLIND01", "BLIND02"]) {
      await page.getByLabel("Mission scenario").selectOption(scenario);
      for (const step of [18, 30, 42, 54, 66]) {
        await page.getByLabel("Mission checkpoint").selectOption(String(step));
        await page.locator(".bo-land").waitFor();
        assert.equal(await page.locator(".mission-recording .item").count(), 4);
      }
    }
    await page.getByRole("button", { name: "Forecast +60 min" }).click();
    await page.locator(".bo-land").click();
    await page.locator(".bo-map .cell").waitFor();
  }
  await visit("overview");
  await page
    .locator(".picker select")
    .selectOption("firefighting_intervention");
  await page
    .getByText("Synthetic scenario", { exact: false })
    .first()
    .waitFor();
  await page.locator(".land").waitFor();
  assert.deepEqual(errors, []);
  await page.close();
  console.log(live ? "API smoke test passed" : "Recorded smoke test passed");
}
try {
  await verify(false);
  if (process.argv.includes("--live")) await verify(true);
} finally {
  await browser.close();
}
