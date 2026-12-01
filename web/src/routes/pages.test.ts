import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '#lib/app.svelte.ts';
import type { Member } from '#lib/api.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import Home from './+page.svelte';
import Login from './login/+page.svelte';

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };
const quinn: Member = { id: 'm2', name: 'Quinn', role: 'member', tz: 'UTC', color: 'plum', pending: false };
const sam: Member = { id: 'm3', name: 'Sam', role: 'member', tz: 'UTC', color: 'clay', pending: true };

function serve(routes: Record<string, () => Response>) {
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string, init?: RequestInit) => {
			const route = routes[`${init?.method ?? 'GET'} ${path}`];
			if (!route) throw new Error(`unexpected request: ${init?.method} ${path}`);
			return route();
		})
	);
}

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

afterEach(() => vi.unstubAllGlobals());

describe('the login page', () => {
	it('signs in with the name and password typed', async () => {
		class Quiet {
			addEventListener() {}
			close() {}
		}
		vi.stubGlobal('EventSource', Object.assign(Quiet, { CLOSED: 2 }));
		serve({
			'POST /api/v1/auth/login': () =>
				json(200, { member: robin, household: { id: 'h', name: 'The Test House' } })
		});
		render(Login);
		await userEvent.type(screen.getByLabelText('Your name'), 'Robin');
		await userEvent.type(screen.getByLabelText('Password'), 'a long password');
		await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
		await waitFor(() => expect(app.phase).toBe('signed-in'));
		const [, init] = vi.mocked(fetch).mock.calls[0];
		expect(JSON.parse(init?.body as string)).toEqual({ name: 'Robin', password: 'a long password' });
		app.signOutLocally();
	});

	it('shows the server’s plain message and clears the password after a wrong try', async () => {
		serve({
			'POST /api/v1/auth/login': () =>
				json(401, { type: 'https://erelong.invalid/problems/bad-login', title: 'That name and password do not match.' })
		});
		render(Login);
		await userEvent.type(screen.getByLabelText('Your name'), 'Robin');
		await userEvent.type(screen.getByLabelText('Password'), 'wrong wrong');
		await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
		expect(await screen.findByRole('alert')).toHaveTextContent('That name and password do not match.');
		expect(screen.getByLabelText('Password')).toHaveValue('');
	});
});

describe('the household page', () => {
	beforeEach(() => {
		app.me = { member: robin, household: { id: 'h', name: 'The Test House' }, appearance: DEFAULT_APPEARANCE };
		app.phase = 'signed-in';
	});

	it('lists the members and who has not joined yet', async () => {
		serve({ 'GET /api/v1/members': () => json(200, [robin, quinn, sam]) });
		render(Home);
		expect(await screen.findByText('Quinn')).toBeInTheDocument();
		expect(screen.getByText(/has not joined yet/)).toBeInTheDocument();
	});

	it('lets an adult add and remove people', async () => {
		serve({ 'GET /api/v1/members': () => json(200, [robin, quinn]) });
		render(Home);
		await screen.findByText('Quinn');
		expect(screen.getByRole('heading', { name: 'Add someone' })).toBeInTheDocument();
		expect(screen.getByRole('button', { name: 'Remove' })).toBeInTheDocument();
	});

	it('shows a plain member no way to run the household', async () => {
		app.me = { member: quinn, household: { id: 'h', name: 'The Test House' }, appearance: DEFAULT_APPEARANCE };
		serve({ 'GET /api/v1/members': () => json(200, [robin, quinn]) });
		render(Home);
		await screen.findByText('Robin');
		expect(screen.queryByRole('heading', { name: 'Add someone' })).toBeNull();
		expect(screen.queryByRole('button', { name: 'Remove' })).toBeNull();
		expect(screen.queryByRole('button', { name: 'Make an adult' })).toBeNull();
	});

	it('asks twice before removing someone', async () => {
		serve({
			'GET /api/v1/members': () => json(200, [robin, quinn]),
			'DELETE /api/v1/members/m2': () => new Response(null, { status: 204 })
		});
		render(Home);
		await userEvent.click(await screen.findByRole('button', { name: 'Remove' }));
		expect(vi.mocked(fetch).mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(false);
		await userEvent.click(screen.getByRole('button', { name: 'Yes, remove Quinn' }));
		await waitFor(() =>
			expect(vi.mocked(fetch).mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(true)
		);
	});

	it('shows a new join code once, with a link that keeps the code out of the address the server sees', async () => {
		serve({
			'GET /api/v1/members': () => json(200, [robin]),
			'POST /api/v1/members': () =>
				json(201, {
					member: { ...sam, name: 'Sam' },
					join_code: 'ABCD-EFGH-JKMN-PQRS',
					join_code_expires_at: '2026-12-07T00:00:00Z'
				})
		});
		render(Home);
		await userEvent.type(await screen.findByLabelText('Name'), 'Sam');
		await userEvent.click(screen.getByRole('button', { name: 'Add' }));
		expect(await screen.findByLabelText('Join code')).toHaveTextContent('ABCD-EFGH-JKMN-PQRS');
		expect(screen.getByText(/\/join#code=ABCD-EFGH-JKMN-PQRS/)).toBeInTheDocument();
	});
});
