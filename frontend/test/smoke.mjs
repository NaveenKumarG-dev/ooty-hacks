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
  const visit = async (n) => {
    await page.locator("nav a").nth(n).click();
    await page.locator(".land").waitFor();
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
  await visit(1);
  assert.equal(await page.locator(".band").count(), 5);
  await visit(2);
  assert.equal(await page.locator("tbody tr").count(), 4);
  await visit(3);
  if (live) await page.getByText("Optimize plan").click();
  await page.locator(".unit").first().waitFor();
  await visit(4);
  await page.getByLabel("Next step").click();
  await page.getByText("Step 1 / 72").waitFor();
  await visit(0);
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
