# Schema Matcher Named Workbook Demo Kit

This kit contains real `.xlsx` files with synthetic Indonesian public-statistics
examples. Use the standard Schema Matcher UI and upload the file directly; the
mock API maps each recognized filename to a deterministic response. There is
no second UI mode, scenario selector, or scenario request header.

The filenames are deliberately descriptive of the dataset, geography, time
period, and source/review context so they are suitable sample inputs for a
future real-server workflow that extracts context from filenames. The current
mock does **not** infer meaning from filenames or workbook data, and does not
run an LLM, BGE-M3, vector search, or asynchronous matching.

## Files and outcomes

| File | Worksheet | Expected behavior |
|---|---|---|
| `Jumlah_Penduduk_BPS_2023_Baseline.xlsx` | `Jumlah Penduduk 2023` | First non-failed upload to an empty catalog creates an accepted initial dataset and audit event |
| `Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024.xlsx` | `Jumlah Penduduk 2020-2024` | `new_dataset` proposal when a catalog entry already exists |
| `Jumlah_Penduduk_Kabupaten_Kota_Sumber_Dukcapil_2024.xlsx` | `Data Dukcapil 2024` | `new_source` proposal; acceptance creates a separate source entry |
| `Jumlah_Penduduk_dan_Kepadatan_Kabupaten_Kota_2020-2024.xlsx` | `Penduduk dan Kepadatan` | `enrichment` proposal adding coverage for 2020-2024 and columns `luas` and `kepadatan` |
| `Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024_Salinan.xlsx` | `Jumlah Penduduk 2020-2024` | `duplicate` proposal with unchanged catalog snapshot |
| `Jumlah_Penduduk_Kabupaten_Kota_2024_Perlu_Verifikasi.xlsx` | `Penduduk 2024 - Verifikasi` | `needs_review` proposal requiring a manual verdict |
| `Jumlah_Penduduk_Menurut_Kabupaten_Kota_2024.xlsx` | `Jumlah Penduduk 2024` | Failed-job UI path; not a separate business verdict |

When the catalog is empty, the first non-failed workbook is stored as the
initial accepted dataset, regardless of which recognized filename was
uploaded. For a repeatable demonstration, start with the dedicated baseline
workbook. Upload the remaining files one at a time; each upload still follows
the normal upload, job, proposal, reviewer, catalog, and audit-history pages.
Accept the `new_dataset` proposal if you want to show a second dataset. The
other matching fixtures resolve against the accepted baseline entry.

After accepting an enrichment, open the target entry's audit history to see
the before/after years and columns. Accepting `new_source` creates a separate
entry under the matched dataset with a source-specific history event. A
rejected proposal leaves the catalog unchanged. `needs_review` requires a
manual verdict before acceptance.

## Run locally

Start the mock API from the repository's `api-mock` directory:

```powershell
Set-Location C:\Fernando\code\internship-project\schema-matcher\api-mock
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In another terminal, start the standard UI:

```powershell
Set-Location C:\Fernando\code\internship-project\schema-matcher\web
npm run dev
```

Open `http://localhost:5173/upload`. To reset local mock data before a
repeatable walkthrough, call the mock-only endpoint directly:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/mock/reset
```

This destructive route clears all submissions, uploaded bytes, jobs,
decisions, catalog data, and audit history. It is omitted from published
OpenAPI and must never be exposed on a production server.

## API verification script

`run-demo.ps1` optionally uploads the fixture matrix directly to the mock API
and records expected job and verdict results:

```powershell
Set-Location C:\Fernando\code\internship-project\schema-matcher\api-mock\demo-kit
.\run-demo.ps1 -Reset
```

The script verifies the initial accepted entry and the deterministic proposal
and failed-job results. It does not evaluate model accuracy or replace the
browser walkthrough.
