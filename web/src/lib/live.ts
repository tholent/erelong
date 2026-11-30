/**
 * The live-update channel (M0 lays it down; M1's features ride on it).
 *
 * One EventSource on the server's stream. Named events go to whoever asked for that name with
 * `on()`. The browser reconnects by itself after a dropped connection; if the server refuses the
 * stream (the login ended), it closes for good and `onClosed` lets the app look at its session.
 */
export type LiveState = 'connecting' | 'open' | 'closed';

export interface LiveEvent {
	type: string;
	id: string;
	data: unknown;
}

type Listener = (event: LiveEvent) => void;
type SourceFactory = (url: string) => EventSource;

export const STREAM_PATH = '/api/v1/events/stream';

// EventSource.CLOSED: the browser has given up on the stream and will not retry.
const CLOSED = 2;

export class LiveChannel {
	state: LiveState = 'connecting';
	private source: EventSource | null = null;
	private listeners = new Map<string, Set<Listener>>();

	constructor(
		private onState: (state: LiveState) => void = () => {},
		private factory: SourceFactory = (url) => new EventSource(url, { withCredentials: true })
	) {}

	start(): void {
		if (this.source) return;
		const source = this.factory(STREAM_PATH);
		this.source = source;
		this.set('connecting');
		source.addEventListener('open', () => this.set('open'));
		source.addEventListener('error', () => {
			this.set(source.readyState === CLOSED ? 'closed' : 'connecting');
		});
		source.addEventListener('ready', () => this.set('open'));
		for (const type of this.listeners.keys()) this.attach(type);
	}

	stop(): void {
		this.source?.close();
		this.source = null;
		this.set('closed');
	}

	/** Listen for one named event. Returns a function that stops listening. */
	on(type: string, listener: Listener): () => void {
		let set = this.listeners.get(type);
		if (!set) {
			set = new Set();
			this.listeners.set(type, set);
			this.attach(type);
		}
		set.add(listener);
		return () => set.delete(listener);
	}

	private attach(type: string): void {
		this.source?.addEventListener(type, (raw) => {
			const message = raw as MessageEvent<string>;
			let data: unknown = null;
			try {
				data = JSON.parse(message.data);
			} catch {
				return; // the server only ever sends JSON; ignore anything else
			}
			for (const listener of this.listeners.get(type) ?? []) {
				listener({ type, id: message.lastEventId, data });
			}
		});
	}

	private set(state: LiveState): void {
		if (state === this.state) return;
		this.state = state;
		this.onState(state);
	}
}
