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
		client: {"start":"_app/immutable/entry/start.D6L4Sx3F.js","app":"_app/immutable/entry/app.DXCFADPl.js","imports":["_app/immutable/entry/start.D6L4Sx3F.js","_app/immutable/chunks/entry.BTu9N4EK.js","_app/immutable/chunks/scheduler.B6qKaUU7.js","_app/immutable/entry/app.DXCFADPl.js","_app/immutable/chunks/scheduler.B6qKaUU7.js","_app/immutable/chunks/index.D8PduPgZ.js"],"stylesheets":[],"fonts":[],"uses_env_dynamic_public":false},
		nodes: [
			__memo(() => import('./nodes/0.js-C-oQIRE5.js')),
			__memo(() => import('./nodes/1.js-O6BdYgSt.js')),
			__memo(() => import('./nodes/2.js-e23CKv7L.js')),
			__memo(() => import('./nodes/3.js-_8iTEuq6.js')),
			__memo(() => import('./nodes/4.js-lU49rbO3.js')),
			__memo(() => import('./nodes/5.js-D9-auUib.js')),
			__memo(() => import('./nodes/6.js-sJTDmfBj.js')),
			__memo(() => import('./nodes/7.js-CK2o35J3.js')),
			__memo(() => import('./nodes/8.js-kkjkw3_u.js')),
			__memo(() => import('./nodes/9.js-Ctg7Sw8B.js')),
			__memo(() => import('./nodes/10.js-CsyEhtyx.js')),
			__memo(() => import('./nodes/11.js-RRcvSHn-.js')),
			__memo(() => import('./nodes/12.js-CUmXruMv.js'))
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
//# sourceMappingURL=manifest.js-Be7pR3Cs.js.map
