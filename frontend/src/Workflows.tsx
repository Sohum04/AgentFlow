import { Runner } from "./Runner";
import { useState, useRef, useEffect } from "react";
import { useStore } from "zustand";
import { useQuery } from "@tanstack/react-query";
import {
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  Handle,
  Position,
  Controls,
  MiniMap,
  Background,
  MarkerType,
  type NodeProps,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Plus,
  Undo2,
  Redo2,
  Bot,
  Play,
  Square,
  MessageSquare,
  Wrench,
  GitBranch,
  Split,
  Shuffle,
  UserCheck,
  FileOutput,
  Keyboard,
} from "lucide-react";
import { Button } from "./components/ui/button";
import { api, type Saved, type Catalog } from "./agentApi";
import {
  history,
  initial,
  kinds,
  type Graph,
  type SavedGraph,
  type Kind,
  type Step,
  type Report,
} from "./graph";
import "./workflows.css";

const icons = {
  Start: Play,
  End: Square,
  Agent: Bot,
  Prompt: MessageSquare,
  Input: Keyboard,
  Tool: Wrench,
  Condition: GitBranch,
  Parallel: Split,
  Transform: Shuffle,
  Approval: UserCheck,
  Output: FileOutput,
};
const fields: Partial<Record<Kind, string>> = {
  Input: "Input question",
  Prompt: "Prompt text",
  Condition: "Input contains",
  Transform: "Transformation instructions",
  Approval: "Review instructions",
  Output: "Output label",
};
function Block({ data, selected }: NodeProps<Node<Step>>) {
  const Icon = icons[data.kind];
  return (
    <div className={"block-node " + (selected ? "chosen" : "")}>
      {data.kind !== "Start" && (
        <Handle type="target" position={Position.Left} />
      )}
      <i>
        <Icon />
      </i>
      <div className="min-w-0">
        <small>{data.kind}</small>
        <div className="truncate">{data.label || "Unnamed"}</div>
      </div>
      {data.kind === "Condition"
        ? ["true", "false"].map((r, i) => (
            <Handle
              key={r}
              id={r}
              title={r}
              style={{ top: i ? "75%" : "25%" }}
              type="source"
              position={Position.Right}
            />
          ))
        : data.kind !== "End" && (
            <Handle type="source" position={Position.Right} />
          )}
    </div>
  );
}
const nodeTypes = { block: Block };
type Summary = { id: string; name: string; latest: number };
export function Workflows({ user }: { user: string }) {
  const [active, open] = useState<SavedGraph | null>(null);
  const [offset, page] = useState(0);
  const [error, fail] = useState("");
  const list = useQuery({
    queryKey: ["workflows", user, offset],
    queryFn: () => api<Summary[]>("workflows?offset=" + offset),
    enabled: !active,
  });
  if (active)
    return (
      <ReactFlowProvider>
        <Editor user={user} start={active} close={() => open(null)} />
      </ReactFlowProvider>
    );
  return (
    <div className="wf">
      <div className="bar">
        <p>
          Build and validate drafts. Run supported paths from saved versions.
        </p>
        <Button
          onClick={() =>
            open({ id: "", revision: 0, latest: 0, graph: initial() })
          }
        >
          <Plus />
          New workflow
        </Button>
      </div>
      {list.isPending ? (
        <p>Loading workflows…</p>
      ) : list.error ? (
        <Button onClick={() => list.refetch()}>Retry loading workflows</Button>
      ) : !list.data.length ? (
        <article className="empty">No workflows saved yet.</article>
      ) : (
        list.data.slice(0, 20).map((w) => (
          <article className="bar" key={w.id}>
            <div className="break-all">
              {w.name}
              <em>{w.latest ? "Latest version " + w.latest : "Draft"}</em>
            </div>
            <Button
              variant="outline"
              onClick={() =>
                api<SavedGraph>("workflows/" + w.id)
                  .then(open)
                  .catch((e) => fail(e.message))
              }
            >
              Open
            </Button>
          </article>
        ))
      )}
      {error && <p role="alert">{error}</p>}
      {offset > 0 && (
        <Button onClick={() => page(offset - 20)}>Previous</Button>
      )}
      {list.data && list.data.length > 20 && (
        <Button onClick={() => page(offset + 20)}>Next</Button>
      )}
    </div>
  );
}
function Editor({
  user,
  start,
  close,
}: {
  user: string;
  start: SavedGraph;
  close: () => void;
}) {
  const [store] = useState(() => history(start.graph));
  const { graph: g, set, undo, redo, past, future } = useStore(store);
  const [saved, save] = useState(start);
  const [selected, pick] = useState("");
  const [message, say] = useState("");
  const [issues, show] = useState<string[]>([]);
  const [busy, wait] = useState(false);
  const [route, branch] = useState("true");
  const drag = useRef<Graph | null>(null);
  const flow = useReactFlow();
  const node = g.nodes.find((n) => n.id === selected);
  const dirty = !saved.id || JSON.stringify(saved.graph) !== JSON.stringify(g);
  const path = "workflows/" + saved.id;
  const agents = useQuery({
    queryKey: ["workflowAgents", user],
    queryFn: async () => {
      const all: Saved[] = [];
      for (;;) {
        const batch = await api<Saved[]>(
          "agents?limit=50&offset=" + all.length,
        );
        all.push(...batch);
        if (batch.length < 50) return all;
      }
    },
  });
  const catalog = useQuery({
    queryKey: ["providers", user],
    queryFn: () => api<Catalog>("providers"),
  });
  useEffect(() => {
    say("");
    show([]);
  }, [g]);
  useEffect(() => {
    function warn(e: BeforeUnloadEvent) {
      if (dirty) e.preventDefault();
    }
    function guard(e: Event) {
      if (dirty && !confirm("Discard unsaved workflow changes?"))
        e.preventDefault();
    }
    window.addEventListener("agentflow:navigate", guard);
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("agentflow:navigate", guard);
      window.removeEventListener("beforeunload", warn);
    };
  }, [dirty]);
  async function run(job: () => Promise<void>) {
    wait(true);
    say("");
    show([]);
    try {
      await job();
    } catch (e) {
      show([e instanceof Error ? e.message : "Request failed"]);
    } finally {
      wait(false);
    }
  }
  const check = async (graph: Graph) =>
    api<Report>("workflows/validate", "POST", graph);
  async function persist(version: boolean) {
    if (version) {
      const report = await check(g);
      if (report.errors.length) {
        show(report.errors);
        return;
      }
    }
    let w = saved;
    if (dirty)
      w = await api<SavedGraph>(
        saved.id ? path + "?revision=" + saved.revision : "workflows",
        saved.id ? "PUT" : "POST",
        g,
      );
    save({ ...w, graph: g });
    if (version) {
      w = await api<SavedGraph>(
        "workflows/" + w.id + "/versions?revision=" + w.revision,
        "POST",
      );
      save({ ...w, graph: g });
    }
    say(version ? "Created version " + w.latest : "Draft saved");
  }
  function add(kind: Kind, position?: { x: number; y: number }, copy?: Step) {
    const id = crypto.randomUUID();
    set({
      ...g,
      nodes: [
        ...g.nodes,
        {
          kind,
          id,
          label: copy?.label ?? kind,
          value: copy?.value ?? "",
          ...(position ?? {
            x: 250 + ((g.nodes.length - 2) % 3) * 215,
            y: 80 + Math.floor((g.nodes.length - 2) / 3) * 110,
          }),
        },
      ],
    });
    pick(id);
  }
  function change(p: Partial<Step>) {
    set({ ...g, nodes: g.nodes.map((n) => (n === node ? { ...n, ...p } : n)) });
  }
  function connect(source: string, target: string, r: string) {
    if (
      source === target ||
      g.edges.some((e) => e.source === source && e.target === target)
    ) {
      show(["Choose a different target."]);
      return;
    }
    set({ ...g, edges: [...g.edges, { source, target, route: r }] });
  }
  function replace(graph: Graph) {
    set(graph);
    pick("");
    setTimeout(() => flow.fitView({ maxZoom: 1 }), 80);
  }
  return (
    <fieldset disabled={busy} className="wf">
      <div className="bar">
        <Button
          variant="ghost"
          onClick={() => {
            if (!dirty || confirm("Discard unsaved changes?")) close();
          }}
        >
          Back
        </Button>
        <input
          aria-label="Workflow name"
          maxLength={100}
          value={g.name}
          onChange={(e) => set({ ...g, name: e.target.value })}
        />
        <Button
          aria-label="Undo"
          variant="ghost"
          disabled={!past.length}
          onClick={undo}
        >
          <Undo2 />
        </Button>
        <Button
          aria-label="Redo"
          variant="ghost"
          disabled={!future.length}
          onClick={redo}
        >
          <Redo2 />
        </Button>
        <Button
          variant="outline"
          onClick={() =>
            run(async () => {
              const r = await check(g);
              show(r.errors);
              if (!r.errors.length) say("Graph valid");
            })
          }
        >
          Validate
        </Button>
        <Button disabled={!dirty} onClick={() => run(() => persist(false))}>
          Save draft
        </Button>
        <Button variant="outline" onClick={() => run(() => persist(true))}>
          Create version
        </Button>
      </div>
      <div className="bar">
        <span>
          {" "}
          {dirty ? "Unsaved" : "Draft r" + saved.revision} ·{" "}
          {saved.latest
            ? "Latest version " + saved.latest
            : "Version required to run"}
        </span>
        <label className="cursor-pointer">
          Import JSON
          <input
            className="sr-only"
            type="file"
            accept=".json"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (f)
                run(async () => {
                  if (f.size > 1048576) throw Error("Maximum 1 MiB");
                  const r = await check(JSON.parse(await f.text()));
                  replace(r.graph);
                });
            }}
          />
        </label>
        <button
          onClick={() => {
            const a = document.createElement("a");
            a.href = URL.createObjectURL(
              new Blob([JSON.stringify(g, null, 2)], {
                type: "application/json",
              }),
            );
            a.download = "workflow.json";
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1000);
          }}
        >
          Export JSON
        </button>
        {saved.latest > 0 && (
          <select
            aria-label="Load version into draft"
            value=""
            onChange={(e) => {
              const v = e.target.value;
              run(async () =>
                replace(await api<Graph>(path + "/versions/" + v)),
              );
            }}
          >
            <option value="" disabled>
              Load version into draft
            </option>
            {Array.from({ length: saved.latest }, (_, i) => (
              <option key={i} value={i + 1}>
                Version {i + 1}
              </option>
            ))}
          </select>
        )}
      </div>
      {saved.latest > 0 && (
        <Runner
          key={saved.id + ":" + saved.latest}
          id={saved.id}
          latest={saved.latest}
        />
      )}
      {busy && <p>Working…</p>}
      {message && <p role="status">{message}</p>}
      {issues.length > 0 && (
        <div role="alert">
          {issues.map((s, i) => (
            <div key={i}>{s}</div>
          ))}
        </div>
      )}
      <div className="palette">
        {kinds.map((k) => {
          const Icon = icons[k];
          return (
            <button
              key={k}
              draggable
              onDragStart={(e) =>
                e.dataTransfer.setData("application/agentflow", k)
              }
              onClick={() => add(k)}
            >
              <Icon />
              {k}
            </button>
          );
        })}
      </div>
      <div className="studio">
        <div
          className="canvas"
          inert={busy}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const k = e.dataTransfer.getData("application/agentflow") as Kind;
            if (kinds.includes(k))
              add(k, flow.screenToFlowPosition({ x: e.clientX, y: e.clientY }));
          }}
        >
          <ReactFlow
            colorMode={localStorage.theme === "light" ? "light" : "dark"}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ maxZoom: 1 }}
            minZoom={0.1}
            nodes={g.nodes.map((n) => ({
              id: n.id,
              type: "block",
              data: n,
              position: { x: n.x, y: n.y },
              width: 180,
              height: 68,
              selected: n.id === selected,
            }))}
            edges={g.edges.map((e, i) => ({
              ...e,
              id: String(i),
              sourceHandle: e.route || null,
              label: e.route,
              markerEnd: { type: MarkerType.ArrowClosed },
            }))}
            onNodeClick={(_, n) => pick(n.id)}
            onPaneClick={() => pick("")}
            onNodeDragStart={(_, n) => {
              drag.current = g;
              pick(n.id);
            }}
            onNodesChange={(changes) => {
              for (const c of changes)
                if (c.type === "position" && c.position) {
                  const next = {
                    ...g,
                    nodes: g.nodes.map((n) =>
                      n.id === c.id ? { ...n, ...c.position } : n,
                    ),
                  };
                  if (c.dragging) store.setState({ graph: next });
                  else {
                    set(next, drag.current ?? g);
                    drag.current = null;
                  }
                }
            }}
            deleteKeyCode={null}
            onConnect={(c) => connect(c.source, c.target, c.sourceHandle || "")}
          >
            <Background />
            <Controls showInteractive={false} />
            <MiniMap pannable zoomable style={{ width: 125, height: 85 }} />
          </ReactFlow>
        </div>
        <article className="inspector">
          {!node ? (
            <>
              <h4>Node settings</h4>
              <p>
                Click or drag a node from the toolbar. Connect its right handle
                to another node’s left handle, or select a node below.
              </p>
            </>
          ) : (
            <h4>{node.kind} settings</h4>
          )}
          <select
            aria-label="Select node"
            value={node?.id ?? ""}
            onChange={(e) => pick(e.target.value)}
          >
            <option value="">Select node</option>
            {g.nodes.map((n) => (
              <option value={n.id} key={n.id}>
                {n.label}
              </option>
            ))}
          </select>
          {node && (
            <>
              <label>
                Node name
                <input
                  maxLength={100}
                  value={node.label}
                  onChange={(e) => change({ label: e.target.value })}
                />
              </label>
              {fields[node.kind] && (
                <label>
                  {fields[node.kind]}
                  <textarea
                    maxLength={2000}
                    value={node.value}
                    onChange={(e) => change({ value: e.target.value })}
                  />
                </label>
              )}
              {node.kind === "Parallel" && (
                <p>
                  Connect 2–4 Agent workers. Each must connect directly to the
                  same next node. Without a supervisor, workers receive
                  identical input.
                </p>
              )}
              {(node.kind === "Agent" || node.kind === "Parallel") && (
                <label>
                  {node.kind === "Parallel"
                    ? "Supervisor (optional)"
                    : "Saved agent"}
                  <select
                    value={node.value}
                    onChange={(e) => change({ value: e.target.value })}
                  >
                    <option value="">
                      {node.kind === "Parallel"
                        ? "Shared input"
                        : "Select agent"}
                    </option>
                    {agents.data?.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.definition.name}
                      </option>
                    ))}
                  </select>
                  {agents.error
                    ? "Cannot load agents"
                    : agents.data?.length === 0
                      ? "Create an agent under Agents."
                      : null}
                </label>
              )}
              {node.kind === "Tool" && (
                <>
                  <label>
                    Authorizing agent
                    <select
                      value={node.value.split(":")[0]}
                      onChange={(e) => change({ value: e.target.value + ":" })}
                    >
                      <option value="">Choose agent</option>
                      {agents.data?.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.definition.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Allowed tool
                    <select
                      value={node.value.split(":")[1] ?? ""}
                      onChange={(e) =>
                        change({
                          value:
                            node.value.split(":")[0] + ":" + e.target.value,
                        })
                      }
                    >
                      <option value="">Choose enabled tool</option>
                      {agents.data
                        ?.find((a) => a.id === node.value.split(":")[0])
                        ?.definition.allowed_tools.filter(
                          (t) =>
                            t !== "knowledge" &&
                            catalog.data?.tools.includes(t),
                        )
                        .map((t) => (
                          <option key={t}>{t}</option>
                        ))}
                    </select>
                  </label>
                  <p>
                    Uses current workflow text. Knowledge retrieval is
                    unavailable.
                  </p>
                </>
              )}
              {node.kind === "Condition" && (
                <select
                  aria-label="Route"
                  value={route}
                  onChange={(e) => branch(e.target.value)}
                >
                  <option>true</option>
                  <option>false</option>
                </select>
              )}
              {node.kind !== "End" && (
                <select
                  aria-label="Connect to"
                  value=""
                  onChange={(e) =>
                    connect(
                      node.id,
                      e.target.value,
                      node.kind === "Condition" ? route : "",
                    )
                  }
                >
                  <option disabled value="">
                    Connect to…
                  </option>
                  {g.nodes
                    .filter((n) => n !== node && n.kind !== "Start")
                    .map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.label}
                      </option>
                    ))}
                </select>
              )}
              <Button
                variant="ghost"
                onClick={() =>
                  add(node.kind, { x: node.x + 35, y: node.y + 90 }, node)
                }
              >
                Duplicate
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  set({
                    ...g,
                    nodes: g.nodes.filter((n) => n !== node),
                    edges: g.edges.filter(
                      (e) => e.source !== selected && e.target !== selected,
                    ),
                  });
                  pick("");
                }}
              >
                Delete node
              </Button>
            </>
          )}
          <h4>Connections</h4>
          {g.edges.map((e, i) => (
            <button
              key={i}
              title="Remove connection"
              className="wire"
              onClick={() =>
                set({ ...g, edges: g.edges.filter((x) => x !== e) })
              }
            >
              {g.nodes.find((n) => n.id === e.source)?.label ?? "?"} {e.route} →{" "}
              {g.nodes.find((n) => n.id === e.target)?.label ?? "?"} ×
            </button>
          ))}
        </article>
      </div>
    </fieldset>
  );
}
