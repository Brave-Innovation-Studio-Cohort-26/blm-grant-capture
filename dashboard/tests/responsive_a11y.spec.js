const { test, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;

const viewports = [
  [320, 720],
  [375, 812],
  [430, 932],
  [768, 1024],
  [1024, 768],
  [1366, 768],
  [1920, 1080],
];

for (const [width, height] of viewports) {
  test(`no unintended overflow at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/");

    const dimensions = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      document: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
    }));

    expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport);
    expect(dimensions.body).toBeLessThanOrEqual(dimensions.viewport);
  });
}

test("has skip navigation and scoped table headers", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeAttached();
  await expect(page.locator("#main-content")).toBeVisible();

  const tables = page.locator("table");
  for (let i = 0; i < await tables.count(); i++) {
    const headers = tables.nth(i).locator("th");
    for (let j = 0; j < await headers.count(); j++) {
      await expect(headers.nth(j)).toHaveAttribute("scope", "col");
    }
  }
});

test("has no serious or critical automated accessibility violations", async ({ page }) => {
  await page.goto("/");
  const results = await new AxeBuilder({ page }).analyze();
  const blockers = results.violations.filter(
    violation => violation.impact === "serious" || violation.impact === "critical"
  );
  expect(blockers, JSON.stringify(blockers, null, 2)).toEqual([]);
});
