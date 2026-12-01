<script lang="ts">
	import { tick } from 'svelte';
	import type { ChecklistItem } from '#lib/api.ts';
	import Checklist from '#lib/card/Checklist.svelte';
	import { carryLine, splitTrip } from './helpers.ts';

	let {
		items,
		oncheck,
		onadd,
		onnext,
		onedit,
		onremove,
		onmove
	}: {
		items: ChecklistItem[];
		/** Sets the state the person chose; it never flips one. */
		oncheck: (item: ChecklistItem, checked: boolean) => void;
		/** Adds an item; resolves true when it was added. */
		onadd: (text: string) => Promise<boolean>;
		/** Starts the next trip with this title; resolves true when it did. */
		onnext: (title: string) => Promise<boolean>;
		/** Editing the list, which the shop view leaves out: rename, remove and reorder. */
		onedit: (item: ChecklistItem, text: string) => void;
		onremove: (item: ChecklistItem) => void;
		onmove: (item: ChecklistItem, index: number) => void;
	} = $props();

	const lists = $derived(splitTrip(items));
	const ticked = $derived(lists.basket.length);
	const everything = $derived(items.length > 0 && lists.left.length === 0);

	let editing = $state(false);
	let editButton = $state<HTMLButtonElement>();
	let text = $state('');
	let adder = $state<HTMLInputElement>();
	let starting = $state(false);
	let title = $state('Next trip');
	let titleField = $state<HTMLInputElement>();
	let startButton = $state<HTMLButtonElement>();
	let sending = $state(false);

	async function tickItem(item: ChecklistItem, checked: boolean) {
		oncheck(item, checked);
		// The row moves to the other group; the keyboard follows it.
		await tick();
		document.getElementById(`trip-item-${item.id}`)?.focus();
	}

	async function add(event: SubmitEvent) {
		event.preventDefault();
		const words = text.trim();
		if (words === '') return;
		// The field keeps its focus, so the next item can be typed straight away.
		if (await onadd(words)) text = '';
		adder?.focus();
	}

	async function open() {
		starting = true;
		await tick();
		titleField?.focus();
		titleField?.select();
	}

	async function start(event: SubmitEvent) {
		event.preventDefault();
		const words = title.trim();
		if (words === '' || sending) return;
		sending = true;
		const went = await onnext(words);
		sending = false;
		if (!went) startButton?.focus();
	}

	function stop() {
		starting = false;
		title = 'Next trip';
		void tick().then(() => startButton?.focus());
	}

	function escape(event: KeyboardEvent) {
		if (event.key === 'Escape') stop();
	}
</script>

