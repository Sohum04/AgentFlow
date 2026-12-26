# Security and deployment boundaries
The current target is single-process, loopback development. Keep Vite and Uvicorn private. Only set API_TARGET to a trusted backend. Use a dedicated test database for automated tests. The browser harness creates and removes a temporary schema.

## Identity
- Registration lowercases email addresses. A conflict returns 409, which reveals registration status. Addresses are unverified. No recovery flow, MFA or external identity provider exists.
- Argon2id hashes passwords of 12–128 characters. Login uses a dummy hash for unknown accounts. Validation responses omit raw input. Audit events record registration, sign-in, failed login and revocation without credentials.
- A random 32-byte session token travels in an HttpOnly, SameSite=Strict cookie. PostgreSQL stores its SHA-256 digest. Sessions expire after 12 hours. Deletion revokes access on subsequent requests. The browser refreshes identity every minute while active. Expired rows and audit records have no automated retention job yet.
- The session list shows up to 50 recent active sessions. Session IDs identify rows and cannot authenticate requests. Queries scope reads and revocation to the server-derived owner.
- Auth writes require X-AgentFlow set to 1 and reject cross-site Fetch Metadata. Cross-origin access is disabled. The middleware rejects chunked requests and declared bodies over 4 KiB. Enforce actual body limits at the deployment edge.
- Login and registration share an in-memory limit of 20 attempts per client address and 500 per process per minute. The development proxy can group users at one address. Restarting resets these limits.

## Before deployment
Require HTTPS and COOKIE_SECURE=true, which enables the __Host- cookie prefix. The local socket configuration defaults to HTTP cookies. Custom database URLs default to secure cookies. Use a dedicated least-privileged database role, migrations under separate credentials, a trusted proxy, shared rate limits and managed secrets. The development cluster uses the local OS account with administrative privileges and no TCP listener. CI uses a fresh PostgreSQL service with trust limited to the isolated runner and loopback port. Never copy its authentication configuration to a deployment.

Review the [OWASP session](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) guidance. Report vulnerabilities privately to the maintainer without posting credentials.

## Agent definitions
Agent API writes require the same custom header as account writes with a 32 KiB declared body limit. The server derives ownership from the session. Foreign and missing agent IDs return 404. Prompts and configuration are stored as readable application data. Keep keys and sensitive documents out of these fields. The demo reads only the configured role, output mapping and supplied text. Permissions are stored as validated tool names. No agents can dispatch tools or contact model endpoints in this milestone.

Workflow writes require the same session and write header. Imported definitions are untrusted JSON. Drafts can reference missing agents. Version creation resolves only the current user's agents. Version snapshots persist prompts even after agent deletion. Exported graphs include node text, so review them before sharing.

## Version execution
Live providers require server-configured model allowlists. Keep endpoints on trusted infrastructure. HTTP is allowed only for loopback hosts. Do not expose a billable endpoint to untrusted users. All registered users can invoke allowed models. Disable external tracing and avoid sensitive input. Prompts and input are sent to the selected model endpoint. Run input, output and observable step metadata persist in PostgreSQL without automatic expiry. Model output is untrusted data and cannot invoke tools. Errors omit upstream bodies. Process-local limits do not provide distributed quota enforcement.

## Collaboration
A live supervisor sees the objective, worker labels and roles. Its generated tasks are untrusted data. The saved graph fixes all destinations and model settings. Workers receive the objective and their own assignment. A downstream agent may receive all merged responses. Review model endpoints before combining providers. Cancellation of an HTTP request cannot guarantee cancellation at an external provider. Group failures discard partial results.

## Day 7 tool and worker boundary
Explicit Tool nodes require a user-owned authorizing agent and a tool on its versioned allowlist. Editing permissions does not revoke old snapshots. No agent-supplied path, command or endpoint is executed. The fixed child entry point receives validated text via stdin and an empty environment. The arithmetic parser dispatches only a small set of numeric operations. A five-second wall timeout, two-second CPU limit and output bound apply. Linux also enforces an address space limit. macOS does not. Process isolation alone is insufficient for hostile PDFs. Use trusted small test documents locally and add OS sandboxing before accepting public uploads. Treat output as untrusted.

Redis is trusted infrastructure. The local script uses an owner-only Unix socket and append-only persistence. Keep broker access private and isolate environments. A worker reloads data using an execution ID. Never expose the broker to users. Retries replay whole workflows, and cancelling a local request cannot undo remote charges. No sensitive external action tools are registered.
