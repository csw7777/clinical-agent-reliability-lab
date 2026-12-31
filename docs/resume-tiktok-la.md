# Resume Draft — TikTok LA (ML/SDE Production Engineering)

Tailored for production ML systems, API design, testing, observability, and
data-consistency roles. All projects are public and verifiable.

---

**Open-Source Projects**

**Clinical Agent Reliability Lab** — Python, FastAPI, SQLite, Pydantic, Docker
https://github.com/csw7777/clinical-agent-reliability-lab

- Built an open-source reliability lab auditing tool-using LLM workflows:
  typed tools with strict validation, read/write separation, patient scoping,
  approval gates, and redacted audit trails. 110 tests, CI green on 3.10/3.12.
- Implemented citation-grounded evaluation: hybrid BM25 retrieval with a
  reranker hook, conservative abstention, and claim-level verification;
  citation accuracy 1.0 with zero unsupported claims on a frozen query set.
- Hardened concurrent writes: serialized the store and made scheduling
  idempotent under a unique-constraint race, proving zero duplicate writes
  across five concurrent threads.
- Shipped frozen reliability metrics (task/citation/P50-P95 latency/token cost)
  behind `/metrics/report`, plus a one-command Docker demo.

**Agent Trajectory Diff** — TypeScript, event-sourced systems, OpenTelemetry
https://github.com/csw7777/dsh-trajectory-diff

- Built a deterministic semantic diff for agent session trajectories that
  pinpoints the first divergence across messages, tool calls, and token usage.
- Normalized volatile identities (IDs, timestamps, sequence numbers) so
  equivalent trajectories compare identical while real regressions are located.
- Added OpenTelemetry OTLP/JSON span mapping; published as v0.1.0 and v0.2.0.

**Open-Source Contributions**

- **OpenTelemetry Python** (PR #5983): bound attribute nesting to prevent
  `RecursionError` from cyclic or excessively nested attribute values, with
  regression tests and benchmarks against main.
- **Langfuse** (PR #21029): added a project-authorized semantic trace-diff
  endpoint with canonical observation alignment and claim-level comparison.

**Skills**

Python, TypeScript, FastAPI, SQLite, Pydantic, pytest, vitest, Ruff, Docker,
GitHub Actions, retrieval-augmented generation, OpenTelemetry, deterministic
testing, idempotency, access control, audit logging.
