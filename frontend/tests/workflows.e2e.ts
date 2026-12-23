import { test, expect } from "@playwright/test";
test("build, validate, version and reopen a workflow", async ({ page }) => {
  page.setDefaultTimeout(5000);
  await page.setViewportSize({ width: 1440, height: 950 });
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  const choose = (name: string, label: string) =>
    page.getByLabel(name, { exact: true }).selectOption({ label });
  await page.goto("/");
  await click("Create an account");
  await page
    .getByLabel("Email address")
    .fill(crypto.randomUUID() + "@example.org");
  await page.getByLabel("Password").fill(crypto.randomUUID());
  await click("Create account");
  await click("Workflows");
  await click("New workflow");
  await click("Validate");
  await expect(page.getByRole("alert")).toContainText("unreachable");
  await page.getByLabel("Workflow name").fill("Brief preparation");
  await click("Prompt");
  await click("Undo");
  await expect(page.locator(".block-node")).toHaveCount(2);
  await click("Redo");
  await choose("Select node", "Prompt");
  await page.getByLabel("Node name").fill("Prepare brief");
  await page.getByLabel("Prompt text").fill("Summarize the supplied notes");
  await choose("Connect to", "End");
  await choose("Select node", "Start");
  await choose("Connect to", "Prepare brief");
  await choose("Select node", "Prepare brief");
  await expect(page.locator(".react-flow__edge-path")).toHaveCount(2);
  const box = await page
    .locator(".block-node")
    .filter({ hasText: "Prepare brief" })
    .boundingBox();
  if (!box) throw Error();
  await page.mouse.move(box.x + 20, box.y + 20);
  await page.mouse.down();
  await page.mouse.move(box.x + 20, box.y - 55, { steps: 10 });
  await page.mouse.up();
  await click("Validate");
  await expect(page.getByText("Graph valid")).toBeVisible();
  await click("Create version");
  await expect(page.getByText("Created version 1")).toBeVisible();
  await expect(page.getByText(/Draft r1/)).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(1440);
  if (process.env.CAPTURE_FLOW)
    await page.screenshot({
      path: "../screenshots/workflows.png",
      fullPage: true,
    });
  await page.getByText("Run saved version").click();
  await page.getByLabel("Run input").fill("Quarterly notes");
  await click("Run workflow");
  await expect(page.locator(".runner pre")).toContainText("Quarterly notes");
  await expect(page.locator(".runner li")).toHaveCount(3);
  if (process.env.CAPTURE_RUN)
    await page.screenshot({ path: "../screenshots/run.png", fullPage: true });
  await page.reload();
  await click("Workflows");
  await click("Open");
  await expect(page.locator(".block-node")).toHaveCount(3);
  await choose("Load version into draft", "Version 1");
  await expect(page.getByLabel("Workflow name")).toHaveValue(
    "Brief preparation",
  );
});
