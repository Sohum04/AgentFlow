export type Health = { service: "agentflow"; status: "ok"; version: string };
export async function checkHealth({
  signal,
}: {
  signal: AbortSignal;
}): Promise<Health> {
  const response = await fetch("/api/v1/health", {
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
  });
  if (!response.ok) throw new Error("Probe failed");
  const data = await response.json();
  if (
    data?.service !== "agentflow" ||
    data.status !== "ok" ||
    typeof data.version !== "string"
  )
    throw new Error("Invalid health response");
  return data;
}
