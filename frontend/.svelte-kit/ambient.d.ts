
// this file is generated — do not edit it


/// <reference types="@sveltejs/kit" />

/**
 * Environment variables [loaded by Vite](https://vitejs.dev/guide/env-and-mode.html#env-files) from `.env` files and `process.env`. Like [`$env/dynamic/private`](https://kit.svelte.dev/docs/modules#$env-dynamic-private), this module cannot be imported into client-side code. This module only includes variables that _do not_ begin with [`config.kit.env.publicPrefix`](https://kit.svelte.dev/docs/configuration#env) _and do_ start with [`config.kit.env.privatePrefix`](https://kit.svelte.dev/docs/configuration#env) (if configured).
 * 
 * _Unlike_ [`$env/dynamic/private`](https://kit.svelte.dev/docs/modules#$env-dynamic-private), the values exported from this module are statically injected into your bundle at build time, enabling optimisations like dead code elimination.
 * 
 * ```ts
 * import { API_KEY } from '$env/static/private';
 * ```
 * 
 * Note that all environment variables referenced in your code should be declared (for example in an `.env` file), even if they don't have a value until the app is deployed:
 * 
 * ```
 * MY_FEATURE_FLAG=""
 * ```
 * 
 * You can override `.env` values from the command line like so:
 * 
 * ```bash
 * MY_FEATURE_FLAG="enabled" npm run dev
 * ```
 */
