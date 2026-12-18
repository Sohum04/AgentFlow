import { test, expect } from "@playwright/test";
test("live health, keyboard navigation and saved appearance", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/");
  const email = crypto.randomUUID() + "@example.org";
  const password = crypto.randomUUID();
  await page.getByText("Create an account").click();
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toHaveText("Healthy");
  await page.evaluate(() => document.fonts.ready);
  if (process.env.CAPTURE)
    await page.screenshot({
      path: "../screenshots/overview.png",
      fullPage: true,
    });
  await page.keyboard.press("Control+k");
  await page.getByLabel("Find a page").fill("doc");
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Documentation" }),
  ).toBeVisible();
  await page.getByLabel("Toggle theme").click();
  await page.reload();
  await expect(page.locator(".workspace")).toHaveClass(/light/);
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(page.getByRole("status")).toHaveText("Healthy");
  await page.getByLabel("Workspace settings").click();
  await expect(page.getByText("This browser")).toBeVisible();
  await page.getByText("Sign out").click();
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("status")).toHaveText("Healthy");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
});
