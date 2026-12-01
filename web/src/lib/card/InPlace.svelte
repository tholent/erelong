<script lang="ts">
	let {
		value,
		label,
		onsave,
		maxlength = 200,
		struck = false
	}: {
		value: string;
		/** What it is, in a word: "Title", "Item". Names the field and the button that opens it. */
		label: string;
		/** Called with the new, trimmed text; never with empty text or the same text. */
		onsave: (text: string) => void;
		maxlength?: number;
		/** Draw the words struck through, as a finished thing. */
		struck?: boolean;
	} = $props();

	// What is being typed, or null when nobody is editing. It is kept here, not in `value`, so a
	// fresh copy arriving from the server while you type does not replace your words.
	let draft = $state<string | null>(null);
	let input = $state<HTMLInputElement>();

	$effect(() => {
		input?.focus();
		input?.select();
	});

	function finish(save: boolean) {
		const text = draft?.trim() ?? '';
		draft = null;
		if (save && text !== '' && text !== value) onsave(text);
	}

	function key(event: KeyboardEvent) {
		if (event.key === 'Enter') {
			event.preventDefault();
			finish(true);
		} else if (event.key === 'Escape') {
			event.preventDefault();
			finish(false);
		}
	}
</script>

{#if draft === null}
	<button type="button" class="edit" class:struck aria-label="Edit {label.toLowerCase()}: {value}" onclick={() => (draft = value)}>
		{value}
	</button>
{:else}
	<input
		type="text"
		aria-label={label}
		{maxlength}
		bind:this={input}
		bind:value={draft}
		onkeydown={key}
		onblur={() => draft !== null && finish(true)}
	/>
{/if}

<style>
	.edit {
		display: block;
		width: 100%;
		min-height: var(--touch);
		justify-content: flex-start;
		padding: var(--s1) var(--s2);
		border: 1.5px solid transparent;
		background: transparent;
		color: inherit;
		font: inherit;
		font-weight: inherit;
		text-align: left;
		overflow-wrap: anywhere;
	}

	.edit:hover {
		border-color: var(--line);
	}

	.struck {
		color: var(--muted);
		text-decoration: line-through;
		text-decoration-thickness: 1.5px;
	}

	input {
		font-weight: inherit;
	}
</style>
