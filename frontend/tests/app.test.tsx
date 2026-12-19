// @vitest-environment jsdom
import { afterEach, it, expect, vi } from "vitest";
import { cleanup, render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "../src/App";
function mount(payload: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (url: string) => ({
      ok: true,
      json: async () => (url.endsWith("sessions") ? [] : payload),
    })),
  );
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <App user={{ id: "1", email: "owner@example.org" }} />
    </QueryClientProvider>,
  );
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
});
it("renders verified health and gates planned modules", async () => {
  mount({ status: "ok", version: "1.2.3", service: "agentflow" });
  expect(await screen.findByText("Healthy")).toBeTruthy();
  expect(screen.getByText("1.2.3")).toBeTruthy();
  expect(
    screen.getByRole("button", { name: "Workflows" }).hasAttribute("disabled"),
  ).toBe(true);
});
it("rejects malformed responses", async () => {
  mount({ status: "ok" });
  expect(await screen.findByRole("alert")).toBeTruthy();
});
it("navigates and persists theme preference", async () => {
  mount(null);
  fireEvent.click(screen.getByRole("button", { name: "Settings" }));
  fireEvent.click(screen.getAllByLabelText("Toggle theme")[0]);
  expect(screen.getByText(/Light theme/)).toBeTruthy();
  expect(localStorage.theme).toBe("light");
});
