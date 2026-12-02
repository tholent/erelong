import 'fake-indexeddb/auto';
import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Member, Today, TodayCard } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import { LiveChannel } from '#lib/live.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import * as offline from '#lib/offline/index.ts';
import * as queue from '#lib/offline/queue.ts';
import * as store from '#lib/offline/store.ts';
import Home from '../+page.svelte';
import TodayPage from './+page.svelte';

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };
const quinn: Member = { id: 'm2', name: 'Quinn', role: 'member', tz: 'UTC', color: 'plum', pending: false };

const row = (id: string, title: string, changes: Partial<TodayCard> = {}): TodayCard => ({
	id,
	board_id: 'b1',
	board_name: 'Weekend jobs',
	column_id: 'c1',
	type: 'task',
	title,
	due_at: null,
	overdue: false,
	assignee_ids: ['m1'],
	items_total: 0,
	items_checked: 0,
	...changes
});

const list = (cards: TodayCard[], total = cards.length): Today => ({
	cards,
	total,
	shown: cards.length,
	more: total > cards.length
});

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

/** What the fake server does with `GET /api/v1/today?limit=N`: `answer` is the whole list, cut to the limit. */
let everything: TodayCard[];
let mode: 'ok' | 'down' | 'signed-out' | 'fault';

function serve() {
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string) => {
			if (mode === 'down') throw new TypeError('Failed to fetch');
			if (mode === 'signed-out') return json(401, { type: 'https://erelong.invalid/problems/not-signed-in', title: 'Sign in first.' });
			if (mode === 'fault') return json(500, { title: 'Something broke.' });
			if (path === '/api/v1/members') return json(200, [robin, quinn]);
			const asked = /^\/api\/v1\/today(?:\?limit=(\d+))?$/.exec(path);
			if (asked) {
				const limit = Number(asked[1] ?? 7);
				return json(200, list(everything.slice(0, limit), everything.length));
			}
			throw new Error(`unexpected request: ${path}`);
		})
	);
}

const calls = () => vi.mocked(fetch).mock.calls.map(([path]) => String(path));

