import { describe, expect, it, vi } from 'vitest';
import { swipe } from './swipe.ts';

describe('the swipe action', () => {
	it('puts its listeners on once, however often it is updated', () => {
		const node = document.createElement('li');
		const add = vi.spyOn(node, 'addEventListener');
		const action = swipe(node, { open: false, onchange: () => {} });
		const first = add.mock.calls.length;
		action.update({ open: true, onchange: () => {} });
		action.update({ open: false, onchange: () => {} });
		expect(add.mock.calls.length).toBe(first);
		const remove = vi.spyOn(node, 'removeEventListener');
		action.destroy();
		expect(remove.mock.calls.length).toBe(first);
	});
});
