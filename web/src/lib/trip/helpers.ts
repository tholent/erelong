import type { ChecklistItem } from '#lib/api.ts';

/** The trip list in the shop: what is still to find first, what is in the basket after, each in list order. */
export function splitTrip(items: ChecklistItem[]): { left: ChecklistItem[]; basket: ChecklistItem[] } {
	return {
		left: items.filter((item) => !item.checked),
		basket: items.filter((item) => item.checked)
	};
}

/** What the next trip will start with, in plain words. */
export function carryLine(left: number): string {
	if (left === 0) return 'Nothing left over; the next trip starts empty.';
	return left === 1
		? '1 item that is not ticked comes with you.'
		: `${left} items that are not ticked come with you.`;
}