beforeEach(async () => {
	mode = 'ok';
	everything = [];
	await store.destroy();
	await offline.clearAll();
	await store.adopt('m1');
	app.features = { boards: true, cards: true, today: true };
	app.me = { member: { ...robin }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
	app.phase = 'signed-in';
	app.channel = null;
	serve();
});

afterEach(() => {
	vi.useRealTimers();
	vi.unstubAllGlobals();
	app.features = {};
	app.me = null;
	app.channel = null;
});

describe('the Today screen', () => {
	it('says plainly and kindly when there is nothing', async () => {
		render(TodayPage);
		expect(await screen.findByText('Nothing for you today.')).toBeInTheDocument();
		expect(screen.getByText('Cards assigned to you show here.')).toBeInTheDocument();
		expect(screen.getByRole('heading', { name: 'Today' })).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Show more' })).toBeNull();
	});

	it('shows the cards in the server\'s order, each linking to its card', async () => {
		everything = [row('k3', 'Pay the bill'), row('k1', 'Sort the shelves'), row('k2', 'Paint the gate')];
		render(TodayPage);
		const links = await screen.findAllByRole('link', { name: /Pay the bill|Sort the shelves|Paint the gate/ });
		expect(links.map((a) => within(a).getByRole('strong').textContent)).toEqual(['Pay the bill', 'Sort the shelves', 'Paint the gate']);
		expect(links[0]).toHaveAttribute('href', '/boards/b1/cards/k3');
		expect(within(links[0]).getByText('Weekend jobs')).toBeInTheDocument();
	});

	it('says overdue, due today and a plain date in words', async () => {
		vi.useFakeTimers({ toFake: ['Date'] });
		vi.setSystemTime(new Date('2026-12-01T10:00:00Z'));
		everything = [
			row('k1', 'Late one', { due_at: '2026-11-20T23:59:00Z', overdue: true }),
			row('k2', 'Today one', { due_at: '2026-12-01T17:30:00Z' }),
			row('k3', 'Far one', { due_at: '2099-03-14T23:59:00Z' }),
			row('k4', 'No date')
		];
		render(TodayPage);
		const late = await screen.findByRole('link', { name: /Late one/ });
		expect(within(late).getByText('Overdue · Fri 20 Nov')).toBeInTheDocument();
		expect(within(screen.getByRole('link', { name: /Far one/ })).getByText('Due Sat 14 Mar 2099')).toBeInTheDocument();
		expect(within(screen.getByRole('link', { name: /No date/ })).queryByText(/Due|Overdue/)).toBeNull();
		expect(within(screen.getByRole('link', { name: /Today one/ })).getByText('Due today, 17:30')).toBeInTheDocument();
	});

	it('marks a trip with a chip and counts ticked items; a plain card says n of m', async () => {
		app.features = { boards: true, cards: true, today: true, trips: true };
		everything = [
			row('k1', 'Saturday shop', { type: 'trip', items_total: 5, items_checked: 2 }),
			row('k2', 'Spring clean', { items_total: 4, items_checked: 1 })
		];
		render(TodayPage);
		const trip = await screen.findByRole('link', { name: /Saturday shop/ });
		expect(within(trip).getByText('Trip')).toBeInTheDocument();
		expect(within(trip).getByText('2 of 5 ticked')).toBeInTheDocument();
		const task = screen.getByRole('link', { name: /Spring clean/ });
		expect(within(task).queryByText('Trip')).toBeNull();
		expect(within(task).getByText('1 of 4')).toBeInTheDocument();
	});

	it('shows who a card is assigned to', async () => {
		everything = [row('k1', 'Sort the shelves', { assignee_ids: ['m1', 'm2'] })];
		render(TodayPage);
		const link = await screen.findByRole('link', { name: /Sort the shelves/ });
		await waitFor(() => expect(within(link).getByRole('img', { name: 'Quinn' })).toBeInTheDocument());
		expect(within(link).getByRole('img', { name: 'Robin' })).toBeInTheDocument();
	});

	it('shows 7, says how many more there are, and asks for 14 on "Show more", keeping the list meanwhile', async () => {
		everything = Array.from({ length: 12 }, (_, n) => row(`k${n}`, `Card ${n}`));
		render(TodayPage);
		await screen.findByRole('link', { name: /Card 0/ });
		expect(screen.getAllByRole('link').filter((a) => a.getAttribute('href')?.includes('/cards/'))).toHaveLength(7);
		expect(screen.getByText('Showing 7 of 12')).toBeInTheDocument();
		expect(calls()).toContain('/api/v1/today?limit=7');
		await userEvent.click(screen.getByRole('button', { name: 'Show more' }));
		await screen.findByRole('link', { name: /Card 11/ });
		expect(calls()).toContain('/api/v1/today?limit=14');
		expect(screen.getAllByRole('link').filter((a) => a.getAttribute('href')?.includes('/cards/'))).toHaveLength(12);
		expect(screen.queryByRole('button', { name: 'Show more' })).toBeNull();
		expect(screen.queryByText(/^Showing/)).toBeNull();
	});

	it('does not clear the list while the next, bigger one is on its way', async () => {
		everything = Array.from({ length: 12 }, (_, n) => row(`k${n}`, `Card ${n}`));
		render(TodayPage);
		await screen.findByRole('link', { name: /Card 0/ });
		let release!: () => void;
		const gate = new Promise<void>((resolve) => (release = resolve));
		const first = vi.mocked(fetch).getMockImplementation()!;
		vi.mocked(fetch).mockImplementation(async (path, init) => {
			if (String(path).includes('limit=14')) await gate;
			return first(path, init);
		});
		await userEvent.click(screen.getByRole('button', { name: 'Show more' }));
		expect(screen.getByRole('link', { name: /Card 0/ })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Show more' })).toBeDisabled();
		release();
		await screen.findByRole('link', { name: /Card 11/ });
	});

	it('says the screen is not available, and asks nothing, with the switch off', async () => {
		app.features = { boards: true, cards: true };
		render(TodayPage);
		expect(screen.getByText('Not available.')).toBeInTheDocument();
		expect(screen.queryByRole('heading', { name: 'Today' })).toBeNull();
		expect(calls()).toEqual([]);
	});

	it('says what went wrong on a server fault', async () => {
		mode = 'fault';
		render(TodayPage);
		expect(await screen.findByRole('alert')).toBeInTheDocument();
		expect(screen.queryByText('Nothing for you today.')).toBeNull();
	});

	it('asks again when a card event arrives', async () => {
		class Source extends EventTarget {
			readyState = 1;
			close() {}
			emit(type: string) {
				this.dispatchEvent(Object.assign(new Event(type), { data: '{}', lastEventId: '' }));
			}
		}
		let source!: Source;
		app.channel = new LiveChannel(undefined, () => (source = new Source()) as unknown as EventSource);
		app.channel.start();
		everything = [row('k1', 'Sort the shelves')];
		render(TodayPage);
		await screen.findByRole('link', { name: /Sort the shelves/ });
		everything = [row('k2', 'Added for Robin'), ...everything];
		source.emit('card.updated');
		expect(await screen.findByRole('link', { name: /Added for Robin/ })).toBeInTheDocument();
		// a checked item and a board hidden for me change the list too
		everything = [];
		source.emit('board.pref');
		expect(await screen.findByText('Nothing for you today.')).toBeInTheDocument();
	});
});

describe('the Home link', () => {
	it('shows only with the switch on', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => json(200, [robin])));
		const { unmount } = render(Home);
		expect(await screen.findByRole('link', { name: 'Today' })).toHaveAttribute('href', '/today');
		unmount();
		app.features = { boards: true, cards: true };
		render(Home);
		await screen.findByRole('link', { name: 'Boards' });
		expect(screen.queryByRole('link', { name: 'Today' })).toBeNull();
	});
});

