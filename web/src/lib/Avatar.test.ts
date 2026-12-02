import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import Avatar from './Avatar.svelte';

describe('a person’s avatar', () => {
	it('is named for the person, and shows their initial on their colour', () => {
		render(Avatar, { name: 'Quinn', color: 'plum' });
		const avatar = screen.getByRole('img', { name: 'Quinn' });
		expect(avatar).toHaveClass('pc-plum');
		expect(avatar).toHaveTextContent('Q');
	});

	it('falls back to stone for a colour it does not know, or none', () => {
		render(Avatar, { name: 'Sam', color: 'chartreuse' });
		render(Avatar, { name: 'Robin' });
		expect(screen.getByRole('img', { name: 'Sam' })).toHaveClass('pc-stone');
		expect(screen.getByRole('img', { name: 'Robin' })).toHaveClass('pc-stone');
	});

	it('takes a size, and an initial from a name that starts with a space or an accent', () => {
		render(Avatar, { name: ' élodie', color: 'rose', size: '3rem' });
		const avatar = screen.getByRole('img', { name: 'élodie' });
		expect(avatar).toHaveTextContent('É');
		expect(avatar.style.getPropertyValue('--size')).toBe('3rem');
	});
});

describe('a person’s picture', () => {
	it('fills the circle, and the name stays on the avatar for a screen reader', () => {
		render(Avatar, { name: 'Quinn', color: 'plum', picture: '/api/v1/members/m2/picture?v=ab12cd34' });
		const avatar = screen.getByRole('img', { name: 'Quinn' });
		const picture = avatar.querySelector('img');
		expect(picture).toHaveAttribute('src', '/api/v1/members/m2/picture?v=ab12cd34');
		expect(picture).toHaveAttribute('alt', '');
		expect(avatar).toHaveClass('pc-plum');
		expect(avatar).not.toHaveTextContent('Q');
	});

	it('shows the initial and colour with no picture, or a null one', () => {
		render(Avatar, { name: 'Sam', color: 'rose', picture: null });
		const avatar = screen.getByRole('img', { name: 'Sam' });
		expect(avatar.querySelector('img')).toBeNull();
		expect(avatar).toHaveTextContent('S');
	});

	it('goes back to the initial when the picture will not load, and tries again for a new one', async () => {
		const { rerender } = render(Avatar, { name: 'Pat', color: 'clay', picture: '/p?v=1' });
		const avatar = screen.getByRole('img', { name: 'Pat' });
		await fireEvent.error(avatar.querySelector('img')!);
		expect(avatar.querySelector('img')).toBeNull();
		expect(avatar).toHaveTextContent('P');
		await rerender({ name: 'Pat', color: 'clay', picture: '/p?v=2' });
		expect(avatar.querySelector('img')).toHaveAttribute('src', '/p?v=2');
	});
});
