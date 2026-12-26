# ◈ AgentFlow
**Intelligent agents. Connected workflows.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB) ![React](https://img.shields.io/badge/React-19-087EA4) ![License](https://img.shields.io/badge/License-MIT-7454DE)

A personal, AI-assisted engineering project by Sohum Lad exploring how teams can build and inspect multi-agent workflows. The current app includes account registration, sign-in, a protected workspace, revocable sessions, reusable agents, PostgreSQL persistence and API diagnostics. The visual editor saves drafts and versioned graphs. LangGraph runs sequential, conditional and parallel paths using frozen agent settings. No evaluation results exist yet.

![Authenticated test workspace connected to the local API](screenshots/overview.png)

## Try it on macOS
Use Python 3.13, Node 24 and npm 11. Run all three terminals from the repository root. No API key or Docker installation is required. On Apple Silicon install the pinned development PostgreSQL 17.12 binary once, then start the private cluster. The npm distribution is a beta wrapper. To use your own PostgreSQL instead, skip these two commands and configure DATABASE_URL and COOKIE_SECURE in the root .env as described in .env.example.

```sh
npm install --prefix .runtime --save-exact @embedded-postgres/darwin-arm64@17.12.0-beta.19
sh scripts/postgres.sh start
```

The database persists under .runtime/pgdata. Stop it from the repository root with `sh scripts/postgres.sh stop`. Start it again before running the API or tests. For Redis, install once using the project-local source build (requires Apple command line tools), then start the private broker each session. An existing private Redis server configured via REDIS_URL can replace these steps.

```sh
sh scripts/redis.sh install
sh scripts/redis.sh start
```

Stop Redis with `sh scripts/redis.sh stop` after stopping workers. In the first terminal run

```sh
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --strictPort
```

In a third terminal start a Celery worker. Use the same root .env or exported settings in API and worker shells, including model allowlists. The local solo pool runs one workflow at a time. Parallel agent calls within a workflow still use asyncio.

```sh
cd backend
source .venv/bin/activate
celery -A app.worker:celery worker --pool=solo --loglevel=INFO
```

Create an account with a 12–128 character password at [AgentFlow](http://127.0.0.1:5173). Open Settings to inspect sessions, revoke another login or sign out. Use ⌘K or Ctrl+K to navigate. Switch themes and reload to check persistence. Stop the API and click Refresh to see the failure state. The 30-second probe reports process liveness only. Swagger is at [API docs](http://127.0.0.1:8000/docs).

```sh
curl -fsS http://127.0.0.1:8000/api/v1/health
```

Optionally copy .env.example to .env at the root and set API_TARGET to a trusted local API origin before starting Vite. The development proxy handles /api, /docs and /openapi.json. A production host would need equivalent routing. Keep both servers local. Docker Compose is pending. Read [security assumptions](SECURITY.md) before changing network settings.

## Build a workflow
Open **Workflows → New workflow**. Add a Prompt, enter its prompt text and connect Start → Prompt → End using the handles or the **Connect to** menu. Click **Validate**, then **Create version**. Use **Save draft** to keep unfinished work. Stored versions are read-only. Loading one copies its graph into the editor. Saving again uses current agent references.

![Workflow editor in Chrome](screenshots/workflows.png)

Drag or click toolbar nodes. Select a node to rename, configure, duplicate or remove it. Click a connection in the inspector to remove it. Conditions require distinct true and false destinations. Parallel steps require two to four Agent workers with one common destination. The editor supports 50 undo steps. JSON files contain graph definitions and agent IDs, excluding agent snapshots. Imported graphs need validation before versioning.

Under /api/v1/workflows, GET lists drafts (offset, 21 rows including lookahead), POST creates, POST /validate checks a graph, GET /{id} reads, PUT /{id}?revision=N replaces, POST /{id}/versions?revision=N snapshots and GET /{id}/versions/{number} retrieves the graph. Use the same session and write header as the agent API. Graphs are limited to 100 nodes, 200 edges and 1 MiB per write. Cycles are unsupported. See the supported execution subset below.

## Run a version
Open **Run saved version**, choose the version, enter some text and click **Run workflow**. The editor polls for the result and displays the visited nodes, branch decisions, model identifiers and final output. Save a new version to include draft changes.

![Actual browser test of a prompt-only version](screenshots/run.png)

- Start and Input use the supplied text. A Prompt substitutes `{{input}}` or appends the input on a new line. Prompt steps format text without a model call.
- Agent uses the version snapshot. Demo produces the configured deterministic mapping and passes serialized JSON onward. Live providers return validated JSON with a single text field and pass that text onward. The field mapping editor applies to demo only.
- Condition performs a case-insensitive substring match against current text. Output and End preserve the latest result. Transform and Approval nodes block execution before dispatch.
- Try Start → Condition → Prompt → End with a second Condition → End edge. Set the condition to `urgent`, route true to Prompt and false directly to End. Set the prompt to `Review: {{input}}`. Compare `urgent request` with `routine request`.
- Authenticated POST `/api/v1/workflows/{id}/versions/{number}/run` with the write header and `{"text":"hello"}` returns 202 and an execution ID. GET `/api/v1/executions/{id}` returns owner-scoped status, finish time, result and sanitized error. Keep the ID to retrieve it after navigation.

### Try a queued tool workflow

Save a Data Analyst agent from the templates. Connect Start → Tool → End. In Tool settings choose the authorizing agent and calculator. Create a version and run `(120 - 90) / 120 * 100`. Expect `25.0`. The worker uses the saved agent's tool permissions without calling a model.

![Calculator result through Celery](screenshots/tool.png)

| Tool | Workflow input |
| --- | --- |
| calculator | Numbers, parentheses, unary minus and + - * / |
| csv | Header and matching rows |
| json | JSON to parse and serialize |
| statistics | JSON list of finite numbers |
| text | Plain text to trim and remove blank lines |
| pdf | Base64 of a small unencrypted PDF of up to five pages |
| report | Text to wrap in a Markdown report |
| datetime | Any nonempty input, returns current UTC time |

The existing 4,000-character state limit applies to both input and output, so inline PDFs must be tiny. Knowledge retrieval and document uploads are pending. The registry only runs explicitly configured Tool nodes. Each Tool node stores the authorizing agent ID and tool name in its value. Reconfigure old Tool nodes and publish a new version before running them.

The runner polls queued, running and retrying states. **Cancel run** sends an authenticated POST to /api/v1/executions/{id}/cancel. Cancellation is terminal in PostgreSQL. In-flight work stops cooperatively. Transient provider failures can replay the entire graph up to three attempts with one and two second backoffs. Each attempt has a 120 second deadline. Replays can repeat model charges. If a run stays queued, check the worker and Redis settings.

### Try supervisor and worker collaboration
Create Research, Planning and Supervisor agents from the templates. The demo defaults need no model. In a new workflow connect the following nodes. Use distinct Agent nodes and choose their saved agents in the inspector.

```mermaid
flowchart LR
 Start --> Team[Parallel]
 Team --> Research
 Team --> Planning
 Research --> End
 Planning --> End
```

Select Parallel and choose the Supervisor agent. Save a version and run it with `Compare launch options`. Expand each worker's details to see its assigned task and structured response. Choose Shared input instead to send the same input to both workers. For a written synthesis, route both workers to the same live report writer agent, then connect it to End.

![Browser test with deterministic supervisor and worker agents](screenshots/team.png)

Each worker must have a single incoming connection and one exit to the shared destination. The final mapping uses worker node IDs as keys and response strings as values. The whole merged JSON must fit the 4,000-character state limit. Keep responses short. If one branch fails the group fails. Runs have a 120-second deadline.

The deterministic supervisor builds role-based assignments. A live supervisor generates a validated task list in connection order. To exercise the live group with the model below, run the optional test command with `tests/test_collaboration.py::test_local_team` as the test path.

### Optional local inference
Start Ollama with `ollama serve` and choose an installed model from `ollama list`. Set OLLAMA_MODELS in the root .env to its exact tag, then restart the API. Create an Ollama agent with that tag, add it between Start and End, create a version and run it. Use only locally installed models for offline operation. The optional test from backend with the virtual environment activated is

```sh
OLLAMA_MODELS=qwen2.5-coder:1.5b TEST_OLLAMA=qwen2.5-coder:1.5b python -m pytest tests/test_inference.py
```

For an OpenAI-compatible server, set OPENAI_BASE_URL including the API prefix (usually /v1), OPENAI_MODELS and optionally OPENAI_API_KEY on the server. Model allowlists use exact comma-separated names without spaces. Chat completions must support JSON mode. External calls may incur charges. Tests mock this adapter. The local Ollama adapter was exercised with qwen2.5-coder:1.5b. These are integration checks, not model quality scores.

## Try an agent
Open **Agents → Agent templates**, select **Research Agent**, review its configuration and choose **Create agent**. Select **Test**, enter `Three sample words` and run the deterministic demo. The structured output includes `word_count: 3`, the saved role and the trimmed text. Edit the mapping to `{"length":"character_count"}` and repeat to get `{"length":18}`.

![Eight agent templates in the authenticated workspace](screenshots/agent-templates.png)

The demo checks input and output wiring locally. It returns `inference: false` and performs no reasoning, model calls, memory writes or tool execution. Live inference is available through versioned workflows. The standalone agent test is demo-only. Never paste credentials into prompts or model fields.

## Agent API
All paths below are relative to /api/v1. Use a session cookie and include `X-AgentFlow: 1` on writes.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /providers | Templates, tools, output sources and available providers |
| GET | /agents?q=research&offset=0&limit=12 | Search owned agents by name, up to 50 per page |
| POST | /agents | Create from a definition, such as a catalog template |
| GET | /agents/{id} | Read definition and revision |
| PUT | /agents/{id}?revision=1 | Replace definition if the revision still matches |
| POST | /agents/{id}/duplicate | Create an independent copy |
| POST | /agents/{id}/test | Test a demo definition with a JSON body such as `{"text":"Three sample words"}` |
| DELETE | /agents/{id}?revision=1 | Delete the matching revision |

Output mappings support 1–12 named fields sourced from input, role, provider, word_count, line_count or character_count. This restricted mapping does not accept arbitrary JSON Schema or executable expressions. A stale revision returns 409. Reload the current definition before editing again.

## Account API
Readiness at /api/v1/ready checks the database schema. Under /api/v1/auth, POST /register and /login accept email and password JSON and issue an HttpOnly cookie. Send that cookie for GET /me and GET /sessions. DELETE /sessions/{session_id} revokes an owned session. POST /logout signs out. Every write requires the header `X-AgentFlow: 1`. Use the browser UI for the complete flow. Swagger documents the routes, but its default requests omit the custom header.

## Architecture
```mermaid
flowchart LR
 Browser[React + Tailwind + TanStack Query] --> Vite
 Vite -->|GET /api/v1/health| FastAPI
 FastAPI -->|SQLAlchemy and psycopg| DB[(PostgreSQL)]
 FastAPI -->|Pydantic JSON| Browser
```
[Component, execution, data and communication diagrams](docs/architecture.md) detail the planned modular monolith. For example, the proposed research workflow will delegate source retrieval, writing and review to separate agents.

## Verification
From backend with the virtual environment active, run

```sh
alembic check
ruff check app tests
ruff format --check app tests
mypy --strict app tests
python -m pytest -q
```

From frontend with Chrome installed, run

```sh
npm run lint
npm test
npm run build
npm run e2e
```

Playwright requires Redis and starts a dedicated Celery queue and separate servers on ports 8011 and 5181 and migrates a temporary test schema. Run only against a development or test database. Set CAPTURE=1 for an updated screenshot. GitHub Actions checks both packages upon push and pull request. See [progress](PROGRESS.md) for actual run status.

## Project notes
Read the [roadmap](DEVELOPMENT_PLAN.md), [contribution guide](CONTRIBUTING.md) and [security notes](SECURITY.md). Released under the [MIT license](LICENSE).
