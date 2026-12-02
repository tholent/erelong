import 'fake-indexeddb/auto';
import { beforeEach, describe, expect, it } from 'vitest';
import { ApiError } from '#lib/api.ts';
import * as offline from './index.ts';
import * as queue from './queue.ts';
import { readThrough } from './readThrough.ts';
import * as store from './store.ts';

const refused = (status: number) => new ApiError(status, 'refused', 'No.');
const noSignal = () => new ApiError(0, 'offline', 'Cannot reach the server. Check your connection.');
const today = { cards: [{ id: 'k1', items_total: 3, items_checked: 1 }], total: 1, shown: 1, more: false };

let on = true;

beforeEach(async () => {
	on = true;
	offline.configure(() => on);
	await store.destroy();
	await store.adopt('m1');
});

describe("Today's saved copy", () => {
	it('is one entry, with its saved time, that counts against neither cap', async () => {
		await readThrough('today', async () => today);
		const saved = await store.get<typeof today>('today');
		expect(saved?.value).toEqual(today);
		expect(saved?.savedAt).toBeGreaterThan(0);
		for (let n = 0; n < store.LIMITS.cards + 3; n++) await store.put(`card:c${n}`, { id: `c${n}` });
		for (let n = 0; n < store.LIMITS.boards + 3; n++) await store.put(`board:b${n}`, { id: `b${n}` });
		expect(await store.keys()).toContain('today');
	});

	it('is answered only when there is no signal', async () => {
		await readThrough('today', async () => today);
		const read = await readThrough('today', async () => Promise.reject(noSignal()));
		expect(read).toMatchObject({ stale: true, value: today });
		for (const status of [401, 403, 404, 500]) {
			await expect(readThrough('today', async () => Promise.reject(refused(status)))).rejects.toMatchObject({ status });
		}
	});

	it('is kept when the server answers 401 or 500 (the person may sign in again), and forgotten on a 404', async () => {
		await readThrough('today', async () => today);
		await expect(readThrough('today', async () => Promise.reject(refused(401)))).rejects.toBeDefined();
		await expect(readThrough('today', async () => Promise.reject(refused(500)))).rejects.toBeDefined();
		expect(await store.keys()).toContain('today');
		await expect(readThrough('today', async () => Promise.reject(refused(404)))).rejects.toBeDefined();
		expect(await store.keys()).not.toContain('today');
	});

	it('goes when a different member signs in', async () => {
		await readThrough('today', async () => today);
		await store.adopt('m2');
		expect(await store.get('today')).toBeNull();
		await expect(readThrough('today', async () => Promise.reject(noSignal()))).rejects.toMatchObject({ status: 0 });
	});

	it('stays for the same member signing in again', async () => {
		await readThrough('today', async () => today);
		await store.adopt('m1');
		expect(await store.get('today')).not.toBeNull();
	});

	it('goes with the other copies when the login ends or the person clears the phone', async () => {
		await readThrough('today', async () => today);
		await queue.enqueue('k1', 'i1', true);
		await offline.forgetCopies();
		expect(await store.keys()).toEqual([]);
		expect(await queue.waiting()).toHaveLength(1);
		await readThrough('today', async () => today);
		await offline.clearAll();
		expect(await store.keys()).toEqual([]);
	});

	it('is not kept, and not answered, with the switch off', async () => {
		on = false;
		await readThrough('today', async () => today);
		expect(await store.keys()).toEqual([]);
		await expect(readThrough('today', async () => Promise.reject(noSignal()))).rejects.toMatchObject({ status: 0 });
	});
});

describe('peeking at a copy', () => {
	it('does not count as use', async () => {
		await store.put('card:old', { id: 'old' });
		for (let n = 0; n < store.LIMITS.cards - 1; n++) await store.put(`card:c${n}`, { id: `c${n}` });
		expect(await store.peek('card:old')).not.toBeNull();
		await store.put('card:newest', { id: 'newest' });
		// "old" was least recently used, and looking at it did not save it
		expect(await store.keys()).not.toContain('card:old');
		expect(await store.peek('card:old')).toBeNull();
	});
});

describe('waiting ticks on Today rows', () => {
	const card = { id: 'k1', items: [{ id: 'i1', checked: true }, { id: 'i2', checked: false }, { id: 'i3', checked: false }] };

	it('groups the waiting ticks by card, one per item, in the order made', async () => {
		await queue.enqueue('k1', 'i2', true);
		await queue.enqueue('k2', 'i9', true);
		await queue.enqueue('k1', 'i2', false);
		await queue.enqueue('k1', 'i3', true);
		const groups = await queue.waitingByCard();
		expect([...groups.keys()]).toEqual(['k2', 'k1']);
		expect(groups.get('k1')?.map((tick) => [tick.itemId, tick.checked])).toEqual([['i2', false], ['i3', true]]);
	});

	it('moves "n of m" by how each tick differs from the saved card', async () => {
		await store.put('card:k1', card);
		await queue.enqueue('k1', 'i2', true); // new tick: +1
		await queue.enqueue('k1', 'i1', true); // already ticked: no change
		const shown = await offline.withWaitingToday(today);
		expect(shown.cards[0]).toMatchObject({ items_total: 3, items_checked: 2 });
		await queue.enqueue('k1', 'i1', false); // an unticking: -1
		expect((await offline.withWaitingToday(today)).cards[0].items_checked).toBe(1);
	});

	it('never goes below nothing or above the total', async () => {
		await store.put('card:k1', card);
		await queue.enqueue('k1', 'i2', true);
		await queue.enqueue('k1', 'i3', true);
		const full = { ...today, cards: [{ id: 'k1', items_total: 3, items_checked: 3 }] };
		expect((await offline.withWaitingToday(full)).cards[0].items_checked).toBe(3);
		await queue.forget('k1', 'i2');
		await queue.forget('k1', 'i3');
		await queue.enqueue('k1', 'i1', false);
		const empty = { ...today, cards: [{ id: 'k1', items_total: 3, items_checked: 0 }] };
		// the server's own count is below what the saved card says, so one unticking would go to -1
		expect((await offline.withWaitingToday(empty)).cards[0].items_checked).toBe(0);
	});

	it('leaves a row alone when nothing waits for it, or its card is not kept, or the switch is off', async () => {
		await queue.enqueue('k1', 'i2', true);
		expect(await offline.withWaitingToday(today)).toEqual(today); // no copy of the card
		await store.put('card:k1', card);
		await queue.enqueue('k5', 'i2', true);
		expect((await offline.withWaitingToday({ ...today, cards: [{ id: 'k9', items_total: 2, items_checked: 1 }] })).cards[0].items_checked).toBe(1);
		on = false;
		expect(await offline.withWaitingToday(today)).toBe(today);
	});
});
