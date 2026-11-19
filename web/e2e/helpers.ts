import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, type APIRequestContext, type Page } from '@playwright/test';

export const API_URL = 'http://127.0.0.1:18771';

export const DEMO_WORKBOOKS = {
  bootstrap: {
    fileName: 'Jumlah_Penduduk_BPS_2023_Baseline.xlsx',
    sheet: 'Jumlah Penduduk 2023',
  },
  newDataset: {
    fileName: 'Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024.xlsx',
    sheet: 'Jumlah Penduduk 2020-2024',
  },
  newSource: {
    fileName: 'Jumlah_Penduduk_Kabupaten_Kota_Sumber_Dukcapil_2024.xlsx',
    sheet: 'Data Dukcapil 2024',
  },
  enrichment: {
    fileName: 'Jumlah_Penduduk_dan_Kepadatan_Kabupaten_Kota_2020-2024.xlsx',
    sheet: 'Penduduk dan Kepadatan',
  },
  duplicate: {
    fileName: 'Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024_Salinan.xlsx',
    sheet: 'Jumlah Penduduk 2020-2024',
  },
  needsReview: {
    fileName: 'Jumlah_Penduduk_Kabupaten_Kota_2024_Perlu_Verifikasi.xlsx',
    sheet: 'Penduduk 2024 - Verifikasi',
  },
  failedJob: {
    fileName: 'Jumlah_Penduduk_Menurut_Kabupaten_Kota_2024.xlsx',
    sheet: 'Jumlah Penduduk 2024',
  },
} as const;

const workbookDirectory = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '..',
  '..',
  'api-mock',
  'demo-kit',
  'workbooks',
);

export function readDemoWorkbook(fileName: string): Buffer {
  return readFileSync(path.join(workbookDirectory, fileName));
}

export function sha256(bytes: Buffer): string {
  return createHash('sha256').update(bytes).digest('hex');
}

export async function uploadBootstrap(request: APIRequestContext): Promise<void> {
  const { fileName, sheet } = DEMO_WORKBOOKS.bootstrap;
  const response = await request.post(`${API_URL}/submissions`, {
    multipart: {
      file: {
        name: fileName,
        mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        buffer: readDemoWorkbook(fileName),
      },
      sheet,
    },
  });
  expect(response.status()).toBe(202);
  const upload = await response.json();
  const [jobResponse, submissionResponse] = await Promise.all([
    request.get(`${API_URL}/jobs/${upload.job_id}`),
    request.get(`${API_URL}/submissions/${upload.submission_id}`),
  ]);
  expect((await jobResponse.json()).status).toBe('completed');
  expect((await submissionResponse.json()).status).toBe('accepted');
}

export async function uploadFromPage(
  page: Page,
  fileName: string,
  expectedSheet: string,
): Promise<{ bytes: Buffer; submissionId: string; jobId: string }> {
  const bytes = readDemoWorkbook(fileName);
  await page.goto('/upload');
  await page.locator('#fi').setInputFiles({
    name: fileName,
    mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    buffer: bytes,
  });
  await expect(page.getByRole('heading', { name: 'Schema masuk' })).toHaveCount(0);
  await expect(page.locator('#sh')).toHaveValue(expectedSheet);
  const uploadResponsePromise = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/submissions') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Mulai analisis' }).click();
  const uploadResponse = await uploadResponsePromise;
  expect(uploadResponse.status()).toBe(202);
  const upload = await uploadResponse.json();
  if (typeof upload.job_id !== 'string') {
    throw new Error('Upload response did not contain job_id.');
  }
  await expect(page.getByRole('heading', { name: 'Schema masuk' })).toBeVisible({
    timeout: 20_000,
  });

  const match = page.url().match(/\/submissions\/([^/]+)$/);
  expect(match).not.toBeNull();
  const submissionId = match?.[1];
  if (!submissionId) throw new Error(`Unexpected submission URL: ${page.url()}`);
  return {
    bytes,
    submissionId: decodeURIComponent(submissionId),
    jobId: upload.job_id,
  };
}
