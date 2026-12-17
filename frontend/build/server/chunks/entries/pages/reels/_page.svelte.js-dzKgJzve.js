import { c as create_ssr_component, b as subscribe, o as onDestroy, e as escape, d as each, f as add_attribute } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { t, l as lang } from '../../../chunks/i18n.js-X-TWIswQ.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

function fmtTime(s) {
  if (s == null) return "—";
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${sec.toString().padStart(2, "0")}`;
}
function statusColor(s) {
  if (s === "done") return "bg-emerald-600/20 text-emerald-400";
  if (s === "failed") return "bg-red-600/20 text-red-400";
  if (["transcribing", "rendering", "render_queued"].includes(s)) return "bg-violet-600/20 text-violet-300 animate-pulse";
  return "bg-gray-700 text-gray-300";
}
const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let tgAccounts;
  let $t, $$unsubscribe_t;
  let $$unsubscribe_lang;
  $$unsubscribe_t = subscribe(t, (value) => $t = value);
  $$unsubscribe_lang = subscribe(lang, (value) => value);
  let jobs = [];
  let accounts = [];
  let accountId = "";
  let selected = null;
  onDestroy(() => {
  });
  function statusLabel(s) {
    return $t(`reels.status.${s}`) || s;
  }
  tgAccounts = accounts.filter((a) => a.platform === "telegram");
  {
    if (!accountId && tgAccounts.length === 1) accountId = tgAccounts[0].id;
  }
  $$unsubscribe_t();
  $$unsubscribe_lang();
  return `${$$result.head += `<!-- HEAD_svelte-1k62qxc_START -->${$$result.title = `<title>${escape($t("reels.title"))} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-1k62qxc_END -->`, ""} <div class="max-w-5xl mx-auto px-4 py-8"><div class="mb-6"><h1 class="text-2xl font-bold text-gray-100">🎬 ${escape($t("reels.title"))}</h1> <p class="text-sm text-gray-400 mt-1">${escape($t("reels.subtitle"))}</p></div> ${``} ${``}  <div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 mb-6"><div class="flex gap-2 mb-4"><button class="${"px-4 py-2 rounded-xl text-sm font-medium transition-colors " + escape(
    "bg-violet-600 text-white",
    true
  )}">🖥 ${escape($t("reels.screenRecording"))}</button> <button class="${"px-4 py-2 rounded-xl text-sm font-medium transition-colors " + escape(
    "bg-gray-800 text-gray-300 hover:bg-gray-700",
    true
  )}">🎥 ${escape($t("reels.longVideo"))}</button></div> <div role="button" tabindex="0" class="${"border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-colors " + escape(
    "border-gray-700 hover:border-gray-500",
    true
  )}">${`<div class="text-4xl mb-2" data-svelte-h="svelte-5r2b9w">📤</div> <div class="text-gray-200 font-medium">${escape($t("reels.dropHere"))}</div> <div class="text-gray-500 text-sm mt-1">${escape($t("reels.dropHint"))}</div>`}</div> <input type="file" accept="video/mp4,video/quicktime,video/webm,video/x-matroska" class="hidden"></div>  ${``}  ${jobs.length > 0 ? `<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6"><h2 class="text-lg font-semibold text-gray-100 mb-4">${escape($t("reels.history"))}</h2> <div class="flex flex-col gap-2">${each(jobs, (j) => {
    return `<button class="${"flex items-center gap-4 px-4 py-3 rounded-xl text-left transition-colors " + escape(
      selected?.id === j.id ? "bg-gray-800 ring-1 ring-violet-600/50" : "bg-gray-800/40 hover:bg-gray-800",
      true
    )}">${j.thumbnail_url ? `<img${add_attribute("src", j.thumbnail_url, 0)} alt="" class="w-9 h-16 object-cover rounded-md bg-black shrink-0">` : `<div class="w-9 h-16 rounded-md bg-gray-800 flex items-center justify-center text-lg shrink-0" data-svelte-h="svelte-1t15knf">🎬</div>`} <div class="flex-1 min-w-0"><div class="text-sm text-gray-200 truncate">${escape(j.hook_text || (j.source_type === "screen_recording" ? $t("reels.screenRecording") : $t("reels.longVideo")))}</div> <div class="text-xs text-gray-500 mt-0.5">${escape(new Date(j.created_at).toLocaleString())} · ${escape(fmtTime(j.duration_sec))}</div></div> <span class="${"px-2.5 py-1 rounded-full text-xs font-medium shrink-0 " + escape(statusColor(j.status), true)}">${escape(statusLabel(j.status))}</span> </button>`;
  })}</div></div>` : ``}</div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-dzKgJzve.js.map
