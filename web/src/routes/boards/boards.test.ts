import { createEvent, fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '#lib/app.svelte.ts';
import type { Board, BoardDetail, Card, Column, Member } from '#lib/api.ts';
import BoardView from '#lib/board/BoardView.svelte';
import { LiveChannel } from '#lib/live.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import BoardPage from './[id]/+page.svelte';
import BoardList from './+page.svelte';

const goto = vi.hoisted(() => vi.fn());
vi.mock('$app/navigation', () => ({ goto }));
vi.mock('$app/state', () => ({ page: { params: { id: 'b1' }, url: new URL('http://x/boards/b1') } }));

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };
const quinn: Member = { id: 'm2', name: 'Quinn', role: 'member', tz: 'UTC', color: 'plum', pending: false };
const sam: Member = { id: 'm3', name: 'Sam', role: 'member', tz: 'UTC', color: 'clay', pending: false };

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

/** A fake server: each route is a function of the request body; the calls are kept to look at. */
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
	app.features = { boards: true, cards: true };
	app.me = { member: { ...robin }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
	app.phase = 'signed-in';
	goto.mockReset();
});

afterEach(() => {
	vi.unstubAllGlobals();
	app.features = {};
	app.me = null;
	app.channel = null;
});

const listing = (boards: Board[]) => ({
	'GET /api/v1/boards': () => json(200, boards),
	'GET /api/v1/members': () => json(200, [robin, quinn, sam])
});
const { columns: _unused, ...plain } = board();
const row = (changes: Partial<Board>): Board => ({ ...plain, ...changes });

describe('the board list', () => {
	it('shows each board with its kind and who can see it, and never a label', async () => {
		serve(
			listing([
				row({ id: 'b1', name: 'Weekend jobs', label: 'Shared with Quinn and Sam' }),
				row({ id: 'b2', name: 'Groceries', kind: 'lists', label: 'Everyone' }),
				row({ id: 'b3', name: 'My own list', label: 'Only me' })
			])
		);
		render(BoardList);
		const link = await screen.findByRole('link', { name: /Weekend jobs/ });
		expect(link).toHaveAttribute('href', '/boards/b1');
		expect(screen.getByText('Shared with Quinn and Sam')).toBeInTheDocument();
		expect(screen.getByText('Everyone')).toBeInTheDocument();
		expect(screen.getByText('Only me')).toBeInTheDocument();
		expect(within(screen.getByRole('link', { name: /Groceries/ })).getByText('List')).toBeInTheDocument();
		expect(screen.queryByText(/label/i)).toBeNull();
	});

	it('keeps hidden boards out of sight until asked, and can hide and show one again', async () => {
		serve({
			...listing([row({ id: 'b1', name: 'Weekend jobs' }), row({ id: 'b2', name: 'Old plans', hidden: true })]),
			'PUT /api/v1/boards/b1/hidden': () => json(200, row({ id: 'b1', name: 'Weekend jobs', hidden: true })),
			'PUT /api/v1/boards/b2/hidden': () => json(200, row({ id: 'b2', name: 'Old plans', hidden: false }))
		});
		render(BoardList);
		await screen.findByRole('link', { name: /Weekend jobs/ });
		expect(calls()).toContain('GET /api/v1/boards?include_hidden=true');
		expect(screen.queryByRole('link', { name: /Old plans/ })).toBeNull();

		await userEvent.click(screen.getByRole('button', { name: 'Show hidden boards' }));
		expect(screen.getByRole('link', { name: /Old plans/ })).toBeInTheDocument();
		await userEvent.click(screen.getByRole('button', { name: /Show again/ }));
		expect(sent('PUT /api/v1/boards/b2/hidden')).toEqual({ hidden: false });
		await waitFor(() => expect(screen.queryByRole('heading', { name: 'Hidden for you' })).toBeNull());

		await userEvent.click(screen.getByRole('button', { name: 'Hide for me Weekend jobs' }));
		expect(sent('PUT /api/v1/boards/b1/hidden')).toEqual({ hidden: true });
	});

	it('opens the new-board form at once when there are no boards', async () => {
		serve(listing([]));
		render(BoardList);
		expect(await screen.findByText('No boards yet.')).toBeInTheDocument();
		expect(screen.getByRole('heading', { name: 'New board' })).toBeInTheDocument();
	});

	it('makes a shared board with the people chosen, then opens it', async () => {
		serve({
			...listing([row({ id: 'b1', name: 'Weekend jobs' })]),
			'POST /api/v1/boards': () => json(201, board({ id: 'b9', name: 'Trip' }))
		});
		render(BoardList);
		await userEvent.click(await screen.findByRole('button', { name: 'New board' }));
		await userEvent.type(screen.getByLabelText('Name'), 'Trip');
		await userEvent.click(screen.getByRole('radio', { name: 'List' }));
		await userEvent.click(screen.getByRole('radio', { name: 'Some people' }));
		expect(screen.queryByRole('checkbox', { name: 'Robin' })).toBeNull(); // you are always on it
		await userEvent.click(screen.getByRole('button', { name: 'Make the board' }));
		expect(await screen.findByRole('alert')).toHaveTextContent('Choose at least one person');
		await userEvent.click(screen.getByRole('checkbox', { name: 'Sam' }));
		await userEvent.click(screen.getByRole('button', { name: 'Make the board' }));
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/boards/b9'));
		expect(sent('POST /api/v1/boards')).toEqual({
			name: 'Trip',
			kind: 'lists',
			visibility: 'shared',
			shared_with: ['m3']
		});
	});

	it('shows the server’s plain message when it says no', async () => {
		serve({
			'GET /api/v1/boards': () =>
				json(500, { type: 'https://erelong.invalid/problems/x', title: 'That did not work.' }),
			'GET /api/v1/members': () => json(200, [robin])
		});
		render(BoardList);
		expect(await screen.findByRole('alert')).toHaveTextContent('That did not work.');
	});

	it('shows the plain notice, and asks the server for nothing, while boards is off', () => {
		app.features = {};
		serve({});
		render(BoardList);
		expect(screen.getByRole('heading', { name: 'Boards are not available' })).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'New board' })).toBeNull();
		expect(calls()).toEqual([]);
	});
});

