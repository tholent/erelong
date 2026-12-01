import { defineConfig, devices } from '@playwright/test';

// A phone-sized window would hide the board's columns behind tabs, so the journeys use a desktop one.
// E2E_CHROMIUM points at a Chromium already on the machine; CI downloads Playwright's own
// (`npx playwright install --with-deps chromium`).
export default defineConfig({
	testDir: 'tests',
	// Each journey starts its own server (one household per server), one after another.
	workers: 1,
	fullyParallel: false,
	retries: 0,
	forbidOnly: !!process.env.CI,
	timeout: 60_000,
	expect: { timeout: 10_000 },
	reporter: [
		['line'],
		['json', { outputFile: process.env.E2E_JSON ?? 'test-results/results.json' }],
		['html', { open: 'never' }]
	],
	use: {
		...devices['Desktop Chrome'],
		trace: 'retain-on-failure',
		screenshot: 'only-on-failure',
		launchOptions: process.env.E2E_CHROMIUM ? { executablePath: process.env.E2E_CHROMIUM } : {}
	}
});
