import { render, screen, within } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '#lib/app.svelte.ts';
import type { Board, Member } from '#lib/api.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import SharingPage from './+page.svelte';

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };
const quinn: Member = { id: 'm2', name: 'Quinn', role: 'member', tz: 'UTC', color: 'plum', pending: false };
const pat: Member = { id: 'm3', name: 'Pat', role: 'member', tz: 'UTC', color: 'clay', pending: false };
const people = { m1: 'Robin', m2: 'Quinn', m3: 'Pat' } as const;

const board = (id: string, name: string, owner: keyof typeof people, seers: (keyof typeof people)[], changes: Partial<Board> = {}): Board => ({
	id,
	name,
	kind: 'kanban',
	visibility: 'shared',
	owner_id: owner,
	mine: owner === 'm1',
	view: 'cards',
	hidden: false,
	created_at: '2026-12-01T00:00:00Z',
	sees: [owner, ...seers.filter((one) => one !== owner)].map((one) => ({ id: one, name: people[one] })),
	label: 'Shared with someone',
	...changes
});

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function serve(boards: Board[], extra: Record<string, () => Response> = {}) {
	const routes: Record<string, () => Response> = {
		'GET /api/v1/boards': () => json(200, boards),
		'GET /api/v1/members': () => json(200, [robin, quinn, pat]),
		...extra
	};
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string, init?: RequestInit) => {
			const key = `${init?.method ?? 'GET'} ${path}`;
			const route = routes[key] ?? routes[key.split('?')[0]];
			if (!route) throw new Error(`unexpected request: ${key}`);
			return route();
		})
	);
}

const calls = () => vi.mocked(fetch).mock.calls.map(([path, init]) => `${init?.method ?? 'GET'} ${path}`);

beforeEach(() => {
	app.features = { boards: true, sharing: true };
	app.me = { member: { ...robin }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
	app.phase = 'signed-in';
});

afterEach(() => {
	vi.unstubAllGlobals();
	app.features = {};
	app.me = null;
	app.channel = null;
});

describe('who sees what', () => {
	it('opens with the plain line, and lists each board with its label and the people who see it', async () => {
		serve([
			board('b2', 'Groceries', 'm1', ['m2', 'm3'], { visibility: 'household', label: 'Everyone' }),
			board('b1', 'Quiet jobs', 'm1', [], { visibility: 'private', label: 'Only me' }),
			board('b3', 'Quinn’s plans', 'm2', ['m1'], { label: 'Shared with Quinn' })
		]);
		render(SharingPage);
		expect(screen.getByText('This shows who can see each board. Private boards that are not yours are never listed.')).toBeInTheDocument();

		const groceries = (await screen.findByRole('heading', { name: 'Groceries' })).closest('section')!;
		expect(within(groceries).getByText('Everyone')).toBeInTheDocument();
		const names = within(groceries).getAllByRole('listitem').map((li) => li.textContent?.replace(/\s+/g, ' ').trim());
		expect(names).toEqual(['R Robin (you) owner', 'Q Quinn', 'P Pat']);
		expect(groceries).toHaveAttribute('id', 'board-b2');
		expect(within(groceries).getByRole('link', { name: 'Groceries' })).toHaveAttribute('href', '/boards/b2');
		expect(within(groceries).getByRole('img', { name: 'Quinn' })).toBeInTheDocument();

		const quiet = screen.getByRole('heading', { name: 'Quiet jobs' }).closest('section')!;
		expect(within(quiet).getByText('Only me')).toBeInTheDocument();
		expect(within(quiet).getAllByRole('listitem')).toHaveLength(1);

		const theirs = screen.getByRole('heading', { name: 'Quinn’s plans' }).closest('section')!;
		expect(within(theirs).getByText('owner').closest('li')).toHaveTextContent('Quinn');
	});

	it('puts your own boards first, then the others by name', async () => {
		serve([
			board('b1', 'Zed', 'm2', ['m1']),
			board('b2', 'Apple', 'm2', ['m1']),
			board('b3', 'Trips', 'm1', ['m2']),
			board('b4', 'Chores', 'm1', ['m2'])
		]);
		render(SharingPage);
		await screen.findByRole('heading', { name: 'Zed' });
		expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Chores', 'Trips', 'Apple', 'Zed']);
	});

	it('never shows another person’s private board, even if one came in the data', async () => {
		serve([
			board('b1', 'Robin’s own', 'm1', [], { visibility: 'private', label: 'Only me' }),
			board('b2', 'Quinn secret', 'm2', [], { visibility: 'private', label: 'Only me', sees: [{ id: 'm2', name: 'Quinn' }] }),
			board('b3', 'Everyone’s', 'm2', ['m1', 'm3'], { visibility: 'household', label: 'Everyone' })
		]);
		render(SharingPage);
		await screen.findByRole('heading', { name: 'Everyone’s' });
		expect(screen.getByRole('heading', { name: 'Robin’s own' })).toBeInTheDocument();
		expect(screen.queryByText('Quinn secret')).toBeNull();
		// The page asks only for the boards the server says this person can see, and for the household.
		expect(calls().sort()).toEqual(['GET /api/v1/boards?include_hidden=true', 'GET /api/v1/members'].sort());
	});

	it('does not offer to change who sees a board, since no screen for that exists yet', async () => {
		serve([board('b1', 'Trips', 'm1', ['m2'])]);
		render(SharingPage);
		await screen.findByRole('heading', { name: 'Trips' });
		expect(screen.queryByText(/Change who can see this/)).toBeNull();
	});

	it('says plainly when there are no boards', async () => {
		serve([]);
		render(SharingPage);
		expect(await screen.findByText('No boards yet.')).toBeInTheDocument();
	});

	it('shows what the server says when it cannot answer', async () => {
		serve([], {
			'GET /api/v1/boards': () => json(500, { type: 'https://erelong.invalid/problems/x', title: 'That did not work.' })
		});
		render(SharingPage);
		expect(await screen.findByRole('alert')).toHaveTextContent('That did not work.');
	});

	it('shows the plain notice, and asks for nothing, with sharing off', () => {
		app.features = { boards: true };
		serve([]);
		render(SharingPage);
		expect(screen.getByRole('heading', { name: 'Not available' })).toBeInTheDocument();
		expect(screen.queryByRole('heading', { name: 'Who sees what' })).toBeNull();
		expect(calls()).toEqual([]);
	});
});
