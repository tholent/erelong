import { expect, type Locator, type Page } from '@playwright/test';
import type { Server } from './server.ts';
import { household } from './people.ts';

/** Set the household up through the real setup screen; ends signed in, on the home page. */
export async function setUp(page: Page, server: Server): Promise<void> {
	await page.goto('/setup');
	await expect(page.getByRole('heading', { name: 'Set up your household' })).toBeVisible();
	await page.getByLabel('Setup code').fill(server.setupCode);
	await page.getByLabel('Household name').fill(household.name);
	await page.getByLabel('Your name').fill(household.person);
	await page.getByLabel('Password', { exact: true }).fill(household.password);
	await page.getByRole('button', { name: 'Create household' }).click();
	await expect(page.getByRole('heading', { name: household.name, level: 1 })).toBeVisible();
}

/** Sign in from the real login screen; ends on the home page. */
export async function signIn(page: Page): Promise<void> {
	await page.goto('/login');
	await expect(page.getByRole('heading', { name: 'Sign in', level: 1 })).toBeVisible();
	await page.getByLabel('Your name').fill(household.person);
	await page.getByLabel('Password', { exact: true }).fill(household.password);
	await page.getByRole('button', { name: 'Sign in' }).click();
	await expect(page.getByRole('heading', { name: household.name, level: 1 })).toBeVisible();
}

export async function signOut(page: Page): Promise<void> {
	await page.getByRole('button', { name: 'Sign out' }).click();
	await expect(page.getByRole('heading', { name: 'Sign in', level: 1 })).toBeVisible();
}

/** Resolves when this page's live-update stream is open (the server sends its first bytes). */
export const streamOpen = (page: Page) =>
	page.waitForResponse((response) => new URL(response.url()).pathname === '/api/v1/events/stream');

/**
 * Make the household's first board (default columns To do, Doing, Done) and land on it. With no
 * boards yet the page opens the new-board form by itself, so this waits for that rather than
 * clicking "New board", which would shut it.
 */
export async function makeBoard(page: Page, name: string): Promise<void> {
	await page.goto('/boards');
	await expect(page.getByText('No boards yet.')).toBeVisible();
	await page.getByLabel('Name', { exact: true }).fill(name);
	await page.getByRole('button', { name: 'Make the board' }).click();
	await expect(page.getByRole('heading', { name, level: 1 })).toBeVisible();
}

/** One column of the open board. */
export const column = (page: Page, name: string): Locator => page.getByRole('region', { name, exact: true });

/** Add a card to a column from its "Add a card" field and wait until the card is on screen. */
export async function addCard(page: Page, columnName: string, title: string): Promise<void> {
	const where = column(page, columnName);
	if (!(await where.getByRole('textbox', { name: /Title of the new card/ }).isVisible())) {
		await where.getByRole('button', { name: /Add a card/ }).click();
	}
	await where.getByRole('textbox', { name: /Title of the new card/ }).fill(title);
	await where.getByRole('button', { name: 'Add', exact: true }).click();
	await expect(where.getByRole('link', { name: title })).toBeVisible();
}

/** Add a trip (a grocery run) to a column from its "Add a trip" button and wait until it is on screen. */
export async function addTrip(page: Page, columnName: string, title: string): Promise<void> {
	const where = column(page, columnName);
	// The add form for cards, if open, hides the buttons; close it first.
	const done = where.getByRole('button', { name: 'Done adding' });
	if (await done.isVisible()) await done.click();
	await where.getByRole('button', { name: /Add a trip/ }).click();
	await where.getByRole('textbox', { name: /Title of the new trip/ }).fill(title);
	await where.getByRole('button', { name: 'Add', exact: true }).click();
	await expect(where.getByRole('link', { name: title })).toBeVisible();
}

/** Open a card from the board and wait for its page. */
export async function openCard(page: Page, title: string): Promise<void> {
	await page.getByRole('link', { name: title }).click();
	await expect(page.getByRole('heading', { name: title, level: 1 })).toBeVisible();
}

/** Add checklist items on an open card page, one at a time, each waited for. */
export async function addItems(page: Page, ...items: string[]): Promise<void> {
	for (const text of items) {
		await page.getByRole('textbox', { name: 'Add an item' }).fill(text);
		await page.getByRole('button', { name: 'Add', exact: true }).click();
		await expect(page.getByRole('checkbox', { name: text })).toBeVisible();
	}
}
