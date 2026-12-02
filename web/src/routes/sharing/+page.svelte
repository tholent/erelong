<script lang="ts">
	import { onMount } from 'svelte';
	import { api, describe, type Board, type Member } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Avatar from '#lib/Avatar.svelte';
	import { isOn } from '#lib/features.ts';
	import { liveRefetch } from '#lib/liveRefetch.ts';
	import { read } from '#lib/offline/index.ts';

	const enabled = $derived(isOn(app.features, 'boards') && isOn(app.features, 'sharing'));

	let boards = $state<Board[]>([]);
	let members = $state<Member[]>([]);
	let loaded = $state(false);
	let error = $state('');

	/**
	 * Your own boards first, then the others by name. The server never sends another person's
	 * private board; one that came anyway is left out here as well.
	 */
	const sections = $derived(
		boards
			.filter((board) => board.mine || board.visibility !== 'private')
			.sort(
				(a, b) =>
					Number(b.mine) - Number(a.mine) ||
					a.name.localeCompare(b.name, undefined, { sensitivity: 'base' })
			)
	);
	const color = (id: string) => members.find((member) => member.id === id)?.color;
	const picture = (id: string) => members.find((member) => member.id === id)?.picture;

	async function load() {
		try {
			// The same copies the board list keeps, so this page also opens with no signal.
			[boards, members] = await Promise.all([
				read('boards', () => api.boards(true)),
				read('members', () => api.members())
			]);
			error = '';
		} catch (problem) {
			error = describe(problem);
		} finally {
			loaded = true;
		}
	}

	onMount(() => {
		if (!enabled) return;
		void load();
		const channel = app.channel;
		return channel ? liveRefetch(channel, ['board.'], load) : undefined;
	});
</script>

<svelte:head><title>Who sees what · erelong</title></svelte:head>

{#if !enabled}
	<div class="notice">
		<h1>Not available</h1>
		<p>This part of erelong has not been switched on.</p>
		<a class="button quiet" href="/">Back home</a>
	</div>
{:else}
	<p><a href="/boards">← Boards</a></p>
	<h1>Who sees what</h1>
	<p class="hint">
		This shows who can see each board. Private boards that are not yours are never listed.
	</p>

	{#if error}<p class="error" role="alert">{error}</p>{/if}

	{#if !loaded}
		<p class="hint">Loading…</p>
	{:else if sections.length === 0 && !error}
		<p>No boards yet.</p>
	{:else}
		{#each sections as board (board.id)}
			<section id={`board-${board.id}`} class="board" aria-labelledby={`name-${board.id}`}>
				<div class="head">
					<h2 id={`name-${board.id}`}><a href={`/boards/${board.id}`}>{board.name}</a></h2>
					<span class="who">{board.label}</span>
				</div>
				<ul class="people" aria-label={`People who can see ${board.name}`}>
					{#each board.sees as person (person.id)}
						<li>
							<Avatar name={person.name} color={color(person.id)} picture={picture(person.id)} />
							<span class="name">
								{person.name}{person.id === app.me?.member.id ? ' (you)' : ''}
							</span>
							{#if person.id === board.owner_id}<span class="owner">owner</span>{/if}
						</li>
					{/each}
				</ul>
			</section>
		{/each}
	{/if}
{/if}

<style>
	.board {
		margin-top: var(--s4);
		padding: var(--s3) var(--s4);
		background: var(--card);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: var(--s2) var(--s3);
	}

	.head h2 {
		margin: 0;
		font-size: 1.15rem;
	}

	.head h2 a {
		display: inline-flex;
		align-items: center;
		min-height: var(--touch);
	}

	.who {
		display: inline-flex;
		align-items: center;
		min-height: 1.75rem;
		padding: 0 var(--s2);
		border: 1.5px solid var(--line);
		border-radius: var(--radius-s);
		font-size: 0.85rem;
		color: var(--muted);
		background: var(--card);
	}

	.people {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s2) var(--s4);
		margin: var(--s2) 0 0;
		padding: 0;
		list-style: none;
	}

	.people li {
		display: inline-flex;
		align-items: center;
		gap: var(--s2);
		min-height: var(--touch);
	}

	.owner {
		font-size: 0.85rem;
		color: var(--muted);
		border: 1.5px solid var(--line);
		border-radius: var(--radius-s);
		padding: 0 var(--s2);
	}
</style>
