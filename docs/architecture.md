# Architecture
Days 1–2 implement the shell, API probes, PostgreSQL persistence for users, sessions and audit events, and account authorization. Vite proxies same-origin API requests in development. All other components below describe the target design.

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
 USER ||--o{ SESSION : authenticates
 USER ||--o{ AGENT : owns
 USER ||--o{ WORKFLOW : owns
 USER ||--o{ DOCUMENT : owns
 USER o|--o{ AUDIT_LOG : generates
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

## Implemented account flow
```mermaid
sequenceDiagram
 participant Browser
 participant API
 participant PostgreSQL
 Browser->>API: Login with email and password
 API->>PostgreSQL: Load user by canonical email
 API->>API: Verify Argon2id and generate opaque token
 API->>PostgreSQL: Commit digest, expiry and audit event
 API-->>Browser: Account and HttpOnly cookie
 Browser->>API: Revoke session by UUID
 API->>PostgreSQL: Resolve unexpired digest and lock target by UUID and owner
 alt Owned
 API->>PostgreSQL: Delete session and record audit event
 API-->>Browser: 204
 else Absent or foreign
 API-->>Browser: 404
 end
```
Server-side sessions trade a database lookup per protected request for straightforward revocation. An unauthenticated request gets 401. Use the active session's user ID when adding future owner-scoped resources.

## Day 3 · implemented agents
Agents belong to users through a cascading foreign key. Name, owner, revision and timestamps are relational columns. The configuration is a PostgreSQL JSONB document checked by the same strict Pydantic definition on writes and reads. This keeps the editable settings together while allowing independent indexing of identity fields. Configuration shape changes will require migration or backward-compatible defaults.

Updates and deletes lock the owned row before comparing the caller's revision. Conflicting edits return 409. Duplication creates a separate snapshot. Audit entries for mutations share the database transaction. Future workflow versions will need their own frozen snapshots.

The provider protocol accepts a definition and a typed text input. Only the deterministic implementation is registered. The registry rejects unavailable providers before dispatch. No network client or tool runner is involved. The eventual inference layer will require a broader output contract than the current demo result type.

## Day 4 · workflow persistence
React Flow renders typed steps. A per-editor Zustand store retains up to 50 previous graphs. The editor loads on demand. Incomplete drafts remain JSONB so disconnected or unfinished graphs can be saved. On version creation the API locks the owned workflow, checks the revision, revalidates references and snapshots agent configurations alongside normalized nodes and edges in one transaction. Composite foreign keys keep edge endpoints in the same version.

Validation walks forward from Start and uses topological sorting to reject cycles. With one End, no cycles and required exits on every other node, every reachable path terminates at End. Validation checks graph structure only. Execution semantics and runtime tool authorization are future work.

## Day 5 · implemented sequential execution
```mermaid
sequenceDiagram
 Browser->>FastAPI: Submit input and version
 FastAPI->>PostgreSQL: Check owner and load frozen graph
 FastAPI->>LangGraph: Compile supported nodes and conditional edges
 FastAPI->>PostgreSQL: Store running execution
 FastAPI-->>Browser: 202 and execution ID
 FastAPI->>LangGraph: Invoke in background task
 LangGraph->>Provider: Dispatch agent using frozen config
 Provider-->>LangGraph: Validated output
 FastAPI->>PostgreSQL: Store terminal result or sanitized error
 Browser->>FastAPI: Poll by execution ID
```
The in-process task has its own database session for completion. A process-local semaphore permits four outstanding runs. A 120 second deadline and 105-step recursion limit bound execution. Text passed between nodes is capped at 4000 characters. The API rejects unsupported nodes on any path before starting. No durable queue or intermediate recovery exists yet. A server crash can leave a running row unfinished. Celery and streaming remain future milestones.

## Day 6 · parallel collaboration
A Parallel node stores an optional supervisor agent ID in its value. Validation enforces two to four direct Agent workers with no other inputs and one common downstream node. Version creation snapshots every referenced agent using the existing owner-scoped lookup. Rechecking the shape during compilation also protects previously saved versions.

LangGraph represents the group as one async node. A supervisor can generate exactly one task per worker in edge order. Pydantic validates live assignments before dispatch. The planner cannot choose additional workers. Each worker gets a private input derived from the same objective. Python TaskGroup waits for all calls and cancels unfinished siblings on failure. The join constructs a fresh mapping keyed by node ID in edge order. LangGraph receives one state update and invokes the next step once. A downstream agent can synthesize the combined results.

Worker trace entries contain the group ID, delegated task, provider, model and observable result. The application bounds concurrency to four workers per group and four active runs per process. Providers may queue requests internally. There are no recursive delegation loops.

## Day 7 · Redis and Celery
The in-process Day 5 task is replaced by a Celery worker. PostgreSQL stores the lifecycle and tool-call metadata. The API authenticates the owner, checks compilation, commits a queued execution and publishes its UUID as JSON. The worker loads the frozen graph and permissions again. Tests use a rollback transaction with a direct dispatch override. Playwright runs a real worker on a distinct queue with a temporary schema.

```mermaid
stateDiagram-v2
 [*] --> queued
 queued --> running
 queued --> failed
 queued --> cancelled
 running --> retrying
 retrying --> running
 retrying --> cancelled
 running --> cancelled
 running --> succeeded
 running --> failed
```

Row locks serialize claims. Attempt numbers prevent stale completions from replacing newer results. The worker checks cancellation approximately every 400 ms during execution and checks again before writing. Transient transport errors, timeouts and HTTP 429/502/503/504 trigger bounded replay. Retry sleeps occupy a worker slot. Redis visibility is 180 seconds with late acknowledgement. A redelivery can reclaim a running attempt older than 135 seconds. This is best-effort recovery. A crash between commit and publish or a lost early redelivery can strand a run. There is no transactional outbox or periodic reconciler. Operators can cancel and resubmit. Exactly-once effects are not guaranteed.
