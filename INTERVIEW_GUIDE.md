# Foundation interview notes
AgentFlow is a personal AI-assisted project for making multi-agent workflows inspectable. So far the working vertical slice connects a React workspace to a FastAPI health probe.

- **Why a modular monolith?** One application package can share validation and authorization between HTTP handlers and future workers. Extra services would add deployment boundaries before workload evidence justifies them.
- **Why validate responses in TypeScript?** Types are erased during compilation. The query checks the service name, status and version before displaying a healthy state.
- **How does liveness differ from readiness?** The handler proves that the process can serve a request. It cannot establish database or broker availability.
- **Which integration issue surfaced?** The installed Inter package lacked the imported latin.css entry. The production build exposed it, so the app now imports index.css. Chrome then verified the rendered shell against FastAPI.
- **How would you test a failure?** Return malformed JSON in a component test and stop the server during a manual refresh. Explain why the last successful check remains visible.
- **What remains unproven?** All model, execution, authorization and scalability claims. See the architecture proposal for future design choices.

Expand with measured results and the full interview set at release.

## Day 2
- **Why opaque sessions?** Each protected request checks an expiring digest in PostgreSQL, so revocation takes effect on the next request. This adds a database lookup.
- **Why two hashes?** User-chosen passwords use salted Argon2id. Random session tokens have 256 bits of input entropy and use a fast SHA-256 lookup digest.
- **Where does authorization happen?** The API derives the owner from the cookie, filters the session row by both ID and owner, and returns the same 404 for foreign and missing rows. The test uses three clients across two accounts.
- **Why did the original test select the wrong session?** PostgreSQL now() is stable within a transaction. Two test sessions shared a timestamp. Selecting the current flag made the test deterministic.
- **How are integration tests isolated?** API tests roll back a surrounding transaction. Chrome uses a temporary schema. Handling Uvicorn's re-raised termination signal let the server run cleanup during shutdown.

## Day 3
- **How do two editors avoid losing changes?** Both read the same revision. On save, the API locks the owned row, compares revisions and increments on success. The second edit sees a conflict. A transaction lock alone would still allow stale replacement.
- **Why JSONB?** The API reads a full configuration at once. Stable ownership and search fields remain relational. Pydantic validates the flexible settings, so future configuration changes need a compatibility plan.
- **What does the demo prove?** It verifies deterministic field mapping, input validation, authorization and the browser-to-database path. It measures no AI quality. The provider protocol keeps the route independent of the demo implementation.

## Day 4
- **Why store drafts and versions differently?** A draft can have dangling references. Version rows enforce valid endpoints and freeze the selected agents in a transaction.
- **Why check reachability and cycles separately?** A disconnected subgraph can be acyclic. A reachable subgraph can contain a cycle. Both checks take linear time in graph size.
- **What did visual testing reveal?** SVG sizing hid edges even though Chrome counted both paths. Correcting the edge layer and inspecting the actual screenshot exposed the difference between DOM presence and visibility.

## Day 5
- **Why compile a version?** Versions bind graph structure to the agent settings present at publication. The same version can still produce different live answers because models and sampling vary.
- **How does a branch work?** A condition records a true or false route in typed state. LangGraph uses that key to select an outgoing edge. Tests verify both paths after deleting the original agent.
- **What does 202 guarantee?** A database row exists and the API accepted work. Process failure can still interrupt the task. Durable delivery, reconciliation and idempotent recovery are separate concerns.

## Day 6
- **Why one LangGraph node per group?** Each worker receives an isolated input. TaskGroup provides concurrent execution and failure cancellation. A single join writes shared state, avoiding conflicting updates.
- **How did you verify concurrency?** A two-party barrier forces both test workers to enter before either returns. A second test verifies cancellation on failure. Each independent event loop needs its own barrier.
- **Does a stable merge make inference deterministic?** No. It fixes ordering and identity. Model outputs and provider scheduling can still vary.

## Day 7
- **Why use two stores?** Redis delivers IDs. PostgreSQL owns user authorization, snapshots, claims, attempts, results and tool metadata. A worker cannot trust a message to supply permissions.
- **How do you handle duplicate delivery?** Lock the execution before claiming, reject active or terminal duplicates and compare the attempt again before completing. A failed publish still leaves a commit-to-broker gap.
- **Why cooperative cancellation?** A database transition lets any API process invalidate work. Polling interrupts the local async graph without killing an unrelated task. External services may still finish.