describe('Today with no signal', () => {
	beforeEach(() => {
		app.features = { boards: true, cards: true, today: true, trips: true, offline: true };
	});

	it('shows the copy kept on the phone, and says so', async () => {
		everything = [row('k1', 'Sort the shelves'), row('k2', 'Saturday shop', { type: 'trip', items_total: 3, items_checked: 1 })];
		const first = render(TodayPage);
		await screen.findByRole('link', { name: /Sort the shelves/ });
		first.unmount();
		mode = 'down';
		render(TodayPage);
		const trip = await screen.findByRole('link', { name: /Saturday shop/ });
		expect(within(trip).getByText('1 of 3 ticked')).toBeInTheDocument();
		expect(screen.getByRole('status')).toHaveTextContent(/^Saved on this phone, (today at \d\d:\d\d|\w{3} \d+ \w{3}, \d\d:\d\d)\.$/);
		expect(screen.queryByRole('alert')).toBeNull();
	});

	it('does not offer "Show more" on the saved copy', async () => {
		everything = Array.from({ length: 9 }, (_, n) => row(`k${n}`, `Card ${n}`));
		const first = render(TodayPage);
		await screen.findByRole('link', { name: /Card 0/ });
		first.unmount();
		mode = 'down';
		render(TodayPage);
		await screen.findByText(/Saved on this phone/);
		expect(screen.getByText('Showing 7 of 9')).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Show more' })).toBeNull();
	});

	it('says it cannot reach the server when nothing was ever saved', async () => {
		mode = 'down';
		render(TodayPage);
		expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server');
		expect(screen.queryByText(/Saved on this phone/)).toBeNull();
	});

	it('never shows the saved copy when the server says the person is signed out', async () => {
		everything = [row('k1', 'Sort the shelves')];
		const first = render(TodayPage);
		await screen.findByRole('link', { name: /Sort the shelves/ });
		first.unmount();
		mode = 'signed-out';
		render(TodayPage);
		expect(await screen.findByRole('alert')).toBeInTheDocument();
		expect(screen.queryByRole('link', { name: /Sort the shelves/ })).toBeNull();
		expect(screen.queryByText(/Saved on this phone/)).toBeNull();
	});

	it('keeps no copy with the offline switch off', async () => {
		app.features = { boards: true, cards: true, today: true };
		everything = [row('k1', 'Sort the shelves')];
		const first = render(TodayPage);
		await screen.findByRole('link', { name: /Sort the shelves/ });
		first.unmount();
		expect(await store.keys()).toEqual([]);
	});

	it('counts ticks waiting for a trip, after the page was left and opened again', async () => {
		everything = [row('k2', 'Saturday shop', { type: 'trip', items_total: 3, items_checked: 1 })];
		// The person opened the trip, so its copy is kept (one item ticked), then ticked two more with no signal.
		await store.put('card:k2', {
			id: 'k2',
			items: [
				{ id: 'i1', checked: true },
				{ id: 'i2', checked: false },
				{ id: 'i3', checked: false }
			]
		});
		await queue.enqueue('k2', 'i2', true);
		await queue.enqueue('k2', 'i3', true);
		await queue.enqueue('k2', 'i1', false);
		await queue.enqueue('k2', 'i1', true);
		const online = render(TodayPage);
		const trip = await screen.findByRole('link', { name: /Saturday shop/ });
		expect(within(trip).getByText('3 of 3 ticked')).toBeInTheDocument();
		online.unmount();
		mode = 'down';
		render(TodayPage);
		const again = await screen.findByRole('link', { name: /Saturday shop/ });
		expect(within(again).getByText('3 of 3 ticked')).toBeInTheDocument();
		expect(screen.getByText(/Saved on this phone/)).toBeInTheDocument();
	});
});
