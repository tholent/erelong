import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Me } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import * as offline from '#lib/offline/index.ts';
import * as queue from '#lib/offline/queue.ts';
import * as store from '#lib/offline/store.ts';

const me = (id: string, name: string): Me => ({
	member: { id, name, role: 'adult', tz: 'UTC', color: 'teal', pending: false },
	household: { id: 'h', name: 'The Test House' },
	appearance: DEFAULT_APPEARANCE
});

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

interface World {
	down: boolean;
	member: Me | null;
	features: Record<string, boolean>;
}

let world: World;

function serve() {
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string) => {
			if (world.down) throw new TypeError('Failed to fetch');
			if (path === '/api/v1/setup/status') return json(200, { needs_setup: false });
			if (path === '/api/v1/features') return json(200, { features: world.features });
			if (path === '/api/v1/auth/me')
				return world.member
					? json(200, world.member)
					: json(401, { type: 'https://erelong.invalid/problems/unauthorized', title: 'Sign in first.' });
			throw new Error(`unexpected request: ${path}`);
		})
	);
}

/** An event stream that never says anything. */
class Quiet {
	addEventListener() {}
	close() {}
}

beforeEach(async () => {
	vi.stubGlobal('EventSource', Object.assign(Quiet, { CLOSED: 2 }));
	world = { down: false, member: me('m1', 'Robin'), features: { boards: true, cards: true, offline: true } };
	serve();
	await store.destroy();
});

afterEach(async () => {
	app.signOutLocally();
	app.features = {};
	app.fromSaved = false;
	await store.destroy();
	vi.unstubAllGlobals();
});

describe('starting the app', () => {
	it('keeps a copy of who is signed in, and the switches, when the switch is on', async () => {
		await app.load();
		expect(app.phase).toBe('signed-in');
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		expect(await store.owner()).toBe('m1');
	});

	it('starts signed in from the saved copy when the server cannot be reached', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		// the page is closed and opened again later, with no signal
		app.channel?.stop();
		app.channel = null;
		app.me = null;
		app.phase = 'loading';
		offline.stopSync();
		app.features = {};
		world.down = true;
		await app.load();
		expect(app.phase).toBe('signed-in');
		expect((app.me as Me | null)?.member.name).toBe('Robin');
		expect(app.features).toMatchObject({ offline: true, cards: true });
		expect(app.signal).toBe('none');
		expect(app.fromSaved).toBe(true);
	});

	it('says it cannot reach the server when nothing was saved', async () => {
		world.down = true;
		await app.load();
		expect(app.phase).toBe('unreachable');
	});

	it('does not start from a copy while the switch is off, and deletes the old store', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		app.signOutLocally(true);
		world.features = { boards: true, cards: true };
		await app.load();
		await vi.waitFor(async () => expect((await indexedDB.databases()).map((one) => one.name)).not.toContain(store.DATABASE));
		app.signOutLocally(true);
		world.down = true;
		await app.load();
		expect(app.phase).toBe('unreachable');
	});

	it('keeps nothing at all while the switch is off', async () => {
		world.features = { boards: true, cards: true };
		await app.load();
		expect(app.phase).toBe('signed-in');
		await new Promise((resolve) => setTimeout(resolve, 30));
		expect((await indexedDB.databases()).map((one) => one.name)).not.toContain(store.DATABASE);
	});

	it('goes to the sign-in page, not the saved copy, when the server says the login ended; waiting ticks stay', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		await queue.enqueue('c1', 'i1', true);
		world.member = null;
		await app.load();
		expect(app.phase).toBe('signed-out');
		await vi.waitFor(async () => expect(await store.get('session')).toBeNull());
		expect(await queue.waiting()).toHaveLength(1);
	});
});

describe('who it belongs to', () => {
	it('signing out on purpose deletes the copies and the waiting ticks', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		await queue.enqueue('c1', 'i1', true);
		app.signOutLocally();
		await vi.waitFor(async () => expect(await store.keys()).toEqual([]));
		expect(await queue.waiting()).toEqual([]);
	});

	it('a different member signing in deletes the first member’s copies and waiting ticks', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		await queue.enqueue('c1', 'i1', true);
		app.signOutLocally(true); // the first login ended; their ticks wait
		expect(app.phase).toBe('signed-out');
		app.signIn(me('m2', 'Quinn'));
		await vi.waitFor(async () => expect(await store.owner()).toBe('m2'));
		expect(await queue.waiting()).toEqual([]);
		expect((await store.get<{ me: Me }>('session'))?.value.me.member.id).toBe('m2');
	});

	it('removes the saved data on request and stays the same member’s', async () => {
		await app.load();
		await vi.waitFor(async () => expect(await store.get('session')).not.toBeNull());
		await queue.enqueue('c1', 'i1', true);
		await app.clearOfflineData();
		expect(await store.keys()).toEqual([]);
		expect(await queue.waiting()).toEqual([]);
		expect(await store.owner()).toBe('m1');
	});
});
