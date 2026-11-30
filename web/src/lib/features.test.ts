import { render } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { beforeEach, describe, expect, it } from 'vitest';
import { app } from './app.svelte';
import Feature from './Feature.svelte';
import { isOn } from './features';

const content = createRawSnippet(() => ({ render: () => '<p>gift lists</p>' }));

describe('feature switches (ADR-014)', () => {
	beforeEach(() => {
		app.features = {};
	});

	it('treats a switch the server did not name as off', () => {
		expect(isOn({}, 'gift-lists')).toBe(false);
		expect(isOn({ 'gift-lists': false }, 'gift-lists')).toBe(false);
		expect(isOn({ 'gift-lists': true }, 'gift-lists')).toBe(true);
	});

	it('hides what is switched off', () => {
		app.features = { 'gift-lists': false };
		const { queryByText } = render(Feature, { name: 'gift-lists', children: content });
		expect(queryByText('gift lists')).toBeNull();
	});

	it('hides what the server never mentioned', () => {
		const { queryByText } = render(Feature, { name: 'gift-lists', children: content });
		expect(queryByText('gift lists')).toBeNull();
	});

	it('shows what is switched on', () => {
		app.features = { 'gift-lists': true };
		const { getByText } = render(Feature, { name: 'gift-lists', children: content });
		expect(getByText('gift lists')).toBeInTheDocument();
	});
});
