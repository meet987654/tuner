import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("the audio switch works with the keyboard", async ({ page }) => {
  await page.goto("/");
  const clean = page.locator('ol[aria-label="Clean audio scores"]');
  const phone = page.locator('ol[aria-label="Phone audio scores"]');
  await expect(clean).toBeVisible();
  await expect(phone).toBeHidden();
  await page.getByRole("radio", { name: "Clean audio" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(phone).toBeVisible();
  await expect(clean).toBeHidden();
});

test("the amount switch shows one example at a time", async ({ page }) => {
  await page.goto("/");
  const written = page.locator("[data-ex] dd.text-wrong");
  await expect(written.filter({ visible: true })).toHaveText(["₹7,500"]);
  await page.getByRole("radio", { name: "₹750", exact: true }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(written.filter({ visible: true })).toHaveText(["₹420"]);
});

test("the copy button copies the commands", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  await page.getByRole("button", { name: "Copy commands" }).click();
  await expect(page.getByRole("status")).toHaveText("Copied");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.replace(/\r/g, "")).toBe(await page.locator("pre code").innerText());
});

test("the mobile menu opens, closes and navigates", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const menu = page.getByRole("navigation", { name: "Main menu" });
  await expect(menu).toBeHidden();
  await page.getByText("Menu", { exact: true }).click();
  await expect(menu).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await page.getByText("Menu", { exact: true }).click();
  await menu.getByRole("link", { name: "Results" }).click();
  await expect(page).toHaveURL(/\/results\/$/);
  await expect(menu).toBeHidden();
});

test("the result is readable without JavaScript", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator('ol[aria-label="Clean audio scores"]')).toBeVisible();
  await page.getByRole("radio", { name: "Phone audio" }).check();
  await expect(page.locator('ol[aria-label="Phone audio scores"]')).toBeVisible();
  await expect(page.getByText("git clone")).toBeVisible();
  await context.close();
});

for (const width of [360, 390, 768, 1024, 1440, 1920]) {
  test(`no sideways scroll at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(extra).toBe(0);
  });
}

for (const colorScheme of ["light", "dark"] as const) {
  test(`no serious axe errors (${colorScheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await page.goto("/");
    await page.getByText("The chart as a table").click();
    const { violations } = await new AxeBuilder({ page }).analyze();
    const serious = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(", ")}`)).toEqual([]);
  });
}
