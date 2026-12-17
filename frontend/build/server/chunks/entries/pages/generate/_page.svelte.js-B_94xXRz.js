import { c as create_ssr_component, b as subscribe, e as escape, d as each, f as add_attribute } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { l as lang } from '../../../chunks/i18n.js-X-TWIswQ.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let platformGoals;
  let authorStyles;
  let selectedAuthorStyle;
  let isContentPlan;
  let $lang, $$unsubscribe_lang;
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  let L;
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
  L = $lang === "ru" ? {
    title: "Генерация",
    h1: "Генерация контента",
    sub: "Заполни форму — AI напишет пост с учётом контекста и цели",
    error: "Ошибка",
    genError: "Ошибка генерации",
    networkErr: "Ошибка сети",
    provider: "провайдер",
    noCredits: "Недостаточно кредитов — пополните баланс в разделе «Тарифы» или через @VyudPublisherBot",
    imageUploadFail: "Не удалось загрузить изображение",
    imageGenFail: "Не удалось сгенерировать изображение",
    genFirstOrTopic: "Сначала сгенерируйте пост или введите тему",
    genFirst: "Сначала сгенерируй пост",
    enterTopic: "Введи тему",
    pickAccount: "Выбери аккаунт для публикации",
    publishFail: "Не удалось опубликовать",
    publishFailStatus: (st) => `Публикация не удалась (статус: ${st}). Подробности — в Черновиках.`,
    savedDraft: "Сохранено как черновик",
    scheduledMsg: "Запланировано",
    publishedMsg: "Опубликовано",
    savedN: (a, b) => `Сохранено ${a}/${b} постов`,
    savedExpanded: (n) => `Сохранено ${n} развёрнутых постов на расписание`,
    expandedN: (a, b) => `Развёрнуто ${a}/${b}...`,
    expandedCount: (n) => `Развёрнуто ${n} постов`,
    fallback: (r, p) => `⚠️ ${r} недоступен — использовал ${p}`,
    fallback2: (r, p, m) => `⚠️ ${r} недоступен — использовал ${p} (${m})`,
    platform: "Платформа",
    goal: "Цель поста",
    topic: "Тема",
    optional: "необязательно",
    template: "Шаблон",
    overridden: "перекрыт вручную",
    topicPh: "Как мы за неделю снизили churn с 12% до 6%",
    context: "Контекст и факты",
    contextPh: "Цифры, имена, ссылки, личный опыт. Чем больше фактуры — тем лучше пост",
    audience: "Аудитория",
    audiencePh: "Опиши свою аудиторию",
    style: "Стиль автора",
    noStyle: "— Без стиля —",
    customStyle: "✏️ Свой стиль",
    examples: "Ваши примеры постов",
    examplesPh: "Вставьте 1-3 своих поста. Модель скопирует ваш стиль.",
    langLabel: "Язык",
    ruLang: "Русский",
    advanced: "Расширенные настройки",
    modelLabel: "Модель AI (400+ через OpenRouter)",
    modelSearch: "Поиск: claude, gpt, llama, deepseek…",
    lengthLabel: "Длина поста",
    promptOverride: "Шаблон промпта (override)",
    auto: "Авто",
    notSet: "не выбран",
    result: "Результат",
    chars: "символов",
    refineTitle: "Доработать",
    customRequest: "+ Свой запрос",
    refinePh: "Например: убери последний абзац, добавь призыв к действию",
    apply: "Применить",
    refining: "⏳ Дорабатываю...",
    image: "Изображение",
    loading: "Загрузка...",
    uploadBtn: "📎 Загрузить",
    genImgBusy: "Генерация...",
    genImg: "🎨 Сгенерировать",
    account: "Аккаунт",
    selectAccount: "Выбрать аккаунт",
    scheduleOn: "Запланировать на",
    draftBtn: "Черновик",
    scheduleBtn: "Запланировать",
    publishBtn: "Опубликовать",
    genPlanBusy: "Генерирую план...",
    genPlan: "Сгенерировать контент-план на 7 дней",
    genBusy: "Генерирую...",
    genPost: "Сгенерировать пост",
    expandWeek: "🚀 Развернуть неделю",
    outlineToDrafts: "Outline → черновики",
    planTitle: (n) => `Контент-план (${n} дней)`,
    saveExpandedN: (n) => `💾 Сохранить ${n} постов`,
    day: (n) => `День ${n}`,
    genItem: "📝 Сгенерировать",
    toForm: "✍️ В форму",
    expandedPost: "Развёрнутый пост:",
    empty: "Заполни форму слева и нажми «Сгенерировать»",
    refineShorter: "✂️ Короче",
    refineSharper: "🔥 Острее",
    refineNo_cliches: "✨ Без штампов",
    refineMore_concrete: "🎯 Больше конкретики",
    refineSofter: "🤝 Мягче",
    refineMore_emotional: "💬 Эмоциональнее",
    goal_build_audience: "Рост аудитории",
    goal_generate_leads: "Лидогенерация",
    goal_share_insight: "Поделиться экспертизой",
    goal_start_discussion: "Запустить дискуссию",
    goal_entertain: "Развлечь",
    goal_content_plan: "Контент-план",
    len_short: "Короткий",
    len_medium: "Средний",
    len_long: "Длинный",
    aud_0: "фаундеры SMB",
    aud_1: "продакты",
    aud_2: "маркетологи",
    aud_3: "HR",
    aud_4: "инвесторы",
    aud_5: "широкая аудитория",
    aud_6: "Другое"
  } : {
    title: "Generate",
    h1: "AI Content Generation",
    sub: "Fill in the form — the AI writes the post with your context and goal in mind",
    error: "Error",
    genError: "Generation error",
    networkErr: "Network error",
    provider: "provider",
    noCredits: "Not enough credits — top up in Pricing or via @VyudPublisherBot",
    imageUploadFail: "Failed to upload the image",
    imageGenFail: "Failed to generate the image",
    genFirstOrTopic: "Generate a post first or enter a topic",
    genFirst: "Generate a post first",
    enterTopic: "Enter a topic",
    pickAccount: "Pick an account to publish to",
    publishFail: "Publishing failed",
    publishFailStatus: (st) => `Publishing failed (status: ${st}). See Drafts for details.`,
    savedDraft: "Saved as draft",
    scheduledMsg: "Scheduled",
    publishedMsg: "Published",
    savedN: (a, b) => `Saved ${a}/${b} posts`,
    savedExpanded: (n) => `Saved ${n} expanded posts to the schedule`,
    expandedN: (a, b) => `Expanded ${a}/${b}...`,
    expandedCount: (n) => `Expanded ${n} posts`,
    fallback: (r, p) => `⚠️ ${r} unavailable — used ${p}`,
    fallback2: (r, p, m) => `⚠️ ${r} unavailable — used ${p} (${m})`,
    platform: "Platform",
    goal: "Post goal",
    topic: "Topic",
    optional: "optional",
    template: "Template",
    overridden: "overridden manually",
    topicPh: "How we cut churn from 12% to 6% in a week",
    context: "Context & facts",
    contextPh: "Numbers, names, links, personal experience. The more facts, the better the post",
    audience: "Audience",
    audiencePh: "Describe your audience",
    style: "Author style",
    noStyle: "— No style —",
    customStyle: "✏️ Custom style",
    examples: "Your example posts",
    examplesPh: "Paste 1-3 of your posts. The model will copy your style.",
    langLabel: "Language",
    ruLang: "Russian",
    advanced: "Advanced settings",
    modelLabel: "AI model (400+ via OpenRouter)",
    modelSearch: "Search: claude, gpt, llama, deepseek…",
    lengthLabel: "Post length",
    promptOverride: "Prompt template (override)",
    auto: "Auto",
    notSet: "not set",
    result: "Result",
    chars: "characters",
    refineTitle: "Refine",
    customRequest: "+ Custom request",
    refinePh: "e.g. drop the last paragraph, add a call to action",
    apply: "Apply",
    refining: "⏳ Refining...",
    image: "Image",
    loading: "Loading...",
    uploadBtn: "📎 Upload",
    genImgBusy: "Generating...",
    genImg: "🎨 Generate",
    account: "Account",
    selectAccount: "Select account",
    scheduleOn: "Schedule for",
    draftBtn: "Draft",
    scheduleBtn: "Schedule",
    publishBtn: "Publish",
    genPlanBusy: "Generating plan...",
    genPlan: "Generate a 7-day content plan",
    genBusy: "Generating...",
    genPost: "Generate post",
    expandWeek: "🚀 Expand the week",
    outlineToDrafts: "Outline → drafts",
    planTitle: (n) => `Content plan (${n} days)`,
    saveExpandedN: (n) => `💾 Save ${n} posts`,
    day: (n) => `Day ${n}`,
    genItem: "📝 Generate",
    toForm: "✍️ To form",
    expandedPost: "Expanded post:",
    empty: "Fill in the form on the left and click Generate",
    refineShorter: "✂️ Shorter",
    refineSharper: "🔥 Sharper",
    refineNo_cliches: "✨ No clichés",
    refineMore_concrete: "🎯 More concrete",
    refineSofter: "🤝 Softer",
    refineMore_emotional: "💬 More emotional",
    goal_build_audience: "Grow audience",
    goal_generate_leads: "Generate leads",
    goal_share_insight: "Share expertise",
    goal_start_discussion: "Start a discussion",
    goal_entertain: "Entertain",
    goal_content_plan: "Content plan",
    len_short: "Short",
    len_medium: "Medium",
    len_long: "Long",
    aud_0: "SMB founders",
    aud_1: "Product managers",
    aud_2: "Marketers",
    aud_3: "HR",
    aud_4: "Investors",
    aud_5: "General audience",
    aud_6: "Other"
  };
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
  $$unsubscribe_lang();
  return `${$$result.head += `<!-- HEAD_svelte-1v1kms1_START -->${$$result.title = `<title>${escape(L.title)} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-1v1kms1_END -->`, ""} <div class="max-w-screen-xl mx-auto px-4 py-8"><div class="mb-6"><h1 class="text-2xl font-bold text-gray-100">${escape(L.h1)}</h1> <p class="text-sm text-gray-400 mt-1">${escape(L.sub)}</p></div> <div class="grid grid-cols-1 lg:grid-cols-2 gap-6"> <div class="bg-gray-900 border border-gray-800 rounded-2xl p-6 flex flex-col gap-4 h-fit"> <div><label class="block text-sm text-gray-400 mb-1">${escape(L.platform)}</label> <div class="flex gap-2">${each(PLATFORMS, (p) => {
    return `<button class="${"px-3 py-1.5 rounded-lg text-xs font-medium transition-colors " + escape(
      platform === p ? "bg-violet-600 text-white" : "bg-gray-800 text-gray-300 hover:bg-gray-700",
      true
    )}">${escape(p)}</button>`;
  })}</div></div>  <div><label class="block text-sm text-gray-400 mb-1">${escape(L.goal)}</label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">${each(platformGoals, (g) => {
    return `<option${add_attribute("value", g.value, 0)}>${escape(L["goal_" + g.value])}</option>`;
  })}</select>  ${autoPromptName && !isContentPlan ? `<p class="mt-1 text-xs text-gray-500">${escape(L.template)}: <span class="text-gray-400">${escape(autoPromptName)}</span> ${``}</p>` : ``}</div>  <div><label class="block text-sm text-gray-400 mb-1">${escape(L.topic)}</label> <input type="text"${add_attribute("placeholder", L.topicPh, 0)} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"${add_attribute("value", topic, 0)}></div>  <div><label class="block text-sm text-gray-400 mb-1">${escape(L.context)} <span class="text-gray-600">(${escape(L.optional)})</span></label> <textarea rows="4"${add_attribute("placeholder", L.contextPh, 0)} class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500 resize-y">${escape("")}</textarea></div>  <div><label class="block text-sm text-gray-400 mb-1">${escape(L.audience)} <span class="text-gray-600">(${escape(L.optional)})</span></label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500">${each(AUDIENCE_PRESETS, (a) => {
    return `<option${add_attribute("value", a, 0)}>${escape(L["aud_" + AUDIENCE_PRESETS.indexOf(a)])}</option>`;
  })}</select> ${``}</div>  <div><label class="block text-sm text-gray-400 mb-1">${escape(L.style)} <span class="text-gray-600">(${escape(L.optional)})</span></label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"><option value="">${escape(L.noStyle)}</option>${each(authorStyles, (s) => {
    return `<option${add_attribute("value", s.id, 0)}>${escape(s.is_system ? "🔒 " : "")}${escape(s.name)}</option>`;
  })}<option value="__custom__">${escape(L.customStyle)}</option></select>  ${selectedAuthorStyle ? `<p class="mt-1 text-xs text-gray-500 leading-relaxed line-clamp-2">${escape(selectedAuthorStyle.content.slice(0, 100))}…</p>` : ``}</div>  ${``}  <div><label class="block text-sm text-gray-400 mb-1">${escape(L.langLabel)}</label> <select class="w-full bg-gray-800 border border-gray-700 rounded-xl px-3 py-2.5 text-sm text-gray-100 outline-none focus:ring-2 focus:ring-violet-500"><option value="ru">${escape(L.ruLang)}</option><option value="en" data-svelte-h="svelte-1bjraht">English</option></select></div>  <div class="border border-gray-700 rounded-xl overflow-hidden"><button class="w-full flex items-center justify-between px-4 py-3 text-sm text-gray-400 hover:text-gray-200 hover:bg-gray-800 transition-colors"><span>${escape(L.advanced)}</span> <span class="text-xs">${escape("▼")}</span></button> ${``}</div> ${``} ${isContentPlan ? `<button ${""} class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">${escape(L.genPlan)}</button>` : `<button ${""} class="w-full bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 text-sm transition-colors">${escape(L.genPost)}</button>`}</div>  <div class="flex flex-col gap-4">${``} ${``}  ${contentPlan.length > 0 ? `<div class="bg-gray-900 border border-gray-800 rounded-2xl p-6"><div class="flex items-center justify-between mb-4 flex-wrap gap-2"><h2 class="font-semibold text-gray-100">${escape(L.planTitle(contentPlan.length))}</h2> <div class="flex gap-2 flex-wrap"><button ${""} class="text-xs bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">${escape(L.expandWeek)}</button> ${Object.keys(expandedPosts).length > 0 ? `<button ${""} class="text-xs bg-green-700 hover:bg-green-600 disabled:opacity-60 text-white px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">${escape(L.saveExpandedN(Object.keys(expandedPosts).length))}</button>` : `<button ${""} class="text-xs bg-gray-700 hover:bg-gray-600 disabled:opacity-60 text-gray-200 px-3 py-1.5 rounded-lg transition-colors whitespace-nowrap">${escape(L.outlineToDrafts)}</button>`}</div></div> <div class="flex flex-col gap-3 max-h-[600px] overflow-y-auto pr-1">${each(contentPlan, (item, i) => {
    let hasNewSchema = !!(item.weekday || item.format || item.hook);
    return ` <div class="bg-gray-800 rounded-xl p-4 flex flex-col gap-2"> <div class="flex items-center justify-between gap-2"><div class="flex items-center gap-2 flex-wrap">${item.day || item.weekday ? `<span class="text-xs font-semibold text-violet-300">${escape(item.day ? L.day(item.day) : "")} ${escape(item.weekday ? `· ${item.weekday}` : "")} </span>` : ``} ${item.format ? `<span class="text-xs bg-gray-700 text-gray-300 px-2 py-0.5 rounded-md capitalize">${escape(item.format)}</span>` : ``}</div> <div class="flex items-center gap-2 shrink-0"><button ${expandingItemDay === item.day || expandingAll ? "disabled" : ""} class="text-xs text-violet-400 hover:text-violet-300 disabled:opacity-50 transition-colors whitespace-nowrap">${escape(expandingItemDay === item.day ? "⏳" : L.genItem)}</button> <button class="text-xs text-blue-400 hover:text-blue-300 transition-colors whitespace-nowrap">${escape(L.toForm)}</button> </div></div> ${hasNewSchema ? ` ${item.topic ? `<p class="text-sm font-semibold text-gray-100">${escape(item.topic)}</p>` : ``} ${item.hook ? `<p class="text-xs text-gray-400 italic">«${escape(item.hook)}»</p>` : ``} ${item.outline?.length ? `<ul class="text-xs text-gray-300 space-y-0.5 pl-1">${each(item.outline, (point) => {
      return `<li class="before:content-['—'] before:mr-1 before:text-gray-500">${escape(point)}</li>`;
    })} </ul>` : ``} <div class="flex items-center gap-3 flex-wrap mt-1">${item.cta ? `<span class="text-xs text-emerald-400">CTA: ${escape(item.cta)}</span>` : ``} ${item.hashtags?.length ? `<span class="text-xs text-gray-500">${escape(item.hashtags.join(" "))}</span>` : ``}</div> ${item.day && expandedPosts[item.day] ? `<div class="mt-2 bg-gray-900 border border-violet-700/40 rounded-lg p-3"><p class="text-xs text-violet-400 mb-1">${escape(L.expandedPost)}</p> <textarea rows="6" class="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs text-gray-100 outline-none focus:ring-1 focus:ring-violet-500 resize-y">${escape(expandedPosts[item.day] || "")}</textarea> </div>` : ``}` : ` ${item.title ? `<p class="text-xs font-semibold text-gray-300">${escape(item.title)}</p>` : ``} <p class="text-sm text-gray-200 whitespace-pre-wrap">${escape(item.content)}</p>`} </div>`;
  })}</div></div>` : ``} ${contentPlan.length === 0 ? `<div class="bg-gray-900 border border-gray-800 rounded-2xl p-12 text-center"><p class="text-4xl mb-3" data-svelte-h="svelte-j7c8ge">🤖</p> <p class="text-gray-400 text-sm">${escape(L.empty)}</p></div>` : ``}</div></div></div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-B_94xXRz.js.map
