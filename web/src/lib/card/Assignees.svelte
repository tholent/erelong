<script lang="ts">
	import type { Member, Person } from '#lib/api.ts';
	import Avatar from '#lib/Avatar.svelte';

	let {
		members,
		sees,
		assigned,
		ontoggle
	}: {
		members: Member[];
		/** Who can see the board: only they can be given a card. */
		sees: Person[];
		assigned: string[];
		ontoggle: (member: Member) => void;
	} = $props();

	const canSee = (member: Member) => sees.some((person) => person.id === member.id);
</script>

<ul class="people">
	{#each members as member (member.id)}
		{@const on = assigned.includes(member.id)}
		{@const blocked = !canSee(member) && !on}
		<li>
			<button
				type="button"
				class="person"
				class:on
				aria-pressed={on}
				disabled={blocked}
				onclick={() => ontoggle(member)}
			>
				<span aria-hidden="true"><Avatar name={member.name} color={member.color} picture={member.picture} /></span>
				<span class="name">{member.name}</span>
				{#if on}<span class="mark" aria-hidden="true">✓</span>{/if}
				{#if blocked}<span class="why">cannot see this board</span>{/if}
			</button>
		</li>
	{/each}
</ul>

<style>
	.people {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s2);
		list-style: none;
		margin: 0;
		padding: 0;
	}

	.person {
		gap: var(--s2);
		padding: var(--s1) var(--s3) var(--s1) var(--s2);
		border-color: var(--edge);
		background: var(--card);
		color: var(--ink);
		font-weight: 400;
	}

	.person.on {
		border-color: var(--accent);
		background: var(--done-bg);
		font-weight: 600;
	}

	.mark {
		color: var(--accent);
	}

	.why {
		color: var(--muted);
		font-size: 0.85rem;
	}
</style>