declare module '$env/static/private' {
	export const LESSOPEN: string;
	export const BROWSERBASE_PROXIES: string;
	export const _HERMES_GATEWAY: string;
	export const HERMES_SESSION_KEY: string;
	export const AI_AGENT: string;
	export const NODE_EXTRA_CA_CERTS: string;
	export const HERMES_SCRATCH_DIR: string;
	export const USER: string;
	export const npm_config_user_agent: string;
	export const TERMINAL_CONTAINER_CPU: string;
	export const HERMES_SUPERVISED_CHILD: string;
	export const HERMES_SESSION_USER_NAME: string;
	export const TERMINAL_DOCKER_ENV: string;
	export const TERMINAL_CWD: string;
	export const TERMINAL_DOCKER_IMAGE_PINNED: string;
	export const HERMES_REAL_HOME: string;
	export const npm_node_execpath: string;
	export const SHLVL: string;
	export const HERMES_SESSION_CHAT_TYPE: string;
	export const npm_config_noproxy: string;
	export const HOME: string;
	export const HERMES_UI_SESSION_ID: string;
	export const OLDPWD: string;
	export const TERMINAL_DOCKER_FORWARD_ENV: string;
	export const BROWSER_SESSION_TIMEOUT: string;
	export const HERMES_HOME: string;
	export const npm_package_json: string;
	export const PYTHONUNBUFFERED: string;
	export const TERMINAL_DOCKER_EXTRA_ARGS: string;
	export const TERMINAL_DOCKER_IMAGE: string;
	export const HERMES_EXEC_ASK: string;
	export const TERMINAL_DOCKER_MOUNT_CWD_TO_WORKSPACE: string;
	export const TERMINAL_CONTAINER_MEMORY: string;
	export const MANAGERPID: string;
	export const TERMINAL_CONTAINER_PERSISTENT: string;
	export const npm_config_userconfig: string;
	export const npm_config_local_prefix: string;
	export const HERMES_SESSION_USER_ID: string;
	export const SYSTEMD_EXEC_PID: string;
	export const HERMES_TURN_LEASE_TIMEOUT: string;
	export const HERMES_SESSION_CHAT_NAME: string;
	export const HERMES_MEDIA_DELIVERY_STRICT: string;
	export const TERMINAL_MODAL_IMAGE: string;
	export const DBUS_SESSION_BUS_ADDRESS: string;
	export const TERMINAL_DOCKER_NETWORK: string;
	export const COLOR: string;
	export const DEBUGINFOD_URLS: string;
	export const TERMINAL_DOCKER_VOLUMES: string;
	export const CLINE_WRAPPER_PATH: string;
	export const TERMINAL_ENV: string;
	export const TMPDIR: string;
	export const HERMES_SESSION_MESSAGE_ID: string;
	export const TERMINAL_VERCEL_RUNTIME: string;
	export const LOGNAME: string;
	export const HERMES_SESSION_THREAD_ID: string;
	export const IMAGE_TOOLS_DEBUG: string;
	export const TEMP: string;
	export const MANAGERPIDFDID: string;
	export const JOURNAL_STREAM: string;
	export const _: string;
	export const npm_config_prefix: string;
	export const npm_config_npm_version: string;
	export const group_sessions_per_user: string;
	export const MEMORY_PRESSURE_WATCH: string;
	export const TERMINAL_VERCEL_IMAGE: string;
	export const BROWSERBASE_ADVANCED_STEALTH: string;
	export const TERMINAL_DAYTONA_IMAGE: string;
	export const npm_config_cache: string;
	export const HERMES_SESSION_USER_ID_ALT: string;
	export const HERMES_SESSION_CHAT_ID: string;
	export const TERMINAL_TEMP_DIR: string;
	export const TERMINAL_LIFETIME_SECONDS: string;
	export const TERMINAL_TIMEOUT: string;
	export const HERMES_GATEWAY_BUSY_INPUT_MODE: string;
	export const HERMES_GATEWAY_PROFILE_PIN: string;
	export const CLINE_CONNECTOR_CLI_LAUNCH: string;
	export const TERMINAL_DOCKER_SHARED_CONTAINER_KEY: string;
	export const npm_config_node_gyp: string;
	export const PATH: string;
	export const INVOCATION_ID: string;
	export const NODE: string;
	export const npm_package_name: string;
	export const HERMES_SESSION_ACTOR_NAME: string;
	export const TERMINAL_DOCKER_SHM_SIZE: string;
	export const XDG_RUNTIME_DIR: string;
	export const TERMINAL_PERSISTENT_SHELL: string;
	export const LANG: string;
	export const HERMES_QUIET: string;
	export const HERMES_SESSION_PROFILE: string;
	export const MOA_TOOLS_DEBUG: string;
	export const HERMES_MEDIA_TRUST_RECENT_FILES: string;
	export const LS_COLORS: string;
	export const HERMES_MEDIA_TRUST_RECENT_SECONDS: string;
	export const HERMES_MAX_ITERATIONS: string;
	export const TMP: string;
	export const npm_lifecycle_script: string;
	export const SSH_AUTH_SOCK: string;
	export const HERMES_SESSION_ID: string;
	export const HERMES_SESSION_PARENT_CHAT_ID: string;
	export const SHELL: string;
	export const TERMINAL_DEGRADED_MODE: string;
	export const TERMINAL_MODAL_MODE: string;
	export const HERMES_GATEWAY_PLATFORM_CONNECT_TIMEOUT: string;
	export const npm_package_version: string;
	export const npm_lifecycle_event: string;
	export const WEB_TOOLS_DEBUG: string;
	export const VISION_TOOLS_DEBUG: string;
	export const LESSCLOSE: string;
	export const HERMES_SESSION_PLATFORM: string;
	export const HERMES_SESSION_ACTOR_ID: string;
	export const HERMES_STARTUP_WATCHDOG_TIMEOUT_S: string;
	export const GPG_AGENT_INFO: string;
	export const TERMINAL_CONTAINER_DISK: string;
	export const HERMES_SESSION_SCOPE_ID: string;
	export const TERMINAL_DOCKER_RUN_AS_HOST_USER: string;
	export const npm_config_globalconfig: string;
	export const npm_config_init_module: string;
	export const PWD: string;
	export const _config_version: string;
	export const npm_execpath: string;
	export const XDG_DATA_DIRS: string;
	export const npm_config_global_prefix: string;
	export const HERMES_CRON_SESSION: string;
	export const npm_command: string;
	export const BROWSER_INACTIVITY_TIMEOUT: string;
	export const MEMORY_PRESSURE_WRITE: string;
	export const TERMINAL_HOME_MODE: string;
	export const TERMINAL_DOCKER_SNAP_COMPAT: string;
	export const HERMES_AGENT: string;
	export const HERMES_SESSION_SOURCE: string;
	export const INIT_CWD: string;
	export const EDITOR: string;
	export const NODE_ENV: string;
}

