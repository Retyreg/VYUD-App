import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [sveltekit()],
	server: {
		// Local dev: the frontend calls relative /api/* paths. In production Nginx
		// proxies these to the FastAPI backend (same origin); locally we proxy to
		// the backend dev server so `npm run dev` reaches it without CORS.
		proxy: {
			'/api': {
				target: process.env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
				changeOrigin: true
			}
		}
	}
});
