import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '#lib/app.svelte.ts';
import type { Board, BoardDetail, Card, CardDetail, Column, Member } from '#lib/api.ts';
import BoardView from '#lib/board/BoardView.svelte';
import { doneWords } from '#lib/board/helpers.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import CardPage from './[id]/cards/[cardId]/+page.svelte';
import DonePage from './[id]/done/+page.svelte';
import BoardList from './+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/state', () => ({ page: { params: { id: 'b1' }, url: new URL('http://x/boards/b1/done') } }));

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };
const quinn: Member = { id: 'm2', name: 'Quinn', role: 'member', tz: 'UTC', color: 'plum', pending: false };

const columns: Column[] = [
	{ id: 'c1', board_id: 'b1', name: 'To do', position: 0, is_done: false },
	{ id: 'c2', board_id: 'b1', name: 'Doing', position: 1, is_done: false },
	{ id: 'c3', board_id: 'b1', name: 'Done', position: 2, is_done: true }
];

const board = (changes: Partial<BoardDetail> = {}): BoardDetail => ({
	id: 'b1',
	name: 'Weekend jobs',
	kind: 'kanban',
	visibility: 'shared',
	owner_id: 'm1',
	mine: true,
	view: 'cards',
	hidden: false,
	created_at: '2026-12-01T00:00:00Z',
	sees: [
		{ id: 'm1', name: 'Robin' },
		{ id: 'm2', name: 'Quinn' }
	],
	label: 'Shared with Quinn',
	columns,
	...changes
});

const card = (id: string, title: string, changes: Partial<Card> = {}): Card => ({
	id,
	board_id: 'b1',
	column_id: 'c1',
	type: 'task',
	title,
	description: '',
	position: 0,
	due_at: null,
	labels: [],
	status: 'open',
	done_at: null,
	assignee_ids: [],
	hidden: false,
	created_by: 'm1',
	created_at: '2026-12-01T00:00:00Z',
	updated_at: '2026-12-01T00:00:00Z',
	items_total: 0,
	items_checked: 0,
	...changes
});

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function serve(routes: Record<string, (body: any) => Response>) {
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string, init?: RequestInit) => {
			const key = `${init?.method ?? 'GET'} ${path}`;
			const route = routes[key] ?? routes[key.split('?')[0]];
			if (!route) throw new Error(`unexpected request: ${key}`);
			return route(init?.body ? JSON.parse(init.body as string) : undefined);
		})
	);
}

const calls = () => vi.mocked(fetch).mock.calls.map(([path, init]) => `${init?.method ?? 'GET'} ${path}`);
const sent = (call: string) => {
	const found = vi.mocked(fetch).mock.calls.find(([path, init]) => `${init?.method} ${path}` === call);
	return found?.[1]?.body ? JSON.parse(found[1].body as string) : undefined;
};

