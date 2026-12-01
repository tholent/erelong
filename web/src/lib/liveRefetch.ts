import type { LiveChannel } from '#lib/live.ts';

/**
 * Every event the server sends about boards and what is on them. An event carries only ids, never
 * words, so a screen answers one by asking the API again. The browser's stream has no wildcard:
 * each name must be listened for, so this list is what a prefix is matched against. A test checks
 * it against the server's own list.
 */
export const BOARD_EVENTS = [
	'board.created',
	'board.updated',
	'board.removed',
	'board.pref',
	'column.created',
	'column.updated',
	'column.deleted',
	'card.created',
	'card.updated',
	'card.moved',
	'card.completed',
	'card.pref',
	'item.created',
	'item.updated',
	'item.deleted',
	'checklist.item_checked'
] as const;

/**
 * Calls `load` when an event whose name starts with one of `prefixes` arrives, once for a burst
 * (waits `delay` ms for the burst to end). Returns a function that stops listening.
 */
export function liveRefetch(
	channel: Pick<LiveChannel, 'on'>,
	prefixes: readonly string[],
	load: () => void | Promise<void>,
	delay = 150
): () => void {
	let timer: ReturnType<typeof setTimeout> | undefined;
	const soon = () => {
		clearTimeout(timer);
		timer = setTimeout(() => void load(), delay);
	};
	const stops = BOARD_EVENTS.filter((type) => prefixes.some((prefix) => type.startsWith(prefix))).map(
		(type) => channel.on(type, soon)
	);
	return () => {
		clearTimeout(timer);
		for (const stop of stops) stop();
	};
}
