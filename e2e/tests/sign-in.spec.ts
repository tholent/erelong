import { expect, test } from '../support/fixtures.ts';
import { household } from '../support/people.ts';
import { setUp, signIn, signOut } from '../support/ui.ts';

test('set up the household, sign out, and sign in again', async ({ page, server }) => {
	await setUp(page, server);
	await expect(page.getByText(`Signed in as ${household.person}.`)).toBeVisible();

	await signOut(page);
	// Signed out, a private page sends the visitor to the sign-in screen.
	await page.goto('/boards');
	await expect(page.getByRole('heading', { name: 'Sign in', level: 1 })).toBeVisible();

	await signIn(page);
	await expect(page.getByText(`Signed in as ${household.person}.`)).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Who is here' })).toBeVisible();
});
