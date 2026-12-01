/**
 * A card's due date. The server keeps one moment in UTC; the person sees a date and a time on
 * their own clock (their member time zone). A date with no time means the end of that day.
 */

/** The time a date with no time is due: the last minute of that day. */
export const END_OF_DAY = '23:59';

const HOUR = 3_600_000;

export interface DueFields {
	/** `YYYY-MM-DD` on the person's clock. */
	date: string;
	/** `HH:MM`, or empty when the card is due at the end of the day. */
	time: string;
}

const clocks = new Map<string, Intl.DateTimeFormat>();

/** A formatter that spells a moment out in a zone; one is made per zone and kept. */
function clock(tz: string): Intl.DateTimeFormat {
	let one = clocks.get(tz);
	if (!one) {
		one = new Intl.DateTimeFormat('en-GB', {
			timeZone: tz,
			hourCycle: 'h23',
			year: 'numeric',
			month: '2-digit',
			day: '2-digit',
			hour: '2-digit',
			minute: '2-digit',
			second: '2-digit'
		});
		clocks.set(tz, one);
	}
	return one;
}

/** The wall-clock parts of a moment in a zone. */
function parts(ms: number, tz: string) {
	const found: Record<string, number> = {};
	for (const part of clock(tz).formatToParts(new Date(ms))) {
		if (part.type !== 'literal') found[part.type] = Number(part.value);
	}
	return found as Record<'year' | 'month' | 'day' | 'hour' | 'minute' | 'second', number>;
}

/** Minutes the zone is ahead of UTC at that moment (negative west of Greenwich). */
function offsetMinutes(ms: number, tz: string): number {
	const p = parts(ms, tz);
	const asIfUtc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
	return Math.round((asIfUtc - Math.floor(ms / 1000) * 1000) / 60000);
}

const pad = (n: number) => String(n).padStart(2, '0');

/** Whether the zone is one the browser knows. */
export function isZone(tz: string): boolean {
	try {
		clock(tz);
		return true;
	} catch {
		return false;
	}
}

/** The date and time to put in the fields for a due moment, on the person's clock. */
export function dueFields(utc: string, tz: string): DueFields {
	const p = parts(new Date(utc).getTime(), tz);
	const time = `${pad(p.hour)}:${pad(p.minute)}`;
	return {
		date: `${p.year}-${pad(p.month)}-${pad(p.day)}`,
		time: time === END_OF_DAY ? '' : time
	};
}

/**
 * The UTC moment (an ISO string ending in Z) for a date and time on the person's clock, or null
 * when the date is empty or not a real day. No time means the end of the day. A clock time that
 * does not exist because the clocks jumped forward counts as the hour after; one that happens
 * twice because they went back counts as the first time.
 */
export function dueToUtc(date: string, time: string, tz: string): string | null {
	const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
	const clockTime = /^(\d{2}):(\d{2})$/.exec(time.trim() === '' ? END_OF_DAY : time.trim());
	if (!day || !clockTime) return null;
	const [year, month, dayOfMonth] = [Number(day[1]), Number(day[2]), Number(day[3])];
	const [hour, minute] = [Number(clockTime[1]), Number(clockTime[2])];
	if (hour > 23 || minute > 59) return null;
	const wall = new Date(Date.UTC(year, month - 1, dayOfMonth, hour, minute));
	// `Date.UTC` rolls 31 February over into March; a real day comes back as it went in.
	if (wall.getUTCMonth() !== month - 1 || wall.getUTCDate() !== dayOfMonth) return null;
	const guess = wall.getTime();
	const first = offsetMinutes(guess, tz);
	let moment = guess - first * 60000;
	const second = offsetMinutes(moment, tz);
	if (second !== first) {
		const retry = guess - second * 60000;
		// If the other offset fits, that is the answer; if neither does, the time was skipped.
		if (offsetMinutes(retry, tz) === second) moment = retry;
	}
	return new Date(moment).toISOString().replace('.000Z', 'Z');
}

export type DueState = 'later' | 'soon' | 'overdue';

export interface DueChip {
	state: DueState;
	/** What the chip says: "Overdue · Mon 24 Nov", "Due soon · Sat 6 Dec", "Due Sun 14 Dec". */
	text: string;
}

/** How a due moment looks now: past is overdue, within two days is soon, else later. */
export function dueState(utc: string, now: Date): DueState {
	const left = new Date(utc).getTime() - now.getTime();
	if (left < 0) return 'overdue';
	return left <= 48 * HOUR ? 'soon' : 'later';
}

/** "Sat 6 Dec", with the year when it is not this year, and the time when one was set. */
export function dueWords(utc: string, tz: string, now: Date): string {
	const when = new Date(utc);
	const sameYear = parts(when.getTime(), tz).year === parts(now.getTime(), tz).year;
	// Spelled out part by part, so the commas some browsers add are left out.
	const found: Record<string, string> = {};
	for (const part of new Intl.DateTimeFormat('en-GB', {
		timeZone: tz,
		weekday: 'short',
		day: 'numeric',
		month: 'short',
		year: 'numeric'
	}).formatToParts(when)) {
		if (part.type !== 'literal') found[part.type] = part.value;
	}
	const day = [found.weekday, found.day, found.month, sameYear ? '' : found.year]
		.filter(Boolean)
		.join(' ');
	const { time } = dueFields(utc, tz);
	return time ? `${day}, ${time}` : day;
}

/** The chip for a card's due moment, or null when it has none. */
export function dueChip(utc: string | null, tz: string, now: Date = new Date()): DueChip | null {
	if (!utc) return null;
	const state = dueState(utc, now);
	const words = dueWords(utc, tz, now);
	const lead = { overdue: 'Overdue · ', soon: 'Due soon · ', later: 'Due ' }[state];
	return { state, text: lead + words };
}
