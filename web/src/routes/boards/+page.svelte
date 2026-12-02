<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import {
		api,
		describe,
		type Board,
		type BoardKind,
		type Member,
		type Visibility
	} from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import Feature from '#lib/Feature.svelte';
	import { isOn } from '#lib/features.ts';
	import { liveRefetch } from '#lib/liveRefetch.ts';
	import { read } from '#lib/offline/index.ts';

	let boards = $state<Board[]>([]);
	let members = $state<Member[]>([]);
	let loaded = $state(false);
	let error = $state('');
	let showHidden = $state(false);
	let creating = $state<boolean | null>(null);
	let name = $state('');
	let kind = $state<BoardKind>('kanban');
	let visibility = $state<Visibility>('household');
	let sharedWith = $state<string[]>([]);
	let busy = $state(false);
	// Said after hiding or showing a board (the `views` switch).
	let said = $state('');
	const viewsOn = $derived(isOn(app.features, 'views'));

	const shown = $derived(boards.filter((board) => !board.hidden));
	const hidden = $derived(boards.filter((board) => board.hidden));
	// With no boards at all the form is open to begin with; once the person has chosen, it stays as chosen.
	const formOpen = $derived(creating ?? (loaded && boards.length === 0));
	const others = $derived(members.filter((member) => member.id !== app.me?.member.id));

	async function load() {
		try {
			[boards, members] = await Promise.all([read('boards', () => api.boards(true)), read('members', () => api.members())]);
			error = '';
		} catch (problem) {
			error = describe(problem);
		} finally {
			loaded = true;
		}
	}

	onMount(() => {
		if (!isOn(app.features, 'boards')) return;
		void load();
		const channel = app.channel;
		return channel ? liveRefetch(channel, ['board.'], load) : undefined;
	});

	async function create(event: SubmitEvent) {
		event.preventDefault();
		if (visibility === 'shared' && sharedWith.length === 0) {
			error = 'Choose at least one person to share the board with.';
			return;
		}
		busy = true;
		error = '';
		try {
			const made = await api.addBoard({
				name,
				kind,
				visibility,
				shared_with: visibility === 'shared' ? sharedWith : []
			});
			await goto(`/boards/${made.id}`);
		} catch (problem) {
			error = describe(problem);
		} finally {
			busy = false;
		}
	}

	async function hide(board: Board, hide: boolean) {
		error = said = '';
		try {
			const changed = await api.hideBoard(board.id, hide);
			boards = boards.map((one) => (one.id === changed.id ? changed : one));
			if (viewsOn) {
				said = hide
					? `“${board.name}” is hidden. Only you stop seeing it. Everyone else still does.`
					: `“${board.name}” is back on your list.`;
			}
		} catch (problem) {
			error = describe(problem);
		}
	}
</script>

<svelte:head><title>Boards · erelong</title></svelte:head>

