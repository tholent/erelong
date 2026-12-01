import { isOn, type Features } from '#lib/features.ts';

/** Where SvelteKit puts the worker it builds from src/service-worker.ts. */
const WORKER = '/service-worker.js';
/** The worker names its caches with this start (see src/service-worker.ts). */
const CACHE_PREFIX = 'erelong-app-';

/** Both switches use the worker: `install` for the home-screen app, `offline` for starting without signal. */
export function wantsServiceWorker(features: Features): boolean {
	return isOn(features, 'install') || isOn(features, 'offline');
}

/** Whether the page should link the manifest and the home-screen icon (the `install` switch). */
export function manifestLink(features: Features): boolean {
	return isOn(features, 'install');
}

/**
 * Put the service worker in line with the switches: registered when either is on, removed (with its
 * saved files) when neither is. Call it only once the switches are known: an empty set means "off".
 * It does nothing where the browser has no service workers (an http address, a test) and never throws.
 */
export async function syncServiceWorker(features: Features): Promise<void> {
	try {
		const container = typeof navigator === 'undefined' ? undefined : navigator.serviceWorker;
		if (!container) return;
		if (wantsServiceWorker(features)) {
			await container.register(WORKER, { type: import.meta.env.DEV ? 'module' : 'classic' });
			return;
		}
		for (const registration of await container.getRegistrations()) await registration.unregister();
		if (typeof caches !== 'undefined') {
			for (const key of await caches.keys()) {
				if (key.startsWith(CACHE_PREFIX)) await caches.delete(key);
			}
		}
	} catch {
		// Registering is a nicety: the app works without it, so a refusal is not an error to show.
	}
}
