import { SWIPE_SLOP, swipeOffset, swipeSettles } from './helpers.ts';

export interface SwipeParams {
	/** Whether the menu behind the card is open now. */
	open: boolean;
	/** Called when a swipe ends: open or shut. */
	onchange: (open: boolean) => void;
	/** Off on a wide screen, where a card is dragged instead. */
	enabled?: boolean;
}

/**
 * Swipe a card left to show the menu behind it. Put on the wrapper that holds `.actions` and `.card`.
 * The listeners go on once, when the card is made; `update` only swaps the latest settings in, so
 * a refetch or a re-render never stacks a second set.
 */
export function swipe(node: HTMLElement, initial: SwipeParams) {
	let params = initial;
	let down = false;
	let moved = false;
	let startX = 0;
	let startOpen = false;
	let offset = 0;
	let pointer = 0;
	let swallowClick = false;

	const card = () => node.querySelector<HTMLElement>('.card');
	const width = () => node.querySelector<HTMLElement>('.actions')?.offsetWidth ?? 0;

	function press(event: PointerEvent) {
		if (params.enabled === false || (event.target as Element).closest('button')) return;
		down = true;
		moved = false;
		startX = event.clientX;
		startOpen = params.open;
		pointer = event.pointerId;
	}

	function drag(event: PointerEvent) {
		if (!down) return;
		const dx = event.clientX - startX;
		if (!moved) {
			if (Math.abs(dx) <= SWIPE_SLOP) return;
			moved = true;
			// Only now: capturing at the first touch would swallow the click on the title's link.
			try {
				node.setPointerCapture(pointer);
			} catch {
				// a pointer that has already gone: the release below still settles the card
			}
			node.classList.add('dragging');
		}
		offset = swipeOffset(startOpen, dx, width());
		card()?.style.setProperty('--x', `${offset}px`);
	}

	function release() {
		if (!down) return;
		down = false;
		node.classList.remove('dragging');
		if (!moved) return;
		swallowClick = true;
		// the click that follows a swipe comes at once; if none does, do not eat a later one
		setTimeout(() => (swallowClick = false), 100);
		card()?.style.removeProperty('--x');
		params.onchange(swipeSettles(offset, width()));
	}

	function click(event: Event) {
		if (!swallowClick) return;
		swallowClick = false;
		event.preventDefault();
		event.stopPropagation();
	}

	node.addEventListener('pointerdown', press);
	node.addEventListener('pointermove', drag);
	node.addEventListener('pointerup', release);
	node.addEventListener('pointercancel', release);
	node.addEventListener('click', click, true);

	return {
		update(next: SwipeParams) {
			params = next;
		},
		destroy() {
			node.removeEventListener('pointerdown', press);
			node.removeEventListener('pointermove', drag);
			node.removeEventListener('pointerup', release);
			node.removeEventListener('pointercancel', release);
			node.removeEventListener('click', click, true);
		}
	};
}
