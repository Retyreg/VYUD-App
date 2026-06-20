import { browser } from '$app/environment';
import { apiFetch } from '$lib/api';

// Opens the Telegram bot for the current user using a fresh link-token deep link.
//
// The deep link comes only from POST /api/credits/link-token (never hardcoded).
// We open the window *synchronously* (inside the click gesture) to dodge popup
// blockers, then point it at the deep link once the request resolves.
//
// Returns null on success, or an error message string to surface in the UI.
export async function openBot(): Promise<string | null> {
	if (!browser) return null;

	const win = window.open('', '_blank');

	try {
		const res = await apiFetch('/api/credits/link-token', { method: 'POST' });
		if (!res.ok) {
			win?.close();
			let detail = '';
			try {
				detail = (await res.json())?.detail || '';
			} catch {
				/* ignore */
			}
			return detail || 'Failed to open Telegram. Please try again.';
		}
		const data = await res.json();
		const deepLink: string | null = data?.deep_link ?? null;
		if (!deepLink) {
			win?.close();
			return 'Telegram bot is not configured yet. Please try again later.';
		}
		if (win) win.location.href = deepLink;
		else window.open(deepLink, '_blank');
		return null;
	} catch (e: any) {
		win?.close();
		return e?.message || 'Failed to open Telegram. Please try again.';
	}
}
