<script lang="ts">
	import type { Card } from '#lib/api.ts';
	import { dueChip } from './helpers.ts';

	let {
		cards,
		boardId,
		columnName,
		tz,
		onfinish
	}: {
		/** The open cards, in column order and then by place in the column. */
		cards: Card[];
		boardId: string;
		/** The name of the column a card is in. */
		columnName: (columnId: string) => string;
		/** The person's own time zone, for the due words. */
		tz: string;
		onfinish: (card: Card) => void;
	} = $props();
</script>

<!-- The checklist view of a board: one flat list of what is still open, each row a big circle to press. -->
<ul class="list">
	{#each cards as card (card.id)}
		{@const chip = dueChip(card.due_at, false, tz)}
		<li class="row" class:hidden={card.hidden} data-card={card.id}>
			<button class="tick" aria-label={`Mark “${card.title}” done`} onclick={() => onfinish(card)}>
				<span aria-hidden="true"></span>
			</button>
			<a class="body" href={`/boards/${boardId}/cards/${card.id}`}>
				<span class="title">{card.title}</span>
				<span class="meta">
					{#if chip}<span class="chip {chip.tone}">{chip.text}</span>{/if}
					<small><span class="sr-only">In the column </span>{columnName(card.column_id)}</small>
					{#if card.hidden}<small>Hidden for you</small>{/if}
				</span>
			</a>
		</li>
	{:else}
		<li class="empty hint">Nothing open here.</li>
	{/each}
</ul>

<style>
	.list {
		display: grid;
		gap: var(--s2);
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.row {
		display: flex;
		align-items: stretch;
		min-height: 3.5rem;
		background: var(--card);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
	}

	.row.hidden {
		opacity: 0.65;
		border-style: dashed;
	}

	.tick {
		flex: none;
		width: 3.5rem;
		min-height: 3.5rem;
		padding: 0;
		background: transparent;
		border: none;
		color: var(--accent);
	}

	.tick span {
		display: block;
		width: 1.75rem;
		height: 1.75rem;
		border: 2px solid var(--edge);
		border-radius: 50%;
		background: var(--card);
	}

	.tick:hover span {
		border-color: var(--accent);
	}

	.body {
		flex: 1;
		min-width: 0;
		display: grid;
		align-content: center;
		gap: 2px;
		padding: var(--s2) var(--s3) var(--s2) 0;
		color: var(--ink);
		text-decoration: none;
	}

	.title {
		font-weight: 600;
		overflow-wrap: anywhere;
	}

	.body:hover .title {
		text-decoration: underline;
	}

	.meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 var(--s2);
		color: var(--muted);
	}

	small {
		font-size: 0.85rem;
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

	.empty {
		padding: var(--s2) var(--s1);
		list-style: none;
	}
</style>
