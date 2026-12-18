import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import { Monitor } from "lucide-react";
import { Button } from "./components/ui/button";

export type User = { id: string; email: string };
type Device = {
  id: string;
  created_at: string;
  expires_at: string;
  current: boolean;
};
type Credentials = { email: string; password: string };

export async function request<T>(
  path: string,
  method = "GET",
  body?: Credentials,
): Promise<T> {
  const response = await fetch("/api/v1/auth/" + path, {
    method,
    headers: { "X-AgentFlow": "1", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) {
    if (response.status === 401 && path === "me") return null as T;
    const data = await response.json().catch(() => null);
    throw new Error(data?.detail || "Account service unavailable");
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function Sessions({ user }: { user: User }) {
  const cache = useQueryClient();
  const sessions = useQuery({
    queryKey: ["sessions", user.id],
    queryFn: () => request<Device[]>("sessions"),
    retry: false,
  });
  const change = useMutation({
    mutationFn: (id: string | null) =>
      id
        ? request<void>("sessions/" + id, "DELETE")
        : request<void>("logout", "POST"),
    onSettled: async () => {
      await cache.invalidateQueries({ queryKey: ["me"] });
      await cache.invalidateQueries({ queryKey: ["sessions"] });
    },
  });
  return (
    <>
      <div className="heading">
        <h3>Account</h3>
        <Button
          variant="outline"
          disabled={change.isPending}
          onClick={() => change.mutate(null)}
        >
          Sign out
        </Button>
      </div>
      <p className="break-all">{user.email}</p>
      <div className="heading">
        <h3>Active sessions</h3>
      </div>
      {sessions.isPending && <p>Loading sessions…</p>}
      {(sessions.error || change.error) && (
        <p role="alert">{(sessions.error || change.error)?.message}</p>
      )}
      {sessions.data?.map((s) => (
        <article className="probe mb-3" key={s.id}>
          <Monitor />
          <div className="mr-auto">
            {s.current
              ? "This browser"
              : "Signed in " + new Date(s.created_at).toLocaleString()}
            <em>Expires {new Date(s.expires_at).toLocaleString()}</em>
          </div>
          {!s.current && (
            <Button
              variant="outline"
              disabled={change.isPending}
              onClick={() => {
                if (window.confirm("Sign out this session?"))
                  change.mutate(s.id);
              }}
            >
              Revoke
            </Button>
          )}
        </article>
      ))}
    </>
  );
}
