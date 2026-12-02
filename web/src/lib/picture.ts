/** Checks a chosen picture in the browser before it is sent (ADR-024). The server checks again. */

/** The same limit the server holds to: 1 MiB. */
export const MAX_PICTURE_BYTES = 1024 * 1024;
export const PICTURE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const;

export const TOO_BIG = 'That picture is too big. Choose one under 1 MB.';
export const NOT_A_PICTURE = 'That is not a picture erelong can use. Choose a JPEG, PNG or WebP picture.';

/** The side of the square a too-big photo is cut down to; the server makes its own 256 from it. */
const SHRUNK_SIDE = 512;

/**
 * Draws a picture smaller: its middle square, at 512 by 512, as a JPEG. Phone photos are several
 * megabytes, so without this nearly every one would be "too big". Redrawing also leaves behind
 * where the photo was taken. Returns null where the browser cannot do it.
 */
export async function shrink(file: Blob): Promise<Blob | null> {
	try {
		const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
		const side = Math.min(bitmap.width, bitmap.height);
		const canvas = document.createElement('canvas');
		canvas.width = canvas.height = SHRUNK_SIDE;
		const context = canvas.getContext('2d');
		if (!context) return null;
		context.drawImage(
			bitmap,
			(bitmap.width - side) / 2,
			(bitmap.height - side) / 2,
			side,
			side,
			0,
			0,
			SHRUNK_SIDE,
			SHRUNK_SIDE
		);
		bitmap.close();
		return await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/jpeg', 0.85));
	} catch {
		return null;
	}
}

/** What to send, or the plain words for why the picture cannot be used. */
export async function prepare(
	file: File,
	shrinker: (file: Blob) => Promise<Blob | null> = shrink
): Promise<{ send: Blob } | { problem: string }> {
	if (!(PICTURE_TYPES as readonly string[]).includes(file.type)) return { problem: NOT_A_PICTURE };
	if (file.size <= MAX_PICTURE_BYTES) return { send: file };
	const smaller = await shrinker(file);
	if (smaller && smaller.size > 0 && smaller.size <= MAX_PICTURE_BYTES) return { send: smaller };
	return { problem: TOO_BIG };
}
