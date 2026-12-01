import 'fake-indexeddb/auto';
import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Member } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import Banner from '#lib/offline/Banner.svelte';
import * as offline from '#lib/offline/index.ts';
import * as queue from '#lib/offline/queue.ts';
import * as store from '#lib/offline/store.ts';
import * as sync from '#lib/offline/sync.ts';
import Home from './+page.svelte';

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

let calls: string[];

beforeEach(async () => {
	calls = [];
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string, init?: RequestInit) => {
			calls.push(`${init?.method ?? 'GET'} ${path}`);
			if (path === '/api/v1/members') return json(200, [robin]);
			if (path === '/api/v1/auth/logout') return new Response(null, { status: 204 });
			throw new Error(`unexpected request: ${path}`);
		})
	);
	await store.destroy();
	await offline.clearAll();
	await store.adopt('m1');
	app.me = { member: robin, household: { id: 'h', name: 'The Test House' }, appearance: DEFAULT_APPEARANCE };
	app.phase = 'signed-in';
	app.features = { boards: true, cards: true, offline: true };
});

afterEach(() => {
	app.features = {};
	app.me = null;
	app.phase = 'loading';
	vi.unstubAllGlobals();
});

describe('signing out with ticks waiting', () => {
	it('asks first, and "Stay signed in" changes nothing', async () => {
		await queue.enqueue('c1', 'i1', true);
		await queue.enqueue('c1', 'i2', true);
		render(Home);
		await vi.waitFor(() => expect(app.waiting).toBe(2));
		await userEvent.click(screen.getByRole('button', { name: 'Sign out' }));
		expect(screen.getByText(/2 ticks have not reached the server yet\./)).toHaveTextContent('Sign out and lose them?');
		await userEvent.click(screen.getByRole('button', { name: 'Stay signed in' }));
		expect(screen.queryByText(/have not reached the server/)).toBeNull();
		expect(app.phase).toBe('signed-in');
		expect(calls).not.toContain('POST /api/v1/auth/logout');
		expect(await queue.waiting()).toHaveLength(2);
	});

	it('"Sign out" signs out and deletes the waiting ticks', async () => {
		await queue.enqueue('c1', 'i1', true);
		render(Home);
		await vi.waitFor(() => expect(app.waiting).toBe(1));
		await userEvent.click(screen.getByRole('button', { name: 'Sign out' }));
		expect(screen.getByText(/1 tick has not reached the server yet\./)).toBeInTheDocument();
		await userEvent.click(screen.getAllByRole('button', { name: 'Sign out' })[0]);
		await waitFor(() => expect(app.phase).toBe('signed-out'));
		await vi.waitFor(async () => expect(await queue.waiting()).toEqual([]));
	});

	it('signs out at once when nothing waits', async () => {
		render(Home);
		await userEvent.click(screen.getByRole('button', { name: 'Sign out' }));
		await waitFor(() => expect(app.phase).toBe('signed-out'));
	});
});

describe('removing the saved data', () => {
	it('is there only while the switch is on', () => {
		app.features = { boards: true, cards: true };
		render(Home);
		expect(screen.queryByRole('button', { name: 'Remove saved data from this phone' })).toBeNull();
	});

	it('deletes the copies and says so', async () => {
		await store.put('boards', [1]);
		render(Home);
		await userEvent.click(screen.getByRole('button', { name: 'Remove saved data from this phone' }));
		expect(await screen.findByText('Saved data removed from this phone.')).toBeInTheDocument();
		expect(await store.keys()).toEqual([]);
	});

	it('asks first when ticks are waiting', async () => {
		await queue.enqueue('c1', 'i1', true);
		render(Home);
		await vi.waitFor(() => expect(app.waiting).toBe(1));
		await userEvent.click(screen.getByRole('button', { name: 'Remove saved data from this phone' }));
		expect(await queue.waiting()).toHaveLength(1);
		await userEvent.click(screen.getByRole('button', { name: 'Remove' }));
		await vi.waitFor(async () => expect(await queue.waiting()).toEqual([]));
	});
});

describe('the banner', () => {
	beforeEach(() => {
		sync.resetStatus();
		sync.setSignal('ok');
	});

	it('says there is no signal, calmly, and that ticking still works', () => {
		render(Banner);
		expect(screen.queryByRole('status')).toBeNull();
		sync.setSignal('none');
		return waitFor(() =>
			expect(screen.getByRole('status')).toHaveTextContent('No signal. You can still tick items on a trip.')
		);
	});

	it('counts what waits, and lets the person dismiss ticks that could not be sent', async () => {
		await queue.enqueue('c1', 'i1', true);
		render(Banner);
		expect(await screen.findByText('1 waiting to send')).toBeInTheDocument();
		await queue.settle((await queue.waiting())[0]);
		await waitFor(() => expect(screen.queryByRole('status')).toBeNull());
		// a refused tick
		vi.stubGlobal('fetch', vi.fn(async () => json(422, { title: 'No.' })));
		await queue.enqueue('c1', 'i2', true);
		await sync.drain();
		expect(await screen.findByText(/1 tick could not be sent\./)).toBeInTheDocument();
		await userEvent.click(screen.getByRole('button', { name: 'OK' }));
		await waitFor(() => expect(screen.queryByRole('status')).toBeNull());
	});

	it('is not there with the switch off', () => {
		app.features = { boards: true };
		sync.setSignal('none');
		render(Banner);
		expect(screen.queryByRole('status')).toBeNull();
	});
});
