import { describe, expect, it, vi } from 'vitest';
import { MAX_PICTURE_BYTES, NOT_A_PICTURE, prepare, TOO_BIG } from './picture';

const file = (type: string, size: number) => new File([new Uint8Array(size)], 'x', { type });

describe('checking a picture before it is sent', () => {
	it('lets the three types through as they are, up to 1 MiB', async () => {
		for (const type of ['image/jpeg', 'image/png', 'image/webp']) {
			const small = file(type, MAX_PICTURE_BYTES);
			expect(await prepare(small)).toEqual({ send: small });
		}
	});

	it('refuses any other type, and a file with no type', async () => {
		for (const type of ['image/gif', 'image/svg+xml', 'image/heic', 'text/plain', '']) {
			expect(await prepare(file(type, 10))).toEqual({ problem: NOT_A_PICTURE });
		}
	});

	it('draws a bigger picture smaller, and sends that', async () => {
		const smaller = new Blob([new Uint8Array(1000)], { type: 'image/jpeg' });
		const shrinker = vi.fn(async () => smaller);
		expect(await prepare(file('image/jpeg', MAX_PICTURE_BYTES + 1), shrinker)).toEqual({ send: smaller });
		expect(shrinker).toHaveBeenCalledOnce();
	});

	it('says too big when it cannot be made smaller, or is still over the limit', async () => {
		const big = file('image/png', MAX_PICTURE_BYTES + 1);
		expect(await prepare(big, async () => null)).toEqual({ problem: TOO_BIG });
		expect(await prepare(big, async () => file('image/jpeg', MAX_PICTURE_BYTES + 1))).toEqual({ problem: TOO_BIG });
	});

	it('never tries to draw a picture that is already small enough', async () => {
		const shrinker = vi.fn(async () => null);
		await prepare(file('image/png', 500), shrinker);
		expect(shrinker).not.toHaveBeenCalled();
	});
});
