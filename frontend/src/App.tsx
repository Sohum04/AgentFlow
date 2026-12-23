import { lazy, Suspense } from "react";
const Workflows = lazy(() =>
  import("./Workflows").then((m) => ({ default: m.Workflows })),
);
import { Agents } from "./Agents";
import { Sessions, type User } from "./Account";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Layers,
  LayoutDashboard,
  Workflow,
  Bot,
  Blocks,
  Terminal,
  History,
  Database,
  ChartNoAxesCombined,
  ListChecks,
  Settings,
  BookOpen,
  PanelLeft,
  Search,
  Sun,
  Moon,
  Bell,
  ArrowUpRight,
  ArrowRight,
  RefreshCw,
  Server,
  CodeXml,
  FileJson,
  GitBranch,
  Box,
  X,
  LockKeyhole,
  Activity,
} from "lucide-react";
import { Button } from "./components/ui/button";
import { checkHealth } from "./api";
const routes = [
  ["Overview", LayoutDashboard, 1],
  ["Workflows", Workflow, 4],
  ["Agents", Bot, 3],
  ["Templates", Blocks, 11],
  ["Playground", Terminal, 9],
  ["Executions", History, 10],
  ["Knowledge", Database, 8],
  ["Evaluations", ListChecks, 12],
  ["Analytics", ChartNoAxesCombined, 12],
  ["Settings", Settings, 1],
  ["Documentation", BookOpen, 1],
] as const;
const resources = [
  ["API explorer", "Try the health endpoint in Swagger UI.", CodeXml, "/docs"],
  [
    "OpenAPI schema",
    "Inspect the API contract as JSON.",
    FileJson,
    "/openapi.json",
  ],
  [
    "Health endpoint",
    "View the raw service response.",
    Activity,
    "/api/v1/health",
  ],
] as const;
function Illustration() {
  return (
    <div className="diagram" aria-hidden>
      <svg
        viewBox="0 0 400 220"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      >
        <path
          d="M0 110H80C130 110 90 45 145 45H205Q240 45 240 110M80 110C130 110 90 175 145 175H205Q240 175 240 110H400"
          strokeDasharray="5 5"
        />
        <path d="M0 110H400" />
      </svg>
      {[GitBranch, Bot, Database, Layers, Box].map((Icon, i) => (
        <span key={i}>
          <Icon />
        </span>
      ))}
    </div>
  );
}
export default function App({ user }: { user: User }) {
  const [compact, collapse] = useState(false);
  const [light, theme] = useState(() => localStorage.theme === "light");
  const [page, setPage] = useState("Overview");
  function go(next: string) {
    if (
      next !== page &&
      window.dispatchEvent(
        new Event("agentflow:navigate", { cancelable: true }),
      )
    )
      setPage(next);
  }
  const [modal, show] = useState("");
  const [query, search] = useState("");
  const health = useQuery({
    queryKey: ["health"],
    queryFn: checkHealth,
    retry: false,
    refetchInterval: 30000,
  });
  const status = health.isFetching
    ? "Checking"
    : health.isError
      ? "Unavailable"
      : health.data
        ? "Healthy"
        : "Waiting";
  const palette = () => {
    search("");
    show("Search workspace");
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        palette();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const toggle = () => {
    localStorage.theme = light ? "dark" : "light";
    theme(!light);
  };
  const themeButton = (
    <Button variant="ghost" aria-label="Toggle theme" onClick={toggle}>
      {light ? <Moon /> : <Sun />}
    </Button>
  );
  const matches = routes.filter(
    ([name, , day]) =>
      day <= 4 && name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <div
      className={
        "workspace " + (light ? "light " : "") + (compact ? "compact" : "")
      }
    >
      <aside>
        <div className="brand">
          <i>
            <Layers />
          </i>
          <b>AgentFlow</b>
        </div>
        <nav aria-label="Workspace">
          {routes.map(([name, Icon, day], index) => (
            <div key={name}>
              {[0, 5, 9].includes(index) && (
                <small>
                  {index === 0
                    ? "Workspace"
                    : index === 5
                      ? "Operations"
                      : "Support"}
                </small>
              )}
              <button
                title={day <= 4 ? name : name + " · Planned for Day " + day}
                aria-label={name}
                disabled={day > 4}
                aria-current={page === name ? "page" : undefined}
                onClick={() => go(name)}
              >
                <Icon />
                <span>{name}</span>
                {day > 4 && <LockKeyhole className="ml-auto !size-3.5" />}
              </button>
            </div>
          ))}
        </nav>
        <div className="profile">
          <i>{user.email.slice(0, 2).toUpperCase()}</i>
          <span className="truncate" title={user.email}>
            {user.email}
            <em>Personal workspace</em>
          </span>
        </div>
      </aside>
      <section className="flex-1 min-w-0">
        <header>
          <Button
            variant="ghost"
            aria-label="Collapse sidebar"
            aria-pressed={compact}
            onClick={() => collapse(!compact)}
          >
            <PanelLeft />
          </Button>
          <span className="crumb">
            Workspace <span>/</span>
          </span>
          {page}
          <Button
            className="ml-auto"
            variant="ghost"
            aria-label="Search workspace"
            onClick={palette}
          >
            <Search />
            <span className="hidden sm:inline">Search</span>
            <kbd className="hidden sm:inline">⌘ K</kbd>
          </Button>
          {themeButton}
          <Button
            variant="ghost"
            aria-label="Notifications"
            onClick={() => show("Notifications")}
          >
            <Bell />
          </Button>
          <Button
            variant="ghost"
            aria-label="Workspace settings"
            onClick={() => go("Settings")}
          >
            <Settings />
          </Button>
        </header>
        <main>
          <h1>{page}</h1>
          {page === "Overview" && (
            <>
              <article className="hero">
                <div className="relative z-10">
                  <small>
                    <Layers /> AgentFlow · Foundation
                  </small>
                  <h2>
                    Intelligent agents.
                    <br />
                    <strong>Connected workflows.</strong>
                  </h2>
                  <Button onClick={() => go("Documentation")}>
                    View documentation <ArrowRight />
                  </Button>
                </div>
                <Illustration />
              </article>
              <div className="heading">
                <h3>System status</h3>
                <Button
                  variant="ghost"
                  disabled={health.isFetching}
                  onClick={() => health.refetch()}
                >
                  <RefreshCw
                    className={health.isFetching ? "animate-spin" : ""}
                  />
                  Refresh
                </Button>
              </div>
              <article className="probe">
                <i>
                  <Server />
                </i>
                <div>
                  AgentFlow API<em>GET /api/v1/health</em>
                </div>
                <div className="meta">
                  Version<em>{health.data?.version ?? "—"}</em>
                </div>
                <div className="meta">
                  Last success
                  <em>
                    {health.dataUpdatedAt
                      ? new Date(health.dataUpdatedAt).toLocaleTimeString()
                      : "—"}
                  </em>
                </div>
                <span role="status" className={status}>
                  {status}
                </span>
              </article>
              {health.isError && (
                <p role="alert">
                  Cannot reach a valid AgentFlow API. Check the backend and
                  retry.
                </p>
              )}
            </>
          )}
          {page === "Workflows" ? (
            <Suspense fallback={<p>Loading editor…</p>}>
              <Workflows user={user.id} />
            </Suspense>
          ) : page === "Agents" ? (
            <Agents userId={user.id} />
          ) : page === "Settings" ? (
            <>
              <article className="probe">
                <div>
                  Appearance
                  <em>
                    {light ? "Light" : "Dark"} theme · saved on this device
                  </em>
                </div>
                {themeButton}
              </article>
              <Sessions user={user} />
            </>
          ) : (
            <>
              <div className="heading">
                <h3>Developer resources</h3>
              </div>
              <div className="grid gap-4 lg:grid-cols-3">
                {resources.map(([name, desc, Icon, url]) => (
                  <a key={url} href={url} target="_blank" rel="noreferrer">
                    <div className="flex justify-between items-center">
                      <i>
                        <Icon />
                      </i>
                      <ArrowUpRight />
                    </div>
                    <h4>{name}</h4>
                    <p>{desc}</p>
                  </a>
                ))}
              </div>
              <p className="note">
                <LockKeyhole /> Locked modules are planned for later milestones.
              </p>
            </>
          )}
        </main>
      </section>
      <Dialog.Root
        open={!!modal}
        onOpenChange={(open) => {
          if (!open) show("");
        }}
      >
        <Dialog.Overlay className="overlay" />
        <Dialog.Content aria-describedby={undefined}>
          <Dialog.Title>{modal}</Dialog.Title>
          <Dialog.Close aria-label="Close">
            <X />
          </Dialog.Close>
          {modal === "Notifications" ? (
            <p>API status · {status}</p>
          ) : (
            <>
              <input
                aria-label="Find a page"
                placeholder="Find a page…"
                value={query}
                onChange={(e) => search(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && matches.length) {
                    go(matches[0][0]);
                    show("");
                  }
                }}
              />
              {matches.map(([name, Icon]) => (
                <Button
                  key={name}
                  variant="ghost"
                  onClick={() => {
                    go(name);
                    show("");
                  }}
                >
                  <Icon />
                  {name}
                </Button>
              ))}
              {!matches.length && <p>No available pages match.</p>}
            </>
          )}
        </Dialog.Content>
      </Dialog.Root>
    </div>
  );
}
