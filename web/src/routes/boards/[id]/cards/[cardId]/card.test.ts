import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardDetail, CardDetail, ChecklistItem, Member } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import { LiveChannel } from '#lib/live.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import CardPage from './+page.svelte';

const goto = vi.hoisted(() => vi.fn());
vi.mock('$app/navigation', () => ({ goto }));

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };
const quinn: Member = { id: 'm2', name: 'Quinn', role: 'member', tz: 'UTC', color: 'plum', pending: false };
const sam: Member = { id: 'm3', name: 'Sam', role: 'member', tz: 'UTC', color: 'clay', pending: true };

const board: BoardDetail = {
	id: 'b1',
	name: 'Weekend jobs',
	kind: 'kanban',
	visibility: 'shared',
	owner_id: 'm1',
	mine: true,
	view: 'cards',
	hidden: false,
	created_at: '2026-11-01T00:00:00Z',
	sees: [
		{ id: 'm1', name: 'Robin' },
		{ id: 'm2', name: 'Quinn' }
	],
	label: 'Shared with Quinn',
	columns: [
		{ id: 'col1', board_id: 'b1', name: 'To do', position: 0, is_done: false },
		{ id: 'col2', board_id: 'b1', name: 'Doing', position: 1, is_done: false },
		{ id: 'col3', board_id: 'b1', name: 'Finished', position: 2, is_done: true }
	]
};

const item = (id: string, text: string, checked = false, position = 0): ChecklistItem => ({
	id,
	card_id: 'c1',
	text,
	checked,
	checked_at: checked ? '2026-12-01T10:00:00Z' : null,
	position
});

const hours = (n: number) => new Date(Date.now() + n * 3_600_000).toISOString();

function makeCard(): CardDetail {
	return {
		id: 'c1',
		board_id: 'b1',
		column_id: 'col1',
		type: 'task',
		title: 'Pack the tent',
		description: 'Check the pegs.',
		position: 0,
		due_at: hours(24),
		labels: [],
		status: 'open',
		done_at: null,
		assignee_ids: ['m1'],
		hidden: false,
		created_by: 'm1',
		created_at: '2026-11-30T09:00:00Z',
		updated_at: '2026-11-30T09:00:00Z',
		items_total: 3,
		items_checked: 1,
		items: [item('i1', 'Poles', true, 0), item('i2', 'Pegs', false, 1), item('i3', 'Mallet', false, 2)]
	};
}

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const problem = (status: number, title: string) =>
	json(status, { type: 'https://erelong.invalid/problems/refused', title });

interface Call {
	method: string;
	path: string;
	body?: Record<string, unknown>;
}

/** A small stand-in for the server: it keeps one card and answers the way the real API does. */
class FakeServer {
	card = makeCard();
	calls: Call[] = [];
	refuseNext: Response | null = null;
	cardGone = false;
	/** Other cards on the board: one open, one finished. */
	others = { open: 1, done: 1 };
	nextId = 10;

	detail(): CardDetail {
		const items = this.card.items.map((one, position) => ({ ...one, position }));
		return {
			...this.card,
			items,
			items_total: items.length,
			items_checked: items.filter((one) => one.checked).length
		};
	}

	count(method: string, path: string) {
		return this.calls.filter((call) => call.method === method && call.path === path).length;
	}

	last(method: string, path: string) {
		return this.calls.filter((call) => call.method === method && call.path === path).at(-1);
	}

