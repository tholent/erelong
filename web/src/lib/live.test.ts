import { describe, expect, it } from 'vitest';
import { LiveChannel, STREAM_PATH, type LiveState } from './live';

/** A stand-in for the browser's EventSource that the test can drive by hand. */
class FakeSource extends EventTarget {
	static CLOSED = 2;
	readyState = 1;
	closed = false;
	constructor(readonly url: string) {
		super();
	}
	close() {
		this.closed = true;
		this.readyState = 2;
	}
	emit(type: string, data?: string, id = '') {
		this.dispatchEvent(Object.assign(new Event(type), { data, lastEventId: id }));
	}
}

function channel() {
	const sources: FakeSource[] = [];
	const states: LiveState[] = [];
	const live = new LiveChannel(
		(state) => states.push(state),
		(url) => {
			const source = new FakeSource(url);
			sources.push(source);
			return source as unknown as EventSource;
		}
	);
	return { live, sources, states };
}

describe('the live channel', () => {
	it('opens the server’s stream and reports when it is open', () => {
		const { live, sources, states } = channel();
		live.start();
		expect(sources[0].url).toBe(STREAM_PATH);
		sources[0].emit('ready', '{}');
		expect(live.state).toBe('open');
		expect(states).toEqual(['open']); // it starts out connecting, so only the change is reported
	});

	it('hands each named event to whoever asked for it, and no one else', () => {
		const { live, sources } = channel();
		const heard: unknown[] = [];
		const other: unknown[] = [];
		live.on('card.moved', (event) => heard.push(event));
		live.on('card.added', (event) => other.push(event));
		live.start();
		sources[0].emit('card.moved', '{"card":"c1"}', 'e1');
		expect(heard).toEqual([{ type: 'card.moved', id: 'e1', data: { card: 'c1' } }]);
		expect(other).toEqual([]);
	});

	it('hears events asked for after it started', () => {
		const { live, sources } = channel();
		live.start();
		const heard: unknown[] = [];
		live.on('card.moved', (event) => heard.push(event));
		sources[0].emit('card.moved', '{}', 'e2');
		expect(heard).toHaveLength(1);
	});

	it('stops hearing once the listener is removed', () => {
		const { live, sources } = channel();
		const heard: unknown[] = [];
		const off = live.on('card.moved', (event) => heard.push(event));
		live.start();
		off();
		sources[0].emit('card.moved', '{}');
		expect(heard).toEqual([]);
	});

	it('ignores a message that is not JSON', () => {
		const { live, sources } = channel();
		const heard: unknown[] = [];
		live.on('card.moved', (event) => heard.push(event));
		live.start();
		sources[0].emit('card.moved', 'not json');
		expect(heard).toEqual([]);
	});

	it('says it is connecting again after a dropped connection, and closed when refused', () => {
		const { live, sources, states } = channel();
		live.start();
		sources[0].emit('ready', '{}');
		sources[0].readyState = 0; // the browser is retrying by itself
		sources[0].emit('error');
		sources[0].readyState = 2; // the server refused: the browser gives up
		sources[0].emit('error');
		expect(states).toEqual(['open', 'connecting', 'closed']);
	});

	it('closes the stream when stopped', () => {
		const { live, sources } = channel();
		live.start();
		live.stop();
		expect(sources[0].closed).toBe(true);
		expect(live.state).toBe('closed');
	});
});
