import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, describe as suite, expect, it, vi } from 'vitest';
import { ApiError, api, describe, ENDPOINTS } from './api';

const schema = JSON.parse(
	readFileSync(resolve(process.cwd(), '../backend/openapi.json'), 'utf8')
) as { paths: Record<string, Record<string, unknown>> };

afterEach(() => vi.unstubAllGlobals());

function reply(status: number, body: unknown, headers: Record<string, string> = {}) {
	vi.stubGlobal(
		'fetch',
		vi.fn(async () => new Response(body === undefined ? null : JSON.stringify(body), { status, headers }))
	);
}

suite('the endpoints the web app calls', () => {
	it.each(ENDPOINTS)('%s %s is in the published API', (method, path) => {
		// The schema documents /healthz and the API paths alike; the stream is documented too.
		expect(schema.paths[path], `${path} is missing from backend/openapi.json`).toBeDefined();
		expect(schema.paths[path][method], `${method} ${path}`).toBeDefined();
	});
});

suite('talking to the server', () => {
	it('sends JSON with the login cookie and returns the answer', async () => {
		reply(200, { member: { name: 'Robin' } });
		const me = await api.login('Robin', 'a long password');
		expect(me).toEqual({ member: { name: 'Robin' } });
		const [, init] = vi.mocked(fetch).mock.calls[0];
		expect(init?.credentials).toBe('same-origin');
		expect(init?.body).toBe(JSON.stringify({ name: 'Robin', password: 'a long password' }));
	});

	it('turns a problem into an ApiError carrying its slug and title', async () => {
		reply(401, { type: 'https://erelong.invalid/problems/bad-login', title: 'That name and password do not match.' });
		await expect(api.login('Robin', 'x')).rejects.toMatchObject({
			status: 401,
			slug: 'bad-login',
			title: 'That name and password do not match.'
		});
	});

	it('reads a 204 as nothing', async () => {
		reply(204, undefined);
		await expect(api.logout()).resolves.toBeUndefined();
	});

	it('says plainly when the server cannot be reached', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('network'))));
		await expect(api.me()).rejects.toMatchObject({ status: 0, slug: 'offline' });
	});

	it('survives an error that is not JSON', async () => {
		vi.stubGlobal('fetch', vi.fn(async () => new Response('<html>bad gateway</html>', { status: 502 })));
		await expect(api.me()).rejects.toMatchObject({ status: 502 });
	});
});

suite('the methods for boards, cards and looks', () => {
	const sent = () => {
		const [path, init] = vi.mocked(fetch).mock.calls.at(-1) ?? [];
		return [init?.method, path, init?.body === undefined ? undefined : JSON.parse(init.body as string)];
	};

	it('sends each one to the path and the shape the server publishes', async () => {
		reply(200, {});
		await api.setAppearance({ look: 'stone', accent: 'plum', mode: 'dark' });
		expect(sent()).toEqual(['PUT', '/api/v1/auth/me/appearance', { look: 'stone', accent: 'plum', mode: 'dark' }]);
		await api.setColor('gold');
		expect(sent()).toEqual(['PUT', '/api/v1/auth/me/color', { color: 'gold' }]);
		await api.moveCard('c1', 'col2', 0);
		expect(sent()).toEqual(['POST', '/api/v1/cards/c1/move', { column_id: 'col2', index: 0 }]);
		await api.chooseView('b1', null);
		expect(sent()).toEqual(['PUT', '/api/v1/boards/b1/view', { view: null }]);
		await api.checkItem('c1', 'i1', true);
		expect(sent()).toEqual(['PUT', '/api/v1/cards/c1/items/i1/checked', { checked: true }]);
		await api.setDone('c1', false);
		expect(sent()).toEqual(['PUT', '/api/v1/cards/c1/done', { done: false }]);
		await api.addColumn('b1', 'Later');
		expect(sent()).toEqual(['POST', '/api/v1/boards/b1/columns', { name: 'Later', is_done: false }]);
	});

	it('asks for hidden things and further pages only when told to', async () => {
		reply(200, []);
		await api.boards();
		expect(sent()[1]).toBe('/api/v1/boards');
		await api.boards(true);
		expect(sent()[1]).toBe('/api/v1/boards?include_hidden=true');
		await api.doneList('b1');
		expect(sent()[1]).toBe('/api/v1/boards/b1/done');
		await api.doneList('b1', { limit: 10, cursor: 'a b' });
		expect(sent()[1]).toBe('/api/v1/boards/b1/done?limit=10&cursor=a+b');
	});

	it('asks for Today with a limit only when given one', async () => {
		reply(200, { cards: [], total: 0, shown: 0, more: false });
		await api.today();
		expect(sent()).toEqual(['GET', '/api/v1/today', undefined]);
		await api.today(14);
		expect(sent()).toEqual(['GET', '/api/v1/today?limit=14', undefined]);
	});

	it('reads a 204 from a delete as nothing', async () => {
		reply(204, undefined);
		await expect(api.deleteColumn('b1', 'col1')).resolves.toBeUndefined();
		await expect(api.deleteItem('c1', 'i1')).resolves.toBeUndefined();
	});
});

suite('profile pictures', () => {
	it('sends the file itself under its own type, not as JSON', async () => {
		reply(200, { id: 'm1', picture: '/api/v1/members/m1/picture?v=ab12cd34' });
		const file = new File([new Uint8Array(10)], 'me.webp', { type: 'image/webp' });
		const member = await api.setPicture('m1', file);
		expect(member.picture).toBe('/api/v1/members/m1/picture?v=ab12cd34');
		const [path, init] = vi.mocked(fetch).mock.calls[0];
		expect(path).toBe('/api/v1/members/m1/picture');
		expect(init?.method).toBe('PUT');
		expect(init?.body).toBe(file);
		expect(init?.headers).toEqual({ 'Content-Type': 'image/webp' });
	});

	it('removes a picture and reads the 204 as nothing', async () => {
		reply(204, undefined);
		await expect(api.removePicture('m1')).resolves.toBeUndefined();
		const [path, init] = vi.mocked(fetch).mock.calls[0];
		expect([path, init?.method, init?.body]).toEqual(['/api/v1/members/m1/picture', 'DELETE', undefined]);
	});
});

suite('what people are told', () => {
	it('shows the server’s own plain sentence', () => {
		expect(describe(new ApiError(403, 'wrong-setup-code', 'That setup code is not right.'))).toBe(
			'That setup code is not right.'
		);
	});

	it('says how long to wait, in minutes, without raw numbers of seconds', () => {
		expect(describe(new ApiError(429, 'too-many-tries', 'x', 840))).toBe(
			'Too many tries. Please wait 14 minutes and try again.'
		);
		expect(describe(new ApiError(429, 'too-many-tries', 'x', 20))).toBe(
			'Too many tries. Please wait a minute and try again.'
		);
	});

	it('does not show an unknown error’s insides', () => {
		expect(describe(new Error('TypeError at line 40'))).toBe('Something went wrong. Please try again.');
	});
});
