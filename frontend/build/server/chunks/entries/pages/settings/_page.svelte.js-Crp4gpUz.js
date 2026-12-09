import { c as create_ssr_component, b as subscribe, e as escape, d as each } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { t } from '../../../chunks/i18n.js-zVGZWt4J.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let $t, $$unsubscribe_t;
  $$unsubscribe_t = subscribe(t, (value) => $t = value);
  let accounts = [];
  let prompts = [];
  let activeTab = "accounts";
  accounts.filter((a) => a.platform === "telegram");
  prompts.filter((p) => p.type === "post" || !p.type);
  prompts.filter((p) => p.type === "author_style");
  $$unsubscribe_t();
  return `${$$result.head += `<!-- HEAD_svelte-rfxiou_START -->${$$result.title = `<title>${escape($t("set.title"))} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-rfxiou_END -->`, ""} <div class="max-w-screen-xl mx-auto px-4 py-8"><div class="mb-6"><h1 class="text-2xl font-bold text-gray-100">${escape($t("set.title"))}</h1> <p class="text-sm text-gray-400 mt-1">${escape($t("set.subtitle"))}</p></div> <div class="flex gap-2 mb-6 border-b border-gray-800">${each(
    [
      ["accounts", $t("set.accounts")],
      ["add", $t("set.addAccount")],
      ["prompts", "Промпты"],
      ["aikeys", "🔑 AI ключи"],
      ["pubkeys", "🗝 API-ключи"]
    ],
    ([tab, label]) => {
      return `<button class="${"pb-3 px-4 text-sm font-medium border-b-2 transition-colors " + escape(
        activeTab === tab ? "border-violet-500 text-violet-300" : "border-transparent text-gray-400 hover:text-gray-100",
        true
      )}">${escape(label)}</button>`;
    }
  )}</div> ${``} ${``} ${``}  ${`${`<p class="text-gray-400">${escape($t("loading"))}</p>`} `}</div>  ${``}`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-Crp4gpUz.js.map
