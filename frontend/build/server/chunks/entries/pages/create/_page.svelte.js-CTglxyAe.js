import { c as create_ssr_component, b as subscribe, e as escape, d as each, f as add_attribute } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { t } from '../../../chunks/i18n.js-zVGZWt4J.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const MAX_ATTACHMENTS = 5;
function humanSize(bytes) {
  if (!bytes) return "";
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let dzenIssues;
  let filteredAccounts;
  let $t, $$unsubscribe_t;
  $$unsubscribe_t = subscribe(t, (value) => $t = value);
  let content = "";
  let platform = "telegram";
  let scheduledAt = "";
  let accounts = [];
  let attachments = [];
  const PLATFORMS = [
    { value: "telegram", label: "Telegram" },
    { value: "linkedin", label: "LinkedIn" },
    { value: "vk", label: "VK" },
    { value: "instagram", label: "Instagram" },
    { value: "x", label: "X (Twitter)" },
    {
      value: "ok",
      label: "Одноклассники"
    },
    {
      value: "blog",
      label: "Блог"
    },
    {
      value: "dzen",
      label: "Дзен"
    }
  ];
  let announceIds = [];
  let $$settled;
  let $$rendered;
  let previous_head = $$result.head;
  do {
    $$settled = true;
    $$result.head = previous_head;
    dzenIssues = [];
    filteredAccounts = accounts.filter((a) => a.platform === platform);
    accounts.filter((a) => a.platform !== "blog");
    {
      if (announceIds.length) announceIds = [];
    }
    $$rendered = `${$$result.head += `<!-- HEAD_svelte-bpt20v_START -->${$$result.title = `<title>${escape($t("create.title"))} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-bpt20v_END -->`, ""} <div class="max-w-3xl mx-auto px-4 py-8"><div class="mb-6"><h1 class="text-2xl font-bold text-gray-100">${escape($t("create.title"))}</h1> <p class="text-sm text-gray-400 mt-1">${escape($t("create.subtitle"))}</p></div> <div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-5"> <div><label class="block text-sm text-gray-400 mb-2">${escape($t("create.platform"))}</label> <div class="flex gap-2 flex-wrap">${each(PLATFORMS, (p) => {
      return `<button class="${"px-4 py-2 rounded-xl text-sm font-medium transition-colors " + escape(
        platform === p.value ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-300 hover:bg-gray-700",
        true
      )}">${escape(p.label)}</button>`;
    })}</div></div>  ${filteredAccounts.length > 0 ? `<div><label class="block text-sm text-gray-400 mb-2">${escape($t("create.account"))}</label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"><option value="">${escape($t("selectAccount"))}</option>${each(filteredAccounts, (acc) => {
      return `<option${add_attribute("value", acc.id, 0)}>${escape(acc.name)}</option>`;
    })}</select></div>` : `<p class="text-xs text-yellow-400 bg-yellow-900/20 border border-yellow-800 rounded-xl px-4 py-2">${escape($t("create.noAccounts"))} ${escape(platform)}.
				<a href="/settings" class="underline hover:text-yellow-300">${escape($t("create.addInSettings"))}</a></p>`}  ${``}  ${``}  <div><label class="block text-sm text-gray-400 mb-2">${escape($t("create.content"))}</label> <textarea rows="8"${add_attribute("placeholder", $t("create.enterContent"), 0)} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-4 py-3 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y">${escape("")}</textarea> <div class="flex justify-between gap-4 mt-1"><p class="text-xs text-gray-600">${escape("")}</p> <p class="text-xs text-gray-500 whitespace-nowrap">${escape(content.length)} ${escape($t("chars"))}</p></div></div>  <div><label class="block text-sm text-gray-400 mb-2">${escape("Изображение (необязательно)")}</label> ${`<label class="flex items-center gap-3 cursor-pointer w-fit bg-gray-800 hover:bg-gray-700 border border-gray-700 border-dashed rounded-xl px-4 py-3 transition-colors"><svg xmlns="http://www.w3.org/2000/svg" class="w-5 h-5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"></path></svg> <span class="text-sm text-gray-400" data-svelte-h="svelte-1h7cdyq">Выбрать изображение</span> <input type="file" accept="image/jpeg,image/png,image/gif,image/webp" class="hidden"></label> <p class="text-xs text-gray-600 mt-1" data-svelte-h="svelte-w21301">JPG, PNG, GIF, WebP — до 10 МБ</p>`}</div>  ${``}  ${`<div><label class="block text-sm text-gray-400 mb-2" data-svelte-h="svelte-xhcj4k">Файлы (необязательно)</label> ${attachments.length ? `<ul class="space-y-1 mb-2">${each(attachments, (file, i) => {
      return `<li class="flex items-center gap-2 bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5"><span class="text-sm text-gray-200 truncate flex-1"${add_attribute("title", file.filename, 0)}>📎 ${escape(file.filename)}</span> <span class="text-xs text-gray-500 shrink-0">${escape(humanSize(file.size))}</span> <button ${""} aria-label="Убрать файл" class="text-gray-500 hover:text-red-400 transition-colors text-sm disabled:opacity-50">✕</button> </li>`;
    })}</ul>` : ``} ${attachments.length < MAX_ATTACHMENTS ? `<label class="flex items-center gap-3 cursor-pointer w-fit bg-gray-800 hover:bg-gray-700 border border-gray-700 border-dashed rounded-xl px-4 py-3 transition-colors"><span class="text-sm text-gray-400">${escape("📎 Прикрепить файл")}</span> <input type="file" multiple accept=".md,.txt,.csv,.json,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip" class="hidden" ${""}></label>` : ``} <p class="text-xs text-gray-600 mt-1" data-svelte-h="svelte-1mnx2mp">Уйдут в канал отдельными сообщениями после поста — до 20 МБ каждый</p></div>`}  <div><label class="block text-sm text-gray-400 mb-2">${escape($t("create.schedule"))}</label> <input type="datetime-local" class="bg-gray-800 border border-gray-700 rounded-xl px-4 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"${add_attribute("value", scheduledAt, 0)}></div>  ${dzenIssues.length && content.trim() ? `<ul class="text-xs text-amber-400 list-disc ml-5 space-y-0.5">${each(dzenIssues, (issue) => {
      return `<li>${escape(issue)}</li>`;
    })}</ul>` : ``} ${``} ${``} <div class="flex gap-3 flex-wrap"><button ${""} class="flex-1 bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors text-sm">${escape($t("create.draft"))}</button> <button ${"disabled"} class="flex-1 bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors text-sm">${escape($t("create.publishNow"))}</button></div></div></div>`;
  } while (!$$settled);
  $$unsubscribe_t();
  return $$rendered;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-CTglxyAe.js.map