	handle = async (path: string, init?: RequestInit): Promise<Response> => {
		const method = init?.method ?? 'GET';
		const body = init?.body ? (JSON.parse(init.body as string) as Record<string, unknown>) : undefined;
		this.calls.push({ method, path, body });
		if (this.refuseNext && method !== 'GET') {
			const answer = this.refuseNext;
			this.refuseNext = null;
			return answer;
		}
		const card = this.card;
		if (method === 'GET' && path === '/api/v1/cards/c1')
			return this.cardGone ? problem(404, 'No such card.') : json(200, this.detail());
		if (method === 'GET' && path === '/api/v1/boards/b1') return json(200, board);
		if (method === 'GET' && path === '/api/v1/members') return json(200, [robin, quinn, sam]);
		if (method === 'GET' && path === '/api/v1/boards/b1/cards')
			return json(200, Array.from({ length: this.others.open + (card.status === 'open' ? 1 : 0) }, () => card));
		if (method === 'GET' && path.startsWith('/api/v1/boards/b1/done')) {
			const count = this.others.done + (card.status === 'done' ? 1 : 0);
			return json(200, { cards: Array.from({ length: count }, () => card), next_cursor: null });
		}
		if (method === 'PATCH' && path === '/api/v1/cards/c1') {
			const ids = body?.assignee_ids as string[] | undefined;
			if (ids?.some((id) => id === 'm3'))
				return problem(422, 'That card cannot be given to one of those people.');
			Object.assign(card, body);
			return json(200, this.detail());
		}
		if (method === 'PUT' && path === '/api/v1/cards/c1/done') {
			card.status = body?.done ? 'done' : 'open';
			card.column_id = body?.done ? 'col3' : 'col1';
			return json(200, this.detail());
		}
		if (method === 'POST' && path === '/api/v1/cards/c1/move') {
			card.column_id = body?.column_id as string;
			card.status = card.column_id === 'col3' ? 'done' : 'open';
			return json(200, this.detail());
		}
		if (method === 'PUT' && path === '/api/v1/cards/c1/hidden') {
			card.hidden = body?.hidden as boolean;
			return json(200, card);
		}
		if (method === 'POST' && path === '/api/v1/cards/c1/items') {
			const added = item(`i${this.nextId++}`, body?.text as string, false, card.items.length);
			card.items.push(added);
			return json(201, added);
		}
		if (method === 'POST' && path === '/api/v1/cards/c1/next-trip') {
			if (card.type !== 'trip') return problem(409, 'Only a trip card can start a next trip.');
			const left = card.items.filter((it) => !it.checked).map((it, position) => ({ ...it, id: `n${position}`, card_id: 'c9', position }));
			return json(201, { ...card, id: 'c9', title: body?.title, items: left, items_total: left.length, items_checked: 0 });
		}
		const one = /^\/api\/v1\/cards\/c1\/items\/(\w+)(\/checked)?$/.exec(path);
		const found = one && card.items.find((it) => it.id === one[1]);
		if (found && one) {
			if (method === 'PUT') found.checked = body?.checked as boolean;
			else if (method === 'DELETE') {
				card.items = card.items.filter((it) => it !== found);
				return new Response(null, { status: 204 });
			} else if (method === 'PATCH') {
				if (typeof body?.text === 'string') found.text = body.text;
				if (typeof body?.position === 'number') {
					card.items = card.items.filter((it) => it !== found);
					card.items.splice(body.position, 0, found);
				}
			}
			return json(200, found);
		}
		throw new Error(`unexpected request: ${method} ${path}`);
	};
}

/** The browser's event stream, driven by hand. */
class FakeSource extends EventTarget {
	readyState = 1;
	close() {
		this.readyState = 2;
	}
	emit(type: string) {
		this.dispatchEvent(Object.assign(new Event(type), { data: '{}', lastEventId: '' }));
	}
}

let server: FakeServer;
let source: FakeSource;

function signIn(member: Member = robin, features: Record<string, boolean> = { boards: true, cards: true }) {
	app.me = { member, household: { id: 'h', name: 'The Test House' }, appearance: DEFAULT_APPEARANCE };
	app.phase = 'signed-in';
	app.features = features;
	app.channel = new LiveChannel(undefined, () => (source = new FakeSource()) as unknown as EventSource);
	app.channel.start();
}

async function open() {
	render(CardPage, { params: { id: 'b1', cardId: 'c1' } });
	await screen.findByRole('heading', { level: 1 });
}

beforeEach(() => {
	goto.mockReset();
	server = new FakeServer();
	vi.stubGlobal('fetch', vi.fn(server.handle));
	signIn();
});

