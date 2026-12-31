# Resume Draft — USC (Medical Agent / AI Engineering)

Tailored for medical-agent, tool-using LLM workflow, and AI reliability roles.
Emphasizes safety, audit, and evaluation. All projects are public and
verifiable; the lab uses synthetic data only and makes no clinical claims.

---

**Open-Source Projects**

**Clinical Agent Reliability Lab** — Python, FastAPI, SQLite, Pydantic, Docker
https://github.com/csw7777/clinical-agent-reliability-lab

- Built an open-source lab that audits tool-using clinical-operations agents on
  synthetic, de-identified data: typed tools, read/write separation, per-patient
  scoping, explicit approval gates, and idempotent writes. 110 tests, CI green.
- Implemented **citation-grounded evaluation** for agent answers: hybrid BM25
  retrieval with a reranker hook, conservative abstention, and claim-level
  verification that catches citation hallucination; citation accuracy 1.0 with
  zero unsupported claims on a frozen query set.
- Added **reliability engineering** controls: a 20-scenario fault-injection
  catalogue, deterministic trajectory replay, redacted audit trails, and frozen
  task/citation/latency/token-cost metrics.
- Proved safety-relevant invariants: zero unauthorized writes for reader roles
  and zero duplicate writes under five-thread concurrency.

**Agent Trajectory Diff** — TypeScript, event-sourced systems, OpenTelemetry
https://github.com/csw7777/dsh-trajectory-diff

- Built a deterministic semantic diff for agent session trajectories, locating
  the first divergence across messages, tool calls, and token usage — the
  foundation for regression-testing agent behavior changes.
- Added OpenTelemetry OTLP/JSON span mapping so instrumented traces can be
  diffed against session logs.

**Open-Source Contributions**

- **OpenTelemetry Python** (PR #5983): prevented `RecursionError` from cyclic or
  excessively nested attribute values, with regression tests and benchmarks.
- **Langfuse** (PR #21029): added a semantic trace-diff endpoint for comparing
  agent observation trees with claim-level alignment.

**Skills**

Python, TypeScript, FastAPI, SQLite, Pydantic, pytest, vitest, Docker, GitHub
Actions, retrieval-augmented generation, citation verification, OpenTelemetry,
fault injection, idempotency, access control, audit logging, deterministic
replay.

**Note**: The Clinical Agent Reliability Lab is an engineering reliability
exercise on synthetic data. It does not provide medical advice and makes no
clinical-efficacy claims.
