import { describe, expect, it } from 'vitest';
import type { ChecklistItem } from '#lib/api.ts';
import { carryLine, splitTrip } from './helpers';

const item = (id: string, checked: boolean): ChecklistItem => ({
	id,
	card_id: 'c',
	text: id,
	checked,
	checked_at: null,
	position: 0
});

describe('the trip list', () => {
	it('puts what is left first and what is in the basket after, each in list order', () => {
		const { left, basket } = splitTrip([item('a', true), item('b', false), item('c', true), item('d', false)]);
		expect(left.map((one) => one.id)).toEqual(['b', 'd']);
		expect(basket.map((one) => one.id)).toEqual(['a', 'c']);
	});

	it('says plainly what the next trip starts with', () => {
		expect(carryLine(0)).toBe('Nothing left over; the next trip starts empty.');
		expect(carryLine(1)).toBe('1 item that is not ticked comes with you.');
		expect(carryLine(4)).toBe('4 items that are not ticked come with you.');
	});
});
