// Stage 4 review findings R1, R2 and R3 (ADR-019, Amendment): what the phone does when a person leaves or is gone. Made-up names only.
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, type Me } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import * as offline from '#lib/offline/index.ts';
import { readThrough } from '#lib/offline/readThrough.ts';
import * as store from '#lib/offline/store.ts';

const me = (id: string, name: string): Me => ({
	member: { id, name, role: 'adult', tz: 'UTC', color: 'teal', pending: false },
	household: { id: 'h', name: 'The Test House' },
	appearance: DEFAULT_APPEARANCE
});
const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

// The server, as the browser sees it: a cookie jar that only the server's answers change.
let down = false;
let cookieFor: Me | null = me('m1', 'Robin');
const calls: string[] = [];

class Quiet {
	addEventListener() {}
	close() {}
}

beforeEach(async () => {
	down = false;
	cookieFor = me('m1', 'Robin');
	calls.length = 0;
	vi.stubGlobal('EventSource', Object.assign(Quiet, { CLOSED: 2 }));
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string, init?: RequestInit) => {
			calls.push(`${init?.method ?? 'GET'} ${path}`);
			if (down) throw new TypeError('Failed to fetch');
			if (path === '/api/v1/setup/status') return json(200, { needs_setup: false });
			if (path === '/api/v1/features') return json(200, { features: { boards: true, cards: true, offline: true } });
			if (path === '/api/v1/auth/logout') {
				cookieFor = null; // the server ends the login and clears the cookie
				return new Response(null, { status: 204 });
			}
			if (path === '/api/v1/auth/me')
				return cookieFor ? json(200, cookieFor) : json(401, { type: 'x/unauthorized', title: 'Sign in first.' });
			throw new Error(`unexpected ${path}`);
		})
	);
	await store.destroy();
});

afterEach(async () => {
	app.signOutLocally();
	app.features = {};
	await store.destroy();
	vi.unstubAllGlobals();
});

describe('signing out with no signal', () => {
	it('ends the login on the server when the signal returns, so the next start is not signed in as the last person', async () => {
		await app.load();
		expect(app.me?.member.name).toBe('Robin');

		// In the shop, no signal: Robin taps "Sign out" and hands the phone over.
		down = true;
		await app.signOut().catch(() => {});
		expect(app.phase).toBe('signed-out'); // looks signed out
		expect(cookieFor?.member.name).toBe('Robin'); // the server never heard; the cookie is still there

		// Back home, signal returns; the next person opens the app.
		down = false;
		app.phase = 'loading';
		await app.load();
		// one try that never got there, and one when the signal returned
		expect(calls.filter((c) => c === 'POST /api/v1/auth/logout')).toHaveLength(2);
		expect(app.phase).toBe('signed-out');
	});
});

describe('a sign-out still owed', () => {
	it('is dropped when someone signs in afresh, so the next start does not end their login', async () => {
		await app.load();
		down = true;
		await app.signOut().catch(() => {});
		down = false;
		// Quinn signs in on the login page before the app has started again.
		app.signIn(me('m2', 'Quinn'));
		cookieFor = me('m2', 'Quinn');
		app.phase = 'loading';
		await app.load();
		expect(app.me?.member.name).toBe('Quinn');
		expect(calls.filter((c) => c === 'POST /api/v1/auth/logout')).toHaveLength(1); // only the one that never got there
	});
});

describe('a board the member has lost sight of', () => {
	const none = () => Promise.reject(new ApiError(0, 'offline', 'no signal'));
	const setup = async () => {
		offline.configure(() => true);
		await store.adopt('m2');
		const board = { id: 'B', name: 'Surprise party', sees: [] };
		const card = { id: 'C', title: 'Buy the present', board_id: 'B', items: [] };
		await readThrough('board:B', async () => board);
		await readThrough('board:B:cards', async () => [card]);
		await readThrough('card:C', async () => card);
		await readThrough('today', async () => ({ cards: [card] }));
	};

	it('is forgotten with its cards when the fresh board list no longer has it', async () => {
		await setup();
		await readThrough('boards', async () => []);
		expect(await store.keys()).toEqual(['boards']);
		await expect(readThrough('card:C', none)).rejects.toMatchObject({ status: 0 });
	});

	it('is forgotten with its cards when the server says there is no such board', async () => {
		await setup();
		await readThrough('board:B', () => Promise.reject(new ApiError(404, 'not-found', 'No such board.'))).catch(() => {});
		expect(await store.keys()).toEqual([]);
	});

	it('keeps the boards that are still on the list, and their cards', async () => {
		await setup();
		await readThrough('boards', async () => [{ id: 'B' }]);
		expect((await store.keys()).sort()).toEqual(['board:B', 'board:B:cards', 'boards', 'card:C', 'today']);
	});
});

describe('the saved copy of a long absence', () => {
	it('does not start the app as the last member from a copy older than a login lasts', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		// Robin is removed on the server meanwhile (the phone cannot know); a year passes away from home.
		cookieFor = null;
		vi.useFakeTimers({ toFake: ['Date'] });
		vi.setSystemTime(Date.now() + 365 * 24 * 3600 * 1000);
		app.channel?.stop();
		app.channel = null;
		app.me = null;
		app.phase = 'loading';
		offline.stopSync();
		down = true;
		await app.load();
		vi.useRealTimers();
		expect(app.phase).not.toBe('signed-in');
	});
});