beforeEach(() => {
	app.features = { boards: true, cards: true, views: true };
	app.me = { member: { ...robin }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
	app.phase = 'signed-in';
});

afterEach(() => {
	vi.unstubAllGlobals();
	app.features = {};
	app.me = null;
	app.channel = null;
});

const THIS_WEEK = new Date(Date.now() + 36 * 3600_000).toISOString();

/** A board's server: the open cards, the done list, and the view you chose. */
function boardServer(state: { open: Card[]; done?: Card[]; view?: 'cards' | 'checklist' }) {
	const done = state.done ?? [];
	serve({
		'GET /api/v1/boards/b1': () => json(200, board({ view: state.view ?? 'cards' })),
		'GET /api/v1/members': () => json(200, [robin, quinn]),
		'GET /api/v1/boards/b1/cards': () => json(200, state.open.filter((c) => !c.hidden)),
		'GET /api/v1/boards/b1/done': () => json(200, { cards: done, next_cursor: null }),
		'PUT /api/v1/boards/b1/view': (body) => {
			state.view = body.view ?? 'cards';
			return json(200, board({ view: state.view }));
		},
		'PUT /api/v1/cards/k1/done': () => {
			state.open = state.open.filter((c) => c.id !== 'k1');
			return json(200, card('k1', 'x'));
		}
	});
}

describe('cards or checklist, per person', () => {
	it('asks the server to keep the choice, and says only you see it that way', async () => {
		boardServer({ open: [card('k1', 'Sort the shelves')] });
		render(BoardView, { id: 'b1' });
		await userEvent.click(await screen.findByRole('radio', { name: 'Checklist' }));
		expect(sent('PUT /api/v1/boards/b1/view')).toEqual({ view: 'checklist' });
		await waitFor(() => expect(screen.getByRole('radio', { name: 'Checklist' })).toBeChecked());
		expect(screen.getByRole('status')).toHaveTextContent('Only you see the board this way, on every device.');
	});

	it('goes back to the board’s own view with a null choice', async () => {
		boardServer({ open: [], view: 'checklist' });
		render(BoardView, { id: 'b1' });
		await userEvent.click(await screen.findByRole('button', { name: 'Use the board’s own view' }));
		expect(sent('PUT /api/v1/boards/b1/view')).toEqual({ view: null });
		await waitFor(() => expect(screen.getByRole('radio', { name: 'Cards' })).toBeChecked());
		expect(screen.getByRole('status')).toHaveTextContent('Back to the board’s own view.');
	});

	it('says plainly when the choice cannot reach the server', async () => {
		serve({
			'GET /api/v1/boards/b1': () => json(200, board()),
			'GET /api/v1/members': () => json(200, [robin]),
			'GET /api/v1/boards/b1/cards': () => json(200, []),
			'GET /api/v1/boards/b1/done': () => json(200, { cards: [], next_cursor: null })
		});
		render(BoardView, { id: 'b1' });
		const radio = await screen.findByRole('radio', { name: 'Checklist' });
		// From here on there is no signal: any other request fails to leave the phone.
		vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));
		await userEvent.click(radio);
		expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server.');
		expect(screen.getByRole('radio', { name: 'Cards' })).toBeChecked();
	});

	it('shows the checklist as a flat list of open cards, in column order, with the column and due words', async () => {
		boardServer({
			view: 'checklist',
			open: [
				card('k2', 'Paint the gate', { column_id: 'c2', position: 0 }),
				card('k3', 'Buy bulbs', { column_id: 'c1', position: 1, due_at: THIS_WEEK }),
				card('k1', 'Sort the shelves', { column_id: 'c1', position: 0 })
			],
			done: [card('k4', 'Fix the porch light', { column_id: 'c3', status: 'done' })]
		});
		render(BoardView, { id: 'b1' });
		await screen.findByRole('link', { name: /Sort the shelves/ });
		const rows = screen.getAllByRole('listitem').filter((li) => li.hasAttribute('data-card'));
		expect(rows.map((li) => within(li).getAllByRole('link')[0].textContent?.trim().split('\n')[0])).toEqual([
			expect.stringContaining('Sort the shelves'),
			expect.stringContaining('Buy bulbs'),
			expect.stringContaining('Paint the gate')
		]);
		expect(screen.queryByText('Fix the porch light')).toBeNull(); // finished cards are on the done list
		expect(screen.queryByRole('region', { name: 'Doing' })).toBeNull();
		const gate = rows[2];
		expect(within(gate).getByText('Doing')).toBeInTheDocument();
		expect(within(rows[1]).getByText(/Due soon/)).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Done list' })).toHaveAttribute('href', '/boards/b1/done');
	});

	it('ticks a card done from the checklist with a big circle, and it leaves the list', async () => {
		boardServer({ view: 'checklist', open: [card('k1', 'Sort the shelves'), card('k2', 'Paint the gate')] });
		render(BoardView, { id: 'b1' });
		const tick = await screen.findByRole('button', { name: 'Mark “Sort the shelves” done' });
		await userEvent.click(tick);
		expect(calls()).toContain('PUT /api/v1/cards/k1/done');
		expect(sent('PUT /api/v1/cards/k1/done')).toEqual({ done: true });
		await waitFor(() => expect(screen.queryByRole('link', { name: /Sort the shelves/ })).toBeNull());
		expect(screen.getByRole('link', { name: /Paint the gate/ })).toBeInTheDocument();
		expect(screen.getByRole('status')).toHaveTextContent('Done.');
	});

	it('says what happened when a tick cannot reach the server, and puts the card back', async () => {
		serve({
			'GET /api/v1/boards/b1': () => json(200, board({ view: 'checklist' })),
			'GET /api/v1/members': () => json(200, [robin]),
			'GET /api/v1/boards/b1/cards': () => json(200, [card('k1', 'Sort the shelves')]),
			'GET /api/v1/boards/b1/done': () => json(200, { cards: [], next_cursor: null })
		});
		render(BoardView, { id: 'b1' });
		const tick = await screen.findByRole('button', { name: 'Mark “Sort the shelves” done' });
		// Only the tick itself fails; the lists still answer once it has.
		const answer = vi.mocked(fetch).getMockImplementation()!;
		vi.stubGlobal(
			'fetch',
			vi.fn(async (path: string, init?: RequestInit) => {
				if (init?.method === 'PUT') throw new TypeError('offline');
				return answer(path, init);
			})
		);
		await userEvent.click(tick);
		expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server.');
		expect(screen.getByRole('link', { name: /Sort the shelves/ })).toBeInTheDocument();
	});

	it('offers nothing new, and keeps the old checklist, with views off', async () => {
		app.features = { boards: true, cards: true };
		boardServer({
			view: 'checklist',
			open: [card('k1', 'Sort the shelves')],
			done: [card('k4', 'Fix the porch light', { column_id: 'c3', status: 'done' })]
		});
		render(BoardView, { id: 'b1' });
		await screen.findByRole('link', { name: 'Sort the shelves' });
		expect(screen.getByRole('link', { name: 'Fix the porch light' })).toBeInTheDocument();
		expect(screen.queryByRole('link', { name: 'Done list' })).toBeNull();
		expect(screen.queryByRole('checkbox', { name: 'Show cards I hid' })).toBeNull();
		expect(screen.queryByRole('button', { name: 'Use the board’s own view' })).toBeNull();
		expect(screen.queryByRole('link', { name: 'Who can see this' })).toBeNull();
	});
});

