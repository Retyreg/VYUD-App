import { c as create_ssr_component, d as each, e as escape, f as add_attribute } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import '../../../chunks/i18n.js-zVGZWt4J.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let platformGoals;
  let authorStyles;
  let selectedAuthorStyle;
  let isContentPlan;
  let accounts = [];
  let prompts = [];
  let platform = "telegram";
  let goal = "share_insight";
  let topic = "";
  let authorStyleId = "";
  let autoPromptName = "";
  let contentPlan = [];
  let expandingItemDay = null;
  let expandingAll = false;
  let expandedPosts = {};
  const PLATFORMS = ["telegram", "linkedin", "vk", "instagram", "x", "ok", "blog"];
  const GOALS = {
    telegram: [
      {
        value: "build_audience",
        label: "Рост аудитории"
      },
      {
        value: "generate_leads",
        label: "Лидогенерация"
      },
      {
        value: "share_insight",
        label: "Поделиться экспертизой"
      },
      {
        value: "start_discussion",
        label: "Запустить дискуссию"
      },
      {
        value: "content_plan",
        label: "Контент-план"
      }
    ],
    linkedin: [
      {
        value: "build_audience",
        label: "Рост аудитории"
      },
      {
        value: "generate_leads",
        label: "Лидогенерация"
      },
      {
        value: "share_insight",
        label: "Поделиться экспертизой"
      },
      {
        value: "content_plan",
        label: "Контент-план"
      }
    ],
    vk: [
      {
        value: "build_audience",
        label: "Рост аудитории"
      },
      {
        value: "generate_leads",
        label: "Лидогенерация"
      },
      {
        value: "share_insight",
        label: "Поделиться экспертизой"
      },
      {
        value: "entertain",
        label: "Развлечь"
      },
      {
        value: "content_plan",
        label: "Контент-план"
      }
    ],
    instagram: [
      {
        value: "build_audience",
        label: "Рост аудитории"
      },
      {
        value: "share_insight",
        label: "Поделиться экспертизой"
      },
      {
        value: "entertain",
        label: "Развлечь"
      },
      {
        value: "content_plan",
        label: "Контент-план"
      }
    ],
    ok: [
      {
        value: "build_audience",
        label: "Рост аудитории"
      },
      {
        value: "generate_leads",
        label: "Лидогенерация"
      },
      {
        value: "share_insight",
        label: "Поделиться экспертизой"
      },
      {
        value: "entertain",
        label: "Развлечь"
      },
      {
        value: "content_plan",
        label: "Контент-план"
      }
    ]
  };
  const AUDIENCE_PRESETS = [
    "фаундеры SMB",
    "продакты",
    "маркетологи",
    "HR",
    "инвесторы",
    "широкая аудитория",
    "Другое"
  ];
  platformGoals = GOALS[platform] ?? GOALS["telegram"];
  {
    {
      if (!platformGoals.find((g) => g.value === goal)) {
        goal = platformGoals[0]?.value ?? "share_insight";
      }
    }
  }
  accounts.filter((a) => a.platform === platform);
  authorStyles = prompts.filter((p) => p.type === "author_style");
  selectedAuthorStyle = authorStyles.find((s) => s.id === authorStyleId);
  prompts.filter((p) => p.type === "post" && (p.platform === platform || p.platform === "all" || !p.platform));
  isContentPlan = goal === "content_plan";
  {
    {
      const exactMatch = prompts.find((p) => p.is_system && p.type === "post" && p.platform === platform && p.goal === goal);
      const fallback = prompts.find((p) => p.is_system && p.type === "post" && p.platform === "all" && p.goal === goal);
      const matched = exactMatch ?? fallback ?? null;
      matched?.id ?? null;
      autoPromptName = matched ? matched.name : "";
      matched ? matched.content : "";
    }
  }
  return `${$$result.head += `<!-- HEAD_svelte-bva594_START -->${$$result.title = `<title>Генерация — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-bva594_END -->`, ""} <div class="max-w-screen-xl mx-auto px-4 py-8"><div class="mb-6" data-svelte-h="svelte-g5xtne"><h1 class="text-2xl font-bold text-gray-100">Генерация контента</h1> <p class="text-sm text-gray-400 mt-1">Заполни форму — AI напишет пост с учётом контекста и цели</p></div> <div class="grid grid-cols-1 lg:grid-cols-2 gap-6"> <div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-4 h-fit"> <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-xyciof">Платформа</label> <div class="flex gap-2">${each(PLATFORMS, (p) => {
    return `<button class="${"px-3 py-1.5 rounded-lg text-xs font-medium transition-colors " + escape(
      platform === p ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-300 hover:bg-gray-700",
      true
    )}">${escape(p)}</button>`;
  })}</div></div>  <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-aga7kh">Цель поста</label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">${each(platformGoals, (g) => {
    return `<option${add_attribute("value", g.value, 0)}>${escape(g.label)}</option>`;
  })}</select>  ${autoPromptName && !isContentPlan ? `<p class="mt-1 text-xs text-gray-500">Шаблон: <span class="text-gray-400">${escape(autoPromptName)}</span> ${``}</p>` : ``}</div>  <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-17fo4ds">Тема</label> <input type="text" placeholder="Как мы за неделю снизили churn с 12% до 6%" class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"${add_attribute("value", topic, 0)}></div>  <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-hi56c4">Контекст и факты <span class="text-gray-600">(необязательно)</span></label> <textarea rows="4" placeholder="Цифры, имена, ссылки, личный опыт. Чем больше фактуры — тем лучше пост" class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y">${escape("")}</textarea></div>  <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-1tr175u">Аудитория <span class="text-gray-600">(необязательно)</span></label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">${each(AUDIENCE_PRESETS, (a) => {
    return `<option${add_attribute("value", a, 0)}>${escape(a)}</option>`;
  })}</select> ${``}</div>  <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-186rfd2">Стиль автора <span class="text-gray-600">(необязательно)</span></label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"><option value="" data-svelte-h="svelte-1olb2to">— Без стиля —</option>${each(authorStyles, (s) => {
    return `<option${add_attribute("value", s.id, 0)}>${escape(s.is_system ? "🔒 " : "")}${escape(s.name)}</option>`;
  })}<option value="__custom__" data-svelte-h="svelte-aulh9f">✏️ Свой стиль</option></select>  ${selectedAuthorStyle ? `<p class="mt-1 text-xs text-gray-500 leading-relaxed line-clamp-2">${escape(selectedAuthorStyle.content.slice(0, 100))}…</p>` : ``}</div>  ${``}  <div><label class="block text-sm text-gray-400 mb-1" data-svelte-h="svelte-19gh5h6">Язык</label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"><option value="ru" data-svelte-h="svelte-kb8mvn">Русский</option><option value="en" data-svelte-h="svelte-1bjraht">English</option></select></div>  <div class="border border-gray-700 rounded-xl overflow-hidden"><button class="w-full flex items-center justify-between px-4 py-3 text-sm text-gray-400 hover:text-gray-200 hover:bg-gray-800 transition-colors"><span data-svelte-h="svelte-1b1mfw7">Расширенные настройки</span> <span class="text-xs">${escape("▼")}</span></button> ${``}</div> ${``} ${isContentPlan ? `<button ${""} class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">${escape("Сгенерировать контент-план на 7 дней")}</button>` : `<button ${""} class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">${escape("Сгенерировать пост")}</button>`}</div>  <div class="flex flex-col gap-4">${``} ${``}  ${contentPlan.length > 0 ? `<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6"><div class="flex items-center justify-between mb-4 flex-wrap gap-2"><h2 class="font-semibold text-gray-100">Контент-план (${escape(contentPlan.length)} дней)</h2> <div class="flex gap-2 flex-wrap"><button ${""} class="text-xs bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">${escape("🚀 Развернуть неделю")}</button> ${Object.keys(expandedPosts).length > 0 ? `<button ${""} class="text-xs bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">${escape(`💾 Сохранить ${Object.keys(expandedPosts).length} постов`)}</button>` : `<button ${""} class="text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-200 px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">${escape("Outline → черновики")}</button>`}</div></div> <div class="flex flex-col gap-3 max-h-[600px] overflow-y-auto pr-1">${each(contentPlan, (item, i) => {
    let hasNewSchema = !!(item.weekday || item.format || item.hook);
    return ` <div class="bg-gray-800 rounded-xl p-4 flex flex-col gap-2"> <div class="flex items-center justify-between gap-2"><div class="flex items-center gap-2 flex-wrap">${item.day || item.weekday ? `<span class="text-xs font-semibold text-violet-300">${escape(item.day ? `День ${item.day}` : "")} ${escape(item.weekday ? `· ${item.weekday}` : "")} </span>` : ``} ${item.format ? `<span class="text-xs bg-gray-700 text-gray-300 px-2 py-0.5 rounded-md capitalize">${escape(item.format)}</span>` : ``}</div> <div class="flex items-center gap-2 shrink-0"><button ${expandingItemDay === item.day || expandingAll ? "disabled" : ""} class="text-xs text-violet-400 hover:text-violet-300 disabled:opacity-50 transition-colors whitespace-nowrap">${escape(expandingItemDay === item.day ? "⏳" : "📝 Сгенерировать")}</button> <button class="text-xs text-blue-400 hover:text-blue-300 transition-colors whitespace-nowrap" data-svelte-h="svelte-i0je20">✍️ В форму</button> </div></div> ${hasNewSchema ? ` ${item.topic ? `<p class="text-sm font-semibold text-gray-100">${escape(item.topic)}</p>` : ``} ${item.hook ? `<p class="text-xs text-gray-400 italic">«${escape(item.hook)}»</p>` : ``} ${item.outline?.length ? `<ul class="text-xs text-gray-300 space-y-0.5 pl-1">${each(item.outline, (point) => {
      return `<li class="before:content-['—'] before:mr-1 before:text-gray-500">${escape(point)}</li>`;
    })} </ul>` : ``} <div class="flex items-center gap-3 flex-wrap mt-1">${item.cta ? `<span class="text-xs text-emerald-400">CTA: ${escape(item.cta)}</span>` : ``} ${item.hashtags?.length ? `<span class="text-xs text-gray-500">${escape(item.hashtags.join(" "))}</span>` : ``}</div> ${item.day && expandedPosts[item.day] ? `<div class="mt-2 bg-gray-900 border border-violet-700/40 rounded-lg p-3"><p class="text-xs text-violet-400 mb-1" data-svelte-h="svelte-ar0vd7">Развёрнутый пост:</p> <textarea rows="6" class="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100 outline-none focus:ring-1 focus:ring-violet-500 resize-y">${escape(expandedPosts[item.day] || "")}</textarea> </div>` : ``}` : ` ${item.title ? `<p class="text-xs font-semibold text-gray-300">${escape(item.title)}</p>` : ``} <p class="text-sm text-gray-200 whitespace-pre-wrap">${escape(item.content)}</p>`} </div>`;
  })}</div></div>` : ``} ${contentPlan.length === 0 ? `<div class="bg-gray-900 border border-gray-800 rounded-2xl p-12 text-center" data-svelte-h="svelte-16qw0xv"><p class="text-4xl mb-3">🤖</p> <p class="text-gray-400 text-sm">Заполни форму слева и нажми «Сгенерировать»</p></div>` : ``}</div></div></div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-DUcKbXUh.js.map