/** The server's state for one board, as the board screen sees it. */
function boardServer(state: { open: Card[]; done: Card[]; board?: BoardDetail; next?: string | null }) {
	const moved: Record<string, any>[] = [];
	serve({
		'GET /api/v1/boards/b1': () => json(200, state.board ?? board()),
		'GET /api/v1/members': () => json(200, [robin, quinn, sam]),
		'GET /api/v1/boards/b1/cards': () => json(200, state.open),
		'GET /api/v1/boards/b1/done': () => json(200, { cards: state.done, next_cursor: state.next ?? null }),
		'PUT /api/v1/cards/k1/done': (body) => {
			moved.push(body);
			const one = state.open.find((c) => c.id === 'k1') ?? state.done.find((c) => c.id === 'k1')!;
			if (body.done) {
				state.open = state.open.filter((c) => c.id !== 'k1');
				state.done = [{ ...one, status: 'done', column_id: 'c3' }, ...state.done];
			} else {
				state.done = state.done.filter((c) => c.id !== 'k1');
				state.open = [...state.open, { ...one, status: 'open', column_id: 'c1' }];
			}
			return json(200, one);
		},
		'POST /api/v1/cards/k1/move': (body) => {
			moved.push(body);
			const one = state.open.find((c) => c.id === 'k1')!;
			state.open = state.open.map((c) => (c.id === 'k1' ? { ...c, column_id: body.column_id } : c));
			return json(200, one);
		},
		'PATCH /api/v1/boards/b1/columns/c1': (body) => {
			moved.push(body);
			return json(200, columns[0]);
		},
		'POST /api/v1/boards/b1/columns': (body) => {
			moved.push(body);
			return json(201, { id: 'c9', board_id: 'b1', name: body.name, position: 3, is_done: false });
		},
		'POST /api/v1/boards/b1/cards': (body) => {
			moved.push(body);
			state.open = [...state.open, card('k9', body.title, { column_id: body.column_id })];
			return json(201, card('k9', body.title));
		}
	});
	return moved;
}

const THIS_WEEK = new Date(Date.now() + 36 * 3600_000).toISOString();
const LAST_WEEK = new Date(Date.now() - 7 * 24 * 3600_000).toISOString();

