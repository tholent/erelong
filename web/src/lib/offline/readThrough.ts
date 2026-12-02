import { ApiError } from '#lib/api.ts';
import { config, drop, dropBoard, get, keepOnlyBoards, put } from './store.ts';

export interface Read<T> {
	value: T;
	/** True when this is the copy kept on the phone because the server could not be reached. */
	stale: boolean;
	/** When the copy on the phone was saved, if stale. */
	savedAt: number | null;
}

/** Whether an error is "the request never got there" (no signal), not an answer from the server. */
export function isNoSignal(error: unknown): boolean {
	return error instanceof ApiError && error.status === 0 && error.slug === 'offline';
}

type Watcher = (reached: boolean) => void;
let watcher: Watcher = () => {};

/** The app listens to learn whether the server answered (true) or could not be reached (false). */
export function watchSignal(next: Watcher): void {
	watcher = next;
}

/**
 * Asks the server. If it answers, the answer is kept (when the `offline` switch is on) and
 * returned. If it cannot be reached, the copy kept on the phone is returned, marked stale, or
 * the error is thrown when there is none. Any other answer (signed out, gone, not yours) is
 * never replaced by the kept copy; a "gone" answer deletes the kept copy.
 */
export async function readThrough<T>(key: string, fetcher: () => Promise<T>): Promise<Read<T>> {
	let value: T;
	try {
		value = await fetcher();
	} catch (error) {
		if (isNoSignal(error)) {
			watcher(false);
			if (config.enabled()) {
				const saved = await get<T>(key);
				if (saved) return { value: saved.value, stale: true, savedAt: saved.savedAt };
			}
		} else {
			watcher(true);
			if (error instanceof ApiError && error.status === 404 && config.enabled()) {
				await drop(key);
				// "No such board" also takes the copies of the cards on it.
				const board = /^board:([^:]+)$/.exec(key)?.[1];
				if (board) await dropBoard(board);
			}
		}
		throw error;
	}
	watcher(true);
	if (config.enabled()) {
		await put(key, value);
		// The board list is the whole list of what the person can see (every page that reads it asks for the
		// hidden ones too), so a board missing from it, and its cards, no longer stay on the phone.
		if (key === 'boards' && Array.isArray(value) && value.every((one) => typeof one?.id === 'string'))
			await keepOnlyBoards(new Set(value.map((one: { id: string }) => one.id)));
	}
	return { value, stale: false, savedAt: null };
}

/** Like `readThrough`, for a page that only needs the value. */
export async function read<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
	return (await readThrough(key, fetcher)).value;
}