afterEach(() => {
	app.channel?.stop();
	app.channel = null;
	app.features = {};
	app.me = null;
	vi.unstubAllGlobals();
});

describe('the card page', () => {
	it('shows the title, the board, who sees it, who it is for, when it is due and the checklist', async () => {
		await open();
		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Pack the tent');
		expect(screen.getByRole('link', { name: /Weekend jobs/ })).toHaveAttribute('href', '/boards/b1');
		expect(screen.getByText('Shared with Quinn')).toBeInTheDocument();
		expect(screen.getByLabelText('Description')).toHaveValue('Check the pegs.');
		expect(screen.getByRole('button', { name: /Robin/ })).toHaveAttribute('aria-pressed', 'true');
		expect(screen.getByRole('button', { name: /Quinn/ })).toHaveAttribute('aria-pressed', 'false');
		expect(screen.getByText(/^Due soon · /)).toHaveClass('soon');
		expect(screen.getByText('1 of 3')).toBeInTheDocument();
		expect(screen.getByRole('checkbox', { name: 'Poles' })).toBeChecked();
		expect(screen.getByRole('checkbox', { name: 'Pegs' })).not.toBeChecked();
		expect(screen.getByLabelText('Move to column')).toHaveValue('col1');
	});

	it('says an overdue card is overdue, in words', async () => {
		server.card.due_at = hours(-30);
		await open();
		expect(screen.getByText(/^Overdue · /)).toHaveClass('overdue');
	});

	it('shows nothing, and asks the server for nothing, when the cards switch is off', async () => {
		app.features = { boards: true };
		render(CardPage, { params: { id: 'b1', cardId: 'c1' } });
		expect(screen.getByRole('heading', { name: 'Not available' })).toBeInTheDocument();
		expect(screen.queryByText('Pack the tent')).toBeNull();
		expect(fetch).not.toHaveBeenCalled();
	});

	it('says plainly when the card cannot be loaded', async () => {
		server.cardGone = true;
		render(CardPage, { params: { id: 'b1', cardId: 'c1' } });
		expect(await screen.findByRole('heading', { name: 'This card is no longer available' })).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Back to your boards' })).toHaveAttribute('href', '/boards');
	});
});

describe('finishing and reopening', () => {
	it('finishes the card, then says so quietly', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Mark “Pack the tent” done' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/done')?.body).toEqual({ done: true }));
		const line = await screen.findByText('Done. 2 of 3 finished on this board.');
		expect(line).toHaveAttribute('role', 'status');
		expect(line).toHaveAttribute('aria-live', 'polite');
		expect(screen.getByRole('button', { name: 'Reopen “Pack the tent”' })).toBeInTheDocument();
	});

	it('reopens it and names it', async () => {
		server.card.status = 'done';
		server.card.column_id = 'col3';
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Reopen “Pack the tent”' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/done')?.body).toEqual({ done: false }));
		expect(await screen.findByText('“Pack the tent” is open again.')).toBeInTheDocument();
	});

	it('counts moving it into the done column as finishing it', async () => {
		await open();
		await userEvent.selectOptions(screen.getByLabelText('Move to column'), 'Finished (done)');
		await waitFor(() => expect(server.last('POST', '/api/v1/cards/c1/move')?.body).toEqual({ column_id: 'col3' }));
		expect(await screen.findByText('Done. 2 of 3 finished on this board.')).toBeInTheDocument();
	});

	it('moves it to another column', async () => {
		await open();
		await userEvent.selectOptions(screen.getByLabelText('Move to column'), 'Doing');
		await waitFor(() => expect(server.last('POST', '/api/v1/cards/c1/move')?.body).toEqual({ column_id: 'col2' }));
		await waitFor(() => expect(screen.getByLabelText('Move to column')).toHaveValue('col2'));
		expect(screen.queryByText(/^Done\./)).toBeNull();
	});
});

