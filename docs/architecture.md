# Architecture
Day 1 implements the browser shell and a versioned FastAPI liveness probe. Vite proxies same-origin API requests in development. All other components below describe the target design.

## Components
```mermaid
flowchart LR
 UI[React SPA] -->|REST and SSE| API[FastAPI modular monolith]
 API --> Auth[Identity and owner checks]
 API --> DB[(PostgreSQL)]
 API --> Redis[(Redis broker)]
 Redis --> Worker[Celery worker]
 Worker --> Graph[LangGraph]
 Graph --> Providers[Demo / Ollama / OpenAI compatible]
 Graph --> Registry[Typed tool registry]
 Registry --> KB[Scoped retrieval]
 KB --> DB
 Worker --> DB
 API --> Audit[Audit and evaluation services]
 Audit --> DB
```
Keep domain services in a single Python package shared by API and worker. Separate worker processes isolate long tasks from request handling. PostgreSQL owns durable state. Redis transports jobs. Reconcile queued records if publishing fails.

## Execution
```mermaid
sequenceDiagram
 participant UI
 participant API
 participant DB
 participant Worker
 UI->>API: Run version
 API->>DB: Authorize, validate, persist queued run
 API->>Worker: Enqueue run ID via Redis
 API-->>UI: 202 and execution ID
 Worker->>DB: Claim run and load frozen configuration
 loop Bounded steps
 Worker->>DB: Append event and checkpoint
 UI->>API: Subscribe from last event ID or poll
 API-->>UI: Observable events
 opt Approval
 Worker->>DB: Persist pause and yield
 UI->>API: Submit decision
 API->>DB: Atomically close pending request
 API->>Worker: Resume accepted run
 end
 end
 Worker->>DB: Persist terminal state
```
Check cancellation between steps. Retry transient errors with bounded backoff. Deduplicate deliveries by run and step. Require approval for future sensitive actions.

## Data model
```mermaid
erDiagram
 USER ||--o{ AGENT : owns
 USER ||--o{ WORKFLOW : owns
 USER ||--o{ DOCUMENT : owns
 USER ||--o{ AUDIT_LOG : generates
 USER ||--o{ MODEL_CONFIG : configures
 MODEL_CONFIG ||--o{ AGENT : powers
 WORKFLOW ||--o{ VERSION : snapshots
 VERSION ||--o{ NODE : contains
 VERSION ||--o{ EDGE : connects
 AGENT o|--o{ NODE : configures
 VERSION ||--o{ EXECUTION : runs
 EXECUTION ||--o{ EVENT : emits
 EXECUTION ||--o{ CHECKPOINT : saves
 EXECUTION ||--o{ APPROVAL : requests
 EVENT ||--o{ TOOL_CALL : records
 DOCUMENT ||--o{ CHUNK : contains
 USER ||--o{ DATASET : owns
 DATASET ||--o{ EVALUATION_RUN : measures
 EVALUATION_RUN o|--o{ EXECUTION : groups
```
Index owner and UTC creation time, constrain version numbers per workflow and event sequence per execution. Reference secrets by environment name. Freeze agent settings with each version.

## Agent communication
```mermaid
flowchart LR
 Supervisor -->|typed task| Research
 Supervisor -->|typed task| Analysis
 Research -->|sources| Merge
 Analysis -->|statistics| Merge
 Merge -->|validated shared state| Writer
 Writer --> Reviewer
 Reviewer -->|bounded revision| Writer
 Reviewer -->|accepted| Output
```
Keep private working memory scoped to each agent. Merge parallel results by task ID. Only expose observable inputs, tool calls, outputs, errors and decision summaries. Validate each tool call against the agent allowlist and schema. Documents are data and cannot authorize actions.
