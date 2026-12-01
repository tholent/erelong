/**
 * Working with no signal (ADR-019), behind the `offline` switch. The app asks this folder for
 * what it reads (`read`) and what it ticks (`tick`); with the switch off nothing is stored or
 * queued and every call behaves as if this folder were not there.
 */
import type { Features } from '#lib/features.ts';
import type { Me } from '#lib/api.ts';
import * as queue from './queue.ts';
import * as store from './store.ts';
import { isNoSignal, read, readThrough, watchSignal } from './readThrough.ts';
import {
	currentStatus,
	dismissUnsent,
	drain,
	onDrained,
	onSignedOut,
	onStatus,
	resetStatus,
	setSignal,
	startSync,
	stopSync,
	tick
} from './sync.ts';

export type { Read } from './readThrough.ts';
export type { Tick } from './queue.ts';
export type { SyncStatus } from './sync.ts';
export { currentStatus, isNoSignal, dismissUnsent, drain, onDrained, onSignedOut, onStatus, read, readThrough, setSignal, startSync, stopSync, tick };

/** The app says whether the switch is on; until it does, it is off. */
export function configure(enabled: () => boolean): void {
	store.config.enabled = enabled;
	watchSignal((reached) => {
		if (enabled()) setSignal(reached ? 'ok' : 'none');
	});
}

/** What the app keeps to start with no signal. */
interface Session {
	me: Me;
	features: Features;
}

/** Says whose phone data this is (deleting another member's first) and keeps what the app needs to start. */
export async function remember(me: Me, features: Features): Promise<void> {
	await store.adopt(me.member.id);
	await store.put('session', { me, features });
}

/** The copy of `me` and the switches kept for the last signed-in member, if any. */
export async function savedSession(): Promise<(Session & { savedAt: number }) | null> {
	const saved = await store.get<Session>('session');
	return saved ? { ...saved.value, savedAt: saved.savedAt } : null;
}

/** Shows a card with the ticks still waiting laid over it. With the switch off, the card as it is. */
export async function withWaiting<T extends { id: string; items: { id: string; checked: boolean }[]; items_checked: number }>(
	card: T
): Promise<T> {
	if (!store.config.enabled()) return card;
	return queue.overlay(card, await queue.forCard(card.id));
}

export const adopt = store.adopt;

/** Deletes everything kept on the phone: the copies, the waiting ticks, and whose they were. */
export async function clearAll(): Promise<void> {
	await store.clear();
	resetStatus();
}

/** The person's login ended: the copies go, but ticks still waiting stay for the same member. */
export async function forgetCopies(): Promise<void> {
	await store.clear(true);
}

/** The switch is off: delete the whole database. */
export async function removeDatabase(): Promise<void> {
	await store.destroy();
	resetStatus();
}

export const waitingCount = queue.count;
