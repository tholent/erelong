<script lang="ts">
	import type { Card, Column } from '#lib/api.ts';
	import Avatar from '#lib/Avatar.svelte';
	import { app } from '#lib/app.svelte.ts';
	import { isOn } from '#lib/features.ts';
	import { dueChip } from './helpers.ts';
	import { swipe } from './swipe.ts';

	let {
		card,
		boardId,
		people,
		targets,
		narrow,
		menuOpen,
		fresh = false,
		lifted = false,
		movable = true,
		onfinish,
		onmove,
		ontoggle,
		ondragstart,
		ondragend
	}: {
		card: Card;
		boardId: string;
		/** Name and colour for each person on the card. */
		people: (id: string) => { name: string; color?: string; picture?: string | null };
		/** The columns it could move to (not the one it is in). */
		targets: Column[];
		/** A phone: the menu is behind the card and a swipe shows it. */
		narrow: boolean;
		menuOpen: boolean;
		/** Just finished: it settles into the done tint. */
		fresh?: boolean;
		/** Being dragged: a shadow and a slight tilt, nothing more. */
		lifted?: boolean;
		/** False in the checklist view, which has no columns to move between. */
		movable?: boolean;
		onfinish: () => void;
		onmove: (column: Column) => void;
		ontoggle: (open: boolean) => void;
		ondragstart: (event: DragEvent) => void;
		ondragend: () => void;
	} = $props();

	const finished = $derived(card.status === 'done');
	const chip = $derived(dueChip(card.due_at, finished, app.me?.member.tz ?? 'UTC'));
	// With the `trips` switch off, a trip is shown like any card.
	const trip = $derived(card.type === 'trip' && isOn(app.features, 'trips'));
	const hasMeta = $derived(
		trip || chip !== null || card.hidden || card.items_total > 0 || card.assignee_ids.length > 0
	);
	let menu = $state<HTMLElement>();
	let more = $state<HTMLElement>();

	// On a wide screen the menu opens below the card and takes the keyboard's place.
	$effect(() => {
		if (menuOpen && !narrow) menu?.querySelector('button')?.focus();
	});

	function escape(event: KeyboardEvent) {
		if (event.key !== 'Escape' || !menuOpen) return;
		ontoggle(false);
		more?.focus();
	}
</script>

<!-- Escape closes the menu from anywhere inside the card; the keys themselves belong to its buttons. -->
<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<li
	class="swipe"
	class:open={menuOpen && narrow}
	class:narrow
	style:--n={targets.length}
	data-card={card.id}
	use:swipe={{ open: menuOpen, onchange: ontoggle, enabled: narrow && movable }}
	onkeydown={escape}
