import { defineConfig, devices } from '@playwright/test';

/**
 * Playwright E2E config: one core-flow spec (#42) on a desktop and a mobile viewport.
 *
 * The Django dev server is started by `webServer` against its own SQLite DB
 * (e2e.sqlite3, gitignored): migrate + seed_if_empty (demo catalog fixture) and then
 * runserver. So local runs never touch a dev DB and CI needs no separate seed step.
 *
 * PW_PYTHON picks the interpreter (CI/Linux sets PW_PYTHON=python). Windows cmd.exe
 * mis-parses forward slashes at the command position, so the default uses backslashes.
 */
const python = process.env.PW_PYTHON || 'venv\\Scripts\\python.exe';
const port = 8001;

export default defineConfig({
  testDir: './tests',
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  // The dev server is single-process and the flow is heavy; run one test at a time.
  workers: 1,
  reporter: [['list'], ['html', { open: 'never' }]],

  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },

  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],

  webServer: {
    command: [
      `${python} manage.py migrate --noinput`,
      `${python} manage.py seed_if_empty`,
      `${python} manage.py runserver 127.0.0.1:${port} --noreload`,
    ].join(' && '),
    url: `http://127.0.0.1:${port}/`,
    reuseExistingServer: !process.env.CI,
    // First run migrates and loads the ~400-product fixture.
    timeout: 180_000,
    stdout: 'ignore', // console e-mail backend prints whole order e-mails
    stderr: 'pipe', // request log + tracebacks
    env: {
      ...process.env,
      DEBUG: 'True', // runserver serves /static; no SSL redirect
      DATABASE_URL: 'sqlite:///e2e.sqlite3',
      BASIC_AUTH_PASSWORD: '', // Demo's Basic Auth gate off
      PYTHONUTF8: '1',
    } as Record<string, string>,
  },
});
