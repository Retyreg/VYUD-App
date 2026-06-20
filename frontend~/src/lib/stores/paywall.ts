import { writable } from 'svelte/store';

export type CreditPackage = {
	id: string;
	title: string;
	credits: number;
	stars: number;
	description?: string;
};

// Holds the packages to show in the global paywall modal, or null when hidden.
// Written by the shared API layer (api.ts) on HTTP 402; read by PaywallModal.svelte.
export const paywallPackages = writable<CreditPackage[] | null>(null);

export function openPaywall(packages: CreditPackage[]) {
	paywallPackages.set(packages);
}

export function closePaywall() {
	paywallPackages.set(null);
}
