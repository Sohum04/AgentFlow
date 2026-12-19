// @vitest-environment jsdom
import { it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { AgentEditor } from "../src/AgentEditor";
import type { Definition } from "../src/agentApi";

afterEach(cleanup);
function setup() {
  const save = vi.fn();
  const initial: Definition = {
    name: "Research",
    role: "Analyst",
    description: "",
    system_prompt: "Summarize findings",
    provider: "demo",
    model: "demo-v1",
    memory: "off",
    temperature: 0.2,
    max_tokens: 500,
    max_iterations: 2,
    timeout_seconds: 30,
    allowed_tools: [],
    output_schema: { words: "word_count" },
  };
  render(
    <AgentEditor
      initial={initial}
      editing={false}
      busy={false}
      cancel={() => {}}
      save={save}
      catalog={{
        templates: [],
        providers: ["demo", "ollama"],
        available: ["demo"],
        tools: ["pdf"],
        sources: ["word_count"],
      }}
    />,
  );
  return save;
}
it("prevents invalid output mappings from being saved", () => {
  const save = setup();
  fireEvent.change(screen.getByLabelText("Structured output mapping"), {
    target: { value: '{"foo":"invalid"}' },
  });
  fireEvent.click(screen.getByText("Create agent"));
  expect(save).not.toHaveBeenCalled();
  expect(screen.getByRole("alert").textContent).toContain("JSON");
});
it("keeps tool choices and numeric settings when switching providers", () => {
  const save = setup();
  fireEvent.click(screen.getByLabelText("pdf"));
  fireEvent.change(screen.getByLabelText("Timeout (seconds)"), {
    target: { value: "65" },
  });
  fireEvent.change(screen.getByLabelText("Provider"), {
    target: { value: "ollama" },
  });
  fireEvent.change(screen.getByLabelText("Model"), {
    target: { value: "local-model" },
  });
  fireEvent.click(screen.getByText("Create agent"));
  expect(save).toHaveBeenCalledWith(
    expect.objectContaining({
      provider: "ollama",
      model: "local-model",
      timeout_seconds: 65,
      allowed_tools: ["pdf"],
    }),
  );
});
