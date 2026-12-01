<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import favicon from '#lib/assets/favicon.svg';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { app } from '#lib/app.svelte.ts';
	import { showLook } from '#lib/appearance.ts';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	const open = ['/login', '/setup', '/join'];

	onMount(() => {
		void app.load();
	});

	// Put the person's look on the page (and keep following the device when they chose auto).
	// theme-init.js has already set light or dark before the first paint.
	$effect(() => {
		app.rememberMode();
		return showLook(app.look);
	});

	// Send people where they belong: setup before anyone exists, the login page before signing in.
	$effect(() => {
		const path = page.url.pathname;
		const here = open.includes(path);
		if (app.phase === 'needs-setup' && path !== '/setup') void goto('/setup', { replaceState: true });
		else if (app.phase === 'signed-out' && !here) void goto('/login', { replaceState: true });
		else if (app.phase === 'signed-in' && here) void goto('/', { replaceState: true });
		else if (app.phase === 'signed-out' && path === '/setup') void goto('/login', { replaceState: true });
	});
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
	<title>erelong</title>
</svelte:head>

<main>
	<header>
		<a class="wordmark" href="/">erelong</a>
	</header>
	{#if app.phase === 'loading'}
		<p class="hint">Loading…</p>
	{:else if app.phase === 'unreachable'}
		<div class="notice">
			<h1>Cannot reach the server</h1>
			<p>erelong could not be loaded. Check that the server is running, then try again.</p>
			<button onclick={() => location.reload()}>Try again</button>
		</div>
	{:else}
		{@render children()}
	{/if}
</main>

<style>
	main {
		max-width: 38rem;
		margin: 0 auto;
		padding: 1rem 1rem 4rem;
	}

	header {
		padding: 0.5rem 0 1.5rem;
	}

	.wordmark {
		font-family: var(--serif);
		font-size: 1.5rem;
		font-weight: 600;
		color: var(--ink);
		text-decoration: none;
		letter-spacing: 0.01em;
	}
</style>
