<script lang="ts">
	import { page } from '$app/state';
	import { app } from '#lib/app.svelte.ts';
	import BoardView from '#lib/board/BoardView.svelte';
	import Feature from '#lib/Feature.svelte';
	import { isOn } from '#lib/features.ts';
</script>

<Feature name="boards">
	<!-- A new board is a new screen: nothing of the last one is kept. -->
	{#key page.params.id}
		<BoardView id={page.params.id ?? ''} />
	{/key}
</Feature>

{#if !isOn(app.features, 'boards')}
	<div class="notice">
		<h1>Boards are not available</h1>
		<p>This part of erelong has not been switched on.</p>
		<a class="button quiet" href="/">Back home</a>
	</div>
{/if}
