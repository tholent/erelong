import { describe, expect, it } from 'vitest';
import { dueText, MOST, nextLimit, savedWhen } from './helpers.ts';

const now = new Date('2026-12-01T10:00:00Z');

describe('the words for a due date on Today', () => {
	it('says nothing for no date', () => {
		expect(dueText(null, 'UTC', now)).toBeNull();
	});

	it('says Overdue, with the date, for a moment that has passed', () => {
		expect(dueText('2026-11-24T23:59:00Z', 'UTC', now)).toEqual({ tone: 'late', text: 'Overdue · Tue 24 Nov' });
		// earlier the same day is already late
		expect(dueText('2026-12-01T08:00:00Z', 'UTC', now)?.text).toBe('Overdue · Tue 1 Dec, 08:00');
	});

	it('says Due today for later the same day, with the time when one was set', () => {
		expect(dueText('2026-12-01T23:59:00Z', 'UTC', now)).toEqual({ tone: 'soon', text: 'Due today' });
		expect(dueText('2026-12-01T17:30:00Z', 'UTC', now)?.text).toBe('Due today, 17:30');
	});

	it("goes by the person's own clock for what today is", () => {
		// 11:30 UTC is 00:30 on 2 Dec in Auckland, where "now" (10:00 UTC) is still 1 Dec: not today.
		expect(dueText('2026-12-01T11:30:00Z', 'Pacific/Auckland', now)?.text).toBe('Due Wed 2 Dec, 00:30');
		// 02:00 UTC on 2 Dec is 18:00 on 1 Dec in Los Angeles, the same day as "now" there (02:00 on 1 Dec).
		expect(dueText('2026-12-02T02:00:00Z', 'America/Los_Angeles', now)?.text).toBe('Due today, 18:00');
	});

	it('says a plain date for a later day', () => {
		expect(dueText('2026-12-06T23:59:00Z', 'UTC', now)).toEqual({ tone: 'plain', text: 'Due Sun 6 Dec' });
	});
});

describe('Show more', () => {
	it('goes 7, 14, 21 and stops at what the server allows', () => {
		expect(nextLimit(7)).toBe(14);
		expect(nextLimit(14)).toBe(21);
		expect(nextLimit(98)).toBe(MOST);
		expect(nextLimit(MOST)).toBe(MOST);
	});
});

describe('when the saved copy was made', () => {
	it('says today at the time, on the person\'s clock', () => {
		expect(savedWhen(Date.parse('2026-12-01T08:05:00Z'), 'UTC', now)).toBe('today at 08:05');
		expect(savedWhen(Date.parse('2026-12-01T08:05:00Z'), 'Europe/Paris', now)).toBe('today at 09:05');
	});

	it('says the day for an older copy, and keeps 23:59 as a time', () => {
		expect(savedWhen(Date.parse('2026-11-29T23:59:00Z'), 'UTC', now)).toBe('Sun 29 Nov, 23:59');
	});
});
