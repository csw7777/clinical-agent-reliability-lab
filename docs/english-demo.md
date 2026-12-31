# Clinical Agent Reliability Lab — English Demo Walkthrough

A spoken-style walkthrough for an English demo or interview. Companion to
`demo-script.md` (the runnable requests) and `star-stories.md`.

## Opening (30 seconds)

"This is the Clinical Agent Reliability Lab. It's an engineering reliability
exercise, not a medical tool — every record is synthetic. The goal is to show
how you make a tool-using LLM workflow safe enough to audit: typed tools,
access control, approval gates, idempotent writes, redacted audits, and
citation-grounded answers you can verify."

## Demo flow (5 minutes)

1. **Start it**: `docker compose up --build`, then `GET /health`.
2. **Read path**: call `get_patient` as a reader — returns one synthetic
   patient. Point out the typed, validated input.
3. **Access control**: call `schedule_appointment` as the same reader —
   HTTP 403. "Readers cannot write; that's enforced, not promised."
4. **Citation grounding**: ask a guideline question — the answer cites
   `cp-000001`, and an unanswerable question abstains instead of hallucinating.
5. **Metrics**: `GET /metrics/report` — citation accuracy 1.0, zero unsupported
   claims, abstention accuracy 1.0. "These definitions are frozen, so numbers
   are comparable over time."
6. **Audit**: `GET /audit` — identifiers are masked. "Audit trails don't leak."

## Closing (30 seconds)

"The whole thing is 110 tests, CI green on two Python versions, and documented
with real failure cases. It's the reliability layer I'd want around any agent
that touches sensitive operations."

## Anticipated questions

- **Why synthetic data?** Because the lab tests engineering reliability, not
  clinical validity; synthetic data keeps it honest and reproducible.
- **How do you catch citation hallucination?** Claim-level verification against
  the exact retrieved text, plus an abstention contract when evidence is weak.
- **How do you prove no duplicate writes?** A five-thread concurrency test
  shares one idempotency key and asserts a single appointment.
- **What's frozen vs. what moves?** Metric definitions and the query set are
  frozen; the generator and reranker are pluggable for real-model evaluation.
