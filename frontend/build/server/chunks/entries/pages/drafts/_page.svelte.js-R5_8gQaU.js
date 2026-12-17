import { c as create_ssr_component, b as subscribe, e as escape, d as each } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { l as lang } from '../../../chunks/i18n.js-X-TWIswQ.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let PLATFORM_LABELS;
  let counts;
  let statusFilters;
  let $lang, $$unsubscribe_lang;
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  let L;
  let posts = [];
  let filterStatus = "all";
  let filterPlatform = "all";
  const STATUS_FILTER_DEFS = [
    { key: "all", labelKey: "stAll" },
    { key: "draft", labelKey: "stDraft" },
    {
      key: "scheduled",
      labelKey: "stScheduled"
    },
    {
      key: "published",
      labelKey: "stPublished"
    },
    { key: "failed", labelKey: "stFailed" },
    { key: "archived", labelKey: "stArchived" }
  ];
  L = $lang === "ru" ? {
    title: "Черновики",
    h1: "Черновики и расписание",
    sub: "Все посты в одном месте: править, переносить, удалять",
    stAll: "Все",
    stDraft: "Черновики",
    stScheduled: "Запланированные",
    stPublished: "Опубликованные",
    stFailed: "Упавшие",
    stArchived: "Архив",
    sDraft: "Черновик",
    sScheduled: "Запланирован",
    sRetrying: "Ретрай",
    sPublished: "Опубликован",
    sFailed: "Упал",
    sArchived: "В архиве",
    errLoad: "Ошибка загрузки",
    saved: "Сохранено",
    err: "Ошибка",
    rescheduled: "Перепланировано на запуск",
    toDraft: "Возвращён в черновики",
    archived: "Отправлен в архив",
    deleted: "Удалено",
    loading: "Загрузка...",
    empty: "Нет постов под выбранные фильтры",
    retry: (n, d) => `· попытка ${n}, следующая ${d}`,
    retries: (n) => `· ${n} ретраев`,
    slot: (d) => `· слот ${d}`,
    launch: "🚀 Запустить",
    toDraftBtn: "↩ В черновики",
    toDraftPause: "⏸ В черновики",
    archiveBtn: "🗄 В архив",
    archiveTitle: "Скрыть из очереди, запись сохранится",
    edit: "✏️ Редактировать",
    deleteQ: "Удалить?",
    noAccount: "— Без аккаунта —",
    save: "Сохранить",
    cancel: "Отмена",
    platAll: "Все"
  } : {
    title: "Drafts",
    h1: "Drafts & schedule",
    sub: "All posts in one place: edit, reschedule, delete",
    stAll: "All",
    stDraft: "Drafts",
    stScheduled: "Scheduled",
    stPublished: "Published",
    stFailed: "Failed",
    stArchived: "Archive",
    sDraft: "Draft",
    sScheduled: "Scheduled",
    sRetrying: "Retrying",
    sPublished: "Published",
    sFailed: "Failed",
    sArchived: "Archived",
    errLoad: "Load error",
    saved: "Saved",
    err: "Error",
    rescheduled: "Rescheduled for launch",
    toDraft: "Moved back to drafts",
    archived: "Sent to archive",
    deleted: "Deleted",
    loading: "Loading...",
    empty: "No posts match the selected filters",
    retry: (n, d) => `· attempt ${n}, next ${d}`,
    retries: (n) => `· ${n} retries`,
    slot: (d) => `· slot ${d}`,
    launch: "🚀 Launch",
    toDraftBtn: "↩ To drafts",
    toDraftPause: "⏸ To drafts",
    archiveBtn: "🗄 Archive",
    archiveTitle: "Hide from the queue, the record stays",
    edit: "✏️ Edit",
    deleteQ: "Delete?",
    noAccount: "— No account —",
    save: "Save",
    cancel: "Cancel",
    platAll: "All"
  };
  PLATFORM_LABELS = {
    telegram: "TG",
    linkedin: "LI",
    vk: "VK",
    instagram: "IG",
    x: "X",
    ok: "OK",
    blog: $lang === "ru" ? "Блог" : "Blog",
    dzen: $lang === "ru" ? "Дзен" : "Dzen"
  };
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
    return Object.assign({}, f, {
      label: L[f.labelKey],
      count: counts[f.key] || 0
    });
  });
  $$unsubscribe_lang();
  return `${$$result.head += `<!-- HEAD_svelte-1v1kms1_START -->${$$result.title = `<title>${escape(L.title)} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-1v1kms1_END -->`, ""} <div class="max-w-screen-xl mx-auto px-4 py-8"><div class="mb-6"><h1 class="text-2xl font-bold text-gray-100">${escape(L.h1)}</h1> <p class="text-sm text-gray-400 mt-1">${escape(L.sub)}</p></div>  <div class="flex items-center justify-between mb-4 flex-wrap gap-3"><div class="flex gap-1.5 flex-wrap">${each(statusFilters, (f) => {
    return `<button class="${"px-3 py-1.5 rounded-lg text-xs font-medium transition-colors " + escape(
      filterStatus === f.key ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-300 hover:bg-gray-700",
      true
    )}">${escape(f.label)} <span class="opacity-60">${escape(f.count)}</span> </button>`;
  })}</div> <div class="flex gap-1.5">${each(["all", "telegram", "linkedin", "vk", "instagram", "x", "ok", "blog", "dzen"], (plat) => {
    return `<button class="${"px-2.5 py-1 rounded-lg text-xs font-medium transition-colors " + escape(
      filterPlatform === plat ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-400 hover:bg-gray-700",
      true
    )}">${escape(plat === "all" ? L.platAll : PLATFORM_LABELS[plat] || plat)} </button>`;
  })}</div></div> ${``} ${``} ${`<p class="text-sm text-gray-500">${escape(L.loading)}</p>`}</div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-R5_8gQaU.js.map
