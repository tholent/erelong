import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LiveChannel } from './live';
import { BOARD_EVENTS, liveRefetch } from './liveRefetch';

/** A stand-in for the browser's EventSource that the test can drive by hand. */
class FakeSource extends EventTarget {
	readyState = 1;
	constructor(readonly url: string) {
		super();
	}
	close() {
		this.readyState = 2;
	}
	emit(type: string, data = '{}') {
		this.dispatchEvent(Object.assign(new Event(type), { data, lastEventId: '' }));
	}
}

function started() {
	let source!: FakeSource;
	const live = new LiveChannel(undefined, (url) => (source = new FakeSource(url)) as unknown as EventSource);
	return { live, start: () => live.start(), emit: (type: string) => source.emit(type) };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe('loading again when something changes', () => {
	it('loads once, after a short wait, for a burst of events it asked for', () => {
		const { live, start, emit } = started();
		const load = vi.fn();
		liveRefetch(live, ['card.', 'item.'], load);
		start();
		emit('card.moved');
		emit('card.updated');
		emit('item.created');
		expect(load).not.toHaveBeenCalled();
		vi.advanceTimersByTime(149);
		expect(load).not.toHaveBeenCalled();
		vi.advanceTimersByTime(1);
		expect(load).toHaveBeenCalledTimes(1);
	});

	it('ignores events it did not ask for', () => {
		const { live, start, emit } = started();
		const load = vi.fn();
		liveRefetch(live, ['column.'], load);
		start();
		emit('card.moved');
		emit('board.updated');
		vi.advanceTimersByTime(1000);
		expect(load).not.toHaveBeenCalled();
		emit('column.deleted');
		vi.advanceTimersByTime(150);
		expect(load).toHaveBeenCalledTimes(1);
	});

	it('hears the checklist ticks too', () => {
		const { live, start, emit } = started();
		const load = vi.fn();
		liveRefetch(live, ['checklist.'], load);
		start();
		emit('checklist.item_checked');
		vi.advanceTimersByTime(150);
		expect(load).toHaveBeenCalledTimes(1);
	});

	it('stops when told to, even with a load already waiting', () => {
		const { live, start, emit } = started();
		const load = vi.fn();
		const stop = liveRefetch(live, ['board.'], load);
		start();
		emit('board.created');
		stop();
		emit('board.created');
		vi.advanceTimersByTime(1000);
		expect(load).not.toHaveBeenCalled();
	});
});

describe('the list of events', () => {
	it('is exactly the board, column, card, item and checklist events the server publishes', () => {
		const root = resolve(process.cwd(), '../backend/src/erelong');
		const source = ['api/boards.py', 'api/cards.py', 'api/checklists.py']
			.map((file) => readFileSync(resolve(root, file), 'utf8'))
			.join('\n');
		const sent = new Set(source.match(/"(?:board|column|card|item|checklist)\.[a-z_]+"/g)?.map((x) => x.slice(1, -1)));
		// `board.id` and `card.id` are code, not events; every real one has a verb after the dot.
		for (const name of ['board.id', 'card.id']) sent.delete(name);
		expect([...sent].sort()).toEqual([...BOARD_EVENTS].sort());
	});
});
