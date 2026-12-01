<script lang="ts">
	import { isPersonColor, type PersonColor } from '#lib/look.ts';

	let {
		name,
		color,
		size = '1.75rem'
	}: {
		name: string;
		/** One of the eight person colours; anything else is drawn as stone. */
		color?: PersonColor | string;
		/** Any CSS length. */
		size?: string;
		/** Reserved: a picture's address. Pictures come in stage 4 (ADR-024); nothing draws it yet. */
		picture?: string;
	} = $props();

	const initial = $derived([...name.trim()][0]?.toUpperCase() ?? '?');
	const tone = $derived(isPersonColor(color) ? color : 'stone');
</script>

<span class="avatar pc-{tone}" role="img" aria-label={name} style:--size={size}>{initial}</span>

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
	}
</style>
