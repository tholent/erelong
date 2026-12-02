/**
 * The small store the app keeps on the phone (ADR-019): an IndexedDB database written by app
 * code, only while the `offline` switch is on, and only with what the person has opened.
 *
 * It holds a copy of `me` and the switches (so the app can start with no signal), the board
 * list, and for each board and card the person has opened: the board, its open and finished
 * cards, the household, and the card, and Today's last list (one entry, no cap of its own).
 * Never a password, a code or a token. It is capped:
 * the 10 most recently opened boards and the 30 most recently opened cards stay; the least
 * recently used go first. Every entry says when it was saved. One member owns it: when a
 * different member signs in, everything is deleted first.
 */
export const DATABASE = 'erelong-offline';

/** How many boards (each with its lists) and how many cards are kept. */
export const LIMITS = { boards: 10, cards: 30 } as const;

/** How long a copy is trusted to start the app with no signal: the length of a login (30 days) (ADR-019, Amendment, stage 4 review). */
export const SAVED_COPY_DAYS = 30;

/** Whether the `offline` switch is on. The app sets this once it knows the switches. */
export const config = { enabled: (): boolean => false };

export interface Saved<T> {
	value: T;
	/** When it was saved, in milliseconds. */
	savedAt: number;
}

interface Entry extends Saved<unknown> {
	key: string;
	/** Which cap it counts against: `board:<id>` and `card:<id>` entries only. */
	group: 'board' | 'card' | '';
	/** When it was last opened or saved; the least recent goes first when over a cap. */
	touched: number;
}

const ENTRIES = 'entries';
const QUEUE = 'queue';
const META = 'meta';

let opened: Promise<IDBDatabase> | null = null;
let gate: Promise<void> = Promise.resolve();
let last = 0;

/** A time that never repeats within this page, so the order of use is exact. */
export function stamp(): number {
	last = Math.max(Date.now(), last + 1);
	return last;
}

export function available(): boolean {
	return typeof indexedDB !== 'undefined';
}

function open(): Promise<IDBDatabase> {
	opened ??= new Promise((resolve, reject) => {
		const request = indexedDB.open(DATABASE, 1);
		request.onupgradeneeded = () => {
			const db = request.result;
			db.createObjectStore(ENTRIES, { keyPath: 'key' });
			db.createObjectStore(QUEUE, { keyPath: 'k' });
			db.createObjectStore(META, { keyPath: 'key' });
		};
		request.onsuccess = () => resolve(request.result);
		request.onerror = () => {
			opened = null;
			reject(request.error);
		};
	});
	return opened;
}

export function wrap<T>(request: IDBRequest<T>): Promise<T> {
	return new Promise((resolve, reject) => {
		request.onsuccess = () => resolve(request.result);
		request.onerror = () => reject(request.error);
	});
}

async function run<T>(
	names: string[],
	mode: IDBTransactionMode,
	work: (tx: IDBTransaction) => Promise<T>
): Promise<T> {
	const db = await open();
	return new Promise<T>((resolve, reject) => {
		const tx = db.transaction(names, mode);
		let result: T;
		tx.oncomplete = () => resolve(result);
		tx.onerror = tx.onabort = () => reject(tx.error ?? new Error('The saved data could not be used.'));
		work(tx).then(
			(value) => {
				result = value;
			},
			(error) => {
				try {
					tx.abort();
				} catch {
					// already finished
				}
				reject(error);
			}
		);
	});
}

/** Runs work on the stores once any sign-in change has settled. Never throws: a store that cannot be used is no store. */
export async function transact<T>(
	names: string[],
	mode: IDBTransactionMode,
	work: (tx: IDBTransaction) => Promise<T>,
	fallback: T
): Promise<T> {
	if (!available()) return fallback;
	try {
		await gate;
		return await run(names, mode, work);
	} catch {
		return fallback;
	}
}

export const stores = { entries: ENTRIES, queue: QUEUE, meta: META } as const;

const groupOf = (key: string): Entry['group'] =>
	/^board:[^:]+$/.test(key) ? 'board' : /^card:[^:]+$/.test(key) ? 'card' : '';

/** Keeps a copy. `value` must be plain JSON (it is copied, so a reactive object is safe to pass). */
export async function put(key: string, value: unknown): Promise<void> {
	const entry: Entry = {
		key,
		group: groupOf(key),
		value: JSON.parse(JSON.stringify(value)),
		savedAt: Date.now(),
		touched: stamp()
	};
	await transact([ENTRIES, META], 'readwrite', async (tx) => {
		// Nothing is kept for nobody: without a known member a later sign-in could not tell whose it was.
		if (!(await wrap(tx.objectStore(META).get('owner')))) return;
		const table = tx.objectStore(ENTRIES);
		await wrap(table.put(entry));
		if (entry.group === '') return;
		const all = (await wrap(table.getAll())) as Entry[];
		const same = all.filter((one) => one.group === entry.group);
		const cap = entry.group === 'board' ? LIMITS.boards : LIMITS.cards;
		const out = same.sort((a, b) => a.touched - b.touched).slice(0, Math.max(0, same.length - cap));
		for (const old of out) {
			const family = [old.key, ...all.filter((one) => one.key.startsWith(`${old.key}:`)).map((one) => one.key)];
			for (const name of family) table.delete(name);
		}
	}, undefined);
}

