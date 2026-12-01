import { render, screen } from '@testing-library/svelte';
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