describe('the cards you hid, on the board', () => {
	it('asks for them only when the toggle is on, and shows them quieter, marked as hidden', async () => {
		const hidden = card('k5', 'Old plan', { hidden: true });
		serve({
			'GET /api/v1/boards/b1': () => json(200, board()),
			'GET /api/v1/members': () => json(200, [robin]),
			'GET /api/v1/boards/b1/cards': () => json(200, [card('k1', 'Sort the shelves')]),
			'GET /api/v1/boards/b1/done': () => json(200, { cards: [], next_cursor: null }),
			'GET /api/v1/boards/b1/cards?include_hidden=true': () => json(200, [card('k1', 'Sort the shelves'), hidden]),
			'GET /api/v1/boards/b1/done?limit=100&include_hidden=true': () => json(200, { cards: [], next_cursor: null })
		});
		render(BoardView, { id: 'b1' });
		await screen.findByRole('link', { name: 'Sort the shelves' });
		expect(screen.queryByText('Old plan')).toBeNull();
		expect(calls().some((c) => c.includes('include_hidden'))).toBe(false);

		await userEvent.click(screen.getByRole('checkbox', { name: 'Show cards I hid' }));
		expect(await screen.findByRole('link', { name: 'Old plan' })).toBeInTheDocument();
		expect(screen.getByText('Hidden for you')).toBeInTheDocument();
		expect(calls()).toContain('GET /api/v1/boards/b1/cards?include_hidden=true');

		await userEvent.click(screen.getByRole('checkbox', { name: 'Show cards I hid' }));
		await waitFor(() => expect(screen.queryByText('Old plan')).toBeNull());
	});
});

