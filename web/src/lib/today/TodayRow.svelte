<script lang="ts">
	import type { TodayCard } from '#lib/api.ts';
	import Avatar from '#lib/Avatar.svelte';
	import { app } from '#lib/app.svelte.ts';
	import { isOn } from '#lib/features.ts';
	import { dueText } from './helpers.ts';

	let {
		card,
		people
	}: {
		card: TodayCard;
		/** Name and colour for each person on the card. */
		people: (id: string) => { name: string; color?: string; picture?: string | null };
	} = $props();

	const due = $derived(dueText(card.due_at, app.me?.member.tz ?? 'UTC'));
	// With the `trips` switch off, a trip is shown like any card.
	const trip = $derived(card.type === 'trip' && isOn(app.features, 'trips'));
</script>

<li>
	<a class="row" href={`/boards/${card.board_id}/cards/${card.id}`}>
		<strong class="title">{card.title}</strong>
		<span class="meta">
			<span class="board">{card.board_name}</span>
			{#if trip}<span class="chip trip">Trip</span>{/if}
			{#if due}<span class="chip {due.tone}">{due.text}</span>{/if}
			{#if card.items_total > 0}
				<span>{card.items_checked} of {card.items_total}{trip ? ' ticked' : ''}</span>
			{/if}
			{#each card.assignee_ids as id (id)}
				{@const who = people(id)}
				<Avatar name={who.name} color={who.color} picture={who.picture} />
			{/each}
		</span>
	</a>
</li>

<style>
	li {
		list-style: none;
	}

	.row {
		display: flex;
		flex-direction: column;
		justify-content: center;
		gap: var(--s1);
		min-height: 3.5rem;
		padding: var(--s3);
		background: var(--card);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		color: var(--ink);
		text-decoration: none;
	}

	.row:hover {
		border-color: var(--edge);
	}

	.title {
		overflow-wrap: anywhere;
	}

	.meta {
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
</style>
