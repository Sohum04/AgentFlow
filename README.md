# ◈ AgentFlow
**Intelligent agents. Connected workflows.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB) ![React](https://img.shields.io/badge/React-19-087EA4) ![License](https://img.shields.io/badge/License-MIT-7454DE)

A personal, AI-assisted engineering project by Sohum Lad exploring how teams can build and inspect multi-agent workflows. The first milestone delivers a responsive workspace and live API diagnostics. Workflow editing, inference, persistence and evaluation are planned. No evaluation results exist yet.

![Day 1 workspace connected to the local API](screenshots/overview.png)

## Try it on macOS
Use Python 3.13, Node 24 and npm 11. Run both terminals from the repository root. No API key or Docker installation is required.

```sh
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --strictPort
```

Open [Overview](http://127.0.0.1:5173). Use ⌘K or Ctrl+K to navigate. Switch themes and reload to check persistence. Stop the API and click Refresh to see the failure state. The 30-second probe reports process liveness only. Swagger is at [API docs](http://127.0.0.1:8000/docs).

```sh
curl -fsS http://127.0.0.1:8000/api/v1/health
```

Optionally copy .env.example to .env at the root and set API_TARGET to a trusted local API origin before starting Vite. The development proxy handles /api, /docs and /openapi.json. A production host would need equivalent routing. Keep both servers local. Authentication and Docker Compose are pending.

## Architecture
```mermaid
flowchart LR
 Browser[React + Tailwind + TanStack Query] --> Vite
 Vite -->|GET /api/v1/health| FastAPI
 FastAPI -->|Pydantic JSON| Browser
```
[Component, execution, data and communication diagrams](docs/architecture.md) detail the planned modular monolith. For example, the proposed research workflow will delegate source retrieval, writing and review to separate agents.

## Verification
From backend with the virtual environment active, run

```sh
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

Playwright starts both local servers or reuses running instances. Set CAPTURE=1 for an updated screenshot. GitHub Actions checks both packages upon push and pull request. See [progress](PROGRESS.md) for actual run status.

## Project notes
Read the [roadmap](DEVELOPMENT_PLAN.md), [contribution guide](CONTRIBUTING.md) and [security notes](SECURITY.md). Released under the [MIT license](LICENSE).
