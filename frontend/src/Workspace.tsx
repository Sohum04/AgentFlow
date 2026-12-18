import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Layers } from "lucide-react";
import { Button } from "./components/ui/button";
import App from "./App";
import { request, type User } from "./Account";
export function Workspace() {
  const cache = useQueryClient();
  const user = useQuery({
    queryKey: ["me"],
    queryFn: () => request<User | null>("me"),
    retry: false,
    refetchInterval: 60000,
  });
  const [register, setRegister] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function submit(data: FormData) {
    setPending(true);
    setError("");
    try {
      const account = await request<User>(
        register ? "register" : "login",
        "POST",
        {
          email: String(data.get("email")),
          password: String(data.get("password")),
        },
      );
      await cache.cancelQueries({ queryKey: ["me"] });
      cache.removeQueries({ queryKey: ["sessions"] });
      cache.setQueryData(["me"], account);
      setRegister(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign-in failed");
    } finally {
      setPending(false);
    }
  }
  if (user.data) return <App key={user.data.id} user={user.data} />;
  return (
    <div
      className={
        "workspace auth " + (localStorage.theme === "light" ? "light" : "")
      }
    >
      <article>
        <div className="brand">
          <i>
            <Layers />
          </i>
          <b>AgentFlow</b>
        </div>
        {user.isPending ? (
          <p role="status">Checking session…</p>
        ) : user.isError ? (
          <>
            <p role="alert">Cannot connect to the account service.</p>
            <Button onClick={() => user.refetch()}>Retry</Button>
          </>
        ) : (
          <>
            <h1>{register ? "Create account" : "Sign in"}</h1>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                const data = new FormData(event.currentTarget);
                void submit(data);
              }}
            >
              <label>
                Email address
                <input
                  name="email"
                  type="email"
                  autoComplete="email"
                  maxLength={254}
                  required
                />
              </label>
              <label>
                Password
                <input
                  name="password"
                  type="password"
                  required
                  minLength={12}
                  maxLength={128}
                  autoComplete={register ? "new-password" : "current-password"}
                />
              </label>
              <p>Use 12–128 characters.</p>
              {error && <p role="alert">{error}</p>}
              <Button className="w-full" disabled={pending}>
                {pending
                  ? "Please wait…"
                  : register
                    ? "Create account"
                    : "Sign in"}
              </Button>
            </form>
            <Button
              variant="ghost"
              className="w-full"
              disabled={pending}
              onClick={() => {
                setError("");
                setRegister(!register);
              }}
            >
              {register ? "Back to sign in" : "Create an account"}
            </Button>
          </>
        )}
      </article>
    </div>
  );
}
