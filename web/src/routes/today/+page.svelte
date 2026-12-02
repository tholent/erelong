<script lang="ts">
	import { onMount } from 'svelte';
	import { api, ApiError, describe, type Member, type Today } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Feature from '#lib/Feature.svelte';
	import { isOn } from '#lib/features.ts';
	import { liveRefetch } from '#lib/liveRefetch.ts';
	import { onDrained, readThrough, withWaitingToday } from '#lib/offline/index.ts';
	import { MOST, nextLimit, savedWhen, STEP } from '#lib/today/helpers.ts';
	import TodayRow from '#lib/today/TodayRow.svelte';

	let today = $state<Today | null>(null);
	let members = $state<Member[]>([]);
	let limit = $state(STEP);
	let error = $state('');
	let loaded = $state(false);
	let loadingMore = $state(false);
	// When set, what is shown is the copy kept on the phone, saved at this time.
	let savedAt = $state<number | null>(null);
	let turn = 0;

	const tz = $derived(app.me?.member.tz ?? 'UTC');
	// The saved copy has no bigger list to ask for, so "Show more" waits for a signal.
	const canMore = $derived(!!today && today.more && savedAt === null && limit < MOST);

	function person(id: string) {
		const member = members.find((one) => one.id === id);
		return { name: member?.name ?? 'Someone', color: member?.color, picture: member?.picture };
	}

	/** Asks again for the list as it is (or, with no signal, the copy kept on the phone). The old list stays until the new one is here. */
	async function load() {
		const mine = ++turn;
		try {
			const [found, people] = await Promise.all([
				readThrough('today', () => api.today(limit)),
				// Names and colours are a nicety: Today still shows without them.
				readThrough('members', () => api.members()).then(
					(one) => one.value,
					() => null
				)
			]);
			if (mine !== turn) return; // a newer answer is on its way, or already here
			today = await withWaitingToday(found.value);
			if (people) members = people;
			savedAt = found.stale ? found.savedAt : null;
			error = '';
		} catch (problem) {
			if (mine !== turn) return;
			// A list already on screen stays; the problem is said above it.
			error = describe(problem);
			if (problem instanceof ApiError && problem.status === 401) today = null;
		} finally {
			if (mine === turn) {
				loaded = true;
				loadingMore = false;
			}
		}
	}

	function more() {
		limit = nextLimit(limit);
		loadingMore = true;
		void load();
	}

	onMount(() => {
		if (!isOn(app.features, 'today')) return;
		void load();
		const stopSending = onDrained(() => void load());
		const channel = app.channel;
		// A server event only means "look again" (and carries no words): any card, checklist or board
		// event the member is told about may change what is on the list.
		const stopLive = channel
			? liveRefetch(channel, ['board.', 'column.', 'card.', 'item.', 'checklist.'], load)
			: undefined;
		return () => {
			stopSending();
			stopLive?.();
		};
	});
</script>

<svelte:head><title>Today · erelong</title></svelte:head>

<Feature name="today">
	<p><a href="/">← Home</a></p>
	<h1>Today</h1>

	{#if error}<p class="error" role="alert">{error}</p>{/if}

	{#if !loaded}
		<p class="hint">Loading…</p>
	{:else if today}
		{#if savedAt !== null}
			<p class="hint" role="status">Saved on this phone, {savedWhen(savedAt, tz)}.</p>
		{/if}

		{#if today.cards.length === 0}
			<p>Nothing for you today.</p>
			<p class="hint">Cards assigned to you show here.</p>
		{:else}
			<ul class="list" aria-label="Your cards" aria-busy={loadingMore}>
				{#each today.cards as card (card.id)}
					<TodayRow {card} people={person} />
				{/each}
			</ul>
			{#if today.more}
				<p class="hint" role="status">Showing {today.shown} of {today.total}</p>
			{/if}
			{#if canMore}
				<button class="quiet" disabled={loadingMore} onclick={more}>Show more</button>
			{/if}
		{/if}
	{/if}
</Feature>

{#if !isOn(app.features, 'today')}
	<p>Not available.</p>
{/if}

<style>
	.list {
		display: grid;
		gap: var(--s2);
		margin: 0 0 var(--s3);
		padding: 0;
	}
</style>
