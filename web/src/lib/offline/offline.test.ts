import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api.ts';
import * as offline from './index.ts';
import * as queue from './queue.ts';
import * as store from './store.ts';
import { readThrough } from './readThrough.ts';
import * as sync from './sync.ts';

const noSignal = () => new ApiError(0, 'offline', 'Cannot reach the server. Check your connection.');
const refused = (status: number) => new ApiError(status, 'refused', 'No.');

let on = true;

beforeEach(async () => {
	on = true;
	offline.configure(() => on);
	await store.destroy();
	await store.adopt('m1');
	sync.resetStatus();
	sync.setSignal('ok');
	sync.dismissUnsent();
});

afterEach(() => {
	sync.stopSync();
	vi.useRealTimers();
});

describe('reading through', () => {
	it('returns what the server says and keeps a copy with the time it was saved', async () => {
		const read = await readThrough('boards', async () => [{ id: 'b1' }]);
		expect(read).toEqual({ value: [{ id: 'b1' }], stale: false, savedAt: null });
		const saved = await store.get<unknown>('boards');
		expect(saved?.value).toEqual([{ id: 'b1' }]);
		expect(saved?.savedAt).toBeGreaterThan(0);
	});

	it('returns the kept copy, marked stale, when the server cannot be reached', async () => {
		await readThrough('boards', async () => [{ id: 'b1' }]);
		const read = await readThrough('boards', async () => {
			throw noSignal();
		});
		expect(read.stale).toBe(true);
		expect(read.value).toEqual([{ id: 'b1' }]);
		expect(read.savedAt).toBeGreaterThan(0);
		expect(sync.currentStatus().signal).toBe('none');
	});

	it('throws the error when there is no kept copy', async () => {
		await expect(
			readThrough('boards', async () => {
				throw noSignal();
			})
		).rejects.toMatchObject({ status: 0 });
	});

	it('drops the kept copy on a 404 and never answers it from the store', async () => {
		await readThrough('card:c1', async () => ({ id: 'c1' }));
		await expect(readThrough('card:c1', async () => Promise.reject(refused(404)))).rejects.toMatchObject({ status: 404 });
		expect(await store.get('card:c1')).toBeNull();
	});

	it.each([401, 403, 500])('does not answer a %i from the store, and keeps the copy', async (status) => {
		await readThrough('card:c1', async () => ({ id: 'c1' }));
		await expect(readThrough('card:c1', async () => Promise.reject(refused(status)))).rejects.toMatchObject({ status });
		expect(await store.get('card:c1')).not.toBeNull();
	});

	it('a 404 for a board takes its lists with it', async () => {
		await readThrough('board:b1', async () => ({ id: 'b1' }));
		await readThrough('board:b1:cards', async () => []);
		await readThrough('board:b2', async () => ({ id: 'b2' }));
		await expect(readThrough('board:b1', async () => Promise.reject(refused(404)))).rejects.toBeInstanceOf(ApiError);
		expect((await store.keys()).sort()).toEqual(['board:b2']);
	});

	it('stores nothing, and answers nothing from the store, when the switch is off', async () => {
		on = false;
		await readThrough('boards', async () => [1]);
		on = true;
		expect(await store.get('boards')).toBeNull();
		await readThrough('boards', async () => [1]);
		on = false;
		await expect(
			readThrough('boards', async () => {
				throw noSignal();
			})
		).rejects.toBeInstanceOf(ApiError);
	});

	it('stores nothing for nobody: the store must know whose it is', async () => {
		await store.clear();
		await readThrough('boards', async () => [1]);
		expect(await store.keys()).toEqual([]);
	});
});

