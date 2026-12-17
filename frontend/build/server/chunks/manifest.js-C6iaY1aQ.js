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
		client: {"start":"_app/immutable/entry/start.Crb4biFr.js","app":"_app/immutable/entry/app.C10byODo.js","imports":["_app/immutable/entry/start.Crb4biFr.js","_app/immutable/chunks/entry.DvvI4P5V.js","_app/immutable/chunks/scheduler.CaKPJgHh.js","_app/immutable/chunks/index.BBwjUpsZ.js","_app/immutable/entry/app.C10byODo.js","_app/immutable/chunks/scheduler.CaKPJgHh.js","_app/immutable/chunks/index.Y-3JVfFy.js"],"stylesheets":[],"fonts":[],"uses_env_dynamic_public":false},
		nodes: [
			__memo(() => import('./nodes/0.js-CYZkSVvy.js')),
			__memo(() => import('./nodes/1.js-ykpd2RVs.js')),
			__memo(() => import('./nodes/2.js-BzzQRcHM.js')),
			__memo(() => import('./nodes/3.js-EQeYrC61.js')),
			__memo(() => import('./nodes/4.js-Cqkpx1gg.js')),
			__memo(() => import('./nodes/5.js-B63C2F51.js')),
			__memo(() => import('./nodes/6.js-X2rmqpze.js')),
			__memo(() => import('./nodes/7.js-Z5qjzuS_.js')),
			__memo(() => import('./nodes/8.js-Do5mbMRu.js')),
			__memo(() => import('./nodes/9.js-D66L0fi4.js')),
			__memo(() => import('./nodes/10.js-B6j3apwo.js')),
			__memo(() => import('./nodes/11.js-BEBdHqn_.js')),
			__memo(() => import('./nodes/12.js-Dw8OR7kP.js'))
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
//# sourceMappingURL=manifest.js-C6iaY1aQ.js.map
