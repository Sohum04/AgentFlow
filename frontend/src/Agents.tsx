import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  Plus,
  Copy,
  Trash2,
  Play,
  FileSearch,
  ChartColumn,
  FileText,
  PenLine,
  Code,
  Route,
  ListChecks,
  Network,
} from "lucide-react";
import { Button } from "./components/ui/button";
import { AgentEditor } from "./AgentEditor";
import {
  api,
  type Catalog,
  type Definition,
  type Saved,
  type Result,
} from "./agentApi";

const icons = [
  FileSearch,
  ChartColumn,
  FileText,
  PenLine,
  Code,
  Route,
  ListChecks,
  Network,
];
const blank: Definition = {
  name: "",
  description: "",
  role: "",
  system_prompt: "",
  provider: "demo",
  model: "demo-v1",
  temperature: 0.2,
  max_tokens: 1024,
  timeout_seconds: 30,
  max_iterations: 3,
  memory: "off",
  allowed_tools: [],
  output_schema: { text: "input", words: "word_count" },
};
type Draft = { initial: Definition; row?: Saved };
type Action = {
  path: string;
  method: string;
  body?: Definition;
  message: string;
};

export function Agents({ userId }: { userId: string }) {
  const cache = useQueryClient();
  const [templates, tab] = useState(false);
  const [draft, edit] = useState<Draft | null>(null);
  const [probe, test] = useState<Saved | null>(null);
  const [q, search] = useState("");
  const [offset, page] = useState(0);
  const [notice, notify] = useState("");
  const catalog = useQuery({
    queryKey: ["providers", userId],
    queryFn: () => api<Catalog>("providers"),
    retry: false,
  });
  const rows = useQuery({
    queryKey: ["agents", userId, q, offset],
    queryFn: () =>
      api<Saved[]>(
        "agents?limit=13&offset=" + offset + "&q=" + encodeURIComponent(q),
      ),
    retry: false,
  });
  const action = useMutation({
    mutationFn: ({ path, method, body }: Action) =>
      api<Saved | void>(path, method, body),
    onSuccess: (_, a) => {
      edit(null);
      tab(false);
      page(0);
      search("");
      notify(a.message);
    },
    onSettled: () => cache.invalidateQueries({ queryKey: ["agents", userId] }),
  });
  function clear() {
    notify("");
    action.reset();
  }
  if (catalog.isError || rows.isError)
    return (
      <div role="alert">
        Unable to load agents.{" "}
        <Button
          onClick={() => {
            catalog.refetch();
            rows.refetch();
          }}
        >
          Retry
        </Button>
      </div>
    );
  if (!catalog.data) return <p role="status">Loading agent settings…</p>;
  const settings = catalog.data;
  if (probe) return <Probe row={probe} close={() => test(null)} />;
  const error = action.error && <p role="alert">{action.error.message}</p>;
  if (draft) {
    const row = draft.row;
    return (
      <>
        <AgentEditor
          initial={draft.initial}
          editing={!!row}
          busy={action.isPending}
          catalog={settings}
          save={(body) =>
            action.mutate({
              path: row
                ? "agents/" + row.id + "?revision=" + row.revision
                : "agents",
              method: row ? "PUT" : "POST",
              body,
              message: row ? "Changes saved" : "Agent created",
            })
          }
          cancel={() => {
            clear();
            edit(null);
          }}
        />
        {error}
      </>
    );
  }
  return (
    <div className="agents">
      <div className="agentbar">
        <div className="flex gap-1">
          {["My agents", "Agent templates"].map((name, i) => (
            <Button
              key={name}
              variant="ghost"
              aria-pressed={templates === !!i}
              onClick={() => {
                clear();
                tab(!!i);
              }}
            >
              {name}
            </Button>
          ))}
        </div>
        <Button
          onClick={() => {
            clear();
            edit({ initial: blank });
          }}
        >
          <Plus />
          New agent
        </Button>
      </div>
      {notice && <p role="status">{notice}</p>}
      {error}
      {templates ? (
        <>
          <p>
            Choose a starting configuration. You can review every setting before
            saving.
          </p>
          <div className="agent-grid">
            {settings.templates.map((d, i) => {
              const Icon = icons[i] || Bot;
              return (
                <article key={d.name}>
                  <i>
                    <Icon />
                  </i>
                  <h4>{d.name}</h4>
                  <p>{d.description}</p>
                  <Button
                    variant="outline"
                    onClick={() => edit({ initial: d })}
                  >
                    Use template
                  </Button>
                </article>
              );
            })}
          </div>
        </>
      ) : (
        <>
          <input
            type="search"
            aria-label="Search agents"
            placeholder="Search agents by name"
            maxLength={100}
            value={q}
            onChange={(e) => {
              search(e.target.value);
              page(0);
              notify("");
            }}
          />
          {rows.isPending ? (
            <p>Loading agents…</p>
          ) : !rows.data.length ? (
            <article className="empty">
              <i>
                <Bot />
              </i>
              <h3>{q ? "No matching agents" : "Create your first agent"}</h3>
              <p>
                {q
                  ? "Try a different name."
                  : "Start from a role template or configure an agent from scratch."}
              </p>
              <Button
                variant="outline"
                onClick={() => {
                  if (q) search("");
                  else tab(true);
                }}
              >
                {q ? "Clear search" : "Browse templates"}
              </Button>
            </article>
          ) : (
            <div className="agent-grid">
              {rows.data.slice(0, 12).map((row) => {
                const d = row.definition,
                  path = "agents/" + row.id;
                return (
                  <article key={row.id}>
                    <div className="flex items-center justify-between">
                      <i>
                        <Bot />
                      </i>
                      <small>
                        {d.provider === "demo"
                          ? "Demo · no AI"
                          : "Workflow only"}
                      </small>
                    </div>
                    <h4>{d.name}</h4>
                    <p>
                      {d.role} · {d.model}
                    </p>
                    <p>{d.description}</p>
                    <div className="flex flex-wrap items-center gap-1 mt-auto">
                      <Button
                        variant="outline"
                        disabled={action.isPending}
                        onClick={() => {
                          clear();
                          edit({ initial: d, row });
                        }}
                      >
                        Edit
                      </Button>
                      {settings.available.includes(d.provider) && (
                        <Button
                          variant="ghost"
                          onClick={() => {
                            clear();
                            test(row);
                          }}
                        >
                          <Play />
                          Test
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        className="ml-auto"
                        aria-label={"Duplicate " + d.name}
                        title="Duplicate"
                        disabled={action.isPending}
                        onClick={() =>
                          action.mutate({
                            path: path + "/duplicate",
                            method: "POST",
                            message: "Agent duplicated",
                          })
                        }
                      >
                        <Copy />
                      </Button>
                      <Button
                        variant="ghost"
                        aria-label={"Delete " + d.name}
                        title="Delete"
                        disabled={action.isPending}
                        onClick={() => {
                          if (
                            window.confirm(
                              "Delete " + d.name + "? This cannot be undone.",
                            )
                          )
                            action.mutate({
                              path: path + "?revision=" + row.revision,
                              method: "DELETE",
                              message: "Agent deleted",
                            });
                        }}
                      >
                        <Trash2 />
                      </Button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
          <div className="flex justify-between mt-4">
            {offset > 0 && (
              <Button variant="outline" onClick={() => page(offset - 12)}>
                Previous
              </Button>
            )}
            {rows.data && rows.data.length > 12 && (
              <Button
                variant="outline"
                className="ml-auto"
                onClick={() => page(offset + 12)}
              >
                Next
              </Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function Probe({ row, close }: { row: Saved; close: () => void }) {
  const [text, input] = useState("");
  const result = useMutation({
    mutationFn: () =>
      api<Result>("agents/" + row.id + "/test", "POST", { text }),
  });
  return (
    <div className="agent-editor">
      <div className="flex justify-between">
        <h3>{row.definition.name}</h3>
        <Button variant="ghost" onClick={close}>
          Back to agents
        </Button>
      </div>
      <article>
        <small>Deterministic demo · no AI inference</small>
        <p className="my-4">
          Checks the saved output mapping using the role and trimmed input. No
          prompt, tools or memory are executed.
        </p>
        <label>
          Test input
          <textarea
            rows={5}
            maxLength={4000}
            value={text}
            disabled={result.isPending}
            onChange={(e) => {
              input(e.target.value);
              result.reset();
            }}
          />
        </label>
        <Button
          disabled={!text.trim() || result.isPending}
          onClick={() => result.mutate()}
        >
          Run demo
        </Button>
      </article>
      {result.error && <p role="alert">{result.error.message}</p>}
      {result.data && (
        <article>
          <h4>Structured output</h4>
          <pre className="whitespace-pre-wrap break-all">
            {JSON.stringify(result.data, null, 2)}
          </pre>
        </article>
      )}
    </div>
  );
}