describe('the sharing link on the board', () => {
	it('links the label to who sees what only with sharing on', async () => {
		boardServer({ open: [] });
		const { unmount } = render(BoardView, { id: 'b1' });
		await screen.findByText('Shared with Quinn');
		expect(screen.queryByRole('link', { name: 'Who can see this' })).toBeNull();
		unmount();
		app.features = { boards: true, cards: true, sharing: true };
		render(BoardView, { id: 'b1' });
		expect(await screen.findByRole('link', { name: 'Who can see this' })).toHaveAttribute('href', '/sharing#board-b1');
	});
});

describe('hide for me, on the board list', () => {
	const row = (changes: Partial<Board>): Board => {
		const { columns: _columns, ...plain } = board();
		return { ...plain, ...changes };
	};
	const listServer = (extra: Record<string, (body: any) => Response> = {}) =>
		serve({
			'GET /api/v1/boards': () => json(200, [row({ id: 'b1', name: 'Weekend jobs' }), row({ id: 'b2', name: 'Old plans', hidden: true })]),
			'GET /api/v1/members': () => json(200, [robin, quinn]),
			'PUT /api/v1/boards/b1/hidden': () => json(200, row({ id: 'b1', name: 'Weekend jobs', hidden: true })),
			'PUT /api/v1/boards/b2/hidden': () => json(200, row({ id: 'b2', name: 'Old plans', hidden: false })),
			...extra
		});

	it('says only you stop seeing a board, and that everyone else still does', async () => {
		listServer();
		render(BoardList);
		await userEvent.click(await screen.findByRole('button', { name: 'Hide for me Weekend jobs' }));
		expect(sent('PUT /api/v1/boards/b1/hidden')).toEqual({ hidden: true });
		expect(await screen.findByRole('status')).toHaveTextContent(
			'“Weekend jobs” is hidden. Only you stop seeing it. Everyone else still does.'
		);
	});

	it('lists hidden boards dimmed with Show again, and says it is back', async () => {
		listServer();
		render(BoardList);
		await userEvent.click(await screen.findByRole('button', { name: 'Show hidden boards' }));
		await userEvent.click(screen.getByRole('button', { name: /Show again/ }));
		expect(sent('PUT /api/v1/boards/b2/hidden')).toEqual({ hidden: false });
		expect(await screen.findByRole('status')).toHaveTextContent('“Old plans” is back on your list.');
	});

	it('says what happened when it cannot be saved', async () => {
		listServer({
			'PUT /api/v1/boards/b1/hidden': () => json(500, { type: 'https://erelong.invalid/problems/x', title: 'That did not save.' })
		});
		render(BoardList);
		await userEvent.click(await screen.findByRole('button', { name: 'Hide for me Weekend jobs' }));
		expect(await screen.findByRole('alert')).toHaveTextContent('That did not save.');
		expect(screen.queryByRole('status')).toBeNull();
	});

	it('links "Who sees what" only with sharing on, and says nothing new with views off', async () => {
		app.features = { boards: true, cards: true };
		listServer();
		const { unmount } = render(BoardList);
		await userEvent.click(await screen.findByRole('button', { name: 'Hide for me Weekend jobs' }));
		expect(screen.queryByRole('status')).toBeNull();
		expect(screen.queryByRole('link', { name: 'Who sees what' })).toBeNull();
		unmount();
		app.features = { boards: true, cards: true, sharing: true };
		render(BoardList);
		expect(await screen.findByRole('link', { name: 'Who sees what' })).toHaveAttribute('href', '/sharing');
	});
});

