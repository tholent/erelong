import { api, ApiError } from '#lib/api.ts';
import { config } from './store.ts';
import { count, enqueue, forget, onQueueChange, settle, waiting, type Tick } from './queue.ts';
import { isNoSignal } from './readThrough.ts';

/** What the screens show about the queue: how many wait, how many could not be sent, and whether there is a signal. */
export interface SyncStatus {
	waiting: number;
	/** Ticks the server refused since the person last said "OK". */
	unsent: number;
	signal: 'ok' | 'none';
}

const status: SyncStatus = { waiting: 0, unsent: 0, signal: 'ok' };
const statusListeners = new Set<(now: SyncStatus) => void>();
const drainedListeners = new Set<() => void>();
const lostListeners = new Set<() => void>();

const publish = () => statusListeners.forEach((listener) => listener({ ...status }));

export const currentStatus = (): SyncStatus => ({ ...status });

/** Called whenever the status changes. Returns a function that stops listening. */
export function onStatus(listener: (now: SyncStatus) => void): () => void {
	statusListeners.add(listener);
	return () => statusListeners.delete(listener);
}

/** Called after a send run that reached the server, so the open page can ask again. */
export function onDrained(listener: () => void): () => void {
	drainedListeners.add(listener);
	return () => drainedListeners.delete(listener);
}

/** Called when the server says the person is signed out (the ticks are kept). */
export function onSignedOut(listener: () => void): () => void {
	lostListeners.add(listener);
	return () => lostListeners.delete(listener);
}

export function setSignal(signal: SyncStatus['signal']): void {
	if (status.signal === signal) return;
	status.signal = signal;
	publish();
}

export function dismissUnsent(): void {
	status.unsent = 0;
	publish();
}

/** Counts again what is waiting. */
export async function refreshCount(): Promise<void> {
	const now = await count();
	if (now === status.waiting) return;
	status.waiting = now;
	publish();
}

onQueueChange(() => void refreshCount());

/** Forgets the counts (the queue was deleted). */
export function resetStatus(): void {
	status.waiting = 0;
	status.unsent = 0;
	publish();
}

export type Sender = (tick: Tick) => Promise<unknown>;
const sendTick: Sender = (tick) => api.checkItem(tick.cardId, tick.itemId, tick.checked);

export interface Drained {
	sent: number;
	dropped: number;
	/** Why it stopped before the queue was empty, if it did. */
	stopped: 'no-signal' | 'signed-out' | 'later' | null;
}

let running: Promise<Drained> | null = null;

/**
 * Sends what waits, one at a time, in the order made. A tick the server takes is removed; one
 * for something deleted (404) is removed quietly; one it refuses (other 4xx) is removed and
 * counted as not sent. With no signal, or signed out, or a server fault, it stops and keeps the rest.
 */
export function drain(send: Sender = sendTick): Promise<Drained> {
	running ??= (async () => {
		const result: Drained = { sent: 0, dropped: 0, stopped: null };
		try {
			for (;;) {
				const next = (await waiting())[0];
				if (!next) break;
				try {
					await send(next);
					result.sent += 1;
					setSignal('ok');
					await settle(next);
				} catch (error) {
					if (isNoSignal(error)) {
						setSignal('none');
						result.stopped = 'no-signal';
						break;
					}
					if (!(error instanceof ApiError)) {
						result.stopped = 'later';
						break;
					}
					setSignal('ok');
					if (error.status === 401) {
						result.stopped = 'signed-out';
						lostListeners.forEach((listener) => listener());
						break;
					}
					if (error.status === 408 || error.status === 429 || error.status >= 500) {
						result.stopped = 'later';
						break;
					}
					result.dropped += 1;
					await settle(next);
					if (error.status !== 404) {
						status.unsent += 1;
						publish();
					}
				}
			}
		} finally {
			running = null;
		}
		if (result.sent + result.dropped > 0) drainedListeners.forEach((listener) => listener());
		return result;
	})();
	return running;
}

/**
 * The tick for one item. It goes to the server; if there is no signal (and the switch is on) it
 * is kept on the phone and this says `queued`. Any other refusal is thrown as it is.
 */
export async function tick(cardId: string, itemId: string, checked: boolean): Promise<'sent' | 'queued'> {
	try {
		await api.checkItem(cardId, itemId, checked);
	} catch (error) {
		if (isNoSignal(error) && config.enabled()) {
			setSignal('none');
			await enqueue(cardId, itemId, checked);
			return 'queued';
		}
		throw error;
	}
	// It got there in person, so an older waiting tick for this item must not follow it.
	if (config.enabled() && status.waiting > 0) await forget(cardId, itemId);
	setSignal('ok');
	return 'sent';
}

/** How often a visible page tries again while anything waits. */
export const RETRY_MS = 30_000;

let stopper: (() => void) | null = null;

/**
 * Starts sending: now, when the browser says it is online again, and every 30 seconds while
 * anything waits and the page is visible. (The live channel opening again calls `drain` too;
 * the app does that.) Safe to call twice.
 */
export function startSync(): void {
	if (stopper) return;
	const back = () => {
		void (async () => {
			try {
				await api.features();
			} catch (error) {
				if (isNoSignal(error)) return setSignal('none');
			}
			setSignal('ok');
			await drain();
		})();
	};
	const gone = () => setSignal('none');
	const timer = setInterval(() => {
		if (status.waiting > 0 && document.visibilityState === 'visible') void drain();
	}, RETRY_MS);
	window.addEventListener('online', back);
	window.addEventListener('offline', gone);
	stopper = () => {
		clearInterval(timer);
		window.removeEventListener('online', back);
		window.removeEventListener('offline', gone);
	};
	void refreshCount().then(() => (status.waiting > 0 ? drain() : undefined));
}

export function stopSync(): void {
	stopper?.();
	stopper = null;
}
