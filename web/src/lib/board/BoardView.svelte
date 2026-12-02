<script lang="ts">
	import { onMount } from 'svelte';
	import { describe, type BoardView, type Card, type CardType, type Column } from '#lib/api.ts';
	import { app } from '#lib/app.svelte.ts';
	import { isOn } from '#lib/features.ts';
	import { liveRefetch } from '#lib/liveRefetch.ts';
	import CardTile from './CardTile.svelte';
	import ChecklistList from './ChecklistList.svelte';
	import { dropIndex } from './helpers.ts';
	import { BoardModel } from './model.svelte.ts';

	let { id }: { id: string } = $props();

	const cardsOn = isOn(app.features, 'cards');
	// A trip is a grocery run; it can be added only when `trips` is on too.
	const tripsOn = cardsOn && isOn(app.features, 'trips');
	// The screens of the `views` switch: your own view, the cards you hid, the done list; and `sharing`'s link.
	const viewsOn = cardsOn && isOn(app.features, 'views');
	const sharingOn = isOn(app.features, 'sharing');
	// svelte-ignore state_referenced_locally
	const model = new BoardModel(id, cardsOn);

	// A phone is narrower than 48rem: one column at a time, with tabs.
	const query = typeof matchMedia === 'function' ? matchMedia('(max-width: 47.99rem)') : null;
	let narrow = $state(query?.matches ?? false);

	let tab = $state('');
	let menuFor = $state<string | null>(null);
	let adding = $state<string | null>(null);
	// What the open "Add" field makes.
	let kind = $state<CardType>('task');
	let titles = $state<Record<string, string>>({});
	let addError = $state('');
	let dragging = $state<string | null>(null);
	let over = $state<{ column: string; index: number } | null>(null);
	let managing = $state(false);
	let newColumn = $state('');
	let renaming = $state<Record<string, string>>({});
	let manageError = $state('');

	const board = $derived(model.board);
	const me = $derived(app.me?.member);
	const canEdit = $derived(!!board && (board.mine || me?.role === 'adult'));
	const checklist = $derived(board?.view === 'checklist');
	const shown = $derived(
		narrow && !checklist
			? model.columns.filter((column) => column.id === (tab || model.columns[0]?.id))
			: model.columns
	);
	// The checklist of the `views` switch holds what is still open, in column order.
	const openCards = $derived(
		model.columns.flatMap((column) => (column.is_done ? [] : model.cardsIn(column)))
	);
	const columnName = (columnId: string) =>
		model.columns.find((column) => column.id === columnId)?.name ?? '';
	const everything = $derived<Card[]>([
		...model.columns.flatMap((column) => (column.is_done ? [] : model.cardsIn(column))),
		...model.done
	]);

	onMount(() => {
		const change = (event: MediaQueryListEvent) => (narrow = event.matches);
		query?.addEventListener('change', change);
		void model.load();
		return () => query?.removeEventListener('change', change);
	});

	// A server event only means "look again": the board asks, and never reads the event.
	$effect(() => {
		const channel = app.channel;
		if (!channel) return;
		return liveRefetch(channel, ['board.', 'column.', 'card.', 'item.', 'checklist.'], () =>
			model.load()
		);
	});

	const targetsFor = (card: Card) => model.columns.filter((column) => column.id !== card.column_id);
	const toggle = (card: string, open: boolean) => (menuFor = open ? card : menuFor === card ? null : menuFor);

	function finish(card: Card) {
		menuFor = null;
		void model.finish(card);
	}

	function moveTo(card: Card, column: Column) {
		menuFor = null;
		void model.move(card, column);
	}

	async function addCard(event: SubmitEvent, column: Column | undefined) {
		event.preventDefault();
		const key = column?.id ?? '';
		const title = (titles[key] ?? '').trim();
		if (!title) return;
		addError = '';
		try {
			await model.addCard(column, title, kind === 'trip' ? 'trip' : undefined);
			titles[key] = '';
		} catch (problem) {
			addError = describe(problem);
		}
	}

	function stopAdding(event: KeyboardEvent) {
		if (event.key === 'Escape') adding = null;
	}

	function startAdding(key: string, type: CardType) {
		kind = type;
		adding = key;
	}

	// Open the "Add a card" field with the cursor in it.
	const focusFirst = (node: HTMLElement) => node.focus();

	// ---- dragging, on a wide screen ----
	function start(event: DragEvent, card: Card) {
		menuFor = null;
		dragging = card.id;
		if (event.dataTransfer) {
			event.dataTransfer.effectAllowed = 'move';
			event.dataTransfer.setData('text/plain', card.id);
		}
	}

	function end() {
		dragging = null;
		over = null;
	}

	function hover(event: DragEvent, column: Column) {
		if (!dragging) return;
		event.preventDefault();
		if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
		const columnBox = event.currentTarget as HTMLElement;
		const middles = [...columnBox.querySelectorAll<HTMLElement>('[data-card]')]
			.filter((node) => node.dataset.card !== dragging)
			.map((node) => {
				const box = node.getBoundingClientRect();
				return box.top + box.height / 2;
			});
		over = { column: column.id, index: dropIndex(middles, event.clientY) };
	}

	function leave(event: DragEvent) {
		const to = event.relatedTarget as Node | null;
		if (!to || !(event.currentTarget as HTMLElement).contains(to)) over = null;
	}

	function drop(event: DragEvent, column: Column) {
		event.preventDefault();
		const card = everything.find((one) => one.id === dragging);
		const index = over?.column === column.id ? over.index : undefined;
		end();
		if (!card) return;
		// The done column is newest first, so a card there has no place to choose.
		if (column.is_done && card.status === 'done') return;
		menuFor = null;
		void model.move(card, column, column.is_done ? undefined : index);
	}

	// The slot is the line a dragged card will land on; its place counts the other cards only.
	const slotAt = (column: Column) => (over?.column === column.id ? over.index : -1);

	const others = (cards: Card[], i: number) => {
		const lifted = cards.findIndex((one) => one.id === dragging);
		return lifted !== -1 && lifted < i ? i - 1 : i;
	};

	// ---- columns ----
	async function manage(work: () => Promise<void>) {
		manageError = '';
		try {
			await work();
		} catch (problem) {
			manageError = describe(problem);
		}
	}

	const makeColumn = (event: SubmitEvent) => {
		event.preventDefault();
		const name = newColumn.trim();
		if (!name) return;
		return manage(async () => {
			await model.addColumn(name);
			newColumn = '';
		});
	};

	const rename = (event: SubmitEvent, column: Column) => {
		event.preventDefault();
		const name = (renaming[column.id] ?? column.name).trim();
		if (!name || name === column.name) return;
		return manage(() => model.renameColumn(column, name));
	};

	// The choice is the server's to keep: if it did not go through, the buttons say what is really chosen.
	let viewBox = $state<HTMLElement>();
	async function chooseView(view: BoardView | null) {
		await model.chooseView(view, viewsOn);
		for (const input of viewBox?.querySelectorAll<HTMLInputElement>('input[name="view"]') ?? []) {
			input.checked = input.value === model.board?.view;
		}
	}

