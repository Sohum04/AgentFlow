import { test, expect } from "@playwright/test";
test("run an authorized calculator through Redis and Celery", async ({
  page,
}) => {
  const post = async (path: string, data: object) => {
    const r = await page.request.post("/api/v1/" + path, {
      headers: { "X-AgentFlow": "1" },
      data,
    });
    expect(r.ok()).toBeTruthy();
    return r.json();
  };
  await post("auth/register", {
    email: crypto.randomUUID() + "@example.org",
    password: crypto.randomUUID(),
  });
  const { templates } = await (
    await page.request.get("/api/v1/providers")
  ).json();
  const agent = await post("agents", templates[1]);
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  const choose = (name: string, label: string) =>
    page.getByRole("combobox", { name, exact: true }).selectOption({ label });
  await click("Workflows");
  await click("New workflow");
  await page.getByLabel("Workflow name").fill("Margin calculation");
  await click("Tool");
  await page.getByLabel("Authorizing agent").selectOption(agent.id);
  await choose("Allowed tool", "calculator");
  await choose("Connect to", "End");
  await choose("Select node", "Start");
  await choose("Connect to", "Tool");
  await choose("Select node", "Tool");
  await click("Create version");
  await page.getByText("Run saved version").click();
  await page.getByLabel("Run input").fill("(120 - 90) / 120 * 100");
  await click("Run workflow");
  await expect(page.locator(".runner pre")).toContainText("25.0", {
    timeout: 15000,
  });
  await expect(page.locator(".runner")).toContainText("Attempts 1");
  if (process.env.CAPTURE_TOOL)
    await page.screenshot({ path: "../screenshots/tool.png", fullPage: true });
});
