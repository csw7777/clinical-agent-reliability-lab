# Clinical Agent Reliability Lab — STAR Stories

Interview-ready STAR stories. All claims are backed by the public repository.

## S1: Catching citation hallucination before it ships

**Situation**: The lab answers operational questions from a synthetic guideline
corpus, and a medical-adjacent product cannot ship answers that cite evidence
which does not support them.

**Task**: Guarantee that every cited claim is actually supported by retrieved
evidence, and that the system abstains when evidence is insufficient.

**Action**: Implemented claim-level verification: each generated claim is
checked against the exact retrieved chunk text. Found that a generic word like
"patients" could ground an unrelated answer, so added stop-word filtering and a
minimum query-term overlap floor before a chunk may ground an answer.

**Result**: Citation accuracy 1.0 with zero unsupported claims, and abstention
accuracy 1.0 on the frozen query set — including an unanswerable query that the
system now correctly refuses.

## S2: Proving zero duplicate writes under concurrency

**Situation**: The follow-up scheduling workflow must never create two
appointments for one request, even under concurrent callers.

**Task**: Demonstrate zero duplicate writes while keeping the API idempotent.

**Action**: Wrote a five-thread concurrency test sharing one idempotency key.
It exposed a check-then-insert race and an unserialized SQLite connection.
Fixed by serializing store access with an RLock and catching the unique
constraint race to return the stored appointment.

**Result**: The test now asserts exactly one appointment and one successful id
across five concurrent threads; the requirement is proven, not assumed.

## S3: Turning a container crash into a documented fix

**Situation**: The one-command Docker demo built but crashed on startup with
"can't start new thread".

**Task**: Get the demo running with a single command for reviewers.

**Action**: Traced the failure to the default seccomp profile blocking the
`clone()` syscall needed by the Python thread-pool runtime. Documented the
cause and set `seccomp=unconfined` in the compose file with an explanation.

**Result**: `docker compose up` now starts the service reliably; the smoke test
confirms all endpoints respond, and the reason is documented so reviewers do
not hit it blind.

## S4: Freezing metrics so comparisons stay valid

**Situation**: Reliability claims drift when metric definitions change between
runs.

**Task**: Produce a metric report whose numbers are comparable over time.

**Action**: Froze the definitions for task success, citation reliability,
P50/P95 latency, and a deterministic token-cost proxy; exposed them through
`/metrics/report` and documented them in `docs/metrics-report.md`.

**Result**: Every run reports the same metric shapes, so regressions and
improvements are detectable instead of ambiguous.