describe('the title and description', () => {
	it('edits the title in place: Enter saves, Escape does not', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Edit title: Pack the tent' }));
		const field = screen.getByLabelText('Title');
		expect(field).toHaveFocus();
		await userEvent.type(field, '{Escape}');
		expect(screen.queryByLabelText('Title')).toBeNull();
		expect(server.count('PATCH', '/api/v1/cards/c1')).toBe(0);

		await userEvent.click(screen.getByRole('button', { name: 'Edit title: Pack the tent' }));
		await userEvent.clear(screen.getByLabelText('Title'));
		await userEvent.type(screen.getByLabelText('Title'), 'Pack the big tent{Enter}');
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ title: 'Pack the big tent' })
		);
		expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Pack the big tent');
	});

	it('saves the description when you leave the field', async () => {
		await open();
		const field = screen.getByLabelText('Description');
		await userEvent.type(field, ' Bring string.');
		expect(server.count('PATCH', '/api/v1/cards/c1')).toBe(0);
		await userEvent.click(screen.getByLabelText('Add an item'));
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ description: 'Check the pegs. Bring string.' })
		);
	});

	it('saves the description with the Save button, and keeps the focus in the field', async () => {
		await open();
		await userEvent.type(screen.getByLabelText('Description'), ' More.');
		await userEvent.click(screen.getByRole('button', { name: 'Save' }));
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ description: 'Check the pegs. More.' })
		);
		expect(server.count('PATCH', '/api/v1/cards/c1')).toBe(1);
		expect(screen.getByLabelText('Description')).toHaveFocus();
	});
});

describe('who it is for', () => {
	it('gives the card to a person and takes it back, saving each tap at once', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: /Quinn/ }));
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ assignee_ids: ['m1', 'm2'] })
		);
		expect(screen.getByRole('button', { name: /Quinn/ })).toHaveAttribute('aria-pressed', 'true');
		await userEvent.click(screen.getByRole('button', { name: /Robin/ }));
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ assignee_ids: ['m2'] })
		);
	});

	it('does not offer someone who cannot see the board, and says why', async () => {
		await open();
		const person = screen.getByRole('button', { name: /Sam/ });
		expect(person).toBeDisabled();
		expect(person).toHaveTextContent('cannot see this board');
	});

	it('shows the server’s reason in plain words and puts the button back', async () => {
		await open();
		server.refuseNext = problem(422, 'That card cannot be given to one of those people.');
		await userEvent.click(screen.getByRole('button', { name: /Quinn/ }));
		expect(await screen.findByRole('alert')).toHaveTextContent('That card cannot be given to one of those people.');
		await waitFor(() => expect(screen.getByRole('button', { name: /Quinn/ })).toHaveAttribute('aria-pressed', 'false'));
	});
});

describe('the due date', () => {
	it('saves a date and time from the person’s own clock as UTC, and clears it', async () => {
		app.me!.member = { ...robin, tz: 'America/New_York' };
		server.card.due_at = null;
		await open();
		expect(screen.queryByRole('button', { name: 'Clear' })).toBeNull();
		expect(screen.getByText(/America\/New_York/)).toBeInTheDocument();

		const date = screen.getByLabelText('Date');
		await fireEvent.input(date, { target: { value: '2026-12-10' } });
		await fireEvent.change(date);
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ due_at: '2026-12-11T04:59:00Z' })
		);

		const time = screen.getByLabelText('Time (optional)');
		await fireEvent.input(time, { target: { value: '09:30' } });
		await fireEvent.change(time);
		await waitFor(() =>
			expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ due_at: '2026-12-10T14:30:00Z' })
		);
		expect(await screen.findByText(/^Due .*Thu 10 Dec, 09:30/)).toBeInTheDocument();

		await userEvent.click(screen.getByRole('button', { name: 'Clear' }));
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1')?.body).toEqual({ due_at: null }));
		await waitFor(() => expect(screen.queryByText(/^Due /)).toBeNull());
		expect(screen.getByLabelText('Date')).toHaveValue('');
	});

	it('asks for a date before a time', async () => {
		server.card.due_at = null;
		await open();
		const time = screen.getByLabelText('Time (optional)');
		await fireEvent.input(time, { target: { value: '09:30' } });
		await fireEvent.change(time);
		expect(await screen.findByRole('alert')).toHaveTextContent('Choose a date first.');
		expect(server.count('PATCH', '/api/v1/cards/c1')).toBe(0);
	});

	it('shows the server’s reason when saving the date fails', async () => {
		await open();
		server.refuseNext = problem(500, 'The server could not save that. Please try again.');
		const date = screen.getByLabelText('Date');
		await fireEvent.input(date, { target: { value: '2026-12-20' } });
		await fireEvent.change(date);
		expect(await screen.findByRole('alert')).toHaveTextContent('The server could not save that. Please try again.');
	});
});

