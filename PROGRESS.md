# Progress
## Day 1 · 2026-12-17
Empty directory nested in another repository. Initialized an independent main branch. Python 3.13 available alongside default 3.7. Node 23.1, npm 11.6, Git 2.39, gh 2.107, arm64, eight cores, 8 GiB RAM. Docker absent. Initial gh check signed out.

### Verified locally
- React workspace, navigation, light and dark modes, developer links, real FastAPI probe and browser screenshot.
- Two pytest tests, three Vitest tests and one Chrome Playwright test passed. Ruff, mypy, ESLint, Prettier, TypeScript and Vite build passed.
- Node 24.24.0 installed in ignored .runtime because Node 23 was outside test tooling support. From root use `export PATH="$PWD/.runtime/node_modules/.bin:$PATH"`.
- Local development only. No authentication, models, workflows, metrics or Docker setup.

### Day 1 publication
Published [Sohum04/AgentFlow](https://github.com/Sohum04/AgentFlow) on main. Both jobs passed in the [initial Actions run](https://github.com/Sohum04/AgentFlow/actions/runs/50017514244). Updated the checkout and runtime setup actions after GitHub reported Node 20 deprecation warnings. Day 2 requires explicit authorization.

## Day 2 · 2026-12-18
- Installed PostgreSQL 17.12 locally under ignored .runtime. The private cluster uses a peer-authenticated socket. Start with `sh scripts/postgres.sh start`. Applied and reversed the initial migration on an empty cluster, reapplied it and checked schema drift.
- Added users, sessions, audit events, API readiness, registration, login, protected workspace, session inspection, revocation and logout. See SECURITY.md for local-only assumptions and remaining limitations.
- Five backend tests passed in both cookie modes. Three frontend tests and one Chrome flow passed. Verified zero account and temporary-schema residue after fixing browser shutdown cleanup. Ruff, strict mypy, pip check, ESLint, Prettier, TypeScript and production build passed.
- CI now provisions PostgreSQL and checks migrations. See [Actions](https://github.com/Sohum04/AgentFlow/actions/workflows/ci.yml) for the result associated with each push.
- Next milestone is Day 3 agent management. Wait for explicit authorization.

## Day 3 · 2026-12-19
- Migrated PostgreSQL to 022bbfa4f787. Added owner-scoped agent CRUD, duplication, search, pagination, mutation auditing and stale revision protection.
- Added Agents navigation, a configuration editor, eight templates and an explicitly deterministic test screen. Ollama and OpenAI-compatible entries only store settings. Tool permissions, memory and model limits are inactive until execution support. The output contract is a bounded field mapping.
- Nine backend tests, five frontend tests and two Chrome tests passed locally. The agent browser flow covers template creation, persistence after reload, editing, demo results, duplication, deletion and mobile width. Captured screenshots/agent-templates.png from a disposable test account.
- Next milestone is Day 4 visual workflow editing. Wait for explicit authorization.

## Day 4 · 2026-12-23
- Applied 0d543d37c461. Added 11 node types, configuration, connection editing, minimap, bounded history, JSON transfer, owner-scoped drafts, validation and version snapshots. See README for preview instructions.
- Verified 12 backend, 6 frontend and 3 Chrome tests. Schema drift check, strict mypy, Ruff, ESLint, Prettier, TypeScript, production build and npm audit passed. Updated jsdom for the parse5 advisory. Captured screenshots/workflows.png.
- Editing only. Version loading restores graph references, so deleted agents must be replaced before creating another version. Next milestone is Day 5 LangGraph orchestration, pending authorization.

## Day 5 · 2026-12-23
- Applied c8308f6da2b6. Compiled sequential and conditional LangGraph versions, added frozen agent dispatch, bounded in-process background execution, result persistence and browser polling.
- Passed 16 backend tests including an opt-in Ollama qwen2.5-coder:1.5b check, 6 frontend tests and 3 Chrome flows. OpenAI-compatible HTTP was mocked. Ruff, mypy, pip check, schema drift, ESLint, Prettier and production build passed. See README for preview and provider settings.
- No parallel, tool, transform or approval execution. In-process work does not survive restart. Live output uses a fixed text envelope. Next is Day 6 collaboration, pending explicit authorization.

## Day 6 · 2026-12-24
- Implemented supervisor delegation, parallel shared-input mode, ordered worker results, strict fork/join validation and worker details in saved runs. No database migration required.
- Passed 22 backend tests including two opt-in local Ollama tests using qwen2.5-coder:1.5b, six frontend tests and four Chrome flows. Ruff, formatting, strict mypy, pip check, Alembic drift, ESLint, Prettier and production build passed. See README for preview instructions.
- A group supports two to four direct workers and a common join. Merged state is limited to 4,000 characters. Jobs remain in-process. Day 7 tools and background processing require explicit authorization.

## Day 7 · 2026-12-26
- Applied 0cf46f1ef828 and built project-local Redis 7.2.13. Added Celery dispatch, cancellation, bounded replay, tool permissions, subprocess limits and tool call records. See README for three-terminal startup.
- Passed 26 backend tests including two opt-in Ollama checks, six frontend tests and five Chrome flows with a separate Redis queue and Celery worker. The calculator flow returned 25.0. macOS rejected the data segment limit, so the child uses CPU and wall limits with an additional address space cap on Linux.
- Retry and cancellation tests use controlled delivery. Failure recovery is best effort. Inline PDFs are limited by workflow state size. Next is Day 8 knowledge and retrieval, pending explicit authorization.
