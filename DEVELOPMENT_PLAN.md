# AgentFlow development plan
Days are milestones across real sessions. Carry incomplete work forward with reasons. Only proceed to the next milestone on explicit request.

1. **Foundation** — Inspect environment, initialize monorepo and GitHub, document architecture, set up frontend, backend, design system, shell, health endpoint and initial tests.
2. **Database and authentication** — Configure PostgreSQL, SQLAlchemy models and Alembic migrations. Implement and test authentication and resource authorization.
3. **Agent management** — Agent CRUD API, configuration UI, provider abstraction, deterministic demo provider and agent templates.
4. **Visual workflow editor** — React Flow, custom nodes, configuration panels, persistent workflow definitions and graph validation.
5. **LangGraph orchestration** — Compile workflows, execute sequential and conditional paths, integrate configurable LLM providers and test graph execution.
6. **Multi-agent collaboration** — Supervisor and workers, parallel execution, shared state, bounded execution and collaboration tests.
7. **Tools and background processing** — Secure tool registry, Redis, Celery, asynchronous execution, retries, cancellation and worker tests.
8. **Knowledge and RAG** — Upload, extract and chunk documents, embed and retrieve with citations and test relevance.
9. **Playground and approvals** — Agent playground, response streaming, approval nodes, durable pause and resume tests.
10. **Execution monitoring** — Stream events, build timeline, node status visualization, logs and monitoring dashboard.
11. **Workflow templates** — Research, business data, document intelligence, code review and business strategy with sample data, documents and verified example executions.
12. **Evaluation and analytics** — Datasets, structured metrics, model comparison, analytics dashboard and documented evaluation runs.
13. **Security, testing and infrastructure** — Review auth, tool permissions and prompt injection defenses. Complete integration and end-to-end coverage, Docker and GitHub Actions.
14. **Polish and release** — Review UI and accessibility, fix defects, capture screenshots, finish documentation, verify clean install and full tests, prepare interview guide. Release v1.0.0 only after acceptance.

Acceptance requires a local working app, agent configuration, validated multi-agent graph execution through workers, real event monitoring, approvals, attributable retrieval, working samples, reproducible evaluations, tested authorization, passing core tests, Docker verification where available, documented CI status, accurate docs and limitations, and no committed secrets.
