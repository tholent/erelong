import 'fake-indexeddb/auto';
import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardDetail, CardDetail, ChecklistItem, Member } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import * as offline from '#lib/offline/index.ts';
import * as queue from '#lib/offline/queue.ts';
import * as store from '#lib/offline/store.ts';
import CardPage from './+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };

const board: BoardDetail = {
	id: 'b1',
	name: 'Weekend jobs',
	kind: 'kanban',
	visibility: 'household',
	owner_id: 'm1',
	mine: true,
	view: 'cards',
	hidden: false,
	created_at: '2026-11-01T00:00:00Z',
	sees: [{ id: 'm1', name: 'Robin' }],
	label: 'Everyone',
	columns: [{ id: 'col1', board_id: 'b1', name: 'To do', position: 0, is_done: false }]
};

const item = (id: string, text: string, position: number): ChecklistItem => ({
	id,
	card_id: 'c1',
	text,
	checked: false,
	checked_at: null,
	position
});

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

/** A stand-in server that can lose its signal: while `down`, every request fails the way a dead network does. */
class FakeServer {
	down = false;
	card: CardDetail = {
		id: 'c1',
		board_id: 'b1',
		column_id: 'col1',
		type: 'trip',
		title: 'Saturday shop',
		description: '',
		position: 0,
		due_at: null,
		labels: [],
		status: 'open',
		done_at: null,
		assignee_ids: [],
		hidden: false,
		created_by: 'm1',
		created_at: '2026-11-30T09:00:00Z',
		updated_at: '2026-11-30T09:00:00Z',
		items_total: 3,
		items_checked: 0,
		items: [item('t0', 'Milk', 0), item('t1', 'Eggs', 1), item('t2', 'Bread', 2)]
	};
	puts: { path: string; checked: boolean }[] = [];
	itemGone = false;

	handle = async (path: string, init?: RequestInit): Promise<Response> => {
		if (this.down) throw new TypeError('Failed to fetch');
		const method = init?.method ?? 'GET';
		if (method === 'GET' && path === '/api/v1/cards/c1') {
			const items = this.card.items;
			return json(200, { ...this.card, items_checked: items.filter((one) => one.checked).length });
		}
		if (method === 'GET' && path === '/api/v1/boards/b1') return json(200, board);
		if (method === 'GET' && path === '/api/v1/members') return json(200, [robin]);
		const put = /^\/api\/v1\/cards\/c1\/items\/(\w+)\/checked$/.exec(path);
		if (method === 'PUT' && put) {
			const checked = JSON.parse(init?.body as string).checked as boolean;
			this.puts.push({ path, checked });
			const found = this.card.items.find((one) => one.id === put[1]);
			if (!found || this.itemGone)
				return json(404, { type: 'https://erelong.invalid/problems/not-found', title: 'No such item.' });
			found.checked = checked;
			return json(200, found);
		}
		throw new Error(`unexpected request: ${method} ${path}`);
	};
}

let server: FakeServer;
const features = { boards: true, cards: true, trips: true, offline: true };

async function open() {
	render(CardPage, { params: { id: 'b1', cardId: 'c1' } });
	await screen.findByRole('heading', { level: 1 });
}

const box = (name: string) => within(screen.getByRole('region', { name: 'Trip list' })).getByRole('checkbox', { name });

beforeEach(async () => {
	server = new FakeServer();
	vi.stubGlobal('fetch', vi.fn(server.handle));
	await store.destroy();
	await store.adopt('m1');
	offline.stopSync();
	await offline.clearAll();
	await store.adopt('m1');
	app.me = { member: robin, household: { id: 'h', name: 'The Test House' }, appearance: DEFAULT_APPEARANCE };
	app.phase = 'signed-in';
	app.features = features;
});

afterEach(() => {
	app.features = {};
	app.me = null;
	app.channel = null;
	vi.unstubAllGlobals();
});

describe('ticking with no signal', () => {
	it('shows the item ticked, says it is saved on the phone, and later sends one PUT with the state', async () => {
		await open();
		server.down = true;
		await userEvent.click(box('Milk'));
		expect(await screen.findByText(/Saved on this phone\. It will be sent when you have a signal\./)).toBeInTheDocument();
		expect(app.waiting).toBe(1); // the layout's banner says how many
		expect(screen.queryByRole('alert')).toBeNull();
		expect(box('Milk')).toBeChecked();
		expect(server.puts).toEqual([]);

		server.down = false;
		await offline.drain();
		await waitFor(() => expect(server.puts).toHaveLength(1));
		expect(server.puts[0]).toEqual({ path: '/api/v1/cards/c1/items/t0/checked', checked: true });
		await waitFor(() => expect(screen.queryByText(/Saved on this phone/)).toBeNull());
		expect(box('Milk')).toBeChecked();
		expect(await queue.waiting()).toEqual([]);
	});

	it('keeps only the last choice when the item is ticked and unticked', async () => {
		await open();
		server.down = true;
		await userEvent.click(box('Milk'));
		await userEvent.click(box('Milk'));
		await waitFor(async () => expect((await queue.waiting()).map((tick) => tick.checked)).toEqual([false]));
		server.down = false;
		await offline.drain();
		expect(server.puts.map((one) => one.checked)).toEqual([false]);
	});

	it('drops a tick for an item that was deleted meanwhile, without a word', async () => {
		await open();
		server.down = true;
		await userEvent.click(box('Eggs'));
		await screen.findByText(/Saved on this phone/);
		server.down = false;
		server.itemGone = true;
		await offline.drain();
		await waitFor(() => expect(screen.queryByText(/Saved on this phone/)).toBeNull());
		expect(screen.queryByRole('alert')).toBeNull();
		expect(app.unsent).toBe(0);
	});

	it('opens from the copy on the phone, with the waiting ticks laid over it', async () => {
		await open();
		server.down = true;
		await userEvent.click(box('Bread'));
		await screen.findByText(/Saved on this phone/);
		// the page is left and opened again, still with no signal
		document.body.innerHTML = '';
		await open();
		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Saturday shop');
		expect(box('Bread')).toBeChecked();
		expect(box('Milk')).not.toBeChecked();
		expect(app.waiting).toBe(1); // the layout's banner says how many
	});

	it('says plainly that it cannot reach the server for any other change, and queues nothing', async () => {
		await open();
		server.down = true;
		await userEvent.click(screen.getByRole('button', { name: 'Mark “Saturday shop” done' }));
		expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server');
		expect(await queue.waiting()).toEqual([]);
	});

	it('shows the error and keeps nothing when the switch is off', async () => {
		app.features = { boards: true, cards: true, trips: true };
		await open();
		server.down = true;
		await userEvent.click(box('Milk'));
		expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server');
		expect(screen.queryByText(/Saved on this phone/)).toBeNull();
		expect(await queue.waiting()).toEqual([]);
		expect(await store.keys()).toEqual([]);
	});
});
