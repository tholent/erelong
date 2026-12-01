import { describe, expect, it } from 'vitest';
import { strategyFor, type RequestInfo } from '#lib/sw-rules.ts';

const ORIGIN = 'https://home.example';
const OWN = new Set(['/index.html', '/manifest.webmanifest', '/icons/icon-192.png', '/_app/immutable/entry/app.abc.js', '/theme-init.js']);

const ask = (url: string, method = 'GET', mode = 'cors') => strategyFor({ method, url, mode } satisfies RequestInfo, ORIGIN, OWN);

describe('what the service worker does with a request', () => {
	it('never touches the family data or its live stream', () => {
		for (const path of ['/api', '/api/', '/api/v1/events/stream', '/api/v1/cards/1', '/api/v1/today?tz=UTC']) {
			for (const mode of ['cors', 'same-origin', 'navigate', 'no-cors']) {
				expect(ask(ORIGIN + path, 'GET', mode), `${mode} ${path}`).toBe('ignore');
			}
		}
	});

	it('never touches a request that is not a plain GET', () => {
		for (const method of ['POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS', 'get']) {
			for (const path of ['/', '/index.html', '/_app/immutable/entry/app.abc.js', '/api/v1/events/stream', '/boards/1', '/icons/icon-192.png']) {
				expect(ask(ORIGIN + path, method, 'navigate'), `${method} ${path}`).toBe('ignore');
				expect(ask(ORIGIN + path, method), `${method} ${path}`).toBe('ignore');
			}
		}
	});

	it('never touches another site', () => {
		for (const url of [
			'https://other.example/_app/immutable/x.js',
			'https://other.example/',
			'http://home.example/',
			'https://home.example:8443/',
			'https://cdn.home.example/index.html'
		]) {
			expect(ask(url, 'GET', 'navigate'), url).toBe('ignore');
			expect(ask(url), url).toBe('ignore');
		}
	});

	it('answers the app’s own saved files from the cache first', () => {
		for (const path of ['/index.html', '/manifest.webmanifest', '/icons/icon-192.png', '/_app/immutable/entry/app.abc.js', '/theme-init.js']) {
			expect(ask(ORIGIN + path), path).toBe('cache-first');
		}
		// a hashed file is trusted by its place even when this worker did not list it
		expect(ask(ORIGIN + '/_app/immutable/chunks/new.js')).toBe('cache-first');
	});

	it('does not treat a file with a query string as a saved one', () => {
		expect(ask(ORIGIN + '/theme-init.js?x=1')).toBe('ignore');
		expect(ask(ORIGIN + '/_app/immutable/entry/app.abc.js?x=1')).toBe('ignore');
	});

	it('sends a page load to the network first, with the saved shell as the fallback', () => {
		for (const path of ['/', '/login', '/boards/7', '/boards/7/cards/3', '/account', '/index.html']) {
			expect(ask(ORIGIN + path, 'GET', 'navigate'), path).toBe('navigate');
		}
	});

	it('leaves everything else to the network', () => {
		for (const path of ['/healthz', '/service-worker.js', '/robots.txt', '/_app/version.json', '/something.json']) {
			expect(ask(ORIGIN + path), path).toBe('ignore');
		}
	});

	it('does not throw on a url it cannot read', () => {
		expect(ask('not a url')).toBe('ignore');
	});
});
