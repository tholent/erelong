import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '#lib/app.svelte.ts';
import type { Member } from '#lib/api.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import Account from './account/+page.svelte';

const robin: Member = { id: 'm1', name: 'Robin', role: 'adult', tz: 'UTC', color: 'teal', pending: false };

function serve(routes: Record<string, (body: unknown) => Response>) {
	vi.stubGlobal(
		'fetch',
		vi.fn(async (path: string, init?: RequestInit) => {
			const route = routes[`${init?.method ?? 'GET'} ${path}`];
			if (!route) throw new Error(`unexpected request: ${init?.method} ${path}`);
			return route(init?.body ? JSON.parse(init.body as string) : undefined);
		})
	);
}

const json = (status: number, body: unknown) =>
	new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const choose = (group: string, name: string) => within(screen.getByRole('group', { name: group })).getByRole('radio', { name });

const calls = () => vi.mocked(fetch).mock.calls.map(([path, init]) => `${init?.method} ${path}`);

beforeEach(() => {
	app.features = { appearance: true };
	app.me = { member: { ...robin }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
	app.phase = 'signed-in';
});

afterEach(() => {
	vi.unstubAllGlobals();
	app.features = {};
	app.me = null;
});

describe('how erelong looks, on the account page', () => {
	it('is not there while the appearance switch is off', () => {
		app.features = {};
		render(Account);
		expect(screen.queryByRole('heading', { name: 'How erelong looks' })).toBeNull();
		expect(screen.getByRole('heading', { name: 'Change your password' })).toBeInTheDocument();
	});

	it('offers each choice as radio buttons, with the current ones picked', () => {
		app.me!.appearance = { look: 'stone', accent: 'plum', mode: 'dark' };
		render(Account);
		const radios = (group: string) => screen.getByRole('group', { name: group }).querySelectorAll('input');
		expect([...radios('Look')].map((r) => r.labels?.[0].textContent?.trim())).toEqual(['Paper', 'Stone', 'Plain']);
		expect([...radios('Accent')].map((r) => r.labels?.[0].textContent?.trim())).toEqual(['Green', 'Blue', 'Plum', 'Graphite']);
		expect([...radios('Light or dark')].map((r) => r.labels?.[0].textContent?.trim())).toEqual(['Light', 'Dark', 'Auto']);
		expect(choose('Look', 'Stone')).toBeChecked();
		expect(choose('Accent', 'Plum')).toBeChecked();
		expect(choose('Light or dark', 'Dark')).toBeChecked();
		expect(screen.getByRole('group', { name: 'Your colour' }).querySelectorAll('input')).toHaveLength(8);
		expect(choose('Your colour', 'Teal')).toBeChecked();
	});

	it('saves a choice at once and changes the look before waiting for the server', async () => {
		serve({
			'PUT /api/v1/auth/me/appearance': (body) => json(200, body)
		});
		render(Account);
		await userEvent.click(choose('Accent', 'Blue'));
		expect(app.look).toEqual({ look: 'paper', accent: 'blue', mode: 'auto' });
		await userEvent.click(choose('Light or dark', 'Dark'));
		await waitFor(() => expect(calls()).toHaveLength(2));
		const [, init] = vi.mocked(fetch).mock.calls[1];
		expect(JSON.parse(init?.body as string)).toEqual({ look: 'paper', accent: 'blue', mode: 'dark' });
		expect(await screen.findByRole('status')).toHaveTextContent('Saved.');
		expect(app.me?.appearance).toEqual({ look: 'paper', accent: 'blue', mode: 'dark' });
	});

	it('saves the colour beside a person’s initial', async () => {
		serve({
			'PUT /api/v1/auth/me/color': (body) => json(200, { ...robin, ...(body as object) })
		});
		render(Account);
		await userEvent.click(choose('Your colour', 'Gold'));
		await waitFor(() => expect(calls()).toEqual(['PUT /api/v1/auth/me/color']));
		expect(JSON.parse(vi.mocked(fetch).mock.calls[0][1]?.body as string)).toEqual({ color: 'gold' });
		expect(app.me?.member.color).toBe('gold');
	});

	it('says so in plain words and puts the old choice back when saving fails', async () => {
		serve({
			'PUT /api/v1/auth/me/appearance': () =>
				json(503, { type: 'https://erelong.invalid/problems/busy', title: 'That did not save. Please try again.' })
		});
		render(Account);
		await userEvent.click(choose('Look', 'Plain'));
		expect(await screen.findByRole('alert')).toHaveTextContent('That did not save. Please try again.');
		expect(choose('Look', 'Paper')).toBeChecked();
		expect(app.look.look).toBe('paper');
	});

	it('can be used from the keyboard: arrow keys move through a group and save', async () => {
		serve({ 'PUT /api/v1/auth/me/appearance': (body) => json(200, body) });
		render(Account);
		choose('Look', 'Paper').focus();
		await userEvent.keyboard('{ArrowRight}');
		expect(choose('Look', 'Stone')).toBeChecked();
		await waitFor(() => expect(app.me?.appearance.look).toBe('stone'));
	});
});

describe('on your phone, on the account page', () => {
	it('is not there while the install switch is off', () => {
		render(Account);
		expect(screen.queryByRole('heading', { name: 'On your phone' })).toBeNull();
	});

	it('gives the steps for each phone and the reason for a secure address', () => {
		app.features = { install: true };
		render(Account);
		const section = screen.getByRole('heading', { name: 'On your phone' }).closest('section')!;
		expect(section).toHaveTextContent('iPhone: tap Share, then Add to Home Screen.');
		expect(section).toHaveTextContent('Android: open the browser menu, then tap Install app.');
		expect(section).toHaveTextContent('Your phone only allows this on a secure address');
		expect(screen.queryByRole('button', { name: 'Install erelong' })).toBeNull();
	});

	it('offers the install button only once the browser has said it can, and asks the browser when pressed', async () => {
		app.features = { install: true };
		render(Account);
		const prompt = vi.fn(async () => ({ outcome: 'accepted' }));
		const event = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), { prompt });
		window.dispatchEvent(event);
		expect(event.defaultPrevented).toBe(true);
		await userEvent.click(await screen.findByRole('button', { name: 'Install erelong' }));
		expect(prompt).toHaveBeenCalledOnce();
		expect(screen.queryByRole('button', { name: 'Install erelong' })).toBeNull();
	});

	it('takes the button away when the app has been installed', async () => {
		app.features = { install: true };
		render(Account);
		window.dispatchEvent(Object.assign(new Event('beforeinstallprompt'), { prompt: vi.fn() }));
		await screen.findByRole('button', { name: 'Install erelong' });
		window.dispatchEvent(new Event('appinstalled'));
		await waitFor(() => expect(screen.queryByRole('button', { name: 'Install erelong' })).toBeNull());
	});
});
