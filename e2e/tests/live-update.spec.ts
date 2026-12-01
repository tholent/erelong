import { expect, test } from '../support/fixtures.ts';
import { addCard, addItems, makeBoard, openCard, setUp, signIn, streamOpen } from '../support/ui.ts';

test('a tick in one browser shows in a second within 2 seconds', async ({ browser, page, server }) => {
	await setUp(page, server);
	await makeBoard(page, 'Camping');
	await addCard(page, 'To do', 'Pack the car');
	await openCard(page, 'Pack the car');
	await addItems(page, 'Tent', 'Stove');
	const cardUrl = page.url();

	// The same person on a second device.
	const other = await browser.newContext({ baseURL: server.baseUrl });
	try {
		const second = await other.newPage();
		await signIn(second);
		const open = streamOpen(second);
		await second.goto(cardUrl);
		await open;
		await expect(second.getByRole('checkbox', { name: 'Tent' })).not.toBeChecked();

		await page.getByRole('checkbox', { name: 'Tent' }).check();
		await expect(second.getByRole('checkbox', { name: 'Tent' })).toBeChecked({ timeout: 2000 });
		await expect(second.getByRole('checkbox', { name: 'Stove' })).not.toBeChecked();

		// And back the other way: anyone's tick reaches everyone (P3).
		await second.getByRole('checkbox', { name: 'Stove' }).check();
		await expect(page.getByRole('checkbox', { name: 'Stove' })).toBeChecked({ timeout: 2000 });
	} finally {
		await other.close();
	}
});
