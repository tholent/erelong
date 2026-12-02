/** The small pieces of the Today screen that need no page to test: due words, the saved-copy line, the next limit. */
import { dueFields, dueState, dueWords } from '#lib/card/due.ts';

/** Today shows this many at first, and each "Show more" adds this many (ADR-023). */
export const STEP = 7;

/** The most the server will give in one answer. */
export const MOST = 100;

/** The limit to ask for after this one: 7, 14, 21 ... never over what the server allows. */
export function nextLimit(limit: number): number {
	return Math.min(MOST, limit + STEP);
}

export interface DueText {
	/** `late` and `soon` are also said in words, never by colour alone. */
	tone: 'late' | 'soon' | 'plain';
	text: string;
}

/** "Overdue · Mon 24 Nov", "Due today" (with the time when one was set), "Due Sat 6 Dec"; null for no date. */
export function dueText(dueAt: string | null, tz: string, now: Date = new Date()): DueText | null {
	if (!dueAt || Number.isNaN(new Date(dueAt).getTime())) return null;
	if (dueState(dueAt, now) === 'overdue') return { tone: 'late', text: `Overdue · ${dueWords(dueAt, tz, now)}` };
	const due = dueFields(dueAt, tz);
	if (due.date === dueFields(now.toISOString(), tz).date) {
		return { tone: 'soon', text: due.time ? `Due today, ${due.time}` : 'Due today' };
	}
	return { tone: 'plain', text: `Due ${dueWords(dueAt, tz, now)}` };
}

/** "today at 14:05", or "Mon 24 Nov, 14:05" for another day, on the person's clock. */
export function savedWhen(savedAt: number, tz: string, now: Date = new Date()): string {
	const moment = new Date(savedAt).toISOString();
	const { date, time } = dueFields(moment, tz);
	// `dueFields` leaves out a time of 23:59, which is a real time here.
	const clock =
		time ||
		new Intl.DateTimeFormat('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(
			new Date(savedAt)
		);
	if (date === dueFields(now.toISOString(), tz).date) return `today at ${clock}`;
	// A saved time never carries the end-of-day meaning, so the words are the date part alone.
	return `${dueWords(moment, tz, now).split(',')[0]}, ${clock}`;
}