describe('hide for me, on the card', () => {
	const detail = (changes: Partial<CardDetail> = {}): CardDetail => ({ ...card('k1', 'Sort the shelves'), items: [], ...changes });
	const cardServer = (state: { hidden: boolean }) =>
		serve({
			'GET /api/v1/cards/k1': () => json(200, detail({ hidden: state.hidden })),
			'GET /api/v1/boards/b1': () => json(200, board()),
			'GET /api/v1/members': () => json(200, [robin, quinn]),
			'PUT /api/v1/cards/k1/hidden': (body) => {
				state.hidden = body.hidden;
				return json(200, card('k1', 'Sort the shelves', { hidden: body.hidden }));
			}
		});

	it('hides and shows the card again, and says only you stop seeing it', async () => {
		cardServer({ hidden: false });
		render(CardPage, { params: { id: 'b1', cardId: 'k1' } });
		expect(await screen.findByText(/Only you stop seeing it\. Everyone else still does\./)).toBeInTheDocument();
		await userEvent.click(screen.getByRole('button', { name: 'Hide this card from me' }));
		expect(sent('PUT /api/v1/cards/k1/hidden')).toEqual({ hidden: true });
		await userEvent.click(await screen.findByRole('button', { name: 'Show this card again' }));
		expect(vi.mocked(fetch).mock.calls.filter(([p]) => String(p).endsWith('/hidden'))).toHaveLength(2);
	});

	it('keeps the older words with views off', async () => {
		app.features = { boards: true, cards: true };
		cardServer({ hidden: false });
		render(CardPage, { params: { id: 'b1', cardId: 'k1' } });
		expect(await screen.findByRole('button', { name: 'Hide for me' })).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Hide this card from me' })).toBeNull();
	});
});

