export type Definition = {
  name: string;
  description: string;
  role: string;
  system_prompt: string;
  provider: string;
  model: string;
  temperature: number;
  max_tokens: number;
  timeout_seconds: number;
  max_iterations: number;
  memory: "off" | "run";
  allowed_tools: string[];
  output_schema: Record<string, string>;
};
export type Saved = {
  id: string;
  revision: number;
  updated_at: string;
  definition: Definition;
};
export type Catalog = {
  templates: Definition[];
  tools: string[];
  sources: string[];
  providers: string[];
  available: string[];
};
export type Result = {
  provider: "demo";
  model: "demo-v1";
  inference: false;
  output: Record<string, string | number>;
};
export async function api<T>(
  path: string,
  method = "GET",
  body?: Definition | { text: string },
): Promise<T> {
  const response = await fetch("/api/v1/" + path, {
    method,
    headers: { "X-AgentFlow": "1", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(10000),
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw new Error(data?.detail || "Agent service unavailable");
  return data;
}
