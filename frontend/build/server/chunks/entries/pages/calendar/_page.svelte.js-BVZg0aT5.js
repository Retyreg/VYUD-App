import { c as create_ssr_component, b as subscribe, e as escape, d as each } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { l as lang, t } from '../../../chunks/i18n.js-zVGZWt4J.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

function getDaysInMonth(year, month) {
  return new Date(year, month + 1, 0).getDate();
}
function getFirstDayOfWeek(year, month) {
  const d = new Date(year, month, 1).getDay();
  return d === 0 ? 6 : d - 1;
}
function isoMonday(d) {
  const copy = new Date(d);
  const day = copy.getDay();
  copy.setDate(copy.getDate() - (day === 0 ? 6 : day - 1));
  copy.setHours(0, 0, 0, 0);
  return copy;
}
const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let MONTHS;
  let filteredPosts;
  let scheduledPosts;
  let onboardingSteps;
  let $lang, $$unsubscribe_lang;
  let $t, $$unsubscribe_t;
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  $$unsubscribe_t = subscribe(t, (value) => $t = value);
  const PLATFORM_ICONS = {
    telegram: "✈️",
    linkedin: "💼",
    vk: "🅥",
    instagram: "📸",
    x: "𝕏",
    ok: "🅾️",
    blog: "📝",
    dzen: "🎧"
  };
  let posts = [];
  let accounts = [];
  let view = "month";
  let channelFilter = "";
  let currentDate = /* @__PURE__ */ new Date();
  let currentYear = currentDate.getFullYear();
  let currentMonth = currentDate.getMonth();
  const MONTHS_RU = [
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь"
  ];
  const MONTHS_EN = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December"
  ];
  MONTHS = $lang === "ru" ? MONTHS_RU : MONTHS_EN;
  isoMonday(currentDate);
  (() => {
    const daysInMonth = getDaysInMonth(currentYear, currentMonth);
    const firstDay = getFirstDayOfWeek(currentYear, currentMonth);
    const days = Array(firstDay).fill(null);
    for (let i = 1; i <= daysInMonth; i++) days.push(i);
    while (days.length % 7 !== 0) days.push(null);
    return days;
  })();
  filteredPosts = posts;
  scheduledPosts = filteredPosts.filter((p) => {
    if (p.status !== "scheduled" || !p.scheduled_at) return false;
    return new Date(p.scheduled_at) >= /* @__PURE__ */ new Date();
  }).sort((a, b) => new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime());
  filteredPosts.filter((p) => p.status === "scheduled" || p.status === "publishing").sort((a, b) => {
    const ta = new Date(a.scheduled_at || a.created_at).getTime();
    const tb = new Date(b.scheduled_at || b.created_at).getTime();
    return ta - tb;
  });
  filteredPosts.length;
  scheduledPosts.length;
  onboardingSteps = [
    accounts.length >= 1,
    posts.length >= 1,
    posts.some((p) => p.status === "scheduled" || p.status === "published")
  ];
  onboardingSteps.filter(Boolean).length;
  $$unsubscribe_lang();
  $$unsubscribe_t();
  return `${$$result.head += `<!-- HEAD_svelte-1qoqx5e_START -->${$$result.title = `<title>${escape($t("nav.calendar"))} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-1qoqx5e_END -->`, ""} <div class="max-w-screen-2xl mx-auto px-4 py-6 flex gap-6 flex-col xl:flex-row items-start">${``}  <aside class="w-full xl:w-[250px] shrink-0 xl:sticky xl:top-20 flex flex-col gap-4"><details open class="xl:open rounded-xl border border-white/10 bg-[#111114] overflow-hidden"><summary class="xl:hidden cursor-pointer select-none px-4 py-3 text-sm font-semibold text-gray-100">☰ ${escape($t("cal.sidebar"))}</summary> <div class="p-4 flex flex-col gap-4"> <div><p class="font-mono text-[10px] uppercase tracking-wider text-gray-500 mb-2">${escape($t("cal.channels"))}</p> <div class="flex flex-col gap-1"><button class="${"flex items-center gap-2 text-sm px-2.5 py-1.5 rounded-md border transition-colors text-left " + escape(
    "border-[#0D7EFF]/50 bg-[#0D7EFF]/10 text-white",
    true
  )}"><span class="w-1.5 h-1.5 rounded-full bg-[#0D7EFF]"></span> ${escape($t("cal.allChannels"))}</button> ${each(accounts, (acc) => {
    return `<button class="${"flex items-center gap-2 text-sm px-2.5 py-1.5 rounded-md border transition-colors text-left truncate " + escape(
      channelFilter === acc.id ? "border-[#0D7EFF]/50 bg-[#0D7EFF]/10 text-white" : "border-transparent text-gray-300 hover:bg-white/5",
      true
    )}"><span class="shrink-0">${escape(PLATFORM_ICONS[acc.platform] || "•")}</span> <span class="truncate">${escape(acc.name)}</span> </button>`;
  })}</div> <a href="/settings" class="mt-2 flex items-center justify-center gap-1.5 text-xs font-semibold px-2.5 py-2 rounded-lg border border-white/10 text-gray-200 hover:border-[#0D7EFF]/50 hover:text-white transition-colors">+ ${escape($t("cal.connectChannel"))}</a></div>  <div><p class="font-mono text-[10px] uppercase tracking-wider text-gray-500 mb-2">${escape($t("cal.quotas"))}</p> ${`${`<p class="text-xs text-gray-500" data-svelte-h="svelte-1hrca35">—</p>`}`}</div>  <a href="https://t.me/VyudPublisherBot" target="_blank" rel="noopener noreferrer" class="mt-auto flex items-center gap-2 px-2.5 py-2 rounded-lg text-xs text-gray-400 hover:text-gray-100 hover:bg-white/5 transition-colors"><span class="text-[#29A9EB]" data-svelte-h="svelte-abfom3">✈️</span> <span>${escape($t("cal.tgNotifications"))}</span> <span class="font-mono text-[10px] text-gray-600" data-svelte-h="svelte-mxuj2e">@VyudPublisherBot</span></a></div></details></aside>  <main class="flex-1 min-w-0 w-full rounded-xl border border-white/10 bg-[#111114]"> <div class="flex flex-wrap items-center justify-between gap-3 px-4 py-3 border-b border-white/10"><div class="flex items-center gap-2"><div class="flex rounded-lg border border-white/10 bg-[#09090B] p-0.5">${each(
    [
      { id: "week", label: $t("cal.viewWeek") },
      { id: "month", label: $t("cal.viewMonth") },
      { id: "queue", label: $t("cal.viewQueue") }
    ],
    (v) => {
      return `<button class="${"font-mono text-xs px-3 py-1.5 rounded-md transition-colors " + escape(
        view === v.id ? "bg-[#0D7EFF] text-white" : "text-gray-400 hover:text-gray-100",
        true
      )}">${escape(v.label)}</button>`;
    }
  )}</div> ${`<div class="flex items-center gap-1"><button class="w-8 h-8 inline-flex items-center justify-center rounded-lg border border-white/10 text-gray-400 hover:text-gray-100 hover:bg-white/5 transition-colors" data-svelte-h="svelte-64etik">‹</button> <button class="font-mono text-xs px-3 py-1.5 rounded-lg border border-white/10 text-gray-300 hover:text-white hover:bg-white/5 transition-colors">${escape($t("cal.today"))}</button> <button class="w-8 h-8 inline-flex items-center justify-center rounded-lg border border-white/10 text-gray-400 hover:text-gray-100 hover:bg-white/5 transition-colors" data-svelte-h="svelte-1ywiqv6">›</button></div> <h2 class="text-base font-semibold text-white tracking-tight capitalize hidden sm:block">${escape(`${MONTHS[currentMonth]} ${currentYear}`)}</h2>`}</div> <div class="flex items-center gap-2"><a href="/create" class="text-xs font-semibold text-white px-3 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">+ ${escape($t("cal.createPost"))}</a> <a href="/generate" class="text-xs font-semibold text-gray-200 px-3 py-1.5 rounded-lg border border-white/10 hover:border-[#0D7EFF]/50 hover:text-white transition-colors">✨ ${escape($t("cal.aiPlan"))}</a></div></div> ${`<div class="text-center py-16 text-gray-400">${escape($t("loading"))}</div>`}</main></div> ${``}`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-BVZg0aT5.js.map
