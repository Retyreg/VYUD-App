

export const index = 4;
let component_cache;
export const component = async () => component_cache ??= (await import('../entries/pages/billing/_page.svelte.js')).default;
export const imports = ["_app/immutable/nodes/4.DpXHqtpU.js","_app/immutable/chunks/scheduler.D8CZmbVi.js","_app/immutable/chunks/each.DdCN9Imo.js","_app/immutable/chunks/index.Dxb3-b7Q.js"];
export const stylesheets = [];
export const fonts = [];
