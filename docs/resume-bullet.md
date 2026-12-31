# Clinical Agent Reliability Lab — Resume Bullets

Copy-ready bullets for a resume or LinkedIn. All claims are backed by the
public repository and its CI.

## One-line summary

Built an open-source reliability lab that audits tool-using clinical-operations
agents on synthetic data: typed tools, deterministic replay, fault injection,
access control, and citation-grounded evaluation (110 tests, CI green).

## Bullet options

- Designed and shipped an open-source **Clinical Agent Reliability Lab**: a
  synthetic-data platform auditing tool-using LLM workflows for typed-tool
  validation, read/write separation, patient scoping, approval gates, idempotent
  concurrent writes, and redacted audit trails.
- Implemented **citation-grounded evaluation** for agent answers: hybrid BM25
  retrieval with a reranker hook, conservative abstention, and claim-level
  verification; measured citation accuracy 1.0 with zero unsupported claims on
  the frozen query set.
- Built **deterministic reliability tooling**: 120-encounter synthetic corpus
  with data-quality stresses, a 20-scenario fault-injection catalogue, trajectory
  recording with replay, and frozen task/citation/latency/token-cost metrics.
- Hardened concurrent writes: serialized the SQLite store and made appointment
  scheduling idempotent under a unique-constraint race, proving zero duplicate
  writes across five concurrent threads.
- Shipped a **one-command Docker demo** and a verified demo script; documented
  real failure cases with regression tests and an architecture overview.

## Skills demonstrated

Python, FastAPI, SQLite, Pydantic, pytest, Ruff, Docker, retrieval-augmented
generation, citation verification, fault injection, idempotency, access control,
audit logging, deterministic replay, CI/CD (GitHub Actions).

## Link

https://github.com/csw7777/clinical-agent-reliability-lab
