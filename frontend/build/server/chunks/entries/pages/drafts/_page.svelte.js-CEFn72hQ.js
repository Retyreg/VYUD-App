import { c as create_ssr_component, d as each, e as escape } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import '../../../chunks/exports.js-pSybUuQm.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let counts;
  let statusFilters;
  let posts = [];
  let filterStatus = "all";
  let filterPlatform = "all";
  const PLATFORM_LABELS = {
    telegram: "TG",
    linkedin: "LI",
    vk: "VK",
    instagram: "IG",
    x: "X",
    ok: "OK",
    blog: "Блог",
    dzen: "Дзен"
  };
  const STATUS_FILTER_DEFS = [
    { key: "all", label: "Все" },
    {
      key: "draft",
      label: "Черновики"
    },
    {
      key: "scheduled",
      label: "Запланированные"
    },
    {
      key: "published",
      label: "Опубликованные"
    },
    {
      key: "failed",
      label: "Упавшие"
    },
    {
      key: "archived",
      label: "Архив"
    }
  ];
  posts.filter((p) => p.status !== "archived" && filterPlatform === "all");
  counts = {
    all: posts.filter((p) => p.status !== "archived").length,
    archived: posts.filter((p) => p.status === "archived").length,
    draft: posts.filter((p) => p.status === "draft").length,
    scheduled: posts.filter((p) => p.status === "scheduled" || p.status === "retrying").length,
    published: posts.filter((p) => p.status === "published").length,
    failed: posts.filter((p) => p.status === "failed").length
  };
  statusFilters = STATUS_FILTER_DEFS.map(function(f) {
    return Object.assign({}, f, { count: counts[f.key] || 0 });
  });
  return `${$$result.head += `<!-- HEAD_svelte-1yiuhsi_START -->${$$result.title = `<title>Черновики — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-1yiuhsi_END -->`, ""} <div class="max-w-screen-xl mx-auto px-4 py-8"><div class="mb-6" data-svelte-h="svelte-tjbler"><h1 class="text-2xl font-bold text-gray-100">Черновики и расписание</h1> <p class="text-sm text-gray-400 mt-1">Все посты в одном месте: править, переносить, удалять</p></div>  <div class="flex items-center justify-between mb-4 flex-wrap gap-3"><div class="flex gap-1.5 flex-wrap">${each(statusFilters, (f) => {
    return `<button class="${"px-3 py-1.5 rounded-lg text-xs font-medium transition-colors " + escape(
      filterStatus === f.key ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-300 hover:bg-gray-700",
      true
    )}">${escape(f.label)} <span class="opacity-60">${escape(f.count)}</span> </button>`;
  })}</div> <div class="flex gap-1.5">${each(["all", "telegram", "linkedin", "vk", "instagram", "x", "ok", "blog", "dzen"], (plat) => {
    return `<button class="${"px-2.5 py-1 rounded-lg text-xs font-medium transition-colors " + escape(
      filterPlatform === plat ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-400 hover:bg-gray-700",
      true
    )}">${escape(plat === "all" ? "Все" : PLATFORM_LABELS[plat] || plat)} </button>`;
  })}</div></div> ${``} ${``} ${`<p class="text-sm text-gray-500" data-svelte-h="svelte-yirf7g">Загрузка...</p>`}</div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-CEFn72hQ.js.map
