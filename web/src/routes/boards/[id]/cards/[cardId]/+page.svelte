<script lang="ts">
	import { goto } from '$app/navigation';
	import { untrack } from 'svelte';
	import {
		api,
		ApiError,
		browserTimezone,
		describe,
		type BoardDetail,
		type CardDetail,
		type ChecklistItem,
		type Member
	} from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { isOn } from '#lib/features.ts';
	import { liveRefetch } from '#lib/liveRefetch.ts';
	import * as offline from '#lib/offline/index.ts';
	import Assignees from '#lib/card/Assignees.svelte';
	import Checklist from '#lib/card/Checklist.svelte';
	import DueField from '#lib/card/DueField.svelte';
	import { isZone } from '#lib/card/due.ts';
	import InPlace from '#lib/card/InPlace.svelte';
	import TripView from '#lib/trip/TripView.svelte';

	// SvelteKit also passes `data`; this page needs only the address.
	let { params }: { params: { id: string; cardId: string } } = $props();

	const enabled = $derived(isOn(app.features, 'boards') && isOn(app.features, 'cards'));
	// A trip card gets the shop view when the `trips` switch is on; otherwise it is a plain card.
	const tripsOn = $derived(isOn(app.features, 'trips'));
	const zone = $derived(
		app.me?.member.tz && isZone(app.me.member.tz) ? app.me.member.tz : browserTimezone()
	);

	let card = $state<CardDetail | null>(null);
	const asTrip = $derived(tripsOn && card?.type === 'trip');
	let board = $state<BoardDetail | null>(null);
	let members = $state<Member[]>([]);
	let loaded = $state(false);
	let gone = $state(false);
	let error = $state('');
	let payoff = $state('');
	// Words typed in the description and not yet saved; kept apart from the card so a fresh copy
	// from the server does not replace them.
	let descDraft = $state<string | null>(null);
	let descField = $state<HTMLTextAreaElement>();
	let descSave = $state<HTMLButtonElement>();

	// Changes go to the server one after another, so a quick second change builds on the first.
	let chain: Promise<unknown> = Promise.resolve();
	let waiting = 0;

	function queue<T>(work: () => Promise<T>): Promise<T> {
		waiting += 1;
		const next = chain.then(work).finally(() => (waiting -= 1));
		chain = next.catch(() => {});
		return next;
	}

	function lost(problem: unknown): boolean {
		if (problem instanceof ApiError && problem.status === 404) {
			gone = true;
			return true;
		}
		return false;
	}

	/** Asks the API for the card, its board and the household. Never throws. */
	async function load(id: string) {
		try {
			// With no signal this is the copy kept on the phone, with the ticks still waiting laid over it.
			const fresh = await offline.withWaiting(await offline.read(`card:${id}`, () => api.card(id)));
			const [theBoard, people] = await Promise.all([
				offline.read(`board:${fresh.board_id}`, () => api.board(fresh.board_id)),
				offline.read('members', () => api.members())
			]);
			card = fresh;
			board = theBoard;
			members = people;
			gone = false;
			loaded = true;
		} catch (problem) {
			if (!lost(problem)) error = describe(problem);
			loaded = true;
		}
	}

	const refresh = () => queue(() => load(params.cardId));

	/**
	 * Runs a change. `work` returns the card as the server now has it, or nothing, in which case
	 * the card is read again. Only the last change waiting shows its answer, so an early answer
	 * does not undo a later tap. If the server says no, the plain reason is shown and the card is
	 * read again so the screen tells the truth.
	 */
	async function run(work: () => Promise<CardDetail | void>): Promise<boolean> {
		error = '';
		try {
			await queue(async () => {
				const result = await work();
				if (waiting > 1) return;
				if (result) card = result;
				else await load(params.cardId);
			});
			return true;
		} catch (problem) {
			if (!lost(problem)) {
				error = describe(problem);
				void refresh();
			}
			return false;
		}
	}

	// Start (and start again for another card), and listen for changes while the page is open.
	$effect(() => {
		const id = params.cardId;
		if (!enabled) return;
		untrack(() => {
			card = board = null;
			loaded = gone = false;
			error = payoff = '';
			descDraft = null;
			void queue(() => load(id));
		});
		const channel = app.channel;
		// Ticks that were waiting have reached the server: look again.
		const stopSending = offline.onDrained(() => void refresh());
		const stopLive = channel
			? liveRefetch(channel, ['card.', 'item.', 'checklist.', 'column.', 'board.'], refresh)
			: undefined;
		return () => {
			stopSending();
			stopLive?.();
		};
	});

	const finished = $derived(card?.status === 'done');
	const columns = $derived(board?.columns ?? []);
	const viewsOn = $derived(isOn(app.features, 'views'));
	const hasDoneColumn = $derived(columns.some((column) => column.is_done));

	/** How many cards on the board are finished, and how many there are. */
	async function boardCounts(boardId: string): Promise<{ done: number; all: number } | null> {
		try {
			const open = (await api.cards(boardId)).length;
			let done = 0;
			let cursor: string | undefined;
			for (let page = 0; page < 5; page++) {
				const found = await api.doneList(boardId, { limit: 100, cursor });
				done += found.cards.length;
				if (!found.next_cursor) break;
				cursor = found.next_cursor;
			}
			return { done, all: done + open };
		} catch {
			return null;
		}
	}

	/** The one quiet line after a card is finished or reopened. */
	async function say(before: CardDetail, after: CardDetail) {
		if (before.status === after.status) return;
		if (after.status === 'open') {
			payoff = `“${after.title}” is open again.`;
			return;
		}
		const counts = await boardCounts(after.board_id);
		payoff = counts
			? `Done. ${counts.done} of ${counts.all} finished on this board.`
			: 'Done.';
	}

	async function change(work: (before: CardDetail) => Promise<CardDetail>) {
		const before = card;
		if (!before) return;
		payoff = '';
		let after: CardDetail | undefined;
		await run(async () => {
			after = await work(before);
			return after;
		});
		if (after) await say(before, after);
	}

	const toggleDone = () => card && change((was) => api.setDone(was.id, was.status !== 'done'));

	async function moveTo(select: HTMLSelectElement) {
		const columnId = select.value;
		if (card && columnId !== card.column_id) await change((was) => api.moveCard(was.id, columnId));
		// If the server said no, the list must say where the card really is.
		select.value = card?.column_id ?? columnId;
	}

	function saveTitle(title: string) {
		if (!card) return;
		const id = card.id;
		card.title = title;
		void run(() => api.changeCard(id, { title }));
	}

	function saveDescription() {
		if (!card || descDraft === null || descDraft === card.description) {
			descDraft = null;
			return;
		}
		const id = card.id;
		const description = descDraft;
		card.description = description;
		descDraft = null;
		void run(() => api.changeCard(id, { description }));
	}

	function toggleAssignee(member: Member) {
		if (!card) return;
		const id = card.id;
		const ids = card.assignee_ids.includes(member.id)
			? card.assignee_ids.filter((one) => one !== member.id)
			: [...card.assignee_ids, member.id];
		card.assignee_ids = ids;
		void run(() => api.changeCard(id, { assignee_ids: ids }));
	}

	const saveDue = (utc: string | null) => {
		const id = card?.id;
		return id ? run(() => api.changeCard(id, { due_at: utc })) : Promise.resolve(false);
	};

	async function hide(hidden: boolean) {
		if (!card) return;
		const id = card.id;
		await run(async () => {
			const out = await api.hideCard(id, hidden);
			if (card) card.hidden = out.hidden;
		});
	}

	// The checklist. Each change shows at once and is then checked against the server.
	const addItem = (text: string) => {
		const id = card?.id;
		return id ? run(async () => void (await api.addItem(id, text))) : Promise.resolve(false);
	};

	function checkItem(item: ChecklistItem, checked: boolean) {
		if (!card) return;
		const id = card.id;
		item.checked = checked;
		// With no signal (and the `offline` switch on) the tick waits on the phone and is sent later.
		void run(async () => void (await offline.tick(id, item.id, checked)));
	}

	/** Starts the next trip and goes to it. Waits for ticks still on their way, so what is carried over is right. */
	async function startNextTrip(title: string): Promise<boolean> {
		if (!card) return false;
		const id = card.id;
		error = '';
		try {
			const next = await queue(() => api.nextTrip(id, title));
			await goto(`/boards/${next.board_id}/cards/${next.id}`);
			return true;
		} catch (problem) {
			if (!lost(problem)) error = describe(problem);
			return false;
		}
	}

	function editItem(item: ChecklistItem, text: string) {
		if (!card) return;
		const id = card.id;
		item.text = text;
		void run(async () => void (await api.changeItem(id, item.id, { text })));
	}

	function removeItem(item: ChecklistItem) {
		if (!card) return;
		const id = card.id;
		card.items = card.items.filter((one) => one.id !== item.id);
		void run(() => api.deleteItem(id, item.id));
	}

	function moveItem(item: ChecklistItem, index: number) {
		if (!card) return;
		const id = card.id;
		const rest = card.items.filter((one) => one.id !== item.id);
		rest.splice(index, 0, item);
		card.items = rest;
		void run(async () => void (await api.changeItem(id, item.id, { position: index })));
	}