/**
 * Similar to [`$env/static/private`](https://kit.svelte.dev/docs/modules#$env-static-private), except that it only includes environment variables that begin with [`config.kit.env.publicPrefix`](https://kit.svelte.dev/docs/configuration#env) (which defaults to `PUBLIC_`), and can therefore safely be exposed to client-side code.
 * 
 * Values are replaced statically at build time.
 * 
 * ```ts
 * import { PUBLIC_BASE_URL } from '$env/static/public';
 * ```
 */
declare module '$env/static/public' {
	
}

/**
 * This module provides access to runtime environment variables, as defined by the platform you're running on. For example if you're using [`adapter-node`](https://github.com/sveltejs/kit/tree/main/packages/adapter-node) (or running [`vite preview`](https://kit.svelte.dev/docs/cli)), this is equivalent to `process.env`. This module only includes variables that _do not_ begin with [`config.kit.env.publicPrefix`](https://kit.svelte.dev/docs/configuration#env) _and do_ start with [`config.kit.env.privatePrefix`](https://kit.svelte.dev/docs/configuration#env) (if configured).
 * 
 * This module cannot be imported into client-side code.
 * 
 * Dynamic environment variables cannot be used during prerendering.
 * 
 * ```ts
 * import { env } from '$env/dynamic/private';
 * console.log(env.DEPLOYMENT_SPECIFIC_VARIABLE);
 * ```
 * 
 * > In `dev`, `$env/dynamic` always includes environment variables from `.env`. In `prod`, this behavior will depend on your adapter.
 */
