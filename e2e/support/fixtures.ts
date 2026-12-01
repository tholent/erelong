import { test as base } from '@playwright/test';
import { serverLog, startServer, stopServer, type Server } from './server.ts';

/**
 * `server` is a fresh erelong with no household yet, started for this one journey and stopped after
 * it (a server holds one household, and its setup code works once). `baseURL` points at it.
 */
export const test = base.extend<{ server: Server }>({
	server: async ({}, use, info) => {
		const server = await startServer();
		await use(server);
		await stopServer(server);
		if (info.status !== info.expectedStatus) {
			await info.attach('server.log', { body: await serverLog(server), contentType: 'text/plain' });
		}
	},
	baseURL: async ({ server }, use) => use(server.baseUrl)
});

export { expect } from '@playwright/test';
