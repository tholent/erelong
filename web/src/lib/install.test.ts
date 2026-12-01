import { afterEach, describe, expect, it, vi } from 'vitest';
import { manifestLink, syncServiceWorker, wantsServiceWorker } from '#lib/install.ts';

function fake(registered = 2) {
	const registrations = Array.from({ length: registered }, () => ({ unregister: vi.fn(async () => true) }));
	const container = {
		register: vi.fn(async (_url: string, _options?: object) => ({})),
		getRegistrations: vi.fn(async () => registrations)
	};
	vi.stubGlobal('navigator', { serviceWorker: container });
	return { container, registrations };
}

function fakeCaches(keys: string[]) {
	const deleted: string[] = [];
	vi.stubGlobal('caches', {
		keys: async () => keys,
		delete: async (key: string) => (deleted.push(key), true)
	});
	return deleted;
}

afterEach(() => vi.unstubAllGlobals());

describe('the service worker follows the switches', () => {
	it('registers the worker when install is on', async () => {
		const { container } = fake();
		await syncServiceWorker({ install: true });
		expect(container.register).toHaveBeenCalledOnce();
		expect(container.register.mock.calls[0][0]).toBe('/service-worker.js');
		expect(container.getRegistrations).not.toHaveBeenCalled();
	});

	it('registers the worker when only offline is on', async () => {
		const { container } = fake();
		await syncServiceWorker({ offline: true, cards: true });
		expect(container.register).toHaveBeenCalledOnce();
	});

	it('removes the worker and its saved files when neither is on, and only erelong’s own', async () => {
		const { container, registrations } = fake(2);
		const deleted = fakeCaches(['erelong-app-v1', 'erelong-app-v2', 'someone-elses']);
		await syncServiceWorker({ boards: true });
		expect(container.register).not.toHaveBeenCalled();
		for (const registration of registrations) expect(registration.unregister).toHaveBeenCalledOnce();
		expect(deleted).toEqual(['erelong-app-v1', 'erelong-app-v2']);
	});

	it('treats an empty set of switches as both off', async () => {
		const { registrations } = fake(1);
		await syncServiceWorker({});
		expect(registrations[0].unregister).toHaveBeenCalledOnce();
	});

	it('does nothing, and does not throw, where the browser has no service workers', async () => {
		vi.stubGlobal('navigator', {});
		await expect(syncServiceWorker({ install: true })).resolves.toBeUndefined();
		await expect(syncServiceWorker({})).resolves.toBeUndefined();
	});

	it('does not throw when the browser refuses', async () => {
		const { container } = fake();
		container.register.mockRejectedValueOnce(new Error('insecure'));
		await expect(syncServiceWorker({ install: true })).resolves.toBeUndefined();
		container.getRegistrations.mockRejectedValueOnce(new Error('no'));
		await expect(syncServiceWorker({})).resolves.toBeUndefined();
	});
});

describe('which switch wants what', () => {
	it('links the manifest only for install', () => {
		expect(manifestLink({ install: true })).toBe(true);
		expect(manifestLink({ offline: true })).toBe(false);
		expect(manifestLink({})).toBe(false);
	});

	it('wants the worker for either switch', () => {
		expect(wantsServiceWorker({ install: true })).toBe(true);
		expect(wantsServiceWorker({ offline: true })).toBe(true);
		expect(wantsServiceWorker({ install: false, offline: false })).toBe(false);
	});
});
