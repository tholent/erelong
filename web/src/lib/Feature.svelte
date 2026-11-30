<script lang="ts">
	import type { Snippet } from 'svelte';
	import { app } from '#lib/app.svelte.ts';
	import { isOn } from '#lib/features.ts';

	let { name, children }: { name: string; children: Snippet } = $props();
</script>

{#if isOn(app.features, name)}
	{@render children()}
{/if}
