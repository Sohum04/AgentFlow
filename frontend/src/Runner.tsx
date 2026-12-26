import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { api } from "./agentApi";
import { Button } from "./components/ui/button";
type Step = {
  node: string;
  name: string;
  kind: string;
  provider?: string;
  model?: string;
  route?: string;
  tool?: string;
  group?: string;
  task?: string;
  result?: string;
};
type Run = {
  id: string;
  attempts: number;
  status:
    "queued" | "retrying" | "cancelled" | "running" | "succeeded" | "failed";
  error: string | null;
  result: { steps: Step[]; output: Record<string, string | number> } | null;
};

export function Runner({ id, latest }: { id: string; latest: number }) {
  const [version, setVersion] = useState(latest);
  const [text, input] = useState("");
  const start = useMutation({
    mutationFn: () =>
      api<Run>("workflows/" + id + "/versions/" + version + "/run", "POST", {
        text,
      }),
  });
  const active = (r?: Run) =>
    !!r && ["queued", "running", "retrying"].includes(r.status);
  const run = useQuery({
    queryKey: ["execution", start.data?.id],
    enabled: !!start.data,
    queryFn: () => api<Run>("executions/" + start.data!.id),
    retry: 1,
    refetchInterval: (q) =>
      q.state.error || !active(q.state.data) ? false : 900,
  });
  const current = run.data ?? start.data;
  const busy = start.isPending || active(current);
  const cancel = useMutation({
    mutationFn: () => api<Run>("executions/" + current!.id + "/cancel", "POST"),
    onSettled: () => {
      void run.refetch();
    },
  });
  return (
    <details className="runner">
      <summary>Run saved version</summary>
      <p>
        Uses frozen settings, ignoring draft edits. Live agents send input to
        the configured model server. Demo agents perform deterministic mapping
        only.
      </p>
      <div className="bar">
        <select
          aria-label="Run version"
          disabled={busy}
          value={version}
          onChange={(e) => {
            start.reset();
            setVersion(Number(e.target.value));
          }}
        >
          {Array.from({ length: latest }, (_, i) => (
            <option key={i} value={i + 1}>
              Version {i + 1}
            </option>
          ))}
        </select>
        <input
          aria-label="Run input"
          placeholder="Enter workflow input"
          maxLength={4000}
          value={text}
          disabled={busy}
          onChange={(e) => {
            start.reset();
            input(e.target.value);
          }}
        />
        <Button disabled={busy || !text.trim()} onClick={() => start.mutate()}>
          <Play />
          {busy ? "Running…" : "Run workflow"}
        </Button>
      </div>
      {current && busy && (
        <Button
          variant="outline"
          disabled={cancel.isPending}
          onClick={() => cancel.mutate()}
        >
          Cancel run
        </Button>
      )}
      {cancel.error && active(current) && (
        <p role="alert">{cancel.error.message}</p>
      )}
      {start.error && <p role="alert">{start.error.message}</p>}
      {run.error && (
        <Button variant="outline" onClick={() => run.refetch()}>
          Retry status check
        </Button>
      )}
      {current && (
        <p className="break-all">
          Version {version} · {current.status} · Attempts {current.attempts} ·{" "}
          {current.id}
        </p>
      )}
      {current?.error && <p role="alert">{current.error}</p>}
      {current?.result && (
        <>
          <ol className="flex flex-wrap gap-2 my-3">
            {current.result.steps.map((s) => (
              <li key={s.node}>
                {s.kind === "Parallel" && s.provider
                  ? "Supervisor · "
                  : s.group
                    ? "Worker · "
                    : ""}
                {s.name}
                {s.tool && " · " + s.tool}
                {s.route && " → " + s.route}
                {s.provider && " · " + s.provider + " / " + s.model}
              </li>
            ))}
          </ol>
          {current.result.steps
            .filter((s) => s.group)
            .map((s) => (
              <details key={s.node} className="my-2">
                <summary>{s.name} · worker details</summary>
                <p>{s.task || "Shared input"}</p>
                <pre className="whitespace-pre-wrap break-all">{s.result}</pre>
              </details>
            ))}
          <pre className="whitespace-pre-wrap break-all">
            {JSON.stringify(current.result.output, null, 2)}
          </pre>
        </>
      )}
    </details>
  );
}
