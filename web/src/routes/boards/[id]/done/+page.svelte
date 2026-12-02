<script lang="ts">
	import { untrack } from 'svelte';
	import { page } from '$app/state';
	import { api, ApiError, browserTimezone, describe, type BoardDetail, type Card } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { doneWords } from '#lib/board/helpers.ts';
	import { isZone } from '#lib/card/due.ts';
	import { isOn } from '#lib/features.ts';
	import { read } from '#lib/offline/index.ts';

	/** How many finished cards one look at the list holds. */
	const PAGE = 25;

	const id = $derived(page.params.id ?? '');
	const enabled = $derived(
		isOn(app.features, 'boards') && isOn(app.features, 'cards') && isOn(app.features, 'views')
	);
	const zone = $derived(
		app.me?.member.tz && isZone(app.me.member.tz) ? app.me.member.tz : browserTimezone()
	);

	let board = $state<BoardDetail | null>(null);
	let cards = $state<Card[]>([]);
	let next = $state<string | null>(null);
	let loaded = $state(false);
	let gone = $state(false);
	let error = $state('');
	let said = $state('');
	let older = $state(false);
	let moving = $state<string | null>(null);

	// Start, and start again for another board.
	$effect(() => {
		const wanted = id;
		if (!enabled) return;
		untrack(() => {
			board = null;
			cards = [];
			next = null;
			loaded = gone = false;
			error = said = '';
			void load(wanted);
		});
	});

	async function load(id: string) {
		try {
			const [theBoard, first] = await Promise.all([
				read(`board:${id}`, () => api.board(id)),
				read(`board:${id}:donepage`, () => api.doneList(id, { limit: PAGE }))
			]);
			board = theBoard;
			cards = first.cards;
			next = first.next_cursor;
		} catch (problem) {
			if (problem instanceof ApiError && problem.status === 404) gone = true;
			else error = describe(problem);
		} finally {
			loaded = true;
		}
	}

	/** The next, older page goes under what is shown; nothing already shown is replaced. */
	async function showOlder() {
		if (!next) return;
		older = true;
		error = '';
		try {
			const more = await api.doneList(id, { limit: PAGE, cursor: next });
			const have = new Set(cards.map((card) => card.id));
			cards = [...cards, ...more.cards.filter((card) => !have.has(card.id))];
			next = more.next_cursor;
		} catch (problem) {
			error = describe(problem);
		} finally {
			older = false;
		}
	}

	async function reopen(card: Card) {
		moving = card.id;
		error = said = '';
		try {
			await api.setDone(card.id, false);
			cards = cards.filter((one) => one.id !== card.id);
			said = `“${card.title}” is open again.`;
		} catch (problem) {
			error = describe(problem);
		} finally {
			moving = null;
		}
	}
</script>

<svelte:head><title>{board ? `Done on ${board.name} · erelong` : 'Done list · erelong'}</title></svelte:head>

{#if !enabled}
	<div class="notice">
		<h1>Not available</h1>
		<p>The done list has not been switched on.</p>
		<a class="button quiet" href="/">Back home</a>
	</div>
{:else if !loaded}
	<p class="hint">Loading…</p>
{:else if gone}
	<div class="notice">
		<h1>No such board</h1>
		<p>This board is not here, or you cannot see it.</p>
		<a class="button quiet" href="/boards">Back to your boards</a>
	</div>
{:else if !board}
	<p class="error" role="alert">{error}</p>
	<button class="quiet" onclick={() => load(id)}>Try again</button>
{:else}
	<p><a href={`/boards/${board.id}`}>← {board.name}</a></p>
	<h1>Done</h1>
	<p class="hint">Finished cards on this board, newest first.</p>

	{#if error}<p class="error" role="alert">{error}</p>{/if}
	{#if said}<p class="said" role="status">{said}</p>{/if}

	<ul class="rows" aria-label="Finished cards">
		{#each cards as card (card.id)}
			<li class="row">
				<div class="what">
					<a class="title" href={`/boards/${board.id}/cards/${card.id}`}>{card.title}</a>
					{#if card.done_at}<small>Done {doneWords(card.done_at, zone)}</small>{/if}
				</div>
				<button class="quiet" disabled={moving === card.id} onclick={() => reopen(card)}>
					Move back to open<span class="sr-only">: {card.title}</span>
				</button>
			</li>
		{:else}
			{#if !next}<li class="empty">Nothing finished on this board yet.</li>{/if}
		{/each}
	</ul>

	{#if next}
		<p><button class="quiet" disabled={older} onclick={showOlder}>Show older</button></p>
	{/if}
{/if}

<style>
	.rows {
		display: grid;
		gap: var(--s2);
		margin: var(--s3) 0;
		padding: 0;
		list-style: none;
	}

	.row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--s2) var(--s3);
		padding: var(--s2) var(--s4);
		background: var(--done-bg);
		border-radius: var(--radius);
		min-height: 3.5rem;
	}

	.what {
		flex: 1 1 10rem;
		min-width: 0;
		display: grid;
	}

	.title {
		font-weight: 600;
		color: var(--ink);
		overflow-wrap: anywhere;
	}

	small {
		color: var(--muted);
		font-size: 0.85rem;
	}

	.empty {
		padding: var(--s2) 0;
		color: var(--muted);
	}

	.said {
		margin: var(--s2) 0 0;
		color: var(--accent);
		font-weight: 600;
	}
</style>