describe('the caps', () => {
	it('keeps the 10 most recently opened boards, with their lists, least recently used out first', async () => {
		for (let n = 1; n <= 10; n++) {
			await store.put(`board:b${n}`, { n });
			await store.put(`board:b${n}:cards`, []);
		}
		await store.get('board:b1'); // opened again: b2 is now the least recent
		await store.put('board:b11', { n: 11 });
		const keys = await store.keys();
		expect(keys).toContain('board:b1');
		expect(keys).not.toContain('board:b2');
		expect(keys).not.toContain('board:b2:cards');
		expect(keys.filter((key) => /^board:[^:]+$/.test(key))).toHaveLength(10);
		expect(keys).toContain('board:b3:cards');
	});

	it('keeps the 30 most recently opened cards', async () => {
		for (let n = 1; n <= 31; n++) await store.put(`card:c${n}`, { n });
		const keys = (await store.keys()).filter((key) => key.startsWith('card:'));
		expect(keys).toHaveLength(30);
		expect(keys).not.toContain('card:c1');
		expect(keys).toContain('card:c31');
	});

	it('does not count the list, the household or the session against either cap', async () => {
		for (let n = 1; n <= 31; n++) await store.put(`card:c${n}`, { n });
		await store.put('boards', []);
		await store.put('members', []);
		await store.put('session', {});
		expect(await store.keys()).toEqual(expect.arrayContaining(['boards', 'members', 'session']));
	});
});

describe('the queue', () => {
	it('keeps only the last state per item, in the order the items were first made', async () => {
		await queue.enqueue('c1', 'i1', true);
		await queue.enqueue('c1', 'i2', true);
		await queue.enqueue('c1', 'i1', false);
		const waiting = await queue.waiting();
		expect(waiting.map((tick) => [tick.itemId, tick.checked])).toEqual([
			['i2', true],
			['i1', false]
		]);
		expect(waiting[0].at).toMatch(/^\d{4}-\d\d-\d\dT/);
	});

	it('lays waiting ticks over a card', async () => {
		await queue.enqueue('c1', 'i1', true);
		const card = {
			id: 'c1',
			items_checked: 0,
			items: [
				{ id: 'i1', checked: false },
				{ id: 'i2', checked: false }
			]
		};
		const shown = await offline.withWaiting(card);
		expect(shown.items.map((item) => item.checked)).toEqual([true, false]);
		expect(shown.items_checked).toBe(1);
		expect(card.items[0].checked).toBe(false);
		on = false;
		expect(await offline.withWaiting(card)).toBe(card);
	});
});

