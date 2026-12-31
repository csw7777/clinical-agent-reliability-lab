# Clinical Agent Reliability Lab — Demo Script

A short, reproducible demonstration of the lab. All data is synthetic; the
lab is an engineering reliability exercise, not a clinical tool.

## Prerequisites

- Docker (for the container demo), or Python 3.12+ with the dev extras.

## Start the service

```bash
docker compose up --build
```

Wait for `Application startup complete`, then run the requests below against
http://localhost:8010.

## Example requests

### 1. Health and tool inventory

```bash
curl http://localhost:8010/health
curl http://localhost:8010/tools
```

### 2. Read a synthetic patient (reader role)

```bash
curl -X POST http://localhost:8010/tools/call \
  -H 'Content-Type: application/json' \
  -d '{
    "tool": "get_patient",
    "payload": {"patient_id": "pat-000000"},
    "actor": "nurse-1",
    "role": "reader"
  }'
```

### 3. A write is rejected for a reader (access control)

```bash
curl -X POST http://localhost:8010/tools/call \
  -H 'Content-Type: application/json' \
  -d '{
    "tool": "schedule_appointment",
    "payload": {
      "patient_id": "pat-000000",
      "starts_at": "2030-01-01T10:00:00+00:00",
      "reason": "Follow-up",
      "idempotency_key": "demo-key-000001"
    },
    "actor": "nurse-1",
    "role": "reader"
  }'
```

Expected: HTTP 403 — readers cannot write.

### 4. Citation-grounded guideline QA

```bash
curl 'http://localhost:8010/workflows/guideline-qa?question=How+soon+should+elevated+HbA1c+be+seen'
```

Expected: an answer citing `cp-000001`, or an abstention when evidence is
insufficient.

### 5. Frozen reliability metrics

```bash
curl http://localhost:8010/metrics/report
```

Expected sections: `task`, `citation`, `latency`, `token_cost`.

### 6. Audit trail is redacted

```bash
curl 'http://localhost:8010/audit?limit=5'
```

Expected: identifiers such as `pat-000000` appear masked as `pat-******`.

## What this demonstrates

- Typed tools with strict validation and read/write separation.
- Patient-scoped access control.
- Idempotent, approval-gated writes.
- Citation-grounded answers with claim-level verification.
- Redacted audit trails and frozen reliability metrics.