<Feature name="boards">
	<p><a href="/">← Home</a></p>
	<h1>Boards</h1>

	{#if isOn(app.features, 'sharing')}
		<p><a class="linkrow" href="/sharing">Who sees what</a></p>
	{/if}

	{#if error}<p class="error" role="alert">{error}</p>{/if}
	{#if said}<p class="hint" role="status">{said}</p>{/if}

	{#if !loaded}
		<p class="hint">Loading…</p>
	{:else}
		{#if boards.length === 0}
			<p>No boards yet.</p>
		{/if}

		{#snippet row(board: Board)}
			<li class="boardrow" class:dim={board.hidden}>
				<a class="open" href={`/boards/${board.id}`}>
					<strong>{board.name}</strong>
					<small>{board.kind === 'lists' ? 'List' : 'Board'}</small>
				</a>
				<span class="who">{board.label}</span>
				<button class="quiet" onclick={() => hide(board, !board.hidden)}>
					{board.hidden ? 'Show again' : 'Hide for me'}
					<span class="sr-only">{board.name}</span>
				</button>
			</li>
		{/snippet}

		{#if shown.length > 0}
			<ul class="boards" aria-label="Your boards">
				{#each shown as board (board.id)}{@render row(board)}{/each}
			</ul>
		{/if}

		<div class="row actions">
			<button aria-expanded={formOpen} onclick={() => (creating = !formOpen)}>New board</button>
			{#if hidden.length > 0}
				<button class="quiet" aria-expanded={showHidden} onclick={() => (showHidden = !showHidden)}>
					{showHidden ? 'Hide hidden boards' : 'Show hidden boards'}
				</button>
			{/if}
		</div>

		{#if showHidden && hidden.length > 0}
			<h2>Hidden for you</h2>
			<p class="hint">Only you see this list. Nobody else is told.</p>
			<ul class="boards" aria-label="Hidden boards">
				{#each hidden as board (board.id)}{@render row(board)}{/each}
			</ul>
		{/if}

		{#if formOpen}
			<form class="new" onsubmit={create} aria-labelledby="new-heading">
				<h2 id="new-heading">New board</h2>
				<div class="field">
					<label for="board-name">Name</label>
					<input id="board-name" type="text" required maxlength="100" bind:value={name} />
				</div>
				<fieldset class="field">
					<legend>It is a</legend>
					<div class="seg">
						<label><input type="radio" name="kind" value="kanban" bind:group={kind} /><span>Board</span></label>
						<label><input type="radio" name="kind" value="lists" bind:group={kind} /><span>List</span></label>
					</div>
					<p class="hint">A board has columns to move cards along. A list is one run of things to tick off.</p>
				</fieldset>
				<fieldset class="field">
					<legend>Who can see it</legend>
					<div class="seg">
						<label><input type="radio" name="visibility" value="household" bind:group={visibility} /><span>Everyone</span></label>
						<label><input type="radio" name="visibility" value="private" bind:group={visibility} /><span>Only me</span></label>
						<label><input type="radio" name="visibility" value="shared" bind:group={visibility} /><span>Some people</span></label>
					</div>
				</fieldset>
				{#if visibility === 'shared'}
					<fieldset class="field">
						<legend>Share it with</legend>
						{#each others as member (member.id)}
							<label class="choice">
								<input type="checkbox" value={member.id} bind:group={sharedWith} />
								{member.name}
							</label>
						{:else}
							<p class="hint">There is nobody else in the household yet.</p>
						{/each}
					</fieldset>
				{/if}
				<div class="row">
					<button type="submit" disabled={busy}>Make the board</button>
					{#if boards.length > 0}
						<button type="button" class="quiet" onclick={() => (creating = false)}>Cancel</button>
					{/if}
				</div>
			</form>
		{/if}
	{/if}
</Feature>

{#if !isOn(app.features, 'boards')}
	<div class="notice">
		<h1>Boards are not available</h1>
		<p>This part of erelong has not been switched on.</p>
		<a class="button quiet" href="/">Back home</a>
	</div>
{/if}

<style>
	.boards {
		display: grid;
		gap: var(--s2);
		margin: 0 0 var(--s4);
		padding: 0;
		list-style: none;
	}

	.boardrow {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--s2) var(--s3);
		background: var(--card);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		padding: var(--s2) var(--s4);
		min-height: var(--touch);
	}

	.boardrow.dim {
		opacity: 0.7;
		border-style: dashed;
	}

	.open {
		flex: 1 1 8rem;
		display: block;
		color: var(--ink);
		text-decoration: none;
		padding: var(--s1) 0;
	}

	.open strong {
		font-family: var(--serif);
		font-size: 1.1rem;
		font-weight: 600;
	}

	.open:hover strong {
		text-decoration: underline;
	}

	.linkrow {
		display: inline-flex;
		align-items: center;
		min-height: var(--touch);
	}

	small {
		display: block;
		color: var(--muted);
		font-size: 0.85rem;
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

	.actions {
		margin: var(--s4) 0;
	}

	.new {
		margin-top: var(--s5);
		padding-top: var(--s4);
		border-top: 1px solid var(--line);
	}

	fieldset {
		border: 0;
		padding: 0;
		margin: 0 0 var(--s4);
		min-width: 0;
	}

	legend {
		font-weight: 600;
		padding: 0;
		margin-bottom: var(--s2);
	}

	.choice {
		display: flex;
		align-items: center;
		gap: var(--s2);
		font-weight: 400;
		min-height: var(--touch);
	}

	.choice input {
		width: 1.25rem;
		height: 1.25rem;
	}
</style>
