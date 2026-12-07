// Safe client-side analytics (GA4 + Yandex.Metrika).
// SSR-safe and AdBlock-safe: all calls no-op when counters are absent.

export const GA_ID = 'G-D8W5KPY8V9';
export const YM_ID = 114929355;

declare global {
	interface Window {
		gtag?: (...args: unknown[]) => void;
		ym?: (...args: unknown[]) => void;
	}
}

function enabled(): boolean {
	if (typeof window === 'undefined') return false;
	if (window.location.hostname !== 'publisher.vyud.tech') return false;
	return true;
}

/** SPA page view: GA4 page_view + Yandex hit. */
export function trackPageView(url: string, referer?: string): void {
	if (!enabled()) return;
	if (typeof window.gtag === 'function') {
		const parsed = new URL(url);
		window.gtag('event', 'page_view', {
			page_location: url,
			page_path: parsed.pathname + parsed.search,
			page_title: document.title,
			send_to: GA_ID
		});
	}
	if (typeof window.ym === 'function') {
		window.ym(YM_ID, 'hit', url, {
			title: document.title,
			referer: referer || document.referrer
		});
	}
}

/** Conversion / funnel event: GA4 event + Yandex reachGoal. */
export function trackEvent(name: string, params?: Record<string, unknown>): void {
	if (!enabled()) return;
	if (typeof window.gtag === 'function') {
		window.gtag('event', name, params);
	}
	if (typeof window.ym === 'function') {
		window.ym(YM_ID, 'reachGoal', name, params);
	}
}