describe('the board', () => {
	it('shows its columns with counts, its cards, and who it is for', async () => {
		boardServer({
			open: [
				card('k1', 'Sort the shelves', {
					due_at: THIS_WEEK,
					items_total: 5,
					items_checked: 2,
					assignee_ids: ['m2', 'm3']
				}),
				card('k2', 'Book the dentist', { due_at: LAST_WEEK }),
				card('k3', 'Paint the gate', { column_id: 'c2' })
			],
			done: [card('k4', 'Fix the porch light', { column_id: 'c3', status: 'done' })]
		});
		render(BoardView, { id: 'b1' });
		expect(await screen.findByRole('heading', { name: 'Weekend jobs' })).toBeInTheDocument();
		expect(screen.getByText('Shared with Quinn')).toBeInTheDocument();
		for (const [name, count] of [['To do', '2'], ['Doing', '1'], ['Done', '1']]) {
			const column = screen.getByRole('region', { name });
			expect(within(column).getByRole('heading', { name })).toBeInTheDocument();
			expect(within(column).getByText(count)).toBeInTheDocument();
		}
		const shelves = screen.getByRole('link', { name: 'Sort the shelves' });
		expect(shelves).toHaveAttribute('href', '/boards/b1/cards/k1');
		const tile = shelves.closest('li')!;
		expect(within(tile).getByText(/^Due soon · /)).toBeInTheDocument();
		expect(within(tile).getByText('2 of 5')).toBeInTheDocument();
		expect(within(tile).getByRole('img', { name: 'Quinn' })).toBeInTheDocument();
		expect(within(tile).getByRole('img', { name: 'Sam' })).toBeInTheDocument();
		const late = screen.getByRole('link', { name: 'Book the dentist' }).closest('li')!;
		expect(within(late).getByText(/^Overdue · /)).toBeInTheDocument();
		// a card with nothing else shows its title and nothing more
		const bare = screen.getByRole('link', { name: 'Paint the gate' }).closest('li')!;
		expect(within(bare).queryByRole('img')).toBeNull();
		expect(within(bare).queryByText(/of \d/)).toBeNull();
		// the done card is ticked
		expect(screen.getByRole('button', { name: 'Reopen “Fix the porch light”' })).toBeInTheDocument();
	});

	it('does not offer labels anywhere', async () => {
		boardServer({ open: [card('k1', 'Tidy', { labels: ['urgent', 'garden'] })], done: [] });
		render(BoardView, { id: 'b1' });
		await screen.findByRole('link', { name: 'Tidy' });
		expect(screen.queryByText('urgent')).toBeNull();
		expect(screen.queryByText('garden')).toBeNull();
	});

	it('pays off at once when a card is finished, and says so in a polite line', async () => {
		boardServer({
			open: [card('k1', 'Sort the shelves'), card('k2', 'Book the dentist')],
			done: [card('k4', 'Fix the porch light', { column_id: 'c3', status: 'done' })]
		});
		render(BoardView, { id: 'b1' });
		await userEvent.click(await screen.findByRole('button', { name: 'Mark “Sort the shelves” done' }));
		const line = screen.getByRole('status');
		expect(line).toHaveAttribute('aria-live', 'polite');
		await waitFor(() => expect(line).toHaveTextContent('Done. 2 of 3 finished on this board.'));
		expect(vi.mocked(fetch).mock.calls.some(([p, i]) => i?.method === 'PUT' && p === '/api/v1/cards/k1/done')).toBe(true);
		expect(sent('PUT /api/v1/cards/k1/done')).toEqual({ done: true });
		await waitFor(() =>
			expect(within(screen.getByRole('region', { name: 'Done' })).getByRole('link', { name: 'Sort the shelves' })).toBeInTheDocument()
		);
	});

	it('says a card is open again when its circle is pressed in the done column', async () => {
		boardServer({ open: [], done: [card('k1', 'Sort the shelves', { column_id: 'c3', status: 'done' })] });
		render(BoardView, { id: 'b1' });
		await userEvent.click(await screen.findByRole('button', { name: 'Reopen “Sort the shelves”' }));
		expect(screen.getByRole('status')).toHaveTextContent('“Sort the shelves” is open again.');
		expect(sent('PUT /api/v1/cards/k1/done')).toEqual({ done: false });
	});

	it('moves a card from its Move menu, which lists the other columns and is reached by keyboard', async () => {
		boardServer({ open: [card('k1', 'Sort the shelves')], done: [] });
		render(BoardView, { id: 'b1' });
		const more = await screen.findByRole('button', { name: 'Move “Sort the shelves”' });
		more.focus();
		await userEvent.keyboard('{Enter}');
		expect(more).toHaveAttribute('aria-expanded', 'true');
		const menu = screen.getByRole('group', { name: 'Move “Sort the shelves”' });
		expect(within(menu).getAllByRole('button').map((b) => b.textContent?.trim())).toEqual(['Move to Doing', 'Move to Done']);
		await userEvent.keyboard('{Escape}');
		expect(screen.queryByRole('group', { name: 'Move “Sort the shelves”' })).toBeNull();
		await userEvent.keyboard('{Enter}');
		await userEvent.click(screen.getByRole('button', { name: 'Move “Sort the shelves” to Doing' }));
		expect(sent('POST /api/v1/cards/k1/move')).toMatchObject({ column_id: 'c2' });
		await waitFor(() =>
			expect(within(screen.getByRole('region', { name: 'Doing' })).getByRole('link', { name: 'Sort the shelves' })).toBeInTheDocument()
		);
		expect(screen.getByRole('status')).toHaveTextContent('“Sort the shelves” moved to Doing.');
	});

	it('takes a dragged card dropped in the empty space under a column’s cards, and puts it last', async () => {
		boardServer({
			open: [card('k1', 'Sort the shelves'), card('k2', 'Paint the gate', { column_id: 'c2' }), card('k3', 'Fix the light', { column_id: 'c2', position: 1 })],
			done: []
		});
		render(BoardView, { id: 'b1' });
		const doing = await screen.findByRole('region', { name: 'Doing' });
		const held = (await screen.findByRole('link', { name: 'Sort the shelves' })).closest('[draggable="true"]')!;
		await fireEvent.dragStart(held);
		// The pointer is on the column itself, well below its last card (jsdom has no layout: a big Y is "below").
		const over = createEvent.dragOver(doing);
		Object.defineProperty(over, 'clientY', { value: 9999 });
		await fireEvent(doing, over);
		await waitFor(() => expect(doing).toHaveClass('target'));
		await fireEvent.drop(doing);
		await waitFor(() => expect(sent('POST /api/v1/cards/k1/move')).toMatchObject({ column_id: 'c2', index: 2 }));
	});

	it('adds a card to a column with just a title, and keeps the field open for the next', async () => {
		const sentBodies = boardServer({ open: [], done: [] });
		render(BoardView, { id: 'b1' });
		const doing = await screen.findByRole('region', { name: 'Doing' });
		expect(within(screen.getByRole('region', { name: 'Done' })).queryByRole('button', { name: /Add a card/ })).toBeNull();
		await userEvent.click(within(doing).getByRole('button', { name: /Add a card/ }));
		await userEvent.type(within(doing).getByLabelText(/Title of the new card/), 'Water the plants{Enter}');
		await waitFor(() => expect(sentBodies).toEqual([{ title: 'Water the plants', column_id: 'c2' }]));
		expect(await within(doing).findByRole('link', { name: 'Water the plants' })).toBeInTheDocument();
		expect(within(doing).getByLabelText(/Title of the new card/)).toHaveValue('');
	});

	it('offers "Add a trip" only with trips on, and adds a card of the trip type', async () => {
		app.features = { boards: true, cards: true, trips: true };
		const sentBodies = boardServer({ open: [], done: [] });
		render(BoardView, { id: 'b1' });
		const to = await screen.findByRole('region', { name: 'To do' });
		await userEvent.click(within(to).getByRole('button', { name: /Add a trip/ }));
		await userEvent.type(within(to).getByLabelText(/Title of the new trip/), 'Saturday shop{Enter}');
		await waitFor(() => expect(sentBodies).toEqual([{ title: 'Saturday shop', column_id: 'c1', type: 'trip' }]));
	});

	it('does not offer "Add a trip" when only cards is on', async () => {
		boardServer({ open: [], done: [] });
		render(BoardView, { id: 'b1' });
		await screen.findByRole('region', { name: 'To do' });
		expect(screen.queryByRole('button', { name: /Add a trip/ })).toBeNull();
	});

	it('marks a trip on the board and says how much is ticked, in words', async () => {
		app.features = { boards: true, cards: true, trips: true };
		boardServer({
			open: [
				card('k1', 'Saturday shop', { type: 'trip', items_total: 10, items_checked: 3 }),
				card('k2', 'Return the ladder', { items_total: 2, items_checked: 1 })
			],
			done: []
		});
		render(BoardView, { id: 'b1' });
		const shop = (await screen.findByRole('link', { name: 'Saturday shop' })).closest('li')!;
		expect(within(shop).getByText('Trip')).toBeInTheDocument();
		expect(within(shop).getByText('3 of 10 ticked')).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Saturday shop' })).toHaveAttribute('href', '/boards/b1/cards/k1');
		const task = screen.getByRole('link', { name: 'Return the ladder' }).closest('li')!;
		expect(within(task).queryByText('Trip')).toBeNull();
		expect(within(task).getByText('1 of 2')).toBeInTheDocument();
	});

	it('shows a trip like any card while trips is off', async () => {
		boardServer({ open: [card('k1', 'Saturday shop', { type: 'trip', items_total: 10, items_checked: 3 })], done: [] });
		render(BoardView, { id: 'b1' });
		const shop = (await screen.findByRole('link', { name: 'Saturday shop' })).closest('li')!;
		expect(within(shop).queryByText('Trip')).toBeNull();
		expect(within(shop).getByText('3 of 10')).toBeInTheDocument();
	});

	it('does not offer to add a card, or ask for any, while cards is off', async () => {
		app.features = { boards: true };
		boardServer({ open: [], done: [] });
		render(BoardView, { id: 'b1' });
		await screen.findByRole('heading', { name: 'Weekend jobs' });
		expect(screen.queryByRole('button', { name: /Add a card/ })).toBeNull();
		expect(calls().some((c) => c.includes('/cards') || c.includes('/done'))).toBe(false);
	});

	it('asks again when an event arrives, and keeps a title being typed', async () => {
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
		const state = { open: [card('k1', 'Sort the shelves')], done: [] as Card[] };
		boardServer(state);
		render(BoardView, { id: 'b1' });
		const to = await screen.findByRole('region', { name: 'To do' });
		await userEvent.click(within(to).getByRole('button', { name: /Add a card/ }));
		await userEvent.type(within(to).getByLabelText(/Title of the new card/), 'Half a thought');
		const before = calls().filter((c) => c === 'GET /api/v1/boards/b1/cards').length;
		state.open = [...state.open, card('k5', 'Added by Quinn', { position: 1 })];
		source.emit('card.created');
		expect(await screen.findByRole('link', { name: 'Added by Quinn' })).toBeInTheDocument();
		expect(calls().filter((c) => c === 'GET /api/v1/boards/b1/cards').length).toBeGreaterThan(before);
		expect(within(to).getByLabelText(/Title of the new card/)).toHaveValue('Half a thought');
	});

	it('says plainly when the board is gone', async () => {
		serve({
			'GET /api/v1/boards/b1': () => json(404, { type: 'https://erelong.invalid/problems/not-found', title: 'No such board.' }),
			'GET /api/v1/members': () => json(200, [robin]),
			'GET /api/v1/boards/b1/cards': () => json(404, { title: 'No such board.' }),
			'GET /api/v1/boards/b1/done': () => json(404, { title: 'No such board.' })
		});
		render(BoardView, { id: 'b1' });
		expect(await screen.findByRole('heading', { name: 'No such board' })).toBeInTheDocument();
	});

	it('shows the checklist view as one list, when the API says that is the view, and can switch back', async () => {
		boardServer({
			open: [card('k1', 'Sort the shelves'), card('k2', 'Paint the gate', { column_id: 'c2' })],
			done: [card('k4', 'Fix the porch light', { column_id: 'c3', status: 'done' })],
			board: board({ view: 'checklist' })
		});
		render(BoardView, { id: 'b1' });
		await screen.findByRole('link', { name: 'Sort the shelves' });
		expect(screen.queryByRole('region', { name: 'Doing' })).toBeNull();
		expect(screen.getAllByRole('link').filter((a) => a.getAttribute('href')?.includes('/cards/'))).toHaveLength(3);
		expect(screen.getByRole('radio', { name: 'Checklist' })).toBeChecked();
	});

	it('lets an adult or the owner rename and add a column, and no one else', async () => {
		const bodies = boardServer({ open: [], done: [] });
		render(BoardView, { id: 'b1' });
		await userEvent.click(await screen.findByRole('button', { name: 'Edit columns' }));
		expect(screen.getByRole('heading', { name: 'Columns' })).toBeInTheDocument();
		const name = screen.getByLabelText('Name of the column “To do”');
		await userEvent.clear(name);
		await userEvent.type(name, 'Next up');
		await userEvent.click(within(name.closest('form')!).getByRole('button', { name: 'Rename' }));
		await waitFor(() => expect(bodies).toContainEqual({ name: 'Next up' }));
		await userEvent.type(screen.getByLabelText('Name for a new column'), 'Waiting{Enter}');
		await waitFor(() => expect(bodies).toContainEqual({ name: 'Waiting', is_done: false }));
		// no way to delete a column or the board (ruled: none in M1)
		expect(screen.queryByRole('button', { name: /delete|remove/i })).toBeNull();
	});

	it('shows no column controls to a member who does not own the board', async () => {
		app.me = { member: { ...quinn }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
		boardServer({ open: [], done: [], board: board({ mine: false }) });
		render(BoardView, { id: 'b1' });
		await screen.findByRole('heading', { name: 'Weekend jobs' });
		expect(screen.queryByRole('button', { name: 'Edit columns' })).toBeNull();
	});

	it('shows the plain notice, and asks for nothing, with boards off', () => {
		app.features = {};
		serve({});
		render(BoardPage);
		expect(screen.getByRole('heading', { name: 'Boards are not available' })).toBeInTheDocument();
		expect(calls()).toEqual([]);
	});
});

describe('the board on a phone', () => {
	beforeEach(() => {
		vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }));
	});

	it('shows one column at a time, with tabs that hold the counts', async () => {
		boardServer({
			open: [card('k1', 'Sort the shelves'), card('k3', 'Paint the gate', { column_id: 'c2' })],
			done: []
		});
		render(BoardView, { id: 'b1' });
		const tabs = await screen.findAllByRole('tab');
		expect(tabs.map((t) => t.textContent?.replace(/\s+/g, ' ').trim())).toEqual(['To do 1', 'Doing 1', 'Done 0']);
		expect(screen.getByRole('link', { name: 'Sort the shelves' })).toBeInTheDocument();
		expect(screen.queryByRole('link', { name: 'Paint the gate' })).toBeNull();
		await userEvent.click(tabs[1]);
		expect(screen.getByRole('link', { name: 'Paint the gate' })).toBeInTheDocument();
	});

	it('moves a card with the buttons of its swipe menu, opened by the three dots', async () => {
		boardServer({ open: [card('k1', 'Sort the shelves')], done: [] });
		render(BoardView, { id: 'b1' });
		const dots = await screen.findByRole('button', { name: 'Move “Sort the shelves”' });
		expect(dots).toHaveAttribute('aria-expanded', 'false');
		// shut, the buttons behind the card cannot be reached
		const behind = screen.getByRole('button', { name: 'Move “Sort the shelves” to Doing', hidden: true }).parentElement!;
		expect((behind as HTMLElement & { inert: boolean }).inert).toBe(true);
		await userEvent.click(dots);
		expect((behind as HTMLElement & { inert: boolean }).inert).toBe(false);
		expect(dots).toHaveAttribute('aria-expanded', 'true');
		await userEvent.click(screen.getByRole('button', { name: 'Move “Sort the shelves” to Doing' }));
		expect(sent('POST /api/v1/cards/k1/move')).toMatchObject({ column_id: 'c2' });
	});

	it('still finishes a card with its circle', async () => {
		boardServer({ open: [card('k1', 'Sort the shelves')], done: [] });
		render(BoardView, { id: 'b1' });
		await userEvent.click(await screen.findByRole('button', { name: 'Mark “Sort the shelves” done' }));
		await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Done. 1 of 1 finished on this board.'));
	});
});
