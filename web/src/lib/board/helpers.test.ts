import { describe, expect, it } from 'vitest';
import type { Card, Column } from '#lib/api.ts';
import {
	dropIndex,
	dueChip,
	finishedLine,
	inColumn,
	moveLocally,
	SWIPE_SLOP,
	swipeOffset,
	swipeSettles
} from './helpers.ts';

const now = new Date('2026-12-01T12:00:00Z');
const at = (hours: number) => new Date(now.getTime() + hours * 3600_000).toISOString();

describe('the due date chip', () => {
	it('says nothing without a date', () => {
		expect(dueChip(null, false, 'UTC', now)).toBeNull();
	});

	it('is late once the date has passed, and says so in words', () => {
		const chip = dueChip(at(-30), false, 'UTC', now);
		expect(chip?.tone).toBe('late');
		expect(chip?.text).toMatch(/^Overdue · [A-Z][a-z]{2} \d{1,2} Nov(, \d\d:\d\d)?$/);
	});

	it('is soon within two days, and plain after that', () => {
		const soon = dueChip(at(47), false, 'UTC', now);
		expect(soon?.tone).toBe('soon');
		expect(soon?.text).toMatch(/^Due soon · [A-Z][a-z]{2} \d{1,2} Dec(, \d\d:\d\d)?$/);
		const later = dueChip(at(49), false, 'UTC', now);
		expect(later?.tone).toBe('plain');
		expect(later?.text).toMatch(/^Due [A-Z][a-z]{2} \d{1,2} Dec(, \d\d:\d\d)?$/);
	});

	it('is never late or soon on a finished card', () => {
		expect(dueChip(at(-300), true, 'UTC', now)?.tone).toBe('plain');
	});
});

describe('the line said after finishing', () => {
	it('counts the finished cards on the board', () => {
		expect(finishedLine(3, 6)).toBe('Done. 3 of 6 finished on this board.');
	});

	it('gives no count when only part of the finished cards is shown', () => {
		expect(finishedLine(100, 140, true)).toBe('Done.');
	});
});

describe('where a dragged card lands', () => {
	it('counts the cards whose middle is above the pointer', () => {
		const middles = [20, 80, 140];
		expect(dropIndex(middles, 5)).toBe(0);
		expect(dropIndex(middles, 50)).toBe(1);
		expect(dropIndex(middles, 100)).toBe(2);
		expect(dropIndex(middles, 400)).toBe(3);
		expect(dropIndex([], 10)).toBe(0);
	});
});

describe('the swipe', () => {
	const width = 152;

	it('follows the pointer, and stops at shut and at fully open', () => {
		expect(swipeOffset(false, -40, width)).toBe(-40);
		expect(swipeOffset(false, 30, width)).toBe(0);
		expect(swipeOffset(false, -400, width)).toBe(-width);
		expect(swipeOffset(true, 40, width)).toBe(-width + 40);
		expect(swipeOffset(true, -40, width)).toBe(-width);
	});

	it('stays open past halfway and shuts short of it', () => {
		expect(swipeSettles(-width / 2 - 1, width)).toBe(true);
		expect(swipeSettles(-width / 2, width)).toBe(false);
		expect(swipeSettles(0, width)).toBe(false);
	});

	it('has a small slop so a tap is not a swipe', () => {
		expect(SWIPE_SLOP).toBeGreaterThan(0);
	});
});

const column = (id: string, position: number, is_done = false): Column => ({
	id,
	board_id: 'b',
	name: id,
	position,
	is_done
});
const card = (id: string, column_id: string, position: number, status: Card['status'] = 'open'): Card => ({
	id,
	board_id: 'b',
	column_id,
	type: 'task',
	title: id,
	description: '',
	position,
	due_at: null,
	labels: [],
	status,
	done_at: status === 'done' ? at(-1) : null,
	assignee_ids: [],
	hidden: false,
	created_by: null,
	created_at: at(-100),
	updated_at: at(-100),
	items_total: 0,
	items_checked: 0
});

const todo = column('todo', 0);
const doing = column('doing', 1);
const done = column('done', 2, true);

describe('moving a card on screen before the server answers', () => {
	const lists = {
		open: [card('a', 'todo', 0), card('b', 'todo', 1), card('c', 'todo', 2), card('d', 'doing', 0)],
		done: [card('z', 'done', 0, 'done')]
	};
	const ids = (cards: Card[]) => cards.map((one) => one.id);

	it('lists a column in order, and the done column as given', () => {
		expect(ids(inColumn(lists, todo))).toEqual(['a', 'b', 'c']);
		expect(ids(inColumn(lists, done))).toEqual(['z']);
	});

	it('puts the card at the place asked for, in another column', () => {
		const after = moveLocally(lists, 'a', doing, 0);
		expect(ids(inColumn(after, doing))).toEqual(['a', 'd']);
		expect(ids(inColumn(after, todo))).toEqual(['b', 'c']);
		expect(inColumn(after, todo).map((one) => one.position)).toEqual([0, 1]);
	});

	it('puts the card at the bottom when no place is given, and clamps a place past the end', () => {
		expect(ids(inColumn(moveLocally(lists, 'a', doing), doing))).toEqual(['d', 'a']);
		expect(ids(inColumn(moveLocally(lists, 'a', doing, 99), doing))).toEqual(['d', 'a']);
	});

	it('counts the place among the other cards when moving inside a column', () => {
		expect(ids(inColumn(moveLocally(lists, 'a', todo, 2), todo))).toEqual(['b', 'c', 'a']);
		expect(ids(inColumn(moveLocally(lists, 'c', todo, 0), todo))).toEqual(['c', 'a', 'b']);
	});

	it('finishes a card that lands in the done column, newest first', () => {
		const after = moveLocally(lists, 'b', done, undefined, now);
		expect(ids(after.done)).toEqual(['b', 'z']);
		expect(after.done[0]).toMatchObject({ status: 'done', column_id: 'done' });
		expect(ids(inColumn(after, todo))).toEqual(['a', 'c']);
		expect(ids(inColumn(after, doing))).toEqual(['d']);
	});

	it('opens a card again when it leaves the done column', () => {
		const after = moveLocally(lists, 'z', todo, 0);
		expect(after.done).toEqual([]);
		expect(ids(inColumn(after, todo))).toEqual(['z', 'a', 'b', 'c']);
		expect(inColumn(after, todo)[0]).toMatchObject({ status: 'open', done_at: null });
	});

	it('leaves the board alone for a card it does not know', () => {
		expect(moveLocally(lists, 'nope', doing, 0)).toBe(lists);
	});
});
