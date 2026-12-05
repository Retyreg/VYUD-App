import { c as create_ssr_component, b as subscribe, e as escape } from '../../chunks/ssr.js-DUXB9Nhi.js';
import { p as page } from '../../chunks/stores.js-CHddQwtx.js';
import '../../chunks/client.js-Uer3RSIO.js';
import '../../chunks/exports.js-pSybUuQm.js';

const Error = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let $page, $$unsubscribe_page;
  $$unsubscribe_page = subscribe(page, (value) => $page = value);
  $$unsubscribe_page();
  return `<h1>${escape($page.status)}</h1> <p>${escape($page.error?.message)}</p>`;
});

export { Error as default };
//# sourceMappingURL=error.svelte.js-CI69tHmG.js.map
