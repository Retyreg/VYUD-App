import { writable } from 'svelte/store';
import { browser } from '$app/environment';

// Current user's credit balance for the header badge. null = unknown / not yet
// loaded (e.g. logged out), so the badge can hide until we have a real number.
export const creditBalance = writable<number | null>(null);

// Fetch the live balance from the backend and update the store. Kept dependency
// free (reads the token straight from localStorage) so api.ts can import it
// without creating an import cycle. Silent on failure — the badge just won't
// update rather than throwing into unrelated flows.
export async function refreshBalance(): Promise<void> {
	if (!browser) return;
	const token = localStorage.getItem('access_token');
	if (!token) {
		creditBalance.set(null);
		return;
	}
	try {
		const res = await fetch('/api/credits/balance', {
			headers: { Authorization: `Bearer ${token}` }
		});
		if (!res.ok) return;
		const data = await res.json();
		if (typeof data?.balance === 'number') creditBalance.set(data.balance);
	} catch {
		/* ignore — leave the previous value in place */
	}
}
