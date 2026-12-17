const manifest = (() => {
function __memo(fn) {
	let value;
	return () => value ??= (value = fn());
}

return {
	appDir: "_app",
	appPath: "_app",
	assets: new Set(["favicon.svg","logo-mark.svg"]),
	mimeTypes: {".svg":"image/svg+xml"},
	_: {
		client: {"start":"_app/immutable/entry/start.Dsq1IFBG.js","app":"_app/immutable/entry/app.BhSTguFD.js","imports":["_app/immutable/entry/start.Dsq1IFBG.js","_app/immutable/chunks/entry.Cf82s0Cr.js","_app/immutable/chunks/scheduler.CaKPJgHh.js","_app/immutable/chunks/index.BBwjUpsZ.js","_app/immutable/entry/app.BhSTguFD.js","_app/immutable/chunks/scheduler.CaKPJgHh.js","_app/immutable/chunks/index.Y-3JVfFy.js"],"stylesheets":[],"fonts":[],"uses_env_dynamic_public":false},
		nodes: [
			__memo(() => import('./nodes/0.js-BUyrJJc6.js')),
			__memo(() => import('./nodes/1.js-BXVEqGgu.js')),
			__memo(() => import('./nodes/2.js-CLIIIb4L.js')),
			__memo(() => import('./nodes/3.js-BaDv2ReU.js')),
			__memo(() => import('./nodes/4.js-COM9lCv5.js')),
			__memo(() => import('./nodes/5.js-I27Jnhmf.js')),
			__memo(() => import('./nodes/6.js-D_wDOQse.js')),
			__memo(() => import('./nodes/7.js-B8gziTev.js')),
			__memo(() => import('./nodes/8.js-7WmmAUWE.js')),
			__memo(() => import('./nodes/9.js-Cu9ndloT.js')),
			__memo(() => import('./nodes/10.js-BEpKHYMw.js')),
			__memo(() => import('./nodes/11.js-UvaH7KZa.js')),
			__memo(() => import('./nodes/12.js-0cX2GNrI.js'))
		],
		routes: [
			{
				id: "/",
				pattern: /^\/$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 2 },
				endpoint: null
			},
			{
				id: "/analytics",
				pattern: /^\/analytics\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 3 },
				endpoint: null
			},
			{
				id: "/billing",
				pattern: /^\/billing\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 4 },
				endpoint: null
			},
			{
				id: "/calendar",
				pattern: /^\/calendar\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 5 },
				endpoint: null
			},
			{
				id: "/create",
				pattern: /^\/create\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 6 },
				endpoint: null
			},
			{
				id: "/drafts",
				pattern: /^\/drafts\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 7 },
				endpoint: null
			},
			{
				id: "/generate",
				pattern: /^\/generate\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 8 },
				endpoint: null
			},
			{
				id: "/login",
				pattern: /^\/login\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 9 },
				endpoint: null
			},
			{
				id: "/reels",
				pattern: /^\/reels\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 10 },
				endpoint: null
			},
			{
				id: "/register",
				pattern: /^\/register\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 11 },
				endpoint: null
			},
			{
				id: "/settings",
				pattern: /^\/settings\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 12 },
				endpoint: null
			}
		],
		matchers: async () => {
			
			return {  };
		},
		server_assets: {}
	}
}
})();

export { manifest as m };
//# sourceMappingURL=manifest.js-Ba7PVx6p.js.map
