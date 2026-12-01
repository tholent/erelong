/**
 * Which way the service worker treats a request (ADR-019). Kept apart from the worker so it can be
 * tested on its own. The worker keeps only erelong's own files; family data is never cached here.
 *
 * - 'ignore': the worker does not touch it; the browser sends it to the network as if no worker existed.
 * - 'cache-first': one of the app's own files; answer from the cache, else the network.
 * - 'navigate': a page load; the network first, the saved shell when it is slow or down.
 */
export type Strategy = 'ignore' | 'cache-first' | 'navigate';

/** The part of a Request the rules need. */
export interface RequestInfo {
	method: string;
	url: string;
	mode: string;
}

/** The page every path of the app is answered with: the app is one page (adapter-static fallback). */
export const SHELL = '/index.html';

/** How long a page load waits for the network before the saved shell is used. */
export const NAVIGATE_WAIT_MS = 4000;

const IMMUTABLE = '/_app/immutable/';

/**
 * @param request the request the worker was asked about
 * @param origin the address the app is served from, such as 'https://home.example'
 * @param precached the app's own files that the worker saved when it installed, as paths
 */
export function strategyFor(request: RequestInfo, origin: string, precached: ReadonlySet<string>): Strategy {
	if (request.method !== 'GET') return 'ignore';
	let url: URL;
	try {
		url = new URL(request.url);
	} catch {
		return 'ignore';
	}
	if (url.origin !== origin) return 'ignore';
	const path = url.pathname;
	// The family's data and its live stream: straight to the network, always.
	if (path === '/api' || path.startsWith('/api/')) return 'ignore';
	if (request.mode === 'navigate') return 'navigate';
	// A query string means the file is not the one that was saved (it could be anything).
	if (url.search === '' && (precached.has(path) || path.startsWith(IMMUTABLE))) return 'cache-first';
	return 'ignore';
}