describe('the done list', () => {
	const finished = (n: number, day: number) =>
		card(`d${n}`, `Finished ${n}`, { status: 'done', column_id: 'c3', done_at: `2026-11-${String(day).padStart(2, '0')}T10:00:00Z` });

	function doneServer(pages: Record<string, { cards: Card[]; next_cursor: string | null }>, extra: Record<string, (body: any) => Response> = {}) {
		serve({
			'GET /api/v1/boards/b1': () => json(200, board()),
			'GET /api/v1/boards/b1/done': () => json(200, pages.first),
			'GET /api/v1/boards/b1/done?limit=25&cursor=next-1': () => json(200, pages.second),
			...extra
		});
	}

	it('shows the finished cards newest first with "Done" and the date, and no one who finished them', async () => {
		doneServer({ first: { cards: [finished(2, 30), finished(1, 20)], next_cursor: null } });
		render(DonePage);
		const rows = await screen.findAllByRole('listitem');
		expect(rows).toHaveLength(2);
		expect(within(rows[0]).getByRole('link', { name: 'Finished 2' })).toHaveAttribute('href', '/boards/b1/cards/d2');
		expect(within(rows[0]).getByText('Done Mon 30 Nov')).toBeInTheDocument();
		expect(within(rows[1]).getByText('Done Fri 20 Nov')).toBeInTheDocument();
		expect(calls()).toContain('GET /api/v1/boards/b1/done?limit=25');
		expect(screen.queryByRole('button', { name: 'Show older' })).toBeNull();
		expect(screen.getByRole('link', { name: /Weekend jobs/ })).toHaveAttribute('href', '/boards/b1');
	});

	it('pages: "Show older" adds the next 25 under what is shown', async () => {
		doneServer({
			first: { cards: [finished(3, 30)], next_cursor: 'next-1' },
			second: { cards: [finished(2, 20), finished(1, 10)], next_cursor: null }
		});
		render(DonePage);
		await screen.findByRole('link', { name: 'Finished 3' });
		await userEvent.click(screen.getByRole('button', { name: 'Show older' }));
		await screen.findByRole('link', { name: 'Finished 1' });
		expect(screen.getAllByRole('listitem').map((li) => within(li).getAllByRole('link')[0].textContent)).toEqual([
			'Finished 3',
			'Finished 2',
			'Finished 1'
		]);
		expect(calls()).toContain('GET /api/v1/boards/b1/done?limit=25&cursor=next-1');
		expect(screen.queryByRole('button', { name: 'Show older' })).toBeNull();
	});

	it('moves a card back to open with the done endpoint, and says so', async () => {
		doneServer(
			{ first: { cards: [finished(2, 30), finished(1, 20)], next_cursor: null } },
			{ 'PUT /api/v1/cards/d2/done': () => json(200, card('d2', 'Finished 2')) }
		);
		render(DonePage);
		await userEvent.click(await screen.findByRole('button', { name: /Move back to open: Finished 2/ }));
		expect(sent('PUT /api/v1/cards/d2/done')).toEqual({ done: false });
		await waitFor(() => expect(screen.queryByRole('link', { name: 'Finished 2' })).toBeNull());
		expect(screen.getByRole('status')).toHaveTextContent('“Finished 2” is open again.');
		expect(screen.getByRole('link', { name: 'Finished 1' })).toBeInTheDocument();
	});

	it('says what happened when a card cannot be moved back, and keeps it', async () => {
		doneServer(
			{ first: { cards: [finished(1, 20)], next_cursor: null } },
			{ 'PUT /api/v1/cards/d1/done': () => json(500, { type: 'https://erelong.invalid/problems/x', title: 'That did not save.' }) }
		);
		render(DonePage);
		await userEvent.click(await screen.findByRole('button', { name: /Move back to open/ }));
		expect(await screen.findByRole('alert')).toHaveTextContent('That did not save.');
		expect(screen.getByRole('link', { name: 'Finished 1' })).toBeInTheDocument();
	});

	it('keeps what is shown when the next page fails', async () => {
		doneServer(
			{ first: { cards: [finished(3, 30)], next_cursor: 'next-1' } },
			{ 'GET /api/v1/boards/b1/done?limit=25&cursor=next-1': () => json(500, { type: 'https://erelong.invalid/problems/x', title: 'Try that again in a moment.' }) }
		);
		render(DonePage);
		await userEvent.click(await screen.findByRole('button', { name: 'Show older' }));
		expect(await screen.findByRole('alert')).toHaveTextContent('Try that again in a moment.');
		expect(screen.getByRole('link', { name: 'Finished 3' })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Show older' })).toBeInTheDocument();
	});

	it('says plainly when nothing is finished', async () => {
		doneServer({ first: { cards: [], next_cursor: null } });
		render(DonePage);
		expect(await screen.findByText('Nothing finished on this board yet.')).toBeInTheDocument();
	});

	it('says plainly when the board is gone', async () => {
		serve({
			'GET /api/v1/boards/b1': () => json(404, { type: 'https://erelong.invalid/problems/not-found', title: 'No such board.' }),
			'GET /api/v1/boards/b1/done': () => json(404, { type: 'https://erelong.invalid/problems/not-found', title: 'No such board.' })
		});
		render(DonePage);
		expect(await screen.findByRole('heading', { name: 'No such board' })).toBeInTheDocument();
	});

	it('shows the plain notice, and asks for nothing, with views off', () => {
		app.features = { boards: true, cards: true };
		serve({});
		render(DonePage);
		expect(screen.getByRole('heading', { name: 'Not available' })).toBeInTheDocument();
		expect(calls()).toEqual([]);
	});
});

describe('doneWords', () => {
	it('names the day in the person’s own time zone, with the year only when not this year', () => {
		const now = new Date('2026-12-01T12:00:00Z');
		expect(doneWords('2026-11-30T23:30:00Z', 'UTC', now)).toBe('Mon 30 Nov');
		expect(doneWords('2026-11-30T23:30:00Z', 'Pacific/Auckland', now)).toBe('Tue 1 Dec');
		expect(doneWords('2025-03-02T10:00:00Z', 'UTC', now)).toBe('Sun 2 Mar 2025');
		expect(doneWords(null, 'UTC', now)).toBe('');
	});
});
