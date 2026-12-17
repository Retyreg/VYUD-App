import { c as create_ssr_component, b as subscribe, e as escape, v as validate_component } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { l as lang, t } from '../../../chunks/i18n.js-X-TWIswQ.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const DzenStats = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let $$unsubscribe_lang;
  $$unsubscribe_lang = subscribe(lang, (value) => value);
  $$unsubscribe_lang();
  return `${``}`;
});
const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let $$unsubscribe_lang;
  let $t, $$unsubscribe_t;
  $$unsubscribe_lang = subscribe(lang, (value) => value);
  $$unsubscribe_t = subscribe(t, (value) => $t = value);
  $$unsubscribe_lang();
  $$unsubscribe_t();
  return `${$$result.head += `<!-- HEAD_svelte-ce8izm_START -->${$$result.title = `<title>${escape($t("an.title"))} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-ce8izm_END -->`, ""} <div class="max-w-screen-xl mx-auto px-4 py-8"> <div class="flex items-center justify-between mb-6 flex-wrap gap-3"><div><h1 class="text-2xl font-bold text-gray-100">${escape($t("an.title"))}</h1> <p class="text-sm text-gray-400 mt-1">${escape($t("an.subtitle"))}</p></div> <button ${""} class="flex items-center gap-2 px-4 py-2 bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white text-sm font-medium rounded-xl transition-colors">${`${escape($t("an.refresh"))}`}</button></div> ${``} ${``}  ${validate_component(DzenStats, "DzenStats").$$render($$result, {}, {}, {})}  ${``}  ${`<div class="text-center py-16 text-gray-400">${escape($t("loading"))}</div>`}</div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-IdpY-JLB.js.map