describe('the checklist', () => {
	it('sends the state a tick sets, not a flip', async () => {
		await open();
		await userEvent.click(screen.getByRole('checkbox', { name: 'Pegs' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/items/i2/checked')?.body).toEqual({ checked: true }));
		await userEvent.click(screen.getByRole('checkbox', { name: 'Poles' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/items/i1/checked')?.body).toEqual({ checked: false }));
		await waitFor(() => expect(screen.getByText('1 of 3')).toBeInTheDocument());
	});

	it('keeps checked items in place, drawn as done', async () => {
		await open();
		const rows = screen.getAllByRole('listitem').filter((row) => within(row).queryByRole('checkbox'));
		expect(rows.map((row) => within(row).getByRole('checkbox').getAttribute('aria-label'))).toEqual([
			'Poles',
			'Pegs',
			'Mallet'
		]);
		expect(rows[0]).toHaveClass('done');
		expect(rows[1]).not.toHaveClass('done');
	});

	it('adds items one after another, the field keeping its focus', async () => {
		await open();
		const field = screen.getByLabelText('Add an item');
		await userEvent.type(field, 'Lantern{Enter}');
		await waitFor(() => expect(server.last('POST', '/api/v1/cards/c1/items')?.body).toMatchObject({ text: 'Lantern' }));
		await waitFor(() => expect(field).toHaveValue(''));
		expect(field).toHaveFocus();
		await userEvent.type(field, 'Matches{Enter}');
		await waitFor(() => expect(server.count('POST', '/api/v1/cards/c1/items')).toBe(2));
		expect(await screen.findByRole('checkbox', { name: 'Matches' })).toBeInTheDocument();
		expect(screen.getByText('1 of 5')).toBeInTheDocument();
	});

	it('edits an item’s words in place', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Edit item: Pegs' }));
		const field = screen.getByLabelText('Item');
		await userEvent.clear(field);
		await userEvent.type(field, 'Spare pegs{Enter}');
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1/items/i2')?.body).toEqual({ text: 'Spare pegs' }));
		expect(await screen.findByRole('checkbox', { name: 'Spare pegs' })).toBeInTheDocument();
	});

	it('asks before removing an item, and Keep leaves it', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Remove “Pegs”' }));
		expect(screen.getByText('Remove this item?')).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Keep' })).toHaveFocus();
		await userEvent.click(screen.getByRole('button', { name: 'Keep' }));
		expect(screen.queryByText('Remove this item?')).toBeNull();
		await waitFor(() => expect(screen.getByRole('button', { name: 'Remove “Pegs”' })).toHaveFocus());
		expect(server.count('DELETE', '/api/v1/cards/c1/items/i2')).toBe(0);

		await userEvent.click(screen.getByRole('button', { name: 'Remove “Pegs”' }));
		await userEvent.click(screen.getByRole('button', { name: 'Remove' }));
		await waitFor(() => expect(server.count('DELETE', '/api/v1/cards/c1/items/i2')).toBe(1));
		await waitFor(() => expect(screen.queryByRole('checkbox', { name: 'Pegs' })).toBeNull());
		expect(screen.getByText('1 of 2')).toBeInTheDocument();
	});

	it('moves an item up and down with buttons, and the end ones do nothing', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Move “Pegs” up' }));
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1/items/i2')?.body).toEqual({ position: 0 }));
		await waitFor(() =>
			expect(screen.getAllByRole('checkbox').map((box) => box.getAttribute('aria-label'))).toEqual(['Pegs', 'Poles', 'Mallet'])
		);
		await userEvent.click(screen.getByRole('button', { name: 'Move “Pegs” down' }));
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1/items/i2')?.body).toEqual({ position: 1 }));

		const calls = server.count('PATCH', '/api/v1/cards/c1/items/i1');
		const first = screen.getAllByRole('checkbox')[0].getAttribute('aria-label')!;
		const up = screen.getByRole('button', { name: `Move “${first}” up` });
		expect(up).toHaveAttribute('aria-disabled', 'true');
		await userEvent.click(up);
		expect(server.count('PATCH', '/api/v1/cards/c1/items/i1')).toBe(calls);
	});

	it('moves an item by dragging its grip onto another row', async () => {
		await open();
		const rows = screen.getAllByRole('listitem').filter((row) => within(row).queryByRole('checkbox'));
		const grip = rows[2].querySelector('.grip')!;
		const data = new Map<string, string>();
		const transfer = { setData: (k: string, v: string) => data.set(k, v), setDragImage() {}, effectAllowed: '' };
		await fireEvent.dragStart(grip, { dataTransfer: transfer });
		await fireEvent.dragOver(rows[0], { dataTransfer: transfer });
		await fireEvent.drop(rows[0], { dataTransfer: transfer });
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1/items/i3')?.body).toEqual({ position: 0 }));
	});

	it('says so when the list is empty', async () => {
		server.card.items = [];
		await open();
		expect(screen.getByText('Nothing on the list yet.')).toBeInTheDocument();
		expect(screen.queryByText(/^\d+ of \d+$/)).toBeNull();
	});

	it('shows a trip card’s list the same way', async () => {
		server.card.type = 'trip';
		await open();
		expect(screen.getByRole('checkbox', { name: 'Pegs' })).toBeInTheDocument();
	});
});

describe('hiding for yourself', () => {
	it('hides it and offers to show it again', async () => {
		await open();
		await userEvent.click(screen.getByRole('button', { name: 'Hide for me' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/hidden')?.body).toEqual({ hidden: true }));
		await userEvent.click(await screen.findByRole('button', { name: 'Show again' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/hidden')?.body).toEqual({ hidden: false }));
		expect(await screen.findByRole('button', { name: 'Hide for me' })).toBeInTheDocument();
	});
});

describe('when something changes elsewhere', () => {
	it('asks again and updates the rest, without replacing words you are typing', async () => {
		await open();
		const adder = screen.getByLabelText('Add an item');
		await userEvent.type(adder, 'Lant');
		const field = screen.getByLabelText('Description');
		await userEvent.type(field, ' Bring string.');
		const reads = server.count('GET', '/api/v1/cards/c1');

		server.card.title = 'Pack the big tent';
		server.card.description = 'Somebody else wrote this.';
		server.card.items.push(item('i9', 'Torch', false, 3));
		source.emit('card.updated');

		await waitFor(() => expect(server.count('GET', '/api/v1/cards/c1')).toBe(reads + 1));
		expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Pack the big tent');
		expect(await screen.findByRole('checkbox', { name: 'Torch' })).toBeInTheDocument();
		expect(field).toHaveValue('Check the pegs. Bring string.');
		expect(adder).toHaveValue('Lant');
		expect(field).toHaveFocus();
	});

	it('shows a changed description when you have typed nothing', async () => {
		await open();
		server.card.description = 'Somebody else wrote this.';
		source.emit('card.updated');
		await waitFor(() => expect(screen.getByLabelText('Description')).toHaveValue('Somebody else wrote this.'));
	});

	it('listens for checklist, item, column and board events too', async () => {
		await open();
		for (const type of ['item.created', 'checklist.item_checked', 'column.updated', 'board.updated']) {
			const reads = server.count('GET', '/api/v1/cards/c1');
			source.emit(type);
			await waitFor(() => expect(server.count('GET', '/api/v1/cards/c1')).toBe(reads + 1));
		}
	});

	it('says the card is no longer available when it has gone', async () => {
		await open();
		server.cardGone = true;
		source.emit('card.updated');
		expect(await screen.findByRole('heading', { name: 'This card is no longer available' })).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Back to your boards' })).toBeInTheDocument();
		expect(screen.queryByText('Pack the tent')).toBeNull();
	});
});

describe('a trip card', () => {
	const shop = (checked: string[] = ['Milk']) => {
		server.card.type = 'trip';
		server.card.title = 'Saturday shop';
		server.card.items = ['Milk', 'Eggs', 'Bread'].map((text, at) => item(`t${at}`, text, checked.includes(text), at));
	};
	const trips = { boards: true, cards: true, trips: true };
	const trip = () => screen.getByRole('region', { name: 'Trip list' });

	it('shows the shop view, with what is left first and what is in the basket after', async () => {
		shop();
		app.features = trips;
		await open();
		const view = within(trip());
		expect(view.getByText('1 of 3')).toBeInTheDocument();
		const left = view.getAllByRole('list')[0];
		expect(within(left).getAllByRole('checkbox').map((one) => one.getAttribute('aria-label'))).toEqual(['Eggs', 'Bread']);
		expect(view.getByRole('heading', { name: 'In the basket (1)' })).toBeInTheDocument();
		expect(view.getByRole('checkbox', { name: 'Milk' })).toBeChecked();
		expect(screen.getByRole('heading', { name: 'More about this trip' })).toBeInTheDocument();
		expect(screen.getByLabelText('Move to column')).toBeInTheDocument();
		expect(screen.getByRole('link', { name: /Weekend jobs/ })).toHaveAttribute('href', '/boards/b1');
	});

	it('does not show it for a task, or with the trips switch off', async () => {
		app.features = trips;
		await open();
		expect(screen.queryByRole('region', { name: 'Trip list' })).toBeNull();
		expect(screen.queryByText('More about this trip')).toBeNull();
	});

	it('keeps the ordinary page for a trip while the switch is off', async () => {
		shop();
		await open();
		expect(screen.queryByRole('region', { name: 'Trip list' })).toBeNull();
		expect(screen.getByRole('heading', { name: 'Checklist' })).toBeInTheDocument();
		expect(screen.getByLabelText('Description')).toBeInTheDocument();
	});

	it('ticks with the state it sets, and the ticked item moves into the basket', async () => {
		shop();
		app.features = trips;
		await open();
		await userEvent.click(within(trip()).getByRole('checkbox', { name: 'Eggs' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/items/t1/checked')?.body).toEqual({ checked: true }));
		expect(within(trip()).getByRole('heading', { name: 'In the basket (2)' })).toBeInTheDocument();
		expect(within(trip()).getByText('2 of 3')).toBeInTheDocument();
		// A tick on something in the basket puts it back on the list.
		await userEvent.click(within(trip()).getByRole('checkbox', { name: 'Milk' }));
		await waitFor(() => expect(server.last('PUT', '/api/v1/cards/c1/items/t0/checked')?.body).toEqual({ checked: false }));
		expect(within(trip()).getByRole('heading', { name: 'In the basket (1)' })).toBeInTheDocument();
	});

	it('says, quietly, when the last item is ticked', async () => {
		shop(['Milk', 'Eggs']);
		app.features = trips;
		await open();
		expect(within(trip()).queryByText('Everything is ticked.')).toBeNull();
		await userEvent.click(within(trip()).getByRole('checkbox', { name: 'Bread' }));
		expect(await within(trip()).findByText('Everything is ticked.')).toHaveAttribute('role', 'status');
	});

	it('adds an item from the field at the bottom', async () => {
		shop();
		app.features = trips;
		await open();
		await userEvent.type(within(trip()).getByLabelText('Add an item'), 'Rice{Enter}');
		await waitFor(() => expect(server.last('POST', '/api/v1/cards/c1/items')?.body).toMatchObject({ text: 'Rice' }));
		expect(await within(trip()).findByRole('checkbox', { name: 'Rice' })).not.toBeChecked();
	});

	it('starts the next trip with the title asked for, then goes to it', async () => {
		shop();
		app.features = trips;
		await open();
		await userEvent.click(within(trip()).getByRole('button', { name: 'Start the next trip' }));
		const field = within(trip()).getByLabelText('Title of the next trip');
		expect(field).toHaveValue('Next trip');
		expect(within(trip()).getByText('2 items that are not ticked come with you.')).toBeInTheDocument();
		await userEvent.clear(field);
		await userEvent.type(field, 'Sunday top-up');
		await userEvent.click(within(trip()).getByRole('button', { name: 'Start the next trip' }));
		await waitFor(() => expect(server.last('POST', '/api/v1/cards/c1/next-trip')?.body).toEqual({ title: 'Sunday top-up' }));
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/boards/b1/cards/c9'));
	});

	it('says plainly when nothing is left over', async () => {
		shop(['Milk', 'Eggs', 'Bread']);
		app.features = trips;
		await open();
		await userEvent.click(within(trip()).getByRole('button', { name: 'Start the next trip' }));
		expect(within(trip()).getByText('Nothing left over; the next trip starts empty.')).toBeInTheDocument();
		await userEvent.click(within(trip()).getByRole('button', { name: 'Not now' }));
		expect(within(trip()).queryByLabelText('Title of the next trip')).toBeNull();
		expect(goto).not.toHaveBeenCalled();
	});

	it('lists the items once: a trip has no second checklist below, a plain card does', async () => {
		shop();
		app.features = trips;
		await open();
		expect(screen.getAllByRole('checkbox', { name: 'Eggs' })).toHaveLength(1);
		expect(screen.getAllByLabelText('Add an item')).toHaveLength(1);
		expect(screen.queryByRole('heading', { name: 'Checklist' })).toBeNull();
	});

	it('edits the list inside the trip list: rename, reorder and remove, then back to the shop view', async () => {
		shop();
		app.features = trips;
		await open();
		await userEvent.click(within(trip()).getByRole('button', { name: 'Edit list' }));
		expect(within(trip()).queryByRole('button', { name: 'Start the next trip' })).toBeNull();
		await userEvent.click(within(trip()).getByRole('button', { name: 'Edit item: Eggs' }));
		const field = within(trip()).getByRole('textbox', { name: 'Item' });
		await userEvent.clear(field);
		await userEvent.type(field, 'Free-range eggs{Enter}');
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1/items/t1')?.body).toEqual({ text: 'Free-range eggs' }));
		await userEvent.click(within(trip()).getByRole('button', { name: /Move “Bread” up/ }));
		await waitFor(() => expect(server.last('PATCH', '/api/v1/cards/c1/items/t2')?.body).toEqual({ position: 1 }));
		await userEvent.click(within(trip()).getByRole('button', { name: /Remove “Milk”/ }));
		await userEvent.click(within(trip()).getByRole('button', { name: 'Remove' }));
		await waitFor(() => expect(server.count('DELETE', '/api/v1/cards/c1/items/t0')).toBe(1));
		await userEvent.click(within(trip()).getByRole('button', { name: 'Done editing' }));
		expect(within(trip()).getByRole('button', { name: 'Start the next trip' })).toBeInTheDocument();
	});

	it('stays on the page and says why when the server refuses', async () => {
		shop();
		app.features = trips;
		await open();
		await userEvent.click(within(trip()).getByRole('button', { name: 'Start the next trip' }));
		server.refuseNext = problem(409, 'Only a trip card can start a next trip.');
		await userEvent.click(within(trip()).getByRole('button', { name: 'Start the next trip' }));
		expect(await screen.findByRole('alert')).toHaveTextContent('Only a trip card can start a next trip.');
		expect(goto).not.toHaveBeenCalled();
	});
});
