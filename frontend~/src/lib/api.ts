import { goto } from '$app/navigation';
import { browser } from '$app/environment';
import { openPaywall } from '$lib/stores/paywall';
import { refreshBalance } from '$lib/stores/credits';

export function getToken(): string | null {
	if (!browser) return null;
	return localStorage.getItem('access_token');
}

export function isTokenExpired(token: string): boolean {
	try {
		const payload = JSON.parse(atob(token.split('.')[1]));
		return payload.exp * 1000 < Date.now();
	} catch {
		return true;
	}
}

export function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
	const token = getToken();
	const h: Record<string, string> = { 'Content-Type': 'application/json', ...extra };
	if (token) h['Authorization'] = `Bearer ${token}`;
	return h;
}

export async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
	if (browser) {
		const token = getToken();
		if (token && isTokenExpired(token)) {
			localStorage.removeItem('access_token');
			goto('/login');
			throw new Error('Session expired. Please log in again.');
		}
	}

	const res = await fetch(url, {
		...options,
		headers: { ...authHeaders(), ...(options.headers as Record<string, string> || {}) }
	});

	if (res.status === 401 && browser) {
		localStorage.removeItem('access_token');
		goto('/login');
		throw new Error('Session expired. Please log in again.');
	}

	// Global paywall: a 402 with an insufficient_credits body opens the modal.
	// We inspect a clone so the caller can still read the original body.
	if (res.status === 402 && browser) {
		try {
			const body = await res.clone().json();
			// FastAPI wraps HTTPException(detail=...) as { detail: {...} }.
			const payload = body?.error ? body : body?.detail;
			if (payload?.error === 'insufficient_credits' && Array.isArray(payload.packages)) {
				openPaywall(payload.packages);
			}
		} catch {
			/* not a JSON paywall body — leave to the caller */
		}
	}

	// A successful mutation may have consumed credits (generate, publish,
	// schedule…), so refresh the header badge. Cheap and keeps the count honest.
	if (browser && res.ok && (options.method ?? 'GET').toUpperCase() !== 'GET') {
		void refreshBalance();
	}

	return res;
}
