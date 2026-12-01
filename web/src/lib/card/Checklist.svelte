<script lang="ts">
	import { tick } from 'svelte';
	import type { ChecklistItem } from '#lib/api.ts';
	import InPlace from './InPlace.svelte';

	let {
		items,
		onadd,
		oncheck,
		onedit,
		onremove,
		onmove
	}: {
		items: ChecklistItem[];
		/** Adds an item; resolves true when it was added. */
		onadd: (text: string) => Promise<boolean>;
		/** Sets the state the person chose; it never flips one. */
		oncheck: (item: ChecklistItem, checked: boolean) => void;
		onedit: (item: ChecklistItem, text: string) => void;
		onremove: (item: ChecklistItem) => void;
		/** Puts the item at this place in the list (from 0). */
		onmove: (item: ChecklistItem, index: number) => void;
	} = $props();

	/** Puts the keyboard on a button as it appears, so choosing between Remove and Keep needs no hunting. */
	function focusOnMount(node: HTMLElement) {
		node.focus();
	}

	let text = $state('');
	let adder = $state<HTMLInputElement>();
	let removing = $state<string | null>(null);
	let dragging = $state<string | null>(null);
	let over = $state<string | null>(null);

	const checked = $derived(items.filter((item) => item.checked).length);

	async function add(event: SubmitEvent) {
		event.preventDefault();
		const words = text.trim();
		if (words === '') return;
		// The field keeps its focus, so the next item can be typed straight away.
		if (await onadd(words)) text = '';
		adder?.focus();
	}

	async function keep(item: ChecklistItem) {
		removing = null;
		await tick();
		document.getElementById(`remove-${item.id}`)?.focus();
	}

	function remove(item: ChecklistItem) {
		removing = null;
		onremove(item);
		adder?.focus();
	}

	function start(event: DragEvent, item: ChecklistItem) {
		dragging = item.id;
		if (event.dataTransfer) {
			event.dataTransfer.effectAllowed = 'move';
			event.dataTransfer.setData('text/plain', item.id);
			const row = (event.currentTarget as HTMLElement).closest('li');
			if (row) event.dataTransfer.setDragImage(row, 16, 16);
		}
	}

	function end() {
		dragging = null;
		over = null;
	}

	function drop(event: DragEvent, index: number) {
		event.preventDefault();
		const item = items.find((one) => one.id === dragging);
		end();
		if (item && items.indexOf(item) !== index) onmove(item, index);
	}
</script>

<div class="head">
	<h2 id="checklist-heading">Checklist</h2>
	{#if items.length > 0}<span class="count">{checked} of {items.length}</span>{/if}
</div>

{#if items.length === 0}
	<p class="hint">Nothing on the list yet.</p>
{:else}
	<ul class="items" aria-labelledby="checklist-heading">
		{#each items as item, index (item.id)}
			<li
				class:done={item.checked}
				class:dragging={dragging === item.id}
				class:over={over === item.id && dragging !== item.id}
				ondragover={(event) => {
					if (dragging) {
						event.preventDefault();
						over = item.id;
					}
				}}
				ondragleave={() => over === item.id && (over = null)}
				ondrop={(event) => drop(event, index)}
			>
				<span class="grip" draggable="true" aria-hidden="true" title="Drag to move" ondragstart={(event) => start(event, item)} ondragend={end}>⠿</span>
				<label class="circle">
					<input
						type="checkbox"
						aria-label={item.text}
						checked={item.checked}
						onchange={(event) => oncheck(item, event.currentTarget.checked)}
					/>
					<span class="ring" aria-hidden="true">{item.checked ? '✓' : ''}</span>
				</label>
				<div class="words"><InPlace value={item.text} label="Item" struck={item.checked} onsave={(words) => onedit(item, words)} /></div>
				{#if removing === item.id}
					<span class="confirm" role="group" aria-label="Remove “{item.text}”?">
						<span>Remove this item?</span>
						<button type="button" class="danger" onclick={() => remove(item)}>Remove</button>
						<button type="button" class="plain" use:focusOnMount onclick={() => keep(item)}>Keep</button>
					</span>
				{:else}
					<span class="tools">
						<button
							type="button"
							class="plain tool"
							aria-label="Move “{item.text}” up"
							aria-disabled={index === 0}
							onclick={() => index > 0 && onmove(item, index - 1)}>↑</button
						>
						<button
							type="button"
							class="plain tool"
							aria-label="Move “{item.text}” down"
							aria-disabled={index === items.length - 1}
							onclick={() => index < items.length - 1 && onmove(item, index + 1)}>↓</button
						>
						<button type="button" class="plain tool" id="remove-{item.id}" aria-label="Remove “{item.text}”" onclick={() => (removing = item.id)}>✕</button>
					</span>
				{/if}
			</li>
		{/each}
	</ul>
{/if}

<form class="add" onsubmit={add}>
	<label for="new-item" class="sr-only">Add an item</label>
	<input id="new-item" type="text" placeholder="Add an item" maxlength="200" autocomplete="off" bind:this={adder} bind:value={text} />
	<button type="submit">Add</button>
</form>

<style>
	.head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: var(--s3);
	}

	.count {
		color: var(--muted);
		font-size: 0.95rem;
	}

	.items {
		list-style: none;
		margin: 0 0 var(--s3);
		padding: 0;
		display: grid;
		gap: var(--s1);
	}

	li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--s1);
		min-height: var(--touch);
		padding: 0 var(--s1);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		background: var(--card);
	}

	li.done {
		background: var(--done-bg);
		border-color: transparent;
	}

	li.dragging {
		opacity: 0.5;
	}

	li.over {
		border-color: var(--accent);
		box-shadow: 0 -3px 0 var(--accent);
	}

	.grip {
		flex: none;
		display: grid;
		place-items: center;
		width: 1.5rem;
		height: var(--touch);
		color: var(--muted);
		cursor: grab;
		user-select: none;
	}

	.circle {
		position: relative;
		flex: none;
		display: grid;
		place-items: center;
		width: var(--touch);
		height: var(--touch);
		margin: 0;
	}

	.circle input {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		margin: 0;
		opacity: 0;
		cursor: pointer;
	}

	.ring {
		display: grid;
		place-items: center;
		width: 1.5rem;
		height: 1.5rem;
		border: 2px solid var(--edge);
		border-radius: 50%;
		background: var(--card);
		color: var(--accent-ink);
		font-size: 0.95rem;
		line-height: 1;
	}

	.circle:hover .ring {
		border-color: var(--accent);
	}

	li.done .ring {
		background: var(--accent);
		border-color: var(--accent);
	}

	.circle:has(input:focus-visible) .ring {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.words {
		flex: 1 1 9rem;
		min-width: 0;
	}

	.tools,
	.confirm {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: var(--s1);
	}

	.tools,
	.confirm {
		margin-left: auto;
	}

	.confirm {
		font-size: 0.95rem;
		padding: var(--s1) 0;
	}

	/* Dragging needs a mouse; the arrow buttons do the same on a phone. */
	@media (max-width: 30rem), (pointer: coarse) {
		.grip {
			display: none;
		}
	}

	button.plain {
		background: transparent;
		color: var(--ink);
		border-color: var(--edge);
	}

	button.tool {
		min-width: var(--touch);
		padding: 0;
		border-color: transparent;
		color: var(--muted);
		font-size: 1.1rem;
	}

	button.tool:hover {
		border-color: var(--edge);
	}

	button[aria-disabled='true'] {
		opacity: 0.35;
		cursor: default;
	}

	.add {
		display: flex;
		gap: var(--s2);
	}
</style>
