param(
    [string]$BaseUrl = "http://127.0.0.1:8000",
    [switch]$Reset
)

$ErrorActionPreference = "Stop"
$BaseUrl = $BaseUrl.TrimEnd("/")
$workbookDirectory = Join-Path $PSScriptRoot "workbooks"

function Invoke-CurlJson {
    param([string[]]$CurlArguments)

    $responseText = & curl.exe --silent --show-error @CurlArguments
    if ($LASTEXITCODE -ne 0) {
        throw "curl.exe failed with exit code $LASTEXITCODE."
    }

    if (-not $responseText) {
        return $null
    }
    return ($responseText | ConvertFrom-Json)
}

$health = Invoke-RestMethod -Method Get -Uri "$BaseUrl/health"
if ($health.status -ne "ok") {
    throw "The mock API health check did not return status 'ok'."
}
Write-Host "Connected to Schema Matcher Mock API $($health.version) at $BaseUrl"

if ($Reset) {
    Write-Host "WARNING: reset deletes all persisted mock submissions, uploads, jobs, decisions, catalog data, and history."
    $confirmation = Read-Host "Type RESET to continue"
    if ($confirmation -cne "RESET") {
        throw "Reset was not confirmed. No scenario files were uploaded."
    }
    $resetResponse = & curl.exe --silent --show-error --output NUL --write-out "%{http_code}" --request POST "$BaseUrl/mock/reset"
    if ($LASTEXITCODE -ne 0 -or $resetResponse -ne "204") {
        throw "Mock reset failed (HTTP $resetResponse). Confirm the server has the reset endpoint enabled."
    }
    Write-Host "Mock data reset."
} else {
    $existingSubmissions = Invoke-RestMethod -Method Get -Uri "$BaseUrl/submissions?page_size=1"
    $existingDatasets = Invoke-RestMethod -Method Get -Uri "$BaseUrl/catalog/datasets?page_size=1"
    if ($existingSubmissions.total -gt 0 -or $existingDatasets.total -gt 0) {
        throw "The mock is not empty. Rerun with -Reset and confirm to start a repeatable fixture sequence."
    }
}

$scenarios = @(
    @{
        Name = "bootstrap"
        FileName = "Jumlah_Penduduk_BPS_2023_Baseline.xlsx"
        Sheet = "Jumlah Penduduk 2023"
        ExpectedVerdict = "new_dataset"
        ExpectedJob = "completed"
        ExpectedSubmissionStatus = "accepted"
    },
    @{
        Name = "new_dataset"
        FileName = "Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024.xlsx"
        Sheet = "Jumlah Penduduk 2020-2024"
        ExpectedVerdict = "new_dataset"
        ExpectedJob = "completed"
        ExpectedSubmissionStatus = "draft"
    },
    @{
        Name = "new_source"
        FileName = "Jumlah_Penduduk_Kabupaten_Kota_Sumber_Dukcapil_2024.xlsx"
        Sheet = "Data Dukcapil 2024"
        ExpectedVerdict = "new_source"
        ExpectedJob = "completed"
        ExpectedSubmissionStatus = "draft"
    },
    @{
        Name = "enrichment"
        FileName = "Jumlah_Penduduk_dan_Kepadatan_Kabupaten_Kota_2020-2024.xlsx"
        Sheet = "Penduduk dan Kepadatan"
        ExpectedVerdict = "enrichment"
        ExpectedJob = "completed"
        ExpectedSubmissionStatus = "draft"
    },
    @{
        Name = "duplicate"
        FileName = "Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024_Salinan.xlsx"
        Sheet = "Jumlah Penduduk 2020-2024"
        ExpectedVerdict = "duplicate"
        ExpectedJob = "completed"
        ExpectedSubmissionStatus = "draft"
    },
    @{
        Name = "needs_review"
        FileName = "Jumlah_Penduduk_Kabupaten_Kota_2024_Perlu_Verifikasi.xlsx"
        Sheet = "Penduduk 2024 - Verifikasi"
        ExpectedVerdict = "needs_review"
        ExpectedJob = "completed"
        ExpectedSubmissionStatus = "draft"
    },
    @{
        Name = "failed_job"
        FileName = "Jumlah_Penduduk_Menurut_Kabupaten_Kota_2024.xlsx"
        Sheet = "Jumlah Penduduk 2024"
        ExpectedVerdict = "new_dataset"
        ExpectedJob = "failed"
        ExpectedSubmissionStatus = "processing"
    }
)

$results = @()
foreach ($scenario in $scenarios) {
    $filePath = Join-Path $workbookDirectory $scenario.FileName
    if (-not (Test-Path -LiteralPath $filePath -PathType Leaf)) {
        throw "Missing scenario workbook: $filePath"
    }

    $upload = Invoke-CurlJson -CurlArguments @(
        "--request", "POST",
        "--form", "file=@$filePath",
        "--form", "sheet=$($scenario.Sheet)",
        "$BaseUrl/submissions"
    )
    if (-not $upload.submission_id -or -not $upload.job_id) {
        throw "Upload for '$($scenario.Name)' did not return submission and job IDs."
    }

    $job = Invoke-RestMethod -Method Get -Uri "$BaseUrl/jobs/$($upload.job_id)"
    $submission = Invoke-RestMethod -Method Get -Uri "$BaseUrl/submissions/$($upload.submission_id)"
    $verdict = $submission.proposal.verdict
    $passed = $verdict -eq $scenario.ExpectedVerdict `
        -and $job.status -eq $scenario.ExpectedJob `
        -and $submission.status -eq $scenario.ExpectedSubmissionStatus

    $results += [PSCustomObject]@{
        Fixture = $scenario.Name
        FileName = $scenario.FileName
        Sheet = $scenario.Sheet
        ProposalVerdict = $verdict
        JobStatus = $job.status
        SubmissionStatus = $submission.status
        Result = if ($passed) { "PASS" } else { "FAIL" }
        SubmissionId = $upload.submission_id
        JobId = $upload.job_id
    }
}

$results |
    Select-Object Fixture, Result, ProposalVerdict, JobStatus, SubmissionStatus |
    Format-Table -AutoSize
Write-Host "Submitted workbooks:"
foreach ($result in $results) {
    Write-Host ("  {0}: {1} [{2}]" -f $result.Fixture, $result.FileName, $result.Sheet)
}
if (@($results | Where-Object { $_.Result -ne "PASS" }).Count -gt 0) {
    throw "One or more scenario outcomes did not match the expected mock response."
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$resultPath = Join-Path $PSScriptRoot "demo-results-$timestamp.json"
$results | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $resultPath -Encoding UTF8
Write-Host "All named workbook fixtures passed. Results saved to $resultPath"
Write-Host "Note: failed_job is a processing-failure fixture, not a sixth business verdict."
