import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { app } from '#lib/app.svelte.ts';
import type { Member } from '#lib/api.ts';
import { DEFAULT_APPEARANCE } from '#lib/look.ts';
import Account from './+page.svelte';

const robin: Member = {
	id: 'm1',
	name: 'Robin',
	role: 'adult',
	tz: 'UTC',
	color: 'teal',
	pending: false,
	picture: null
};
const withPicture: Member = { ...robin, picture: '/api/v1/members/m1/picture?v=ab12cd34' };

const problem = (status: number, slug: string, title: string) =>
	new Response(JSON.stringify({ type: `https://erelong.invalid/problems/${slug}`, title, status }), {
		status,
		headers: { 'Content-Type': 'application/problem+json' }
	});
const json = (body: unknown) =>
	new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });

const picture = (type = 'image/png', size = 2000) =>
	new File([new Uint8Array(size)], 'me.png', { type });
const input = () => document.querySelector<HTMLInputElement>('input[type="file"]')!;
const calls = () => vi.mocked(fetch).mock.calls;

beforeEach(() => {
	app.features = { pictures: true };
	app.me = { member: { ...robin }, household: { id: 'h', name: 'The Test House' }, appearance: { ...DEFAULT_APPEARANCE } };
	app.phase = 'signed-in';
});

afterEach(() => {
	vi.unstubAllGlobals();
	app.features = {};
	app.me = null;
});

describe('your picture, on the account page', () => {
	it('is not there while the pictures switch is off', () => {
		app.features = {};
		render(Account);
		expect(screen.queryByRole('heading', { name: 'Your picture' })).toBeNull();
		expect(document.querySelector('input[type="file"]')).toBeNull();
	});

	it('offers only the three types, and no way to remove a picture you do not have', () => {
		render(Account);
		expect(screen.getByRole('heading', { name: 'Your picture' })).toBeInTheDocument();
		expect(input()).toHaveAttribute('accept', 'image/jpeg,image/png,image/webp');
		expect(input()).not.toHaveAttribute('capture');
		expect(screen.getByRole('button', { name: 'Choose a picture' })).toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Remove my picture' })).toBeNull();
		expect(document.querySelector('.picture-row img')).toBeNull(); // the initial shows
	});

	it('sends the chosen file as its own bytes and shows it at once', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => json(withPicture)));
		render(Account);
		const file = picture('image/png');
		await userEvent.upload(input(), file);
		await waitFor(() => expect(calls()).toHaveLength(1));
		const [path, init] = calls()[0];
		expect(path).toBe('/api/v1/members/m1/picture');
		expect(init?.method).toBe('PUT');
		expect(init?.body).toBe(file);
		expect(init?.headers).toEqual({ 'Content-Type': 'image/png' });
		expect(await screen.findByRole('status')).toHaveTextContent('Your picture is saved.');
		expect(app.me?.member.picture).toBe(withPicture.picture);
		expect(document.querySelector('.picture-row img')).toHaveAttribute('src', withPicture.picture!);
		expect(screen.getByRole('button', { name: 'Remove my picture' })).toBeInTheDocument();
	});

	it('refuses a file that is not one of the three types without asking the server', async () => {
		vi.stubGlobal('fetch', vi.fn());
		render(Account);
		// Not through userEvent.upload, which drops files the accept list excludes.
		const file = picture('image/gif');
		Object.defineProperty(input(), 'files', { value: [file], configurable: true });
		input().dispatchEvent(new Event('change', { bubbles: true }));
		expect(await screen.findByRole('alert')).toHaveTextContent('That is not a picture erelong can use.');
		expect(fetch).not.toHaveBeenCalled();
	});

	it('says a picture over 1 MB is too big when the browser cannot make it smaller, and sends nothing', async () => {
		vi.stubGlobal('fetch', vi.fn());
		render(Account);
		await userEvent.upload(input(), picture('image/jpeg', 1024 * 1024 + 1));
		expect(await screen.findByRole('alert')).toHaveTextContent('That picture is too big. Choose one under 1 MB.');
		expect(fetch).not.toHaveBeenCalled();
	});

	it('says so in plain words when the server calls a picture too big or not a picture', async () => {
		vi.stubGlobal(
			'fetch',
			vi.fn()
				.mockResolvedValueOnce(problem(413, 'too-large', 'That request is too big.'))
				.mockResolvedValueOnce(problem(415, 'not-a-picture', 'That is not a picture erelong can use.'))
		);
		render(Account);
		await userEvent.upload(input(), picture());
		expect(await screen.findByRole('alert')).toHaveTextContent('That picture is too big.');
		await userEvent.upload(input(), picture());
		await waitFor(() =>
			expect(screen.getByRole('alert')).toHaveTextContent('That is not a picture erelong can use. Choose a JPEG, PNG or WebP picture.')
		);
		expect(app.me?.member.picture).toBeNull();
	});

	it('says it cannot reach the server when there is no signal, and does not queue the picture', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))));
		render(Account);
		await userEvent.upload(input(), picture());
		expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server. Check your connection.');
		expect(app.me?.member.picture).toBeNull();
	});

	it('removes your picture, and the initial shows again', async () => {
		app.me!.member = { ...withPicture };
		vi.stubGlobal('fetch', vi.fn(async () => new Response(null, { status: 204 })));
		render(Account);
		await userEvent.click(screen.getByRole('button', { name: 'Remove my picture' }));
		await waitFor(() => expect(app.me?.member.picture).toBeNull());
		expect(calls()[0][0]).toBe('/api/v1/members/m1/picture');
		expect(calls()[0][1]?.method).toBe('DELETE');
		expect(await screen.findByRole('status')).toHaveTextContent('Your picture is removed.');
		expect(screen.queryByRole('button', { name: 'Remove my picture' })).toBeNull();
		expect(document.querySelector('.picture-row img')).toBeNull();
	});
});