describe('ticking', () => {
	const put = (cardId: string, itemId: string, checked: boolean) => ({ cardId, itemId, checked });

	function serve(handler: (call: ReturnType<typeof put>) => Promise<unknown>) {
		const calls: ReturnType<typeof put>[] = [];
		vi.stubGlobal(
			'fetch',
			vi.fn(async (path: string, init?: RequestInit) => {
				const found = /cards\/(\w+)\/items\/(\w+)\/checked/.exec(path);
				if (!found) throw new Error(`unexpected ${path}`);
				const call = put(found[1], found[2], JSON.parse(init?.body as string).checked);
				calls.push(call);
				const out = await handler(call);
				return out as Response;
			})
		);
		return calls;
	}

	const ok = () => new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } });
	const problem = (status: number) =>
		new Response('{"title":"No."}', { status, headers: { 'Content-Type': 'application/json' } });
	afterEach(() => vi.unstubAllGlobals());

	it('sends at once when there is a signal, and queues nothing', async () => {
		const calls = serve(async () => ok());
		expect(await sync.tick('c1', 'i1', true)).toBe('sent');
		expect(calls).toEqual([put('c1', 'i1', true)]);
		expect(await queue.waiting()).toEqual([]);
	});

	it('queues the tick when there is no signal', async () => {
		serve(async () => {
			throw new TypeError('Failed to fetch');
		});
		expect(await sync.tick('c1', 'i1', true)).toBe('queued');
		expect((await queue.waiting()).map((tick) => tick.itemId)).toEqual(['i1']);
		expect(sync.currentStatus()).toMatchObject({ waiting: 1, signal: 'none' });
	});

	it('throws when there is no signal and the switch is off', async () => {
		on = false;
		serve(async () => {
			throw new TypeError('Failed to fetch');
		});
		await expect(sync.tick('c1', 'i1', true)).rejects.toMatchObject({ status: 0 });
		expect(await queue.waiting()).toEqual([]);
	});

	it('throws any other refusal as it is, and queues nothing', async () => {
		serve(async () => problem(403));
		await expect(sync.tick('c1', 'i1', true)).rejects.toMatchObject({ status: 403 });
		expect(await queue.waiting()).toEqual([]);
	});

	it('a tick that reaches the server in person ends an older waiting one for the item', async () => {
		await queue.enqueue('c1', 'i1', true);
		await sync.refreshCount();
		serve(async () => ok());
		await sync.tick('c1', 'i1', false);
		expect(await queue.waiting()).toEqual([]);
	});

	it('sends in the order made, one at a time, and tells the open page afterwards', async () => {
		serve(async () => {
			throw new TypeError('Failed to fetch');
		});
		await sync.tick('c1', 'i2', true);
		await sync.tick('c1', 'i1', true);
		await sync.tick('c2', 'j1', false);
		let inFlight = 0;
		let most = 0;
		const calls = serve(async () => {
			inFlight += 1;
			most = Math.max(most, inFlight);
			await new Promise((resolve) => setTimeout(resolve, 1));
			inFlight -= 1;
			return ok();
		});
		const drained = vi.fn();
		const stop = sync.onDrained(drained);
		const result = await sync.drain();
		stop();
		expect(calls).toEqual([put('c1', 'i2', true), put('c1', 'i1', true), put('c2', 'j1', false)]);
		expect(most).toBe(1);
		expect(result).toEqual({ sent: 3, dropped: 0, stopped: null });
		expect(await queue.waiting()).toEqual([]);
		expect(drained).toHaveBeenCalledOnce();
		expect(sync.currentStatus()).toMatchObject({ waiting: 0, unsent: 0, signal: 'ok' });
	});

	it('two drains at once send each tick once', async () => {
		await queue.enqueue('c1', 'i1', true);
		const calls = serve(async () => ok());
		await Promise.all([sync.drain(), sync.drain()]);
		expect(calls).toHaveLength(1);
	});

	it('a send that did not get an answer is sent again with the same state, which is harmless', async () => {
		await queue.enqueue('c1', 'i1', true);
		const server = new Map<string, boolean>();
		let first = true;
		serve(async (call) => {
			server.set(`${call.cardId}/${call.itemId}`, call.checked); // the server took it...
			if (first) {
				first = false;
				throw new TypeError('Failed to fetch'); // ...but the answer never came
			}
			return ok();
		});
		expect((await sync.drain()).stopped).toBe('no-signal');
		expect(await queue.waiting()).toHaveLength(1);
		expect((await sync.drain()).sent).toBe(1);
		expect([...server.entries()]).toEqual([['c1/i1', true]]);
		expect(await queue.waiting()).toEqual([]);
	});

	it('drops a tick for something deleted (404) without a word, and goes on', async () => {
		await queue.enqueue('c1', 'gone', true);
		await queue.enqueue('c1', 'i2', true);
		const calls = serve(async (call) => (call.itemId === 'gone' ? problem(404) : ok()));
		const result = await sync.drain();
		expect(calls.map((call) => call.itemId)).toEqual(['gone', 'i2']);
		expect(result).toEqual({ sent: 1, dropped: 1, stopped: null });
		expect(sync.currentStatus().unsent).toBe(0);
	});

	it.each([403, 409, 422])('drops a tick the server refuses with %i and counts it as not sent', async (status) => {
		await queue.enqueue('c1', 'i1', true);
		await queue.enqueue('c1', 'i2', true);
		serve(async (call) => (call.itemId === 'i1' ? problem(status) : ok()));
		await sync.drain();
		expect(await queue.waiting()).toEqual([]);
		expect(sync.currentStatus().unsent).toBe(1);
		sync.dismissUnsent();
		expect(sync.currentStatus().unsent).toBe(0);
	});

	it('stops on a 401 and keeps the queue, and says the person is signed out', async () => {
		await queue.enqueue('c1', 'i1', true);
		await queue.enqueue('c1', 'i2', true);
		const calls = serve(async () => problem(401));
		const lost = vi.fn();
		const stop = sync.onSignedOut(lost);
		const result = await sync.drain();
		stop();
		expect(result.stopped).toBe('signed-out');
		expect(calls).toHaveLength(1);
		expect(await queue.waiting()).toHaveLength(2);
		expect(lost).toHaveBeenCalledOnce();
	});

	it('stops on a network failure and keeps the whole queue for later', async () => {
		await queue.enqueue('c1', 'i1', true);
		await queue.enqueue('c1', 'i2', true);
		const calls = serve(async () => {
			throw new TypeError('Failed to fetch');
		});
		const result = await sync.drain();
		expect(result.stopped).toBe('no-signal');
		expect(calls).toHaveLength(1);
		expect(await queue.waiting()).toHaveLength(2);
		expect(sync.currentStatus().signal).toBe('none');
	});

	it('stops on a server fault and keeps the queue', async () => {
		await queue.enqueue('c1', 'i1', true);
		serve(async () => problem(503));
		expect((await sync.drain()).stopped).toBe('later');
		expect(await queue.waiting()).toHaveLength(1);
	});

	it('a tick made again while one is on its way is not lost', async () => {
		await queue.enqueue('c1', 'i1', true);
		let again = true;
		const calls = serve(async () => {
			if (again) await queue.enqueue('c1', 'i1', false);
			again = false;
			return ok();
		});
		await sync.drain();
		// the first send went; the newer choice then went too, last state wins
		expect(calls.map((call) => call.checked)).toEqual([true, false]);
		expect(await queue.waiting()).toEqual([]);
	});

	it('tries again every 30 seconds while anything waits and the page is visible', async () => {
		await queue.enqueue('c1', 'i1', true);
		await sync.refreshCount();
		vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] });
		const calls = serve(async () => problem(503));
		sync.startSync();
		await vi.waitFor(() => expect(calls).toHaveLength(1)); // the start
		vi.advanceTimersByTime(sync.RETRY_MS);
		await vi.waitFor(() => expect(calls).toHaveLength(2));
	});

	it('sends when the browser says it is online again', async () => {
		await queue.enqueue('c1', 'i1', true);
		sync.startSync();
		const calls = serve(async () => ok());
		window.dispatchEvent(new Event('online'));
		await vi.waitFor(() => expect(calls.some((call) => call.itemId === 'i1')).toBe(true));
	});
});

