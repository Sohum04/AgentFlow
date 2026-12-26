import { useState } from "react";
import { Button } from "./components/ui/button";
import type { Catalog, Definition } from "./agentApi";

const limits = [
  ["temperature", "Temperature", 0, 2, 0.1],
  ["max_tokens", "Max output tokens", 1, 8192, 1],
  ["timeout_seconds", "Timeout (seconds)", 1, 300, 1],
  ["max_iterations", "Max iterations", 1, 20, 1],
] as const;

type Props = {
  catalog: Catalog;
  initial: Definition;
  editing: boolean;
  busy: boolean;
  save: (d: Definition) => void;
  cancel: () => void;
};
export function AgentEditor({
  catalog,
  initial,
  editing,
  busy,
  save,
  cancel,
}: Props) {
  const [data, set] = useState(initial);
  const [schema, change] = useState(
    JSON.stringify(initial.output_schema, null, 2),
  );
  const [error, fail] = useState("");
  const demo = data.provider === "demo";
  function submit(form: HTMLFormElement) {
    let mapping: Record<string, string>;
    try {
      mapping = JSON.parse(schema);
      if (
        !mapping ||
        Array.isArray(mapping) ||
        typeof mapping !== "object" ||
        Object.keys(mapping).length < 1 ||
        Object.keys(mapping).length > 12 ||
        Object.entries(mapping).some(
          ([k, v]) =>
            !/^[a-zA-Z][a-zA-Z0-9_]{0,39}$/.test(k) ||
            !catalog.sources.includes(v),
        )
      )
        throw Error();
    } catch {
      fail(
        "Enter a JSON object with 1–12 field names mapped to the listed sources. Names must start with a letter and use up to 40 letters, digits or underscores.",
      );
      return;
    }
    const fields = new FormData(form);
    fail("");
    save({
      ...data,
      output_schema: mapping,
      ...Object.fromEntries(
        limits.map(([key]) => [key, Number(fields.get(key))]),
      ),
    });
  }
  return (
    <form
      className="agent-editor"
      onSubmit={(e) => {
        e.preventDefault();
        submit(e.currentTarget);
      }}
    >
      <div className="flex items-center justify-between">
        <h3>{editing ? "Edit agent" : "New agent"}</h3>
        <Button type="button" variant="ghost" disabled={busy} onClick={cancel}>
          Cancel
        </Button>
      </div>
      <article>
        <h4>Identity</h4>
        <div className="pair">
          {(["name", "role", "description", "system_prompt"] as const).map(
            (key) => {
              const props = {
                value: data[key],
                onChange: (
                  e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
                ) => set({ ...data, [key]: e.target.value }),
                required: key !== "description",
                maxLength: {
                  name: 100,
                  role: 120,
                  description: 500,
                  system_prompt: 6000,
                }[key],
              };
              return (
                <label
                  key={key}
                  className={
                    key === "name" || key === "role" ? "" : "col-span-full"
                  }
                >
                  {
                    {
                      name: "Name",
                      role: "Role",
                      description: "Description",
                      system_prompt: "System prompt",
                    }[key]
                  }
                  {key === "system_prompt" ? (
                    <textarea rows={4} {...props} />
                  ) : (
                    <input
                      {...props}
                      pattern={props.required ? ".*\\S.*" : undefined}
                    />
                  )}
                </label>
              );
            },
          )}
        </div>
      </article>
      <article>
        <h4>Model and execution</h4>
        <div className="pair">
          <label>
            Provider
            <select
              value={data.provider}
              onChange={(e) =>
                set({
                  ...data,
                  provider: e.target.value,
                  model: e.target.value === "demo" ? "demo-v1" : "",
                })
              }
            >
              {catalog.providers.map((p) => (
                <option key={p} value={p}>
                  {p}
                  {catalog.available.includes(p)
                    ? " · deterministic"
                    : " · workflow runs only"}
                </option>
              ))}
            </select>
          </label>
          <label>
            Model
            <input
              required
              readOnly={demo}
              maxLength={120}
              value={data.model}
              onChange={(e) => set({ ...data, model: e.target.value })}
            />
          </label>
          {limits.map(([key, label, min, max, step]) => (
            <label key={key}>
              {label}
              <input
                type="number"
                name={key}
                min={min}
                max={max}
                step={step}
                required
                defaultValue={data[key]}
              />
            </label>
          ))}
          <label>
            Memory
            <select
              value={data.memory}
              onChange={(e) =>
                set({
                  ...data,
                  memory: e.target.value === "run" ? "run" : "off",
                })
              }
            >
              <option value="off">Off</option>
              <option value="run">Within a run</option>
            </select>
          </label>
        </div>
        <p>
          Live workflow runs require server configuration. Memory and repeat
          iterations remain unavailable. Demo tests only map input and role to
          output fields.
        </p>
      </article>
      <article>
        <h4>Allowed tools</h4>
        <p>
          Tool nodes require these permissions. Knowledge retrieval is pending.
        </p>
        <div className="flex flex-wrap gap-2 mt-3">
          {catalog.tools.map((tool) => (
            <label key={tool} className="tool">
              <input
                type="checkbox"
                checked={data.allowed_tools.includes(tool)}
                onChange={(e) =>
                  set({
                    ...data,
                    allowed_tools: e.target.checked
                      ? [...data.allowed_tools, tool]
                      : data.allowed_tools.filter((t) => t !== tool),
                  })
                }
              />
              {tool}
            </label>
          ))}
        </div>
      </article>
      <article>
        <label>
          Structured output mapping
          <textarea
            rows={5}
            className="font-mono"
            value={schema}
            onChange={(e) => change(e.target.value)}
            required
          />
        </label>
        <p>Map each field to one source from {catalog.sources.join(", ")}.</p>
      </article>
      {error && <p role="alert">{error}</p>}
      <Button disabled={busy}>
        {busy ? "Saving…" : editing ? "Save changes" : "Create agent"}
      </Button>
    </form>
  );
}
