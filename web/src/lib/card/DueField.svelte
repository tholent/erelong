<script lang="ts">
	import { dueChip, dueFields, dueToUtc } from './due.ts';

	let {
		due,
		tz,
		onchange
	}: {
		/** The due moment in UTC, or null. */
		due: string | null;
		/** The person's own time zone: the date and time are on their clock. */
		tz: string;
		/** Saves a new due moment (UTC), or null to clear it. Resolves when the server has answered. */
		onchange: (utc: string | null) => Promise<unknown>;
	} = $props();

	// What is being typed. Kept apart from the saved value so a fresh copy from the server does
	// not replace it; cleared once it is saved.
	let dateDraft = $state<string | null>(null);
	let timeDraft = $state<string | null>(null);
	let problem = $state('');

	const saved = $derived(due ? dueFields(due, tz) : { date: '', time: '' });
	const date = $derived(dateDraft ?? saved.date);
	const time = $derived(timeDraft ?? saved.time);
	const chip = $derived(dueChip(due, tz));

	async function save(nextDate: string, nextTime: string) {
		problem = '';
		if (nextDate === '') {
			if (nextTime !== '') {
				problem = 'Choose a date first.';
				return;
			}
			await send(null);
			return;
		}
		const utc = dueToUtc(nextDate, nextTime, tz);
		if (utc === null) {
			problem = 'That is not a date and time erelong can use.';
			return;
		}
		await send(utc);
	}

	async function send(utc: string | null) {
		await onchange(utc);
		dateDraft = null;
		timeDraft = null;
	}

	function clear() {
		problem = '';
		void send(null);
	}
</script>

<div class="due">
	<div class="field">
		<label for="due-date">Date</label>
		<input
			id="due-date"
			type="date"
			value={date}
			oninput={(event) => (dateDraft = event.currentTarget.value)}
			onchange={(event) => save(event.currentTarget.value, time)}
		/>
	</div>
	<div class="field">
		<label for="due-time">Time (optional)</label>
		<input
			id="due-time"
			type="time"
			value={time}
			oninput={(event) => (timeDraft = event.currentTarget.value)}
			onchange={(event) => save(date, event.currentTarget.value)}
		/>
	</div>
	{#if due}
		<button type="button" class="quiet" onclick={clear}>Clear</button>
	{/if}
	{#if chip}<span class="chip {chip.state}">{chip.text}</span>{/if}
</div>
<p class="hint">
	On your clock ({tz}). With no time, it is due at the end of that day.
</p>
{#if problem}<p class="error" role="alert">{problem}</p>{/if}

<style>
	.due {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: var(--s3);
	}

	.due .field {
		margin: 0;
	}

	input[type='date'],
	input[type='time'] {
		min-height: var(--touch);
		padding: var(--s2) var(--s3);
		border: 1.5px solid var(--edge);
		border-radius: var(--radius);
		background: var(--card);
		color: var(--ink);
		font: inherit;
	}

	.chip {
		display: inline-flex;
		align-items: center;
		min-height: 1.75rem;
		padding: 0 var(--s2);
		border-radius: var(--radius-s);
		background: var(--well);
		color: var(--ink);
		font-size: 0.9rem;
	}

	.chip.soon {
		background: var(--soon-bg);
		color: var(--soon);
		font-weight: 600;
	}

	.chip.overdue {
		background: var(--danger-bg);
		color: var(--danger);
		font-weight: 600;
	}
</style>