</script>

<svelte:head><title>{board ? `${board.name} · erelong` : 'Board · erelong'}</title></svelte:head>

<p><a href="/boards">← Boards</a></p>

{#if model.phase === 'loading'}
	<p class="hint">Loading…</p>
{:else if model.phase === 'missing'}
	<div class="notice">
		<h1>No such board</h1>
		<p>This board is not here, or you cannot see it.</p>
		<a class="button quiet" href="/boards">Back to your boards</a>
	</div>
{:else if model.phase === 'error' || !board}
	<p class="error" role="alert">{model.problem}</p>
	<button class="quiet" onclick={() => model.load()}>Try again</button>
{:else}
	<div class="head">
		<h1>{board.name}</h1>
		<span class="who">{board.label}</span>
		{#if sharingOn}<a class="small" href={`/sharing#board-${board.id}`}>Who can see this</a>{/if}
	</div>

	<div class="tools row">
		<fieldset class="seg-group" bind:this={viewBox}>
			<legend class="sr-only">View</legend>
			<div class="seg">
				{#each [['cards', 'Cards'], ['checklist', 'Checklist']] as const as [value, name] (value)}
					<label>
						<input
							type="radio"
							name="view"
							{value}
							checked={board.view === value}
							onchange={() => chooseView(value)}
						/>
						<span>{name}</span>
					</label>
				{/each}
			</div>
		</fieldset>
		{#if canEdit}
			<button class="quiet" aria-expanded={managing} onclick={() => (managing = !managing)}>
				Edit columns
			</button>
		{/if}
	</div>

	{#if viewsOn}
		<div class="tools row">
			<label class="choice">
				<input
					type="checkbox"
					checked={model.showHidden}
					onchange={(event) => model.setShowHidden(event.currentTarget.checked)}
				/>
				Show cards I hid
			</label>
			<button class="quiet" onclick={() => chooseView(null)}>Use the board’s own view</button>
			<a class="button quiet" href={`/boards/${board.id}/done`}>Done list</a>
		</div>
	{/if}

	{#if model.problem}<p class="error" role="alert">{model.problem}</p>{/if}

	{#if managing && canEdit}
		<section class="notice manage" aria-labelledby="columns-heading">
			<h2 id="columns-heading">Columns</h2>
			{#each model.columns as column (column.id)}
				<form class="row" onsubmit={(event) => rename(event, column)}>
					<label class="sr-only" for={`rename-${column.id}`}>Name of the column “{column.name}”</label>
					<input
						id={`rename-${column.id}`}
						type="text"
						required
						maxlength="100"
						value={renaming[column.id] ?? column.name}
						oninput={(event) => (renaming[column.id] = event.currentTarget.value)}
					/>
					<button class="quiet" type="submit">Rename</button>
				</form>
			{/each}
			<form class="row" onsubmit={makeColumn}>
				<label class="sr-only" for="new-column">Name for a new column</label>
				<input id="new-column" type="text" required maxlength="100" placeholder="New column" bind:value={newColumn} />
				<button type="submit">Add a column</button>
			</form>
			{#if manageError}<p class="error" role="alert">{manageError}</p>{/if}
		</section>
	{/if}

	{#if checklist && viewsOn}
		<div class="well single">
			<ChecklistList
				cards={openCards}
				boardId={board.id}
				{columnName}
				tz={me?.tz ?? 'UTC'}
				onfinish={finish}
			/>
			{#if cardsOn}
				{@render adder(undefined)}
			{/if}
		</div>
	{:else if checklist}
		<!-- The checklist view: every card in one list, with the circle to finish it. -->
		<div class="well single">
			<ul class="stack">
				{#each everything as card (card.id)}
					<CardTile
						{card}
						boardId={board.id}
						people={(personId) => model.person(personId)}
						targets={[]}
						{narrow}
						menuOpen={false}
						fresh={model.fresh === card.id}
						movable={false}
						onfinish={() => finish(card)}
						onmove={() => {}}
						ontoggle={() => {}}
						ondragstart={() => {}}
						ondragend={() => {}}
					/>
				{:else}
					<li class="empty hint">Nothing here yet.</li>
				{/each}
			</ul>
			{#if cardsOn}
				{@render adder(undefined)}
			{/if}
		</div>
	{:else}
		{#if narrow}
			<div class="tabs" role="tablist" aria-label="Columns">
				{#each model.columns as column (column.id)}
					{@const selected = column.id === (tab || model.columns[0]?.id)}
					<button
						class="plain"
						role="tab"
						aria-selected={selected}
						onclick={() => {
							tab = column.id;
							menuFor = null;
						}}
					>
						{column.name}
						{model.cardsIn(column).length}{column.is_done && model.moreDone ? '+' : ''}
					</button>
				{/each}
			</div>
		{/if}
		<div class="cols" class:narrow class:dragging={dragging !== null} style:--count={model.columns.length}>
			{#each shown as column (column.id)}
				{@const cards = model.cardsIn(column)}
				{@const slot = slotAt(column)}
				<!-- The whole column takes the drop, so the empty space under the cards counts as the end of it. -->
				<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
				<section
					class="col"
					class:target={dragging !== null && over?.column === column.id}
					aria-label={column.name}
					ondragover={(event) => hover(event, column)}
					ondragleave={leave}
					ondrop={(event) => drop(event, column)}
				>
					{#if !narrow}
						<header>
							<h2>{column.name}</h2>
							<span>{cards.length}{column.is_done && model.moreDone ? '+' : ''}</span>
						</header>
					{/if}
					<ul class="stack">
						{#each cards as card, i (card.id)}
							{#if slot === others(cards, i) && card.id !== dragging}
								<li class="slot" aria-hidden="true"></li>
							{/if}
							<CardTile
								{card}
								boardId={board.id}
								people={(personId) => model.person(personId)}
								targets={targetsFor(card)}
								{narrow}
								menuOpen={menuFor === card.id}
								fresh={model.fresh === card.id}
								lifted={dragging === card.id}
								onfinish={() => finish(card)}
								onmove={(to) => moveTo(card, to)}
								ontoggle={(open) => toggle(card.id, open)}
								ondragstart={(event) => start(event, card)}
								ondragend={end}
							/>
						{:else}
							{#if slot === 0}<li class="slot" aria-hidden="true"></li>{/if}
							<li class="empty hint">{column.is_done ? 'Nothing finished yet.' : 'Nothing here.'}</li>
						{/each}
						{#if cards.length > 0 && slot === cards.length - (cards.some((one) => one.id === dragging) ? 1 : 0)}
							<li class="slot" aria-hidden="true"></li>
						{/if}
					</ul>
					{#if cardsOn && !column.is_done}
						{@render adder(column)}
					{/if}
				</section>
			{/each}
		</div>
	{/if}

	<p class="payoff" role="status" aria-live="polite">{model.payoff}</p>
{/if}

{#snippet adder(column: Column | undefined)}
	{@const key = column?.id ?? ''}
	{#if adding === key}
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<form class="adder" onsubmit={(event) => addCard(event, column)} onkeydown={stopAdding}>
			<label class="sr-only" for={`add-${key || 'list'}`}>Title of the new {kind === 'trip' ? 'trip' : 'card'}{column ? ` in ${column.name}` : ''}</label>
			<input
				id={`add-${key || 'list'}`}
				type="text"
				required
				maxlength="200"
				placeholder={kind === 'trip' ? 'Name of the trip' : 'Title'}
				autocomplete="off"
				use:focusFirst
				bind:value={titles[key]}
			/>
			<div class="row">
				<button type="submit">Add</button>
				<button type="button" class="quiet" onclick={() => (adding = null)}>Done adding</button>
			</div>
			{#if addError}<p class="error" role="alert">{addError}</p>{/if}
		</form>
	{:else}
		<div class="addrow">
			<button class="quiet addcard" onclick={() => startAdding(key, 'task')}>
				+ Add a card<span class="sr-only">{column ? ` to ${column.name}` : ''}</span>
			</button>
			{#if tripsOn}
				<button class="quiet addcard" onclick={() => startAdding(key, 'trip')}>
					+ Add a trip<span class="sr-only">{column ? ` to ${column.name}` : ''}</span>
				</button>
			{/if}
		</div>
	{/if}
{/snippet}

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: var(--s2) var(--s3);
		margin-bottom: var(--s3);
	}

	.head h1 {
		margin: 0;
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
		white-space: nowrap;
	}

	.tools {
		justify-content: space-between;
		margin-bottom: var(--s3);
	}

	.small {
		display: inline-flex;
		align-items: center;
		min-height: var(--touch);
		font-size: 0.9rem;
	}

	.choice {
		display: inline-flex;
		align-items: center;
		gap: var(--s2);
		min-height: var(--touch);
		margin: 0;
		font-weight: 400;
	}

	.choice input {
		width: 1.25rem;
		height: 1.25rem;
	}

	.seg-group {
		border: 0;
		margin: 0;
		padding: 0;
		min-width: 0;
	}

	.manage {
		margin-bottom: var(--s4);
		display: grid;
		gap: var(--s2);
	}

	.manage input {
		flex: 1;
		min-width: 10rem;
	}

	.tabs {
		display: flex;
		gap: var(--s1);
		margin-bottom: var(--s3);
	}

	.tabs button {
		flex: 1;
		min-width: 0;
		padding: var(--s2) var(--s1);
		background: transparent;
		color: var(--muted);
		border-color: var(--line);
		font-weight: 600;
		overflow-wrap: anywhere;
	}

	.tabs button[aria-selected='true'] {
		background: var(--well);
		color: var(--ink);
		border-color: var(--edge);
	}

	.cols {
		display: grid;
		grid-template-columns: repeat(var(--count), minmax(13rem, 1fr));
		gap: var(--s3);
		overflow-x: auto;
		padding-bottom: var(--s2);
	}

	.cols.narrow {
		grid-template-columns: 1fr;
		overflow: visible;
	}

	/* While a card is held, even a short column is a roomy target with space under its cards. */
	.cols.dragging .col {
		min-height: 14rem;
	}

	.col,
	.well {
		background: var(--well);
		border-radius: var(--radius);
		padding: var(--s3);
		min-width: 0;
	}

	.cols.narrow .col {
		background: transparent;
		padding: 0;
	}

	.col > header {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		margin-bottom: var(--s3);
	}

	.col > header h2 {
		margin: 0;
		font-size: 1.05rem;
	}

	.col > header span {
		color: var(--muted);
		font-size: 0.9rem;
	}

	.stack {
		display: grid;
		gap: var(--s2);
		margin: 0;
		padding: 0;
		list-style: none;
		min-height: 2.75rem;
		border-radius: var(--radius);
	}

	.col.target {
		outline: 2px dashed var(--accent);
		outline-offset: 3px;
	}

	.slot {
		height: 0.25rem;
		border-radius: 2px;
		background: var(--accent);
	}

	.empty {
		padding: var(--s2) var(--s1);
		list-style: none;
	}

	.addrow,
	.adder {
		margin-top: var(--s2);
	}

	.addrow {
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1);
	}

	.addcard {
		flex: 1 1 auto;
		justify-content: flex-start;
	}

	.adder {
		display: grid;
		gap: var(--s2);
	}

	.payoff {
		min-height: 1.6rem;
		margin: var(--s3) 0 0;
		font-size: 0.95rem;
		color: var(--accent);
		font-weight: 600;
	}

	.plain {
		background: transparent;
	}
</style>
