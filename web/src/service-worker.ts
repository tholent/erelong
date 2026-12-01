// The app's own files, kept so erelong starts with no signal (ADR-019). It never sees family data: the
// rules in sw-rules.ts send every /api/ request, and everything that is not a plain GET, to the network.
import { version } from '$app/env';
import { assets, immutable } from '$app/manifest';
import { self as worker } from '$app/service-worker';
import { NAVIGATE_WAIT_MS, SHELL, strategyFor } from '#lib/sw-rules.ts';

// 'erelong-app-' is also what install.ts looks for when it clears the caches.
const CACHE = `erelong-app-${version}`;
// SvelteKit lists the paths without the leading slash; the rules compare whole paths.
const rooted = (file: { path: string }) => (file.path.startsWith('/') ? file.path : `/${file.path}`);
const OWN_FILES = [...immutable.map(rooted), ...assets.map(rooted), SHELL];
const PRECACHED: ReadonlySet<string> = new Set(OWN_FILES);

worker.addEventListener('install', (event) => {
	// No skipWaiting: an updated worker waits until every open erelong window is closed. A page still
	// running the old build would otherwise lose the old files it loads later, mid-use.
	event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(OWN_FILES)));
});

worker.addEventListener('activate', (event) => {
	event.waitUntil(
		(async () => {
			for (const key of await caches.keys()) {
				if (key.startsWith('erelong-app-') && key !== CACHE) await caches.delete(key);
			}
			// Safe because activation only happens with no old page open (see install): the first
			// worker takes over the page that registered it, so offline start works without a reload.
			await worker.clients.claim();
		})()
	);
});

async function cacheFirst(request: Request): Promise<Response> {
	const cache = await caches.open(CACHE);
	const saved = await cache.match(request);
	if (saved) return saved;
	const response = await fetch(request);
	if (response.ok && response.type === 'basic') await cache.put(request, response.clone());
	return response;
}

async function navigate(request: Request): Promise<Response> {
	const cache = await caches.open(CACHE);
	const shell = () => cache.match(SHELL);
	const network = fetch(request);
	const late = new Promise<null>((resolve) => setTimeout(() => resolve(null), NAVIGATE_WAIT_MS));
	try {
		const winner = await Promise.race([network, late]);
		if (winner) return winner;
		// Slow: show the saved shell now, unless there is none; then keep waiting for the network.
		return (await shell()) ?? (await network);
	} catch {
		return (await shell()) ?? Response.error();
	}
}

worker.addEventListener('fetch', (event) => {
	const how = strategyFor(event.request, worker.location.origin, PRECACHED);
	if (how === 'ignore') return;
	event.respondWith(how === 'navigate' ? navigate(event.request) : cacheFirst(event.request));
});
