import { test, expect } from "@playwright/test";
test("manage an agent and check deterministic output", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.goto("/");
  await page.getByText("Create an account").click();
  await page
    .getByLabel("Email address")
    .fill("agent-" + crypto.randomUUID() + "@example.org");
  await page.getByLabel("Password").fill(crypto.randomUUID());
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Create account");
  await click("Agents");
  await click("Browse templates");
  const templates = page.getByRole("button", { name: "Use template" });
  await expect(templates).toHaveCount(8);
  await page.evaluate(() => document.fonts.ready);
  if (process.env.CAPTURE_AGENTS)
    await page.screenshot({
      path: "../screenshots/agent-templates.png",
      fullPage: true,
    });
  await templates.first().click();
  await page.getByLabel("Name", { exact: true }).fill("Research desk");
  await click("Create agent");
  await expect(page.getByText("Agent created")).toBeVisible();
  await page.reload();
  await click("Agents");
  await click("Edit");
  await page.getByLabel("Role", { exact: true }).fill("Reviewer");
  await page
    .getByLabel("Structured output mapping")
    .fill('{"who":"role","words":"word_count"}');
  await click("Save changes");
  await expect(page.getByText("Changes saved")).toBeVisible();
  await click("Test");
  await page.getByLabel("Test input").fill("Three sample words");
  await click("Run demo");
  await expect(page.locator("pre")).toContainText('"who": "Reviewer"');
  await expect(page.locator("pre")).toContainText('"words": 3');
  await click("Back to agents");
  await click("Duplicate Research desk");
  await expect(
    page.getByText("Research desk (copy)", { exact: true }),
  ).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await click("Delete Research desk (copy)");
  await expect(page.getByText("Agent deleted")).toBeVisible();
  await expect(
    page.getByText("Research desk (copy)", { exact: true }),
  ).toHaveCount(0);
  await page.setViewportSize({ width: 375, height: 812 });
  await click("New agent");
  await expect(page.getByLabel("Name", { exact: true })).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
});
