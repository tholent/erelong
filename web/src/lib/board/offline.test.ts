import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardDetail, Member } from '#lib/api.ts';
import { app } from '#lib/app.svelte.ts';
import * as store from '#lib/offline/store.ts';
import { BoardModel } from './model.svelte.ts';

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
const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

let down = false;
let gone = false;

beforeEach(async () => {
	down = gone = false;
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string) => {
			if (down) throw new TypeError('Failed to fetch');
			if (gone) return json(404, { type: 'https://erelong.invalid/problems/not-found', title: 'No such board.' });
			if (path === '/api/v1/boards/b1') return json(200, board);
			if (path === '/api/v1/members') return json(200, [robin]);
			if (path === '/api/v1/boards/b1/cards') return json(200, []);
			if (path.startsWith('/api/v1/boards/b1/done')) return json(200, { cards: [], next_cursor: null });
			throw new Error(`unexpected request: ${path}`);
		})
	);
	await store.destroy();
	await store.adopt('m1');
	app.features = { boards: true, cards: true, offline: true };
});

afterEach(() => {
	app.features = {};
	vi.unstubAllGlobals();
});

describe('a board with no signal', () => {
	it('shows the board as last opened', async () => {
		await new BoardModel('b1', true).load();
		down = true;
		const again = new BoardModel('b1', true);
		await again.load();
		expect(again.phase).toBe('ready');
		expect(again.board?.name).toBe('Weekend jobs');
		expect(again.members.map((one) => one.name)).toEqual(['Robin']);
	});

	it('says it cannot reach the server for a board never opened', async () => {
		down = true;
		const model = new BoardModel('b1', true);
		await model.load();
		expect(model.phase).toBe('error');
		expect(model.problem).toContain('Cannot reach the server');
	});

	it('says the board is gone, and forgets it, on a 404', async () => {
		await new BoardModel('b1', true).load();
		gone = true;
		const model = new BoardModel('b1', true);
		await model.load();
		expect(model.phase).toBe('missing');
		expect((await store.keys()).filter((key) => key.startsWith('board:'))).toEqual([]);
	});

	it('keeps nothing when the switch is off', async () => {
		app.features = { boards: true, cards: true };
		await new BoardModel('b1', true).load();
		expect(await store.keys()).toEqual([]);
	});
});
