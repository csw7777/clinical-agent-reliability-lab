# Clinical Agent Reliability Lab — Failure Cases

Real defects found and fixed during development, kept as regression evidence.
All data is synthetic.

## Case 1: Citation hallucination via generic-term retrieval

**Symptom**: an unanswerable query ("quantum teleportation policy") was
answered by citing an unrelated guideline, because the generic word
"patients" matched almost every chunk.

**Root cause**: BM25 recalled on stop-words and common domain nouns; there was
no minimum evidence threshold, so the conservative generator still produced an
answer.

**Fix**: stop-word filtering plus a minimum query-term overlap floor (0.25)
before a chunk may ground an answer; the generator abstains when nothing
clears the floor.

**Verification**: `test_guideline_qa_abstains_without_evidence` and the
abstention query in the default evaluation set. Abstention accuracy is 1.0.

## Case 2: Concurrent duplicate writes created two appointments

**Symptom**: five threads scheduling with the same idempotency key could each
insert a row, violating the "zero duplicate writes" requirement.

**Root cause**: the check-then-insert was not atomic, and the SQLite connection
was shared across threads without serialization.

**Fix**: serialize all store access with an RLock, and catch the unique
constraint race in `schedule_appointment` to return the stored appointment
instead of surfacing a raw integrity error.

**Verification**: `test_concurrent_duplicate_writes_produce_one_appointment`
asserts exactly one appointment and one successful id across five threads.

## Case 3: Audit trail leaked identifiers

**Symptom**: `/audit` returned raw patient and MRN identifiers.

**Root cause**: audit entries were serialized verbatim.

**Fix**: deterministic identifier masking in `redaction.py`; `/audit` returns
masked entries.

**Verification**: `test_audit_entry_redacted` and the demo-script audit check
show `pat-******`.

## Case 4: Container demo could not start threads

**Symptom**: the Docker image built but the service crashed with
"can't start new thread" on startup.

**Root cause**: the default seccomp profile blocks the `clone()` syscall that
the Python thread-pool runtime needs.

**Fix**: `docker-compose.yml` sets `seccomp=unconfined` for the demo, with the
reason documented.

**Verification**: container smoke test returns `/health` ok and all endpoints
respond.

## Case 5: Depth limit rejected valid 20-level nesting

**Symptom**: early nesting implementation rejected values at 20 container
levels although the documented limit is 20.

**Root cause**: the depth counter was incremented at the wrong point relative
to the boundary check.

**Fix**: align the counter with the boundary so 20 levels are preserved and 21
are rejected, with consistent empty-container handling.

**Verification**: `test_twenty_nested_levels_are_preserved` and
`test_excessive_nesting_is_replaced_with_none`.
