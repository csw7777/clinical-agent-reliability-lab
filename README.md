# Clinical Agent Reliability Lab

A synthetic-data engineering lab that builds and audits tool-using LLM
workflows for clinical-operations scenarios. It demonstrates reliability
engineering — typed tools, deterministic replay, fault injection, access
control, auditing, and idempotency — not clinical capability.

**This project does not provide medical advice, diagnosis, or treatment.
All data is synthetic and de-identified. No real patient information is used
or stored.**

## Scope (non-diagnostic)

The lab covers three operational workflows only:

1. **Lab summary** — aggregate a patient's recent laboratory results into a
   structured, citation-backed summary.
2. **Guideline QA** — answer operational questions about care-coordination
   guidelines with retrieved citations.
3. **Follow-up scheduling** — coordinate follow-up appointments with explicit
   human approval for writes.

## Architecture

- **Data**: SQLite with a minimal FHIR-inspired model (Patient, Observation,
  Encounter, Appointment, CarePlan) seeded with synthetic records.
- **Tools**: four typed tools (`get_patient`, `list_observations`,
  `get_guideline`, `schedule_appointment`) with strict input validation and
  read/write separation.
- **Service**: FastAPI exposing the tools over HTTP with role-based access.
- **Audit**: every tool call and data read is recorded with actor, action,
  and resource references.

## Status

W05 skeleton: runnable API, typed tools, seed data, validation, and access
tests. Later weeks add a synthetic encounter corpus, retrieval evaluation,
deterministic replay, fault injection, and approval/idempotency hardening.

## Development

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

## One-command demo

```bash
docker compose up --build
```

Then open http://localhost:8010/health and http://localhost:8010/metrics/report.
The compose file relaxes seccomp because the default profile blocks the
`clone()` syscall that some Python thread-pool runtimes need to start.

## License

MIT