</script>

<svelte:head><title>{card ? `${card.title} · erelong` : 'Card · erelong'}</title></svelte:head>

{#if !enabled}
	<div class="notice">
		<h1>Not available</h1>
		<p>Cards are not switched on in this household.</p>
		<p><a href="/">Back to home</a></p>
	</div>
{:else if gone}
	<div class="notice">
		<h1>This card is no longer available</h1>
		<p>It may have been taken away, or you may no longer see its board.</p>
		<p><a href="/boards">Back to your boards</a></p>
	</div>
{:else if !loaded}
	<p class="hint">Loading…</p>
{:else if !card || !board}
	<div class="notice">
		<h1>Could not load this card</h1>
		{#if error}<p class="error" role="alert">{error}</p>{/if}
		<p><a href="/boards">Back to your boards</a></p>
	</div>
{:else}
	<p class="back">
		<a href="/boards/{board.id}">← {board.name}</a>
		<span class="who"><span class="sr-only">Who can see this board: </span>{board.label}</span>
	</p>

	<div class="top" class:done={finished}>
		<button
			type="button"
			class="tick"
			aria-label={finished ? `Reopen “${card.title}”` : `Mark “${card.title}” done`}
			onclick={toggleDone}
		>
			<span class="ring" aria-hidden="true">{finished ? '✓' : ''}</span>
		</button>
		<h1><InPlace value={card.title} label="Title" struck={finished} onsave={saveTitle} /></h1>
	</div>
	<p class="payoff" role="status" aria-live="polite">{payoff}</p>
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	{#if app.waiting > 0}
		<p class="hint saved" role="status">
			Saved on this phone. It will be sent when you have a signal.
		</p>
	{/if}

	{#if asTrip}
		{#key card.id}
			<TripView
				items={card.items}
				oncheck={checkItem}
				onadd={addItem}
				onnext={startNextTrip}
				onedit={editItem}
				onremove={removeItem}
				onmove={moveItem}
			/>
		{/key}
		<h2 class="more">More about this trip</h2>
	{/if}

	<section>
		<h2 id="desc-heading">Description</h2>
		<textarea
			aria-labelledby="desc-heading"
			rows="4"
			maxlength="10000"
			value={descDraft ?? card.description}
			oninput={(event) => (descDraft = event.currentTarget.value)}
			bind:this={descField}
			onblur={(event) => event.relatedTarget !== descSave && saveDescription()}
		></textarea>
		{#if descDraft !== null && descDraft !== card.description}
			<button
				type="button"
				class="save"
				bind:this={descSave}
				onblur={(event) => event.relatedTarget !== descField && saveDescription()}
				onclick={() => {
					saveDescription();
					descField?.focus();
				}}>Save</button
			>
		{/if}
	</section>

	<section aria-labelledby="who-heading">
		<h2 id="who-heading">Who it is for</h2>
		<Assignees {members} sees={board.sees} assigned={card.assignee_ids} ontoggle={toggleAssignee} />
	</section>

	<section aria-labelledby="due-heading">
		<h2 id="due-heading">Due</h2>
		<DueField due={card.due_at} tz={zone} onchange={saveDue} />
	</section>

	<!-- A trip edits its items inside the trip list ("Edit list"); a plain card has them here. -->
	{#if !asTrip}
		<section aria-labelledby="checklist-heading">
			<Checklist
				items={card.items}
				onadd={addItem}
				oncheck={checkItem}
				onedit={editItem}
				onremove={removeItem}
				onmove={moveItem}
			/>
		</section>
	{/if}

	<section>
		<h2 id="move-heading">Move to column</h2>
		<select aria-labelledby="move-heading" value={card.column_id} onchange={(event) => moveTo(event.currentTarget)}>
			{#each columns as column (column.id)}
				<option value={column.id}>{column.name}{column.is_done ? ' (done)' : ''}</option>
			{/each}
		</select>
		{#if hasDoneColumn}<p class="hint">Moving a card into the done column finishes it.</p>{/if}
	</section>

	<section aria-labelledby="hide-heading">
		<h2 id="hide-heading">For you only</h2>
		<p class="hint">
			{#if viewsOn}
				{card.hidden
					? 'You hid this card. Only you stop seeing it. Everyone else still does.'
					: 'Hide it to stop seeing it on the board. Only you stop seeing it. Everyone else still does.'}
			{:else}
				{card.hidden
					? 'This card is hidden from your view of the board. Nobody else is told.'
					: 'Hide it to stop seeing it on the board. Nobody else is told.'}
			{/if}
		</p>
		<button type="button" class="quiet" onclick={() => hide(!card?.hidden)}>
			{#if viewsOn}
				{card.hidden ? 'Show this card again' : 'Hide this card from me'}
			{:else}
				{card.hidden ? 'Show again' : 'Hide for me'}
			{/if}
		</button>
	</section>
{/if}

<style>
	.back {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--s2) var(--s3);
		margin-bottom: var(--s3);
	}

	.who {
		display: inline-flex;
		align-items: center;
		min-height: 1.75rem;
		padding: 0 var(--s2);
		border: 1.5px solid var(--line);
		border-radius: var(--radius-s);
		background: var(--card);
		color: var(--muted);
		font-size: 0.85rem;
		white-space: nowrap;
	}

	.top {
		display: flex;
		align-items: center;
		gap: 0;
		padding: var(--s1) var(--s3) var(--s1) var(--s1);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		background: var(--card);
	}

	.top.done {
		background: var(--done-bg);
		border-color: transparent;
	}

	.top h1 {
		flex: 1;
		min-width: 0;
		margin: 0;
	}

	.tick {
		flex: none;
		width: var(--touch);
		height: var(--touch);
		padding: 0;
		background: transparent;
		border: none;
		color: var(--accent);
	}

	.ring {
		display: grid;
		place-items: center;
		width: 1.75rem;
		height: 1.75rem;
		border: 2px solid var(--edge);
		border-radius: 50%;
		background: var(--card);
		color: var(--accent-ink);
		font-size: 1.05rem;
		line-height: 1;
	}

	.tick:hover .ring {
		border-color: var(--accent);
	}

	.top.done .ring {
		background: var(--accent);
		border-color: var(--accent);
	}

	.saved {
		margin: var(--s2) 0 0;
	}


	.payoff {
		min-height: 1.6rem;
		margin: var(--s3) 0 0;
		font-size: 0.95rem;
		color: var(--accent);
		font-weight: 600;
	}

	section {
		margin-top: var(--s5);
	}

	.more {
		margin: var(--s6) 0 0;
		padding-top: var(--s4);
		border-top: 1.5px solid var(--line);
	}

	h2 {
		font-size: 1.15rem;
	}

	textarea {
		display: block;
		width: 100%;
		min-height: 6rem;
		padding: var(--s2) var(--s3);
		border: 1.5px solid var(--edge);
		border-radius: var(--radius);
		background: var(--card);
		color: var(--ink);
		font: inherit;
		resize: vertical;
	}

	.save {
		margin-top: var(--s2);
	}

	select {
		max-width: 100%;
	}
</style>
