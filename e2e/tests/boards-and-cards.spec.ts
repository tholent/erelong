import { expect, test } from '../support/fixtures.ts';
import { addCard, addTrip, column, makeBoard, setUp } from '../support/ui.ts';

test('make a board, add cards, finish one, and see the counts', async ({ page, server }) => {
	await setUp(page, server);
	await makeBoard(page, 'Weekend jobs');

	const todo = column(page, 'To do');
	const done = column(page, 'Done');
	await expect(todo.getByText('Nothing here.')).toBeVisible();

	await addCard(page, 'To do', 'Sort the garage shelves');
	await addCard(page, 'To do', 'Return the ladder');
	await addCard(page, 'To do', 'Buy compost');
	await expect(todo.locator('header > span')).toHaveText('3');
	await expect(done.locator('header > span')).toHaveText('0');

	await page.getByRole('button', { name: 'Mark “Return the ladder” done' }).click();
	// It leaves To do, settles in Done, and the page says so.
	await expect(done.getByRole('link', { name: 'Return the ladder' })).toBeVisible();
	await expect(todo.getByRole('link', { name: 'Return the ladder' })).toHaveCount(0);
	await expect(todo.locator('header > span')).toHaveText('2');
	await expect(done.locator('header > span')).toHaveText('1');
	await expect(done.getByRole('button', { name: 'Reopen “Return the ladder”' })).toBeVisible();
	await expect(page.getByRole('status')).not.toBeEmpty();

	// The new cards are still there after a reload: they live on the server.
	await page.reload();
	await expect(todo.getByRole('link')).toHaveCount(2);
	await expect(done.getByRole('link', { name: 'Return the ladder' })).toBeVisible();

	await addTrip(page, 'To do', 'Trip to the lake');
	await expect(todo.locator('header > span')).toHaveText('3');
});
