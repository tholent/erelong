import { stamp, stores, transact, wrap } from './store.ts';

/**
 * A tick made with no signal, waiting to be sent. It carries the state it sets (ticked or not),
 * never "flip it", so sending it twice does no harm. One per item: a newer tick replaces an older.
 */
export interface Tick {
	cardId: string;
	itemId: string;
	checked: boolean;
	/** When the person made it (ISO). */
	at: string;
	/** The order made; the queue is sent in this order. */
	seq: number;
}

const keyOf = (cardId: string, itemId: string) => `${cardId}/${itemId}`;

type Row = Tick & { k: string };

const listeners = new Set<() => void>();

/** Called after the queue changes. Returns a function that stops listening. */
export function onQueueChange(listener: () => void): () => void {
	listeners.add(listener);
	return () => listeners.delete(listener);
}

const changed = () => listeners.forEach((listener) => listener());

/** Puts a tick in the queue, replacing any waiting tick for the same item. */
export async function enqueue(cardId: string, itemId: string, checked: boolean): Promise<void> {
	const row: Row = { k: keyOf(cardId, itemId), cardId, itemId, checked, at: new Date().toISOString(), seq: stamp() };
	await transact([stores.queue], 'readwrite', async (tx) => void (await wrap(tx.objectStore(stores.queue).put(row))), undefined);
	changed();
}

/** Everything waiting, in the order made. */
export async function waiting(): Promise<Tick[]> {
	const rows = await transact([stores.queue], 'readonly', (tx) => wrap(tx.objectStore(stores.queue).getAll()) as Promise<Row[]>, []);
	return rows.sort((a, b) => a.seq - b.seq).map(({ k: _k, ...tick }) => tick);
}

/** The waiting ticks for one card. */
export async function forCard(cardId: string): Promise<Tick[]> {
	return (await waiting()).filter((tick) => tick.cardId === cardId);
}

/** The waiting ticks, grouped by the card they are for (in the order made). */
export async function waitingByCard(): Promise<Map<string, Tick[]>> {
	const found = new Map<string, Tick[]>();
	for (const tick of await waiting()) found.set(tick.cardId, [...(found.get(tick.cardId) ?? []), tick]);
	return found;
}

/** Takes a tick out once it is dealt with, unless the person has ticked that item again meanwhile. */
export async function settle(tick: Tick): Promise<void> {
	await transact([stores.queue], 'readwrite', async (tx) => {
		const table = tx.objectStore(stores.queue);
		const now = (await wrap(table.get(keyOf(tick.cardId, tick.itemId)))) as Row | undefined;
		if (now && now.seq === tick.seq) table.delete(now.k);
	}, undefined);
	changed();
}

/** Forgets any waiting tick for one item (a tick that has just reached the server in person). */
export async function forget(cardId: string, itemId: string): Promise<void> {
	await transact([stores.queue], 'readwrite', async (tx) => void tx.objectStore(stores.queue).delete(keyOf(cardId, itemId)), undefined);
	changed();
}

export async function count(): Promise<number> {
	return transact([stores.queue], 'readonly', (tx) => wrap(tx.objectStore(stores.queue).count()), 0);
}

/** Shows the card as the person left it: waiting ticks laid over the items. Returns a copy. */
export function overlay<T extends { items: { id: string; checked: boolean }[]; items_checked: number }>(
	card: T,
	ticks: Tick[]
): T {
	if (ticks.length === 0) return card;
	const items = card.items.map((item) => {
		const tick = ticks.find((one) => one.itemId === item.id);
		return tick && tick.checked !== item.checked ? { ...item, checked: tick.checked } : item;
	});
	return { ...card, items, items_checked: items.filter((item) => item.checked).length };
}
