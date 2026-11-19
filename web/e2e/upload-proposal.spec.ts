import { expect, test } from '@playwright/test';
import {
  API_URL,
  DEMO_WORKBOOKS,
  readDemoWorkbook,
  sha256,
  uploadBootstrap,
  uploadFromPage,
} from './helpers';

test.beforeEach(async ({ request }) => {
  const response = await request.post(`${API_URL}/mock/reset`);
  expect(response.status()).toBe(204);
});

test('uploads a workbook, follows job progress, and reads persisted bytes and proposal', async ({
  page,
  request,
}) => {
  await uploadBootstrap(request);
  const { fileName, sheet } = DEMO_WORKBOOKS.newDataset;
  const { bytes, submissionId, jobId } = await uploadFromPage(page, fileName, sheet);
  await expect(page.locator('.review-summary')).toContainText('Alasan judge');
  await expect(page.locator('.review-summary')).toContainText(
    'Tidak ditemukan dataset yang cukup serupa.',
  );
  await expect(page.locator('.review-summary')).toContainText(
    'Tidak ada entri katalog yang dipasangkan.',
  );
  await expect(page.getByRole('heading', { name: 'Entri katalog yang cocok' })).toBeVisible();
  await expect(page.getByText('Proposal tidak menunjuk ke entri katalog tertentu.')).toBeVisible();

  const detailResponse = await request.get(`${API_URL}/submissions/${submissionId}`);
  expect(detailResponse.ok()).toBeTruthy();
  const detail = await detailResponse.json();
  expect(detail.id).toBe(submissionId);
  expect(detail.status).toBe('draft');
  expect(detail.proposal.incoming.columns.length).toBeGreaterThan(0);

  const fileResponse = await request.get(`${API_URL}/submissions/${submissionId}/file`);
  expect(fileResponse.ok()).toBeTruthy();
  const persistedBytes = await fileResponse.body();
  expect(sha256(persistedBytes)).toBe(sha256(bytes));

  const params = new URLSearchParams({
    submission_id: submissionId,
    file_name: fileName,
  });
  await page.goto(`/jobs/${jobId}?${params.toString()}`);
  await expect(page.getByRole('heading', { name: 'Schema masuk' })).toBeVisible({
    timeout: 10_000,
  });
});

test('rejects unsupported files before sending them to the API', async ({ page }) => {
  await page.goto('/upload');
  await page.locator('#fi').setInputFiles({
    name: 'not-a-workbook.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('not an Excel file'),
  });
  await expect(page.getByRole('alert')).toContainText('Hanya file Excel');
  await expect(page.getByRole('button', { name: 'Mulai analisis' })).toBeDisabled();
});

test('does not show fabricated progress before the job response arrives', async ({ page }) => {
  await page.route('**/api/jobs/slow-job', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        job_id: 'slow-job',
        status: 'processing',
        progress: 25,
        message: 'Menganalisis workbook.',
      }),
    });
  });
  await page.goto('/jobs/slow-job');
  await expect(page.getByText('Memuat status job...')).toBeVisible();
  await expect(page.getByRole('progressbar')).toHaveCount(0);
  await expect(page.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '25');
});

test('uploads the bootstrap workbook as the first entry in an empty catalog', async ({
  page,
  request,
}) => {
  const { fileName, sheet } = DEMO_WORKBOOKS.bootstrap;
  const { submissionId } = await uploadFromPage(page, fileName, sheet);
  const submissionResponse = await request.get(`${API_URL}/submissions/${submissionId}`);
  const submission = await submissionResponse.json();
  expect(submission.status).toBe('accepted');
  expect(submission.proposal.verdict).toBe('new_dataset');
  const datasets = await request.get(`${API_URL}/catalog/datasets`);
  expect((await datasets.json()).total).toBe(1);
});

test('named matching workbooks select their proposal through the standard UI', async ({
  page,
  request,
}) => {
  await uploadBootstrap(request);
  const fixtures = [
    {
      ...DEMO_WORKBOOKS.newSource,
      verdict: 'new_source',
      reason: 'Struktur sesuai dengan dataset yang ada dan sumber berbeda.',
    },
    {
      ...DEMO_WORKBOOKS.enrichment,
      verdict: 'enrichment',
      reason: 'Kolom luas dan kepadatan serta periode 2020-2024 memperkaya entri yang cocok.',
    },
    {
      ...DEMO_WORKBOOKS.duplicate,
      verdict: 'duplicate',
      reason: 'Data dan periode sudah tercakup pada entri yang cocok.',
    },
  ];

  for (const fixture of fixtures) {
    const { submissionId } = await uploadFromPage(page, fixture.fileName, fixture.sheet);
    const response = await request.get(`${API_URL}/submissions/${submissionId}`);
    expect((await response.json()).proposal.verdict).toBe(fixture.verdict);
    await expect(page.locator('.review-summary')).toContainText(fixture.reason);
  }
});

test('shows an explicit server validation error for an unknown workbook name', async ({
  page,
}) => {
  const bytes = readDemoWorkbook(DEMO_WORKBOOKS.newDataset.fileName);
  await page.goto('/upload');
  await page.locator('#fi').setInputFiles({
    name: 'Jumlah_Penduduk_Provinsi_Tidak_Terdaftar.xlsx',
    mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    buffer: bytes,
  });
  await page.locator('#sh').selectOption(DEMO_WORKBOOKS.newDataset.sheet);
  await page.getByRole('button', { name: 'Mulai analisis' }).click();
  await expect(page.getByRole('alert')).toContainText('Nama file tidak dikenali');
  await expect(page).toHaveURL(/\/upload$/);
});

test('shows the server failure state and does not navigate to a proposal', async ({ page }) => {
  const { fileName, sheet } = DEMO_WORKBOOKS.failedJob;
  await uploadBootstrap(page.request);
  await page.goto('/upload');
  await page.locator('#fi').setInputFiles({
    name: fileName,
    mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    buffer: readDemoWorkbook(fileName),
  });
  await expect(page.locator('#sh')).toHaveValue(sheet);
  await page.getByRole('button', { name: 'Mulai analisis' }).click();
  await expect(page.getByText('Analisis gagal:')).toBeVisible({ timeout: 15_000 });
  await expect(page).toHaveURL(/\/jobs\//);
});

test('uses the single standard upload mode without demo controls', async ({ page }) => {
  await page.goto('/upload');
  await expect(page.locator('#mock-scenario')).toHaveCount(0);
  await expect(page.getByRole('button', { name: /Reset data demo/ })).toHaveCount(0);
});