declare module '$env/dynamic/private' {
	export const env: {
		LESSOPEN: string;
		BROWSERBASE_PROXIES: string;
		_HERMES_GATEWAY: string;
		HERMES_SESSION_KEY: string;
		AI_AGENT: string;
		NODE_EXTRA_CA_CERTS: string;
		HERMES_SCRATCH_DIR: string;
		USER: string;
		npm_config_user_agent: string;
		TERMINAL_CONTAINER_CPU: string;
		HERMES_SUPERVISED_CHILD: string;
		HERMES_SESSION_USER_NAME: string;
		TERMINAL_DOCKER_ENV: string;
		TERMINAL_CWD: string;
		TERMINAL_DOCKER_IMAGE_PINNED: string;
		HERMES_REAL_HOME: string;
		npm_node_execpath: string;
		SHLVL: string;
		HERMES_SESSION_CHAT_TYPE: string;
		npm_config_noproxy: string;
		HOME: string;
		HERMES_UI_SESSION_ID: string;
		OLDPWD: string;
		TERMINAL_DOCKER_FORWARD_ENV: string;
		BROWSER_SESSION_TIMEOUT: string;
		HERMES_HOME: string;
		npm_package_json: string;
		PYTHONUNBUFFERED: string;
		TERMINAL_DOCKER_EXTRA_ARGS: string;
		TERMINAL_DOCKER_IMAGE: string;
		HERMES_EXEC_ASK: string;
		TERMINAL_DOCKER_MOUNT_CWD_TO_WORKSPACE: string;
		TERMINAL_CONTAINER_MEMORY: string;
		MANAGERPID: string;
		TERMINAL_CONTAINER_PERSISTENT: string;
		npm_config_userconfig: string;
		npm_config_local_prefix: string;
		HERMES_SESSION_USER_ID: string;
		SYSTEMD_EXEC_PID: string;
		HERMES_TURN_LEASE_TIMEOUT: string;
		HERMES_SESSION_CHAT_NAME: string;
		HERMES_MEDIA_DELIVERY_STRICT: string;
		TERMINAL_MODAL_IMAGE: string;
		DBUS_SESSION_BUS_ADDRESS: string;
		TERMINAL_DOCKER_NETWORK: string;
		COLOR: string;
		DEBUGINFOD_URLS: string;
		TERMINAL_DOCKER_VOLUMES: string;
		CLINE_WRAPPER_PATH: string;
		TERMINAL_ENV: string;
		TMPDIR: string;
		HERMES_SESSION_MESSAGE_ID: string;
		TERMINAL_VERCEL_RUNTIME: string;
		LOGNAME: string;
		HERMES_SESSION_THREAD_ID: string;
		IMAGE_TOOLS_DEBUG: string;
		TEMP: string;
		MANAGERPIDFDID: string;
		JOURNAL_STREAM: string;
		_: string;
		npm_config_prefix: string;
		npm_config_npm_version: string;
		group_sessions_per_user: string;
		MEMORY_PRESSURE_WATCH: string;
		TERMINAL_VERCEL_IMAGE: string;
		BROWSERBASE_ADVANCED_STEALTH: string;
		TERMINAL_DAYTONA_IMAGE: string;
		npm_config_cache: string;
		HERMES_SESSION_USER_ID_ALT: string;
		HERMES_SESSION_CHAT_ID: string;
		TERMINAL_TEMP_DIR: string;
		TERMINAL_LIFETIME_SECONDS: string;
		TERMINAL_TIMEOUT: string;
		HERMES_GATEWAY_BUSY_INPUT_MODE: string;
		HERMES_GATEWAY_PROFILE_PIN: string;
		CLINE_CONNECTOR_CLI_LAUNCH: string;
		TERMINAL_DOCKER_SHARED_CONTAINER_KEY: string;
		npm_config_node_gyp: string;
		PATH: string;
		INVOCATION_ID: string;
		NODE: string;
		npm_package_name: string;
		HERMES_SESSION_ACTOR_NAME: string;
		TERMINAL_DOCKER_SHM_SIZE: string;
		XDG_RUNTIME_DIR: string;
		TERMINAL_PERSISTENT_SHELL: string;
		LANG: string;
		HERMES_QUIET: string;
		HERMES_SESSION_PROFILE: string;
		MOA_TOOLS_DEBUG: string;
		HERMES_MEDIA_TRUST_RECENT_FILES: string;
		LS_COLORS: string;
		HERMES_MEDIA_TRUST_RECENT_SECONDS: string;
		HERMES_MAX_ITERATIONS: string;
		TMP: string;
		npm_lifecycle_script: string;
		SSH_AUTH_SOCK: string;
		HERMES_SESSION_ID: string;
		HERMES_SESSION_PARENT_CHAT_ID: string;
		SHELL: string;
		TERMINAL_DEGRADED_MODE: string;
		TERMINAL_MODAL_MODE: string;
		HERMES_GATEWAY_PLATFORM_CONNECT_TIMEOUT: string;
		npm_package_version: string;
		npm_lifecycle_event: string;
		WEB_TOOLS_DEBUG: string;
		VISION_TOOLS_DEBUG: string;
		LESSCLOSE: string;
		HERMES_SESSION_PLATFORM: string;
		HERMES_SESSION_ACTOR_ID: string;
		HERMES_STARTUP_WATCHDOG_TIMEOUT_S: string;
		GPG_AGENT_INFO: string;
		TERMINAL_CONTAINER_DISK: string;
		HERMES_SESSION_SCOPE_ID: string;
		TERMINAL_DOCKER_RUN_AS_HOST_USER: string;
		npm_config_globalconfig: string;
		npm_config_init_module: string;
		PWD: string;
		_config_version: string;
		npm_execpath: string;
		XDG_DATA_DIRS: string;
		npm_config_global_prefix: string;
		HERMES_CRON_SESSION: string;
		npm_command: string;
		BROWSER_INACTIVITY_TIMEOUT: string;
		MEMORY_PRESSURE_WRITE: string;
		TERMINAL_HOME_MODE: string;
		TERMINAL_DOCKER_SNAP_COMPAT: string;
		HERMES_AGENT: string;
		HERMES_SESSION_SOURCE: string;
		INIT_CWD: string;
		EDITOR: string;
		NODE_ENV: string;
		[key: `PUBLIC_${string}`]: undefined;
		[key: `${string}`]: string | undefined;
	}
}

/**
 * Similar to [`$env/dynamic/private`](https://kit.svelte.dev/docs/modules#$env-dynamic-private), but only includes variables that begin with [`config.kit.env.publicPrefix`](https://kit.svelte.dev/docs/configuration#env) (which defaults to `PUBLIC_`), and can therefore safely be exposed to client-side code.
 * 
 * Note that public dynamic environment variables must all be sent from the server to the client, causing larger network requests — when possible, use `$env/static/public` instead.
 * 
 * Dynamic environment variables cannot be used during prerendering.
 * 
 * ```ts
 * import { env } from '$env/dynamic/public';
 * console.log(env.PUBLIC_DEPLOYMENT_SPECIFIC_VARIABLE);
 * ```
 */
declare module '$env/dynamic/public' {
	export const env: {
		[key: `PUBLIC_${string}`]: string | undefined;
	}
}
