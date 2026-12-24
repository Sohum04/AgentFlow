import { test, expect } from "@playwright/test";
test("assign a supervisor and inspect parallel results", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 950 });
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
  const supervisor = await post("agents", templates[7]);
  const a = await post("agents", templates[0]);
  const b = await post("agents", templates[5]);
  const nodes = [
    ["Start", "Start", "", 0, 100],
    ["Team", "Parallel", "", 240, 100],
    ["Research", "Agent", a.id, 480, 0],
    ["Plan", "Agent", b.id, 480, 200],
    ["End", "End", "", 720, 100],
  ].map(([id, kind, value, x, y]) => ({ id, kind, label: id, value, x, y }));
  const edges = [
    ["Start", "Team"],
    ["Team", "Research"],
    ["Team", "Plan"],
    ["Research", "End"],
    ["Plan", "End"],
  ].map(([source, target]) => ({ source, target }));
  await post("workflows", { name: "Research and planning", nodes, edges });
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Workflows");
  await click("Open");
  await page.getByLabel("Select node").selectOption("Team");
  await page.getByLabel("Supervisor (optional)").selectOption(supervisor.id);
  await click("Create version");
  await page.getByText("Run saved version").click();
  await page.getByLabel("Run input").fill("Compare launch options");
  await click("Run workflow");
  await expect(page.locator(".runner li")).toHaveCount(5);
  await page.getByText("Research · worker details").click();
  await expect(
    page.getByText("Supervisor assigns Researcher: Research", { exact: true }),
  ).toBeVisible();
  if (process.env.CAPTURE_TEAM)
    await page.screenshot({ path: "../screenshots/team.png", fullPage: true });
});
