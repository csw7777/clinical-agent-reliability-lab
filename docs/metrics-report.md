# Clinical Agent Reliability Lab — Metric Report

This report documents the frozen reliability metrics for the synthetic
clinical-operations lab. All data is synthetic; the lab is an engineering
reliability exercise, not a clinical tool.

## Metric definitions (frozen for W09)

### Task metrics

- `success_rate`: fraction of workflow runs that complete without error.
- `failure_rate`: complementary failure fraction.

### Citation metrics

- `retrieval_hit_rate`: fraction of queries whose expected guideline is
  retrieved.
- `citation_accuracy`: fraction of generated claims whose cited chunk
  actually supports them (claim-level verification).
- `unsupported_claims`: absolute count of claims not supported by any
  retrieved chunk.
- `abstention_accuracy`: fraction of queries where the system abstained
  exactly when it should have.

### Latency metrics

- `p50_ms` / `p95_ms` / `mean_ms`: measured workflow operation durations.

### Token cost

- `estimated_prompt_tokens`: deterministic characters-per-token proxy from
  corpus size. A production report would replace this with real usage
  accounting; the shape is what matters for reproducibility.

## Measured results (current main)

| metric | value |
| --- | --- |
| task success_rate | 1.0 |
| citation retrieval_hit_rate | 0.857 |
| citation citation_accuracy | 1.0 |
| citation unsupported_claims | 0 |
| citation abstention_accuracy | 1.0 |
| latency p95_ms | < 1 |
| token estimated_prompt_tokens | ~11,700 |

## How to reproduce

```bash
.venv/bin/pytest            # 110 tests, all passing
.venv/bin/ruff check src tests
# then query the live service:
#   GET /metrics/report
```

## Interpretation notes

- `retrieval_hit_rate` below 1.0 is expected: the abstention query has no
  supporting guideline, so a perfect system retrieves nothing for it.
- `citation_accuracy` of 1.0 with `unsupported_claims` of 0 means no
  citation hallucination was observed on the current query set.
- These metrics are a baseline. Adding queries, a live generator, or a real
  reranker will move them; the definitions stay frozen so comparisons remain
  valid.
