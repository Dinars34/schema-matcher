# Schema Matcher mock API

The mock is a deterministic contract/reference server, not an implementation of
the production matching engine. Its default store is SQLite at
`api-mock/data/mock.sqlite3`; set `SCHEMA_MATCHER_MOCK_DB` to another SQLite
file path to use a separate store. Uploaded bytes are kept unchanged in that
database, with a SHA-256 digest. Do not point automated tests at a developer
database.

## Run locally

From `api-mock`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API listens at `http://127.0.0.1:8000`. `GET /openapi.json` serves the
live FastAPI document. Regenerate the checked-in contract artifact after API
model/route changes:

```powershell
.\.venv\Scripts\python.exe export_openapi.py
```

## Reset local mock state

`POST /mock/reset` clears all persisted mock submissions, uploaded file bytes,
jobs, decisions, catalog datasets and entries, and history. It returns
`204 No Content`; the next non-failed recognized workbook is stored as the
initial accepted catalog entry. Use this only with the mock API and do not
expose it on a production or public server.

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/mock/reset
```

## Named workbook fixtures

The mock selects deterministic outcomes from the uploaded file's exact
case-insensitive basename. Upload the bootstrap workbook first after reset:

| File | Result |
|---|---|
| `Jumlah_Penduduk_BPS_2023_Baseline.xlsx` | Accepted initial dataset and audit event |
| `Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024.xlsx` | `new_dataset` proposal |
| `Jumlah_Penduduk_Kabupaten_Kota_Sumber_Dukcapil_2024.xlsx` | `new_source` proposal |
| `Jumlah_Penduduk_dan_Kepadatan_Kabupaten_Kota_2020-2024.xlsx` | `enrichment` proposal adding coverage for 2020-2024 and columns `luas` and `kepadatan` |
| `Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024_Salinan.xlsx` | `duplicate` proposal |
| `Jumlah_Penduduk_Kabupaten_Kota_2024_Perlu_Verifikasi.xlsx` | `needs_review` proposal |
| `Jumlah_Penduduk_Menurut_Kabupaten_Kota_2024.xlsx` | Failed-job path; not a separate verdict |

Unknown basenames return a validation error. The first non-failed upload to an
empty catalog follows the initial accepted-entry path; for a repeatable
walkthrough, begin with the named baseline workbook. Matched outcomes use the
accepted catalog entry as their comparison target. The fixtures are synthetic
and deterministic: the mock does not infer context from names or workbook
contents and does not run an LLM, embeddings, vector search, or asynchronous
matching.

The reset route is intentionally omitted from the published OpenAPI document
and is not part of the production API contract. See
[`web/README.md`](../web/README.md#run-the-workflow) and the complete fixture
notes in [`demo-kit/`](demo-kit/README.md).

## Tests

From `api-mock`, run:

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest
```

`pytest` is a test-only dependency and is not part of the runtime requirements.
The API tests create an isolated shared in-memory SQLite database and do not
reset or connect to a developer database.

## PostgreSQL reference schema

`..\db\schema.sql` describes the intended PostgreSQL/pgvector persistence model.
It is **not** used by the runnable mock and has not been applied or validated
against PostgreSQL 17/pgvector. The PostgreSQL service being available does
not identify a safe test database; no configured developer database is read or
mutated by this mock. To validate PostgreSQL, first provision a dedicated
throwaway database and explicitly configure connection settings without
committing credentials. Apply the schema only to that new database; it contains
no table drops. `pgvector` must be installed and its extension available.

The mock's SQLite transaction tests do not establish PostgreSQL
`SELECT ... FOR UPDATE`, SQL syntax, or pgvector correctness. See the contract
mismatch inventory for remaining real-server and PostgreSQL verification.
