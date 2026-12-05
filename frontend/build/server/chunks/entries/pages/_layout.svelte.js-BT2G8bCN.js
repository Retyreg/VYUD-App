import { c as create_ssr_component, b as subscribe, e as escape, d as each, v as validate_component, f as add_attribute } from '../../chunks/ssr.js-DUXB9Nhi.js';
import { p as page } from '../../chunks/stores.js-CHddQwtx.js';
import '../../chunks/client.js-Uer3RSIO.js';
import { w as writable } from '../../chunks/index.js-C7_p4tRd.js';
import { t, l as lang } from '../../chunks/i18n.js-zVGZWt4J.js';
import '../../chunks/exports.js-pSybUuQm.js';

const paywallPackages = writable(null);
const creditBalance = writable(null);
const PaywallModal = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let $paywallPackages, $$unsubscribe_paywallPackages;
  $$unsubscribe_paywallPackages = subscribe(paywallPackages, (value) => $paywallPackages = value);
  $$unsubscribe_paywallPackages();
  return ` ${$paywallPackages ? `<div class="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/70" role="presentation"><div class="bg-gray-900 border border-gray-800 rounded-2xl w-full max-w-2xl p-6 shadow-2xl" role="dialog" aria-modal="true" aria-labelledby="paywall-title"><div class="flex items-start justify-between gap-4 mb-4"><div data-svelte-h="svelte-1ihhkuy"><h2 id="paywall-title" class="font-display text-xl font-bold text-gray-100">Закончились кредиты</h2> <p class="text-sm text-gray-400 mt-1">Купите пакет кредитов в Telegram Stars, чтобы генерировать на наших ключах.
						Или добавьте свой API-ключ в Настройках (BYOK) — тогда генерация бесплатна.</p></div> <button aria-label="Закрыть" class="text-gray-400 hover:text-gray-100 text-xl leading-none px-2 py-1 rounded-lg hover:bg-gray-800 transition-colors" data-svelte-h="svelte-l2y73h">×</button></div> ${``} <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">${each($paywallPackages, (p) => {
    return `<div class="${"rounded-2xl p-5 border " + escape(
      p.id === "pro" ? "border-vyud-blue bg-vyud-blue/10 relative" : "border-gray-800 bg-gray-800/40",
      true
    )}">${p.id === "pro" ? `<span class="absolute -top-3 left-1/2 -translate-x-1/2 bg-vyud-blue text-white text-xs font-semibold px-3 py-1 rounded-full" data-svelte-h="svelte-m5y4rh">Популярный</span>` : ``} <div class="font-semibold text-gray-100">${escape(p.title)}</div> <div class="mt-2 text-2xl font-bold text-gray-100">${escape(p.stars)} ⭐</div> <div class="mt-1 text-sm font-medium text-vyud-blue">${escape(p.credits)} кредитов</div> ${p.description ? `<div class="mt-2 text-xs text-gray-400">${escape(p.description)}</div>` : ``} </div>`;
  })}</div> <button ${""} class="w-full bg-vyud-blue hover:bg-vyud-blue-dark disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">${escape("Купить кредиты в Telegram")}</button></div></div>` : ``}`;
});
const Layout = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let isPublicPage;
  let isAuthPage;
  let navItems;
  let $t, $$unsubscribe_t;
  let $page, $$unsubscribe_page;
  let $lang, $$unsubscribe_lang;
  let $creditBalance, $$unsubscribe_creditBalance;
  $$unsubscribe_t = subscribe(t, (value) => $t = value);
  $$unsubscribe_page = subscribe(page, (value) => $page = value);
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  $$unsubscribe_creditBalance = subscribe(creditBalance, (value) => $creditBalance = value);
  const PUBLIC_ROUTES = ["/", "/login", "/register"];
  function isPublicPath(p) {
    return p === "/" || PUBLIC_ROUTES.filter((r) => r !== "/").some((r) => p.startsWith(r));
  }
  isPublicPage = isPublicPath($page.url.pathname);
  isAuthPage = $page.url.pathname.startsWith("/login") || $page.url.pathname.startsWith("/register");
  navItems = [
    {
      href: "/calendar",
      label: $t("nav.calendar"),
      icon: "📅"
    },
    {
      href: "/create",
      label: $t("nav.create"),
      icon: "✏️"
    },
    {
      href: "/generate",
      label: $t("nav.generate"),
      icon: "🤖"
    },
    {
      href: "/drafts",
      label: $t("nav.drafts"),
      icon: "📝"
    },
    {
      href: "/reels",
      label: $t("nav.reels"),
      icon: "🎬"
    },
    {
      href: "/settings",
      label: $t("nav.settings"),
      icon: "⚙️"
    },
    {
      href: "/analytics",
      label: $t("nav.analytics"),
      icon: "📊"
    },
    {
      href: "/billing",
      label: $t("nav.billing"),
      icon: "💎"
    }
  ];
  $$unsubscribe_t();
  $$unsubscribe_page();
  $$unsubscribe_lang();
  $$unsubscribe_creditBalance();
  return `${isPublicPage ? `${isAuthPage ? `<button class="fixed top-4 right-4 z-50 text-xs font-semibold px-2.5 py-1 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 hover:text-gray-100 transition-colors border border-gray-700" title="Switch language">${escape($lang === "ru" ? "EN" : "RU")}</button>` : ``} ${slots.default ? slots.default({}) : ``}` : `<div class="flex flex-col min-h-screen"><header class="border-b border-gray-800 bg-gray-900 sticky top-0 z-50"><div class="max-w-screen-2xl mx-auto px-4 h-14 flex items-center justify-between"><div class="flex items-center gap-6"><a href="/" class="flex items-center gap-2.5 shrink-0" data-svelte-h="svelte-1u0q9p1"><img src="/logo-mark.svg" alt="VYUD" class="w-8 h-8"> <span class="font-display font-bold text-lg tracking-tight leading-none"><span class="text-white">VYUD</span><span class="text-vyud-blue">Publisher</span></span></a> <nav class="hidden md:flex items-center gap-1">${each(navItems, (item) => {
    return `<a${add_attribute("href", item.href, 0)} class="${"flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm transition-colors " + escape(
      $page.url.pathname === item.href ? "bg-violet-600/20 text-violet-300" : "text-gray-400 hover:text-gray-100 hover:bg-gray-800",
      true
    )}"><span>${escape(item.icon)}</span> <span>${escape(item.label)}</span> </a>`;
  })}</nav></div> <div class="flex items-center gap-2">${$creditBalance !== null ? `<button title="Кредиты — нажмите, чтобы пополнить через Telegram" class="flex items-center gap-1.5 text-sm font-semibold px-2.5 py-1 rounded-lg bg-violet-600/20 hover:bg-violet-600/30 text-violet-200 transition-colors border border-violet-500/40"><span data-svelte-h="svelte-14u9fr7">⚡</span> <span>${escape($creditBalance)}</span></button>` : ``} <button class="text-xs font-semibold px-2.5 py-1 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 hover:text-gray-100 transition-colors border border-gray-700" title="Switch language">${escape($lang === "ru" ? "EN" : "RU")}</button> <button class="text-sm text-gray-400 hover:text-gray-100 transition-colors px-3 py-1.5 rounded-md hover:bg-gray-800">${escape($t("nav.logout"))}</button></div></div>  <div class="md:hidden flex items-center gap-1 px-4 pb-2 overflow-x-auto">${each(navItems, (item) => {
    return `<a${add_attribute("href", item.href, 0)} class="${"flex items-center gap-1 px-3 py-1.5 rounded-md text-xs whitespace-nowrap transition-colors " + escape(
      $page.url.pathname === item.href ? "bg-violet-600/20 text-violet-300" : "text-gray-400 hover:text-gray-100 hover:bg-gray-800",
      true
    )}"><span>${escape(item.icon)}</span> <span>${escape(item.label)}</span> </a>`;
  })}</div></header> ${``} <main class="flex-1">${slots.default ? slots.default({}) : ``}</main></div>`}  ${validate_component(PaywallModal, "PaywallModal").$$render($$result, {}, {}, {})}`;
});

export { Layout as default };
//# sourceMappingURL=_layout.svelte.js-BT2G8bCN.js.map
