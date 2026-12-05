

export const index = 10;
let component_cache;
export const component = async () => component_cache ??= (await import('../entries/pages/login/_page.svelte.js')).default;
export const imports = ["_app/immutable/nodes/10.fojED-RL.js","_app/immutable/chunks/scheduler.D8CZmbVi.js","_app/immutable/chunks/index.Dxb3-b7Q.js","_app/immutable/chunks/entry.pJZmM-ue.js"];
export const stylesheets = [];
export const fonts = [];