{#snippet row(item: ChecklistItem)}
	<li class:ticked={item.checked}>
		<label>
			<input
				id="trip-item-{item.id}"
				type="checkbox"
				aria-label={item.text}
				checked={item.checked}
				onchange={(event) => tickItem(item, event.currentTarget.checked)}
			/>
			<span class="box" aria-hidden="true">{item.checked ? '✓' : ''}</span>
			<span class="words">{item.text}</span>
		</label>
	</li>
{/snippet}

<section class="trip" aria-labelledby="trip-heading">
	<div class="head">
		<h2 id="trip-heading">Trip list</h2>
		<span class="side">
			{#if items.length > 0 && !editing}<span class="count">{ticked} of {items.length}</span>{/if}
			<button
				type="button"
				class="quiet edit"
				bind:this={editButton}
				aria-pressed={editing}
				onclick={() => (editing = !editing)}>{editing ? 'Done editing' : 'Edit list'}</button
			>
		</span>
	</div>

	{#if editing}
		<Checklist {items} {onadd} {oncheck} {onedit} {onremove} {onmove} />
	{:else}

	{#if items.length === 0}
		<p class="hint">Nothing on the list yet.</p>
	{/if}

	{#if lists.left.length > 0}
		<ul class="items" aria-labelledby="trip-heading">
			{#each lists.left as item (item.id)}{@render row(item)}{/each}
		</ul>
	{/if}

	<p class="payoff" role="status" aria-live="polite">{everything ? 'Everything is ticked.' : ''}</p>

	{#if lists.basket.length > 0}
		<h3 id="basket-heading">In the basket ({lists.basket.length})</h3>
		<ul class="items quiet" aria-labelledby="basket-heading">
			{#each lists.basket as item (item.id)}{@render row(item)}{/each}
		</ul>
	{/if}

	<form class="add" onsubmit={add}>
		<label for="trip-new-item" class="sr-only">Add an item</label>
		<input
			id="trip-new-item"
			type="text"
			placeholder="Add an item"
			maxlength="200"
			autocomplete="off"
			bind:this={adder}
			bind:value={text}
		/>
		<button type="submit">Add</button>
	</form>
	{/if}

	{#if starting && !editing}
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<form class="next" onsubmit={start} onkeydown={escape}>
			<label for="trip-next-title">Title of the next trip</label>
			<input
				id="trip-next-title"
				type="text"
				required
				maxlength="200"
				autocomplete="off"
				bind:this={titleField}
				bind:value={title}
			/>
			<p class="hint" role="status">{carryLine(lists.left.length)}</p>
			<div class="row">
				<button type="submit" disabled={sending}>Start the next trip</button>
				<button type="button" class="quiet" onclick={stop}>Not now</button>
			</div>
		</form>
	{:else if !editing}
		<button type="button" class="quiet start" bind:this={startButton} onclick={open}>Start the next trip</button>
	{/if}
</section>

<style>
	.trip {
		margin-top: var(--s5);
	}

	.head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: var(--s3);
	}

	.side {
		display: flex;
		align-items: center;
		gap: var(--s3);
	}

	.edit {
		min-height: var(--touch);
	}

	.count {
		color: var(--ink);
		font-size: 1.25rem;
		font-weight: 700;
	}

	h3 {
		margin: var(--s5) 0 var(--s2);
		font-family: var(--sans);
		font-size: 1rem;
		font-weight: 600;
		color: var(--muted);
	}

	.items {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: var(--s2);
	}

	/* The whole row is the target: the real checkbox covers it, invisible. */
	li label {
		position: relative;
		display: flex;
		align-items: center;
		gap: var(--s3);
		min-height: 3.5rem;
		margin: 0;
		padding: var(--s2) var(--s3);
		border: 2px solid var(--edge);
		border-radius: var(--radius);
		background: var(--card);
		color: var(--ink);
		font-size: 1.25rem;
		font-weight: 600;
		line-height: 1.3;
		cursor: pointer;
	}

	li input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}

	.box {
		flex: none;
		display: grid;
		place-items: center;
		width: 2rem;
		height: 2rem;
		border: 2.5px solid var(--ink);
		border-radius: var(--radius-s);
		background: var(--card);
		color: var(--accent-ink);
		font-size: 1.25rem;
		line-height: 1;
	}

	.words {
		flex: 1;
		min-width: 0;
		overflow-wrap: anywhere;
	}

	li:has(input:focus-visible) label {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	li.ticked label {
		min-height: 3.5rem;
		border-color: transparent;
		background: var(--done-bg);
		color: var(--muted);
		font-weight: 400;
	}

	li.ticked .box {
		background: var(--accent);
		border-color: var(--accent);
	}

	li.ticked .words {
		text-decoration: line-through;
		text-decoration-thickness: 1.5px;
	}

	.payoff {
		min-height: 1.6rem;
		margin: var(--s3) 0 0;
		color: var(--accent);
		font-size: 1.05rem;
		font-weight: 600;
	}

	.add {
		display: flex;
		gap: var(--s2);
		margin-top: var(--s5);
	}

	.add input,
	.add button {
		min-height: 3.5rem;
		font-size: 1.15rem;
	}

	.add input {
		flex: 1;
		min-width: 0;
	}

	.next {
		display: grid;
		gap: var(--s2);
		margin-top: var(--s4);
		padding: var(--s3) var(--s4);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		background: var(--card);
	}

	.next input {
		min-height: 3.5rem;
		font-size: 1.15rem;
	}

	.next p {
		margin: 0;
	}

	.next button {
		min-height: 3.5rem;
		font-size: 1.1rem;
	}

	.start {
		width: 100%;
		min-height: 3.5rem;
		margin-top: var(--s4);
		font-size: 1.1rem;
		border-color: var(--edge);
		color: var(--ink);
	}
</style>
