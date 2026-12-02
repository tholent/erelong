<script lang="ts">
	import { isPersonColor, type PersonColor } from '#lib/look.ts';

	let {
		name,
		color,
		size = '1.75rem',
		picture = null
	}: {
		name: string;
		/** One of the eight person colours; anything else is drawn as stone. */
		color?: PersonColor | string;
		/** Any CSS length. */
		size?: string;
		/** The address of the person's picture (ADR-024). It fills the circle; without one, or when it will not load, the initial and colour show. */
		picture?: string | null;
	} = $props();

	const initial = $derived([...name.trim()][0]?.toUpperCase() ?? '?');
	const tone = $derived(isPersonColor(color) ? color : 'stone');

	// The address that failed to load, so a new picture is tried afresh.
	let failed = $state<string | null>(null);
	const showPicture = $derived(picture && failed !== picture ? picture : null);
</script>

<span class="avatar pc-{tone}" role="img" aria-label={name} style:--size={size}
	>{#if showPicture}<img src={showPicture} alt="" draggable="false" onerror={() => (failed = showPicture)} />{:else}{initial}{/if}</span
>

<style>
	.avatar {
		display: inline-grid;
		place-items: center;
		flex: none;
		width: var(--size);
		height: var(--size);
		border-radius: 50%;
		background: var(--pbg);
		color: var(--pfg);
		border: 1.5px solid color-mix(in srgb, var(--pfg) 35%, var(--pbg));
		font-size: calc(var(--size) * 0.46);
		font-weight: 600;
		line-height: 1;
		user-select: none;
		overflow: hidden;
	}

	img {
		display: block;
		width: 100%;
		height: 100%;
		object-fit: cover;
	}
</style>
