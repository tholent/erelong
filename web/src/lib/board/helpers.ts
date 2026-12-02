/** The small pieces of the board screens that need no page to test: dates, drop places, the swipe, local moves. */
import type { Card, Column } from '#lib/api.ts';
import { dueState, dueWords } from '#lib/card/due.ts';

export interface DueChip {
	text: string;
	/** `late` and `soon` are also said in words, never by colour alone. */
	tone: 'late' | 'soon' | 'plain';
}

/** The words for a card's due date, or null for none. A finished card is never late or soon. The wording is the card page's (`dueWords`), in the person's own time zone. */
export function dueChip(
	dueAt: string | null,
	finished: boolean,
	tz: string,
	now: Date = new Date()
): DueChip | null {
	if (!dueAt || Number.isNaN(new Date(dueAt).getTime())) return null;
	const day = dueWords(dueAt, tz, now);
	if (finished) return { text: `Due ${day}`, tone: 'plain' };
	const state = dueState(dueAt, now);
	if (state === 'overdue') return { text: `Overdue · ${day}`, tone: 'late' };
	if (state === 'soon') return { text: `Due soon · ${day}`, tone: 'soon' };
	return { text: `Due ${day}`, tone: 'plain' };
}

/** The one plain line after finishing a card (P5). With only part of the done list loaded, no count is honest. */
export function finishedLine(finished: number, total: number, partial = false): string {
	return partial ? 'Done.' : `Done. ${finished} of ${total} finished on this board.`;
}

/** Where a dragged card would land in a column: how many of the others' middles lie above the pointer. */
export function dropIndex(middles: readonly number[], pointerY: number): number {
	return middles.filter((middle) => middle < pointerY).length;
}

/** Pixels the pointer must travel sideways before a press becomes a swipe. */
export const SWIPE_SLOP = 8;

/** Where the card sits while swiped: from shut (0) to fully open (minus the menu's width). */
export function swipeOffset(startOpen: boolean, dx: number, menuWidth: number): number {
	const base = startOpen ? -menuWidth : 0;
	return Math.max(-menuWidth, Math.min(0, base + dx));
}

/** Let go past halfway and the menu stays open; short of it, it shuts. */
export function swipeSettles(offset: number, menuWidth: number): boolean {
	return offset < -menuWidth / 2;
}

export interface Lists {
	/** Open cards, any order; a column's order is by `position`. */
	open: Card[];
	/** Finished cards, newest first. */
	done: Card[];
}

/** The cards of one column, in order. The done column is the finished cards, newest first. */
export function inColumn(lists: Lists, column: Column): Card[] {
	if (column.is_done) return lists.done;
	return lists.open.filter((card) => card.column_id === column.id).sort((a, b) => a.position - b.position);
}

/**
 * What the board will look like after a card moves, worked out here so it shows at once; the server
 * does the same (`index` clamps, left out it is the bottom) and the board is asked again afterwards.
 * Landing in the done column finishes the card; leaving it opens the card again.
 */
export function moveLocally(
	lists: Lists,
	cardId: string,
	target: Column,
	index?: number,
	now: Date = new Date()
): Lists {
	const card = [...lists.open, ...lists.done].find((one) => one.id === cardId);
	if (!card) return lists;
	const open = lists.open.filter((one) => one.id !== cardId);
	let done = lists.done.filter((one) => one.id !== cardId);
	if (target.is_done) {
		const finished: Card = {
			...card,
			column_id: target.id,
			position: 0,
			status: 'done',
			done_at: card.done_at ?? now.toISOString()
		};
		done = [finished, ...done];
		return { open: renumber(open), done };
	}
	const others = open.filter((one) => one.column_id === target.id).sort((a, b) => a.position - b.position);
	const place = index === undefined ? others.length : Math.max(0, Math.min(index, others.length));
	const moved: Card = { ...card, column_id: target.id, status: 'open', done_at: null };
	others.splice(place, 0, moved);
	const rest = open.filter((one) => one.column_id !== target.id);
	return { open: renumber([...rest, ...others.map((one, position) => ({ ...one, position }))]), done };
}

/** Positions run 0..n-1 inside each column again, as the server keeps them. */
function renumber(cards: Card[]): Card[] {
	const count = new Map<string, number>();
	return [...cards]
		.sort((a, b) => a.position - b.position)
		.map((card) => {
			const position = count.get(card.column_id) ?? 0;
			count.set(card.column_id, position + 1);
			return card.position === position ? card : { ...card, position };
		});
}

/** "Sat 6 Dec", with the year when it is not this year, in the person's own time zone; empty for no date. */
export function doneWords(doneAt: string | null, tz: string, now: Date = new Date()): string {
	if (!doneAt || Number.isNaN(new Date(doneAt).getTime())) return '';
	const when = new Date(doneAt);
	const year = (date: Date) => new Intl.DateTimeFormat('en-GB', { timeZone: tz, year: 'numeric' }).format(date);
	const found: Record<string, string> = {};
	for (const part of new Intl.DateTimeFormat('en-GB', {
		timeZone: tz,
		weekday: 'short',
		day: 'numeric',
		month: 'short'
	}).formatToParts(when)) {
		if (part.type !== 'literal') found[part.type] = part.value;
	}
	const day = [found.weekday, found.day, found.month].join(' ');
	return year(when) === year(now) ? day : `${day} ${year(when)}`;
}