/** The saved copy, or null. Opening it counts as use. */
export async function get<T>(key: string): Promise<Saved<T> | null> {
	return transact([ENTRIES], 'readwrite', async (tx) => {
		const table = tx.objectStore(ENTRIES);
		const entry = (await wrap(table.get(key))) as Entry | undefined;
		if (!entry) return null;
		table.put({ ...entry, touched: stamp() });
		return { value: entry.value as T, savedAt: entry.savedAt };
	}, null);
}

/** The saved copy, or null, without counting as use (so looking at one does not keep it past a cap). */
export async function peek<T>(key: string): Promise<Saved<T> | null> {
	return transact([ENTRIES], 'readonly', async (tx) => {
		const entry = (await wrap(tx.objectStore(ENTRIES).get(key))) as Entry | undefined;
		return entry ? { value: entry.value as T, savedAt: entry.savedAt } : null;
	}, null);
}

/**
 * Forgets the copies of every board that is not in `visible`, and of the cards on those boards
 * (a card copy says which board it is on). Today's list goes too when anything went, since it may
 * name those cards. Called with the board list the server has just sent, so a board the person
 * lost sight of does not stay readable on the phone.
 */
export const keepOnlyBoards = (visible: ReadonlySet<string>): Promise<void> => forgetBoards((id) => !visible.has(id));

/** Forgets one board's copies and those of its cards, as `keepOnlyBoards` does. */
export const dropBoard = (boardId: string): Promise<void> => forgetBoards((id) => id === boardId);

async function forgetBoards(lostBoard: (id: string) => boolean): Promise<void> {
	await transact([ENTRIES], 'readwrite', async (tx) => {
		const table = tx.objectStore(ENTRIES);
		const all = (await wrap(table.getAll())) as Entry[];
		let lost = false;
		for (const entry of all) {
			const board = /^board:([^:]+)/.exec(entry.key)?.[1] ?? (/^card:[^:]+$/.test(entry.key) ? (entry.value as { board_id?: string })?.board_id : undefined);
			if (board && lostBoard(board)) {
				table.delete(entry.key);
				lost = true;
			}
		}
		if (lost) table.delete('today');
	}, undefined);
}

/** Forgets a copy and whatever hangs off it (`board:x` takes `board:x:cards` too). */
export async function drop(key: string): Promise<void> {
	await transact([ENTRIES], 'readwrite', async (tx) => {
		const table = tx.objectStore(ENTRIES);
		const keys = (await wrap(table.getAllKeys())) as string[];
		for (const one of keys) if (one === key || one.startsWith(`${key}:`)) table.delete(one);
	}, undefined);
}

export async function keys(): Promise<string[]> {
	return transact([ENTRIES], 'readonly', (tx) => wrap(tx.objectStore(ENTRIES).getAllKeys()) as Promise<string[]>, []);
}

/** The member the store belongs to, or null. */
export async function owner(): Promise<string | null> {
	return transact([META], 'readonly', async (tx) => {
		const row = (await wrap(tx.objectStore(META).get('owner'))) as { value: string } | undefined;
		return row?.value ?? null;
	}, null);
}

/** Deletes the saved copies. `keepQueue` leaves the ticks waiting (and who they belong to). */
export async function clear(keepQueue = false): Promise<void> {
	await transact([ENTRIES, QUEUE, META], 'readwrite', async (tx) => {
		tx.objectStore(ENTRIES).clear();
		if (!keepQueue) {
			tx.objectStore(QUEUE).clear();
			tx.objectStore(META).clear();
		}
	}, undefined);
}

/**
 * Says whose store this is. If it held another member's, everything is deleted first, and
 * every other call waits until that is done.
 */
export function adopt(memberId: string): Promise<void> {
	const work = gate.then(async () => {
		if (!available()) return;
		try {
			await run([ENTRIES, QUEUE, META], 'readwrite', async (tx) => {
				const meta = tx.objectStore(META);
				const row = (await wrap(meta.get('owner'))) as { value: string } | undefined;
				if (row && row.value !== memberId) {
					tx.objectStore(ENTRIES).clear();
					tx.objectStore(QUEUE).clear();
				}
				meta.put({ key: 'owner', value: memberId });
			});
		} catch {
			// no store, no harm
		}
	});
	gate = work;
	return work;
}

/** Deletes the whole database (the switch is off: nothing is kept). */
export async function destroy(): Promise<void> {
	if (!available()) return;
	const work = gate.then(async () => {
		try {
			const db = await opened;
			db?.close();
		} catch {
			// it never opened
		}
		opened = null;
		await new Promise<void>((resolve) => {
			const request = indexedDB.deleteDatabase(DATABASE);
			request.onsuccess = request.onerror = request.onblocked = () => resolve();
		});
	});
	gate = work;
	await work;
}
