import { expect, test } from '../support/fixtures.ts';
import { addTrip, makeBoard, openCard, setUp, signIn } from '../support/ui.ts';

// ADR-019: with no signal a tick waits on the phone, and goes to the server when the signal returns.
test('go offline, tick, come back: the ticks reach the server and the other phone', async ({
	browser,
	context,
	page,
	server
}) => {
	await setUp(page, server);
	await makeBoard(page, 'Grocery runs');
	await addTrip(page, 'To do', 'Saturday shop');
	await openCard(page, 'Saturday shop');
	const cardId = page.url().split('/').pop() ?? '';

	// A trip card shows its items twice (the shop view and the checklist below); this one is the shop view.
	const shop = page.getByRole('region', { name: 'Trip list' });
	for (const text of ['Milk', 'Eggs', 'Bread']) {
		await shop.getByRole('textbox', { name: 'Add an item' }).fill(text);
		await shop.getByRole('textbox', { name: 'Add an item' }).press('Enter');
		await expect(shop.getByRole('checkbox', { name: text })).toBeVisible();
	}

	// The app's own files are kept by a service worker; wait until it is in charge of this page, so a
	// reload with no signal can start.
	await page.waitForFunction(() => navigator.serviceWorker.controller !== null);

	// A second phone, signed in as the same person, looking at the same card.
	const other = await browser.newContext({ baseURL: server.baseUrl });
	const phone = await other.newPage();
	await signIn(phone);
	await phone.goto(page.url());
	const theirList = phone.getByRole('region', { name: 'Trip list' });
	await expect(theirList.getByRole('checkbox', { name: 'Milk' })).not.toBeChecked();

	// No signal: two ticks show at once and are kept on this phone.
	await context.setOffline(true);
	await shop.getByRole('checkbox', { name: 'Milk' }).check();
	await shop.getByRole('checkbox', { name: 'Eggs' }).check();
	await expect(page.getByText('Saved on this phone. It will be sent when you have a signal.')).toBeVisible();
	await expect(page.getByText('2 waiting to send')).toBeVisible();
	await expect(page.getByRole('alert')).toHaveCount(0);
	await expect(shop.getByRole('checkbox', { name: 'Milk' })).toBeChecked();

	// Reloading with no signal still opens the card, with both ticks on it.
	await page.reload();
	await expect(page.getByRole('heading', { name: 'Saturday shop', level: 1 })).toBeVisible();
	await expect(shop.getByRole('checkbox', { name: 'Milk' })).toBeChecked();
	await expect(shop.getByRole('checkbox', { name: 'Eggs' })).toBeChecked();
	await expect(shop.getByRole('checkbox', { name: 'Bread' })).not.toBeChecked();
	await expect(page.getByText('2 waiting to send')).toBeVisible();
	// Nothing has reached the server yet.
	expect(
		await (await other.request.get(`/api/v1/cards/${cardId}`)).json().then((card) => card.items_checked)
	).toBe(0);

	// The signal returns: the ticks are sent, and the other phone shows them within two seconds.
	await context.setOffline(false);
	await expect(theirList.getByRole('checkbox', { name: 'Milk' })).toBeChecked({ timeout: 2000 });
	await expect(theirList.getByRole('checkbox', { name: 'Eggs' })).toBeChecked({ timeout: 2000 });
	await expect(theirList.getByRole('checkbox', { name: 'Bread' })).not.toBeChecked();

	// Read through the public API with this phone's own login: the server has both, and Bread is not ticked.
	await expect
		.poll(async () => {
			const card = await (await page.request.get(`/api/v1/cards/${cardId}`)).json();
			return card.items.filter((item: { checked: boolean }) => item.checked).map((item: { text: string }) => item.text);
		})
		.toEqual(['Milk', 'Eggs']);
	await expect(page.getByText(/Saved on this phone/)).toHaveCount(0);
	await other.close();
});