>
	{#if narrow && movable}
		<div class="actions" inert={!menuOpen}>
			{#each targets as column (column.id)}
				<button
					class:primary={column.is_done}
					aria-label={`Move “${card.title}” to ${column.name}`}
					onclick={() => onmove(column)}
				>
					<small>Move to</small>{column.name}
				</button>
			{/each}
		</div>
	{/if}
	<div
		class="card"
		class:done={finished}
		class:fresh
		class:hiddenCard={card.hidden}
		class:dragging={lifted}
		class:grab={!narrow && movable}
		draggable={!narrow && movable}
		{ondragstart}
		{ondragend}
		role="presentation"
	>
		<button
			class="tick"
			aria-label={finished ? `Reopen “${card.title}”` : `Mark “${card.title}” done`}
			onclick={onfinish}
		>
			<span aria-hidden="true">{finished ? '✓' : ''}</span>
		</button>
		<a class="title" href={`/boards/${boardId}/cards/${card.id}`} draggable="false">{card.title}</a>
		{#if movable}
			<button
				bind:this={more}
				class="more"
				aria-label={`Move “${card.title}”`}
				aria-expanded={menuOpen}
				onclick={() => ontoggle(!menuOpen)}
			>
				<span aria-hidden="true">⋯</span>
			</button>
		{/if}
		{#if hasMeta}
			<div class="meta">
				{#if card.hidden}<span class="chip">Hidden for you</span>{/if}
				{#if trip}<span class="chip trip">Trip</span>{/if}
				{#if chip}<span class="chip {chip.tone}">{chip.text}</span>{/if}
				{#if trip}
					{#if card.items_total > 0}<span>{card.items_checked} of {card.items_total} ticked</span>{/if}
				{:else if card.items_total > 0}<span>{card.items_checked} of {card.items_total}</span>{/if}
				{#each card.assignee_ids as id (id)}
					{@const who = people(id)}
					<Avatar name={who.name} color={who.color} picture={who.picture} />
				{/each}
			</div>
		{/if}
	</div>
	{#if !narrow && menuOpen && movable}
		<div class="menu" bind:this={menu} role="group" aria-label={`Move “${card.title}”`}>
			{#each targets as column (column.id)}
				<button
					class:primary={column.is_done}
					aria-label={`Move “${card.title}” to ${column.name}`}
					onclick={() => onmove(column)}
				>
					Move to {column.name}
				</button>
			{/each}
		</div>
	{/if}
</li>

<style>
	li {
		list-style: none;
		position: relative;
	}

	.card {
		display: grid;
		grid-template-columns: auto 1fr auto;
		gap: var(--s1) var(--s3);
		align-items: start;
		padding: var(--s3);
		background: var(--card);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
	}

	/* A card you hid shows only when asked for, and then quieter than the rest. */
	.card.hiddenCard {
		opacity: 0.65;
		border-style: dashed;
	}

	.card.grab {
		cursor: grab;
	}

	.card.dragging {
		box-shadow: 0 6px 14px rgb(0 0 0 / 0.22);
		transform: rotate(1.2deg);
		border-color: var(--edge);
	}

	.tick {
		width: var(--touch);
		height: var(--touch);
		min-height: 0;
		margin: calc(var(--s2) * -1) 0 calc(var(--s2) * -1) calc(var(--s2) * -1);
		padding: 0;
		background: transparent;
		border: none;
		color: var(--accent);
	}

	.tick span {
		display: grid;
		place-items: center;
		width: 1.5rem;
		height: 1.5rem;
		border: 2px solid var(--edge);
		border-radius: 50%;
		background: var(--card);
		font-size: 0.95rem;
		line-height: 1;
	}

	.tick:hover span {
		border-color: var(--accent);
	}

	.title {
		font-weight: 600;
		color: var(--ink);
		text-decoration: none;
		overflow-wrap: anywhere;
		align-self: center;
	}

	.title:hover {
		text-decoration: underline;
	}

	.more {
		display: grid;
		place-items: center;
		width: var(--touch);
		height: var(--touch);
		min-height: 0;
		padding: 0;
		margin: calc(var(--s2) * -1) calc(var(--s2) * -1) calc(var(--s2) * -1) 0;
		background: transparent;
		color: var(--muted);
		border: none;
		font-size: 1.3rem;
		line-height: 1;
	}

	.meta {
		grid-column: 2 / -1;
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1) var(--s2);
		align-items: center;
		font-size: 0.875rem;
		color: var(--muted);
	}

	.chip {
		display: inline-flex;
		align-items: center;
		min-height: 1.5rem;
		padding: 0 var(--s2);
		border-radius: var(--radius-s);
		background: var(--well);
		color: var(--ink);
		font-size: 0.85rem;
	}

	.chip.trip {
		background: var(--done-bg);
		color: var(--ink);
		font-weight: 600;
	}

	.chip.soon {
		background: var(--soon-bg);
		color: var(--soon);
		font-weight: 600;
	}

	.chip.late {
		background: var(--danger-bg);
		color: var(--danger);
		font-weight: 600;
	}

	.card.done {
		background: var(--done-bg);
		border-color: transparent;
	}

	.card.done .title {
		color: var(--muted);
		text-decoration: line-through;
		text-decoration-thickness: 1.5px;
	}

	.card.done .tick span {
		background: var(--accent);
		border-color: var(--accent);
		color: var(--accent-ink);
	}

	.card.fresh {
		animation: settle 700ms ease-out;
	}

	@keyframes settle {
		from {
			background: var(--card);
			transform: translateY(-4px);
		}
		to {
			background: var(--done-bg);
			transform: none;
		}
	}

	/* The wide menu: the other columns, in a row under the card. */
	.menu {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1);
		margin-top: var(--s1);
	}

	.menu button {
		min-height: var(--touch);
		padding: var(--s1) var(--s3);
		background: var(--card);
		color: var(--ink);
		border-color: var(--edge);
		font-weight: 600;
	}

	.menu button.primary {
		background: var(--accent);
		border-color: var(--accent);
		color: var(--accent-ink);
	}

	/* On a phone: the menu is behind the card, and the card slides left to show it. */
	.swipe.narrow {
		--aw: min(calc(var(--n) * 4.75rem), 80%);
		overflow: hidden;
		border-radius: var(--radius);
	}

	.actions {
		position: absolute;
		inset: 0 0 0 auto;
		display: flex;
		width: var(--aw);
	}

	.actions button {
		flex: 1;
		flex-direction: column;
		min-height: 0;
		padding: var(--s1);
		border: none;
		border-radius: 0;
		background: var(--well);
		color: var(--ink);
		font-size: 0.95rem;
		line-height: 1.25;
		overflow-wrap: anywhere;
	}

	.actions button small {
		font-size: 0.875rem;
		font-weight: 400;
		color: inherit;
		opacity: 0.85;
	}

	.actions button.primary {
		background: var(--accent);
		color: var(--accent-ink);
	}

	.actions button + button {
		border-left: 1.5px solid var(--line);
	}

	.swipe.narrow .card {
		position: relative;
		transform: translateX(var(--x, 0));
		transition: transform 180ms ease-out;
		touch-action: pan-y;
		user-select: none;
	}

	.swipe.narrow.open .card {
		--x: calc(var(--aw) * -1);
	}

	:global(.swipe.dragging) .card {
		transition: none;
	}

	@media (prefers-reduced-motion: reduce) {
		.card.fresh {
			animation: none;
		}

		.swipe.narrow .card {
			transition: none;
		}
	}
</style>
