import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  testMatch: 'render-fix.spec.ts',
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  outputDir: 'artifacts/render-fix-output',
  reporter: [['list'], ['html', { outputFolder: 'artifacts/render-fix-html', open: 'never' }]],
  use: {
    baseURL: process.env.SMOKE_BASE_URL ?? 'http://127.0.0.1:21130',
    storageState: process.env.PLAYWRIGHT_AUTH_STATE || undefined,
    browserName: 'chromium',
    headless: true,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
});
