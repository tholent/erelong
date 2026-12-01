import { describe, expect, it } from 'vitest';
import { dueChip, dueFields, dueState, dueToUtc, isZone } from './due';

const NY = 'America/New_York';

describe('a date and time on the person’s clock, as the server’s UTC', () => {
	it('adds the zone’s offset, winter and summer', () => {
		expect(dueToUtc('2026-12-06', '09:00', NY)).toBe('2026-12-06T14:00:00Z');
		expect(dueToUtc('2026-07-01', '09:00', NY)).toBe('2026-07-01T13:00:00Z');
	});

	it('follows a zone south of the equator, whose summer is our winter', () => {
		expect(dueToUtc('2026-12-06', '09:00', 'Australia/Sydney')).toBe('2026-12-05T22:00:00Z');
		expect(dueToUtc('2026-07-01', '09:00', 'Australia/Sydney')).toBe('2026-06-30T23:00:00Z');
	});

	it('handles a zone off the hour and UTC itself', () => {
		expect(dueToUtc('2026-12-06', '09:00', 'Asia/Kolkata')).toBe('2026-12-06T03:30:00Z');
		expect(dueToUtc('2026-12-06', '09:00', 'UTC')).toBe('2026-12-06T09:00:00Z');
	});

	it('means the end of the day when no time is given', () => {
		expect(dueToUtc('2026-12-06', '', NY)).toBe('2026-12-07T04:59:00Z');
		expect(dueToUtc('2026-12-06', '  ', 'UTC')).toBe('2026-12-06T23:59:00Z');
	});

	it('counts a time that the clocks skip as the hour after, and one they repeat as the first', () => {
		// 8 March 2026: at 02:00 New York clocks jump to 03:00, so 02:30 never happens.
		expect(dueToUtc('2026-03-08', '02:30', NY)).toBe('2026-03-08T07:30:00Z');
		// 1 November 2026: at 02:00 clocks go back to 01:00, so 01:30 happens twice.
		expect(dueToUtc('2026-11-01', '01:30', NY)).toBe('2026-11-01T05:30:00Z');
		// Just after the repeat, the winter offset applies.
		expect(dueToUtc('2026-11-01', '02:30', NY)).toBe('2026-11-01T07:30:00Z');
	});

	it('gives nothing for a date or time that is not real', () => {
		expect(dueToUtc('', '09:00', NY)).toBeNull();
		expect(dueToUtc('2026-02-31', '09:00', NY)).toBeNull();
		expect(dueToUtc('2026-12-06', '25:00', NY)).toBeNull();
		expect(dueToUtc('2026-12-06', '9am', NY)).toBeNull();
	});
});

describe('the fields to show for a due moment', () => {
	it('reads the date and time back on the person’s clock', () => {
		expect(dueFields('2026-12-06T14:00:00Z', NY)).toEqual({ date: '2026-12-06', time: '09:00' });
		expect(dueFields('2026-12-05T22:00:00Z', 'Australia/Sydney')).toEqual({
			date: '2026-12-06',
			time: '09:00'
		});
	});

	it('leaves the time empty for the end of the day', () => {
		expect(dueFields('2026-12-07T04:59:00Z', NY)).toEqual({ date: '2026-12-06', time: '' });
	});

	it('gives back what went in, across a daylight saving change', () => {
		for (const [date, time] of [
			['2026-03-07', '23:30'],
			['2026-03-08', '03:15'],
			['2026-11-01', '00:45'],
			['2026-11-01', '03:00']
		]) {
			expect(dueFields(dueToUtc(date, time, NY)!, NY)).toEqual({ date, time });
		}
	});
});

describe('the chip', () => {
	const now = new Date('2026-12-01T12:00:00Z');

	it('is overdue once the moment has passed', () => {
		expect(dueState('2026-12-01T11:59:00Z', now)).toBe('overdue');
		expect(dueChip('2026-11-24T23:59:00Z', 'UTC', now)).toEqual({
			state: 'overdue',
			text: 'Overdue · Tue 24 Nov'
		});
	});

	it('is soon within two days, and later after that', () => {
		expect(dueState('2026-12-01T12:00:00Z', now)).toBe('soon');
		expect(dueState('2026-12-03T12:00:00Z', now)).toBe('soon');
		expect(dueState('2026-12-03T12:00:01Z', now)).toBe('later');
		expect(dueChip('2026-12-03T00:00:00Z', 'UTC', now)).toEqual({
			state: 'soon',
			text: 'Due soon · Thu 3 Dec, 00:00'
		});
		expect(dueChip('2026-12-14T23:59:00Z', 'UTC', now)).toEqual({
			state: 'later',
			text: 'Due Mon 14 Dec'
		});
	});

	it('names the day on the person’s clock, not on UTC', () => {
		// 03:00 UTC on the 7th is still the evening of the 6th in New York.
		expect(dueChip('2026-12-07T03:00:00Z', NY, now)?.text).toBe('Due Sun 6 Dec, 22:00');
	});

	it('adds the year only when it is not this year', () => {
		expect(dueChip('2027-01-10T23:59:00Z', 'UTC', now)?.text).toBe('Due Sun 10 Jan 2027');
	});

	it('is nothing for a card with no due date', () => {
		expect(dueChip(null, NY, now)).toBeNull();
	});
});

describe('zone names', () => {
	it('knows a real zone from a made-up one', () => {
		expect(isZone('Europe/London')).toBe(true);
		expect(isZone('Mars/Olympus')).toBe(false);
	});
});
