import { defineConfig, devices } from '@playwright/test';

/**
 * Playwright E2E config for the ABRUZZO Django site.
 * The Django dev server is launched automatically before the tests run.
 *
 * The Python interpreter is configurable via PW_PYTHON so the same config works
 * on Windows (default venv path) and in CI/Linux (set PW_PYTHON=python).
 */
// Windows cmd.exe mis-parses forward slashes at the command position
// ("'venv' is not recognized"), so the default uses backslashes. CI/Linux
// overrides this with PW_PYTHON=python.
const pythonBin = process.env.PW_PYTHON || 'venv\\Scripts\\python.exe';

export default defineConfig({
  testDir: './tests',
  // Visual baselines are platform-specific (only *-win32.png exist), so skip
  // visual regression in CI (Linux); it still runs locally on Windows.
  testIgnore: process.env.CI ? '**/visual.spec.ts' : undefined,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  // CI runners are small (2 cores); 3 browsers in parallel OOMs, so cap to 1.
  workers: process.env.CI ? 1 : undefined,
  reporter: [['list'], ['html', { open: 'never' }]],

  use: {
    baseURL: 'http://127.0.0.1:8001',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },

  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],

  // Auto-start the Django dev server (uses the project's venv).
  webServer: {
    command: `${pythonBin} manage.py runserver 127.0.0.1:8001 --noreload`,
    url: 'http://127.0.0.1:8001/',
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
    stdout: 'pipe',
    stderr: 'pipe',
  },
});