/** Feature switches (ADR-014): the server says which are on; anything it does not name is off. */
export type Features = Record<string, boolean>;

export function isOn(features: Features, name: string): boolean {
	return features[name] === true;
}
