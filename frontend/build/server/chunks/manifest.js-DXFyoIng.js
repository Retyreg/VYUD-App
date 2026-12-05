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
		client: {"start":"_app/immutable/entry/start.BSZc91wC.js","app":"_app/immutable/entry/app.gEqAGsGk.js","imports":["_app/immutable/entry/start.BSZc91wC.js","_app/immutable/chunks/entry.pJZmM-ue.js","_app/immutable/chunks/scheduler.D8CZmbVi.js","_app/immutable/entry/app.gEqAGsGk.js","_app/immutable/chunks/scheduler.D8CZmbVi.js","_app/immutable/chunks/index.Dxb3-b7Q.js"],"stylesheets":[],"fonts":[],"uses_env_dynamic_public":false},
		nodes: [
			__memo(() => import('./nodes/0.js-DqaY9Noe.js')),
			__memo(() => import('./nodes/1.js-tIz0yYxw.js')),
			__memo(() => import('./nodes/2.js-CePQmQ-z.js')),
			__memo(() => import('./nodes/3.js-BmyDSGzQ.js')),
			__memo(() => import('./nodes/4.js-D7px6tx6.js')),
			__memo(() => import('./nodes/5.js-B6x7bZ3K.js')),
			__memo(() => import('./nodes/6.js-4iMOI8wd.js')),
			__memo(() => import('./nodes/7.js-BQVov8sI.js')),
			__memo(() => import('./nodes/8.js-BA13Jd4f.js')),
			__memo(() => import('./nodes/9.js-7rLR-pGP.js')),
			__memo(() => import('./nodes/10.js-DoCD-I3d.js')),
			__memo(() => import('./nodes/11.js-BXxa51T2.js')),
			__memo(() => import('./nodes/12.js-HrdXXkkY.js')),
			__memo(() => import('./nodes/13.js--7f3hdCZ.js'))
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
				id: "/billing.bak-root",
				pattern: /^\/billing\.bak-root\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 5 },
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
				page: { layouts: [0,], errors: [1,], leaf: 6 },
				endpoint: null
			},
			{
				id: "/create",
				pattern: /^\/create\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 7 },
				endpoint: null
			},
			{
				id: "/drafts",
				pattern: /^\/drafts\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 8 },
				endpoint: null
			},
			{
				id: "/generate",
				pattern: /^\/generate\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 9 },
				endpoint: null
			},
			{
				id: "/login",
				pattern: /^\/login\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 10 },
				endpoint: null
			},
			{
				id: "/reels",
				pattern: /^\/reels\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 11 },
				endpoint: null
			},
			{
				id: "/register",
				pattern: /^\/register\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 12 },
				endpoint: null
			},
			{
				id: "/settings",
				pattern: /^\/settings\/?$/,
				params: [],
				page: { layouts: [0,], errors: [1,], leaf: 13 },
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
//# sourceMappingURL=manifest.js-DXFyoIng.js.map
