# Foundation interview notes
AgentFlow is a personal AI-assisted project for making multi-agent workflows inspectable. So far the working vertical slice connects a React workspace to a FastAPI health probe.

- **Why a modular monolith?** One application package can share validation and authorization between HTTP handlers and future workers. Extra services would add deployment boundaries before workload evidence justifies them.
- **Why validate responses in TypeScript?** Types are erased during compilation. The query checks the service name, status and version before displaying a healthy state.
- **How does liveness differ from readiness?** The handler proves that the process can serve a request. It cannot establish database or broker availability.
- **Which integration issue surfaced?** The installed Inter package lacked the imported latin.css entry. The production build exposed it, so the app now imports index.css. Chrome then verified the rendered shell against FastAPI.
- **How would you test a failure?** Return malformed JSON in a component test and stop the server during a manual refresh. Explain why the last successful check remains visible.
- **What remains unproven?** All model, execution, authorization and scalability claims. See the architecture proposal for future design choices.

Expand with measured results and the full interview set at release.