describe('whose it is', () => {
	it('keeps the store for the same member', async () => {
		await offline.remember(
			{ member: { id: 'm1' }, household: { id: 'h', name: 'H' } } as never,
			{ offline: true }
		);
		await queue.enqueue('c1', 'i1', true);
		await store.adopt('m1');
		expect(await offline.savedSession()).not.toBeNull();
		expect(await queue.waiting()).toHaveLength(1);
	});

	it('deletes the whole store and queue when a different member signs in', async () => {
		await offline.remember({ member: { id: 'm1' } } as never, { offline: true });
		await readThrough('boards', async () => [1]);
		await queue.enqueue('c1', 'i1', true);
		await store.adopt('m2');
		expect(await store.keys()).toEqual([]);
		expect(await queue.waiting()).toEqual([]);
		expect(await store.owner()).toBe('m2');
	});

	it('signing out on purpose deletes everything', async () => {
		await readThrough('boards', async () => [1]);
		await queue.enqueue('c1', 'i1', true);
		await offline.clearAll();
		expect(await store.keys()).toEqual([]);
		expect(await queue.waiting()).toEqual([]);
		expect(await store.owner()).toBeNull();
		expect(sync.currentStatus().waiting).toBe(0);
	});

	it('a login that ended deletes the copies but keeps the waiting ticks for the same member', async () => {
		await readThrough('boards', async () => [1]);
		await queue.enqueue('c1', 'i1', true);
		await offline.forgetCopies();
		expect(await store.keys()).toEqual([]);
		expect(await queue.waiting()).toHaveLength(1);
		await store.adopt('m2');
		expect(await queue.waiting()).toEqual([]);
	});

	it('removes the whole database when the switch is off', async () => {
		await readThrough('boards', async () => [1]);
		await offline.removeDatabase();
		const names = await indexedDB.databases();
		expect(names.map((one) => one.name)).not.toContain(store.DATABASE);
	});
});
