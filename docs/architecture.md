# Clinical Agent Reliability Lab — Architecture

All data is synthetic; the lab is an engineering reliability exercise, not a
clinical tool.

## Layers

```
                ┌─────────────────────────────────────────────┐
                │              FastAPI service                │
                │  /tools/call  /workflows  /evaluation  ...  │
                └───────────────┬─────────────────────────────┘
                                │
        ┌───────────────────────┼────────────────────────────┐
        │                       │                            │
┌───────▼───────┐      ┌────────▼────────┐          ┌────────▼────────┐
│  Typed tools  │      │    Workflows    │          │  Retrieval/RAG  │
│ get_patient   │      │ lab_summary     │          │ BM25 + reranker │
│ list_obs...   │      │ guideline_qa    │          │ claim verify    │
│ get_guideline │      │ follow_up_sched │          │ abstain contract│
│ schedule_appt │      │ + trajectory    │          └────────┬────────┘
└───────┬───────┘      └────────┬────────┘                   │
        │                       │                            │
        └───────────────────────┼────────────────────────────┘
                                │
                ┌───────────────▼───────────────┐
                │        SQLite store           │
                │ patients/observations/        │
                │ appointments/care_plans/      │
                │ approvals/audit_log           │
                └───────────────────────────────┘
```

## Reliability controls

- **Typed tools**: every input validated by Pydantic before touching the store.
- **Access control**: reader/writer roles plus optional per-patient scoping.
- **Approval gate**: writes require explicit approval; decisions are recorded.
- **Idempotency**: appointment writes are keyed and safe under concurrency.
- **Audit**: every read/write is recorded; identifiers are redacted on output.
- **Fault injection**: a 20-scenario catalogue proves failures are surfaced.
- **Evaluation**: citation accuracy, unsupported claims, and abstention are
  measured against a frozen label set.

## Determinism

Seed data, encounter generation, evaluation queries, and metric definitions
are all deterministic and frozen, so results are reproducible across runs and
comparable over time.
