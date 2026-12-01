// Runs before the page is drawn, so a person who chose dark never sees a flash of light.
// It reads the same key as src/lib/appearance.ts (MODE_KEY); the app takes over once it starts.
(function () {
	try {
		var mode = localStorage.getItem('erelong.mode');
		var dark = mode === 'dark' || (mode !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches);
		document.documentElement.dataset.theme = dark ? 'dark' : 'light';
	} catch (error) {
		// no storage: app.css follows the device by itself
	}
})();
