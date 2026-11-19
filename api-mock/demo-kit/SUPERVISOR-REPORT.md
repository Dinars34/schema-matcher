# Schema Matcher Demonstration — Local Mock

## Purpose and workflow

The demonstration uses the standard web UI and actual `.xlsx` files with
synthetic, Indonesian public-statistics-style data. The local mock maps
dedicated workbook basenames to repeatable job and proposal responses. The
presenter uploads a file directly, follows its job, reviews its proposal,
accepts or rejects it, and inspects catalog and audit history.

Reset the mock API using `POST /mock/reset` before a clean walkthrough, then
upload `Jumlah_Penduduk_BPS_2023_Baseline.xlsx`. The first non-failed upload to
an empty catalog becomes an accepted initial dataset. Additional named files
exercise the five business verdicts: `new_dataset`, `new_source`,
`enrichment`, `duplicate`, and `needs_review`. A separate file demonstrates
job failure and is not a sixth business verdict.

Accepted enrichment records changes to years and columns in before/after
history snapshots. Accepted new-source proposals create a separate entry and
source-specific history record. Rejection does not mutate catalog state.

## Important limitation

The filenames and workbook structures are designed to provide realistic
sample inputs, but the deterministic mock does not infer context from
filenames, sheet names, or cell contents. It does not execute the production
LLM, BGE-M3 embedding, vector search, or real asynchronous workflow. The
synthetic rows use fictional places and illustrative values. This demonstrates
the application UI, API contract, persistence, decisions, catalog, and audit
flow; it does not demonstrate model accuracy, production matching quality,
performance, or production readiness.

## Verification evidence

Run `run-demo.ps1 -Reset` to upload the named fixture matrix and save a
timestamped JSON result with file names, job IDs/statuses, proposal verdicts,
and expected outcomes. API tests additionally verify reset, reviewer
decisions, and audit snapshots; browser E2E tests use the same actual workbook
fixtures through the standard UI.
