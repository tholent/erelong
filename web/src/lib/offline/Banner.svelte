<script lang="ts">
	import { app } from '#lib/app.svelte.ts';
	import { isOn } from '#lib/features.ts';
	import { dismissUnsent } from './index.ts';

	// Only while signed in with the `offline` switch on; otherwise it is not there at all.
	const active = $derived(isOn(app.features, 'offline') && app.phase === 'signed-in');
	const noSignal = $derived(app.signal === 'none');
</script>

{#if active && (noSignal || app.waiting > 0 || app.unsent > 0)}
	<div class="strip" role="status">
		{#if noSignal}<p>No signal. You can still tick items on a trip.</p>{/if}
		{#if app.waiting > 0}<p class="small">{app.waiting} waiting to send</p>{/if}
		{#if app.unsent > 0}
			<p class="small">
				{app.unsent === 1 ? '1 tick' : `${app.unsent} ticks`} could not be sent.
				<button type="button" class="quiet" onclick={dismissUnsent}>OK</button>
			</p>
		{/if}
	</div>
{/if}

<style>
	.strip {
		margin: 0 0 var(--s3);
		padding: var(--s2) var(--s3);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		background: var(--card);
		color: var(--muted);
	}

	p {
		margin: 0;
	}

	.small {
		font-size: 0.9rem;
	}
</style>
