import { c as create_ssr_component, b as subscribe, e as escape, v as validate_component, d as each } from '../../chunks/ssr.js-DUXB9Nhi.js';
import '../../chunks/client.js-Uer3RSIO.js';
import { l as lang } from '../../chunks/i18n.js-X-TWIswQ.js';
import '../../chunks/exports.js-pSybUuQm.js';
import '../../chunks/index.js-C7_p4tRd.js';

const NICHES = [
  { id: "coach", ru: "Эксперт / Коуч", en: "Expert / Coach" },
  { id: "founder", ru: "IT-фаундер", en: "Tech Founder" },
  { id: "services", ru: "Бизнес / Услуги", en: "Service Business" }
];
const MODELS = [
  { id: "claude", label: "Claude 3.5 Sonnet", tone: "Nuanced · narrative" },
  { id: "gpt4o", label: "GPT-4o", tone: "Structured · punchy" },
  { id: "gemini", label: "Gemini Flash", tone: "Fast · visual-first" },
  { id: "llama", label: "Llama 3.3", tone: "Direct · concise" }
];
const CHANNELS = [
  { id: "telegram", label: "Telegram", color: "bg-sky-400" },
  { id: "linkedin", label: "LinkedIn", color: "bg-blue-500" },
  { id: "instagram", label: "Instagram", color: "bg-pink-500" }
];
const POSTS = {
  ru: {
    coach: {
      claude: {
        title: "Почему ваши посты не читают",
        body: "Я провожу 6 консультаций в неделю и вижу одну и ту же ошибку: эксперт пишет о процессе, а не о результате клиента.\n\nЛюди не покупают методологию. Они покупают версию себя «после».\n\nПопробуйте сегодня: возьмите последний пост и посчитайте — сколько в нём предложений про вас, и сколько про читателя. Пришлите цифру в комментарии — разберём вместе. 👇",
        slots: [
          { time: "Пн · 10:00", channel: "telegram", label: "Пн · 10:00", likes: "1 240 просм." },
          { time: "Ср · 09:30", channel: "linkedin", label: "Ср · 09:30", likes: "342 реакций" },
          { time: "Чт · 19:00", channel: "instagram", label: "Чт · 19:00", likes: "860 охват" }
        ]
      },
      gpt4o: {
        title: "3 ошибки эксперта в контенте",
        body: "Работаю с экспертами 4 года. Три ошибки повторяются у 90%:\n\n1. Пост о себе, а не о клиенте.\n2. Ноль конкретики — «помогу изменить жизнь».\n3. Нет CTA — читатель уходит молча.\n\nЧек на 5 минут: откройте 3 последних поста, найдите в каждом имя клиента и цифру результата. Не нашли — я знаю, как это чинить. Сохраните пост и попробуйте.",
        slots: [
          { time: "Пн · 10:00", channel: "telegram", label: "Пн · 10:00", likes: "1 240 просм." },
          { time: "Ср · 09:30", channel: "linkedin", label: "Ср · 09:30", likes: "342 реакций" },
          { time: "Пт · 19:00", channel: "instagram", label: "Пт · 19:00", likes: "860 охват" }
        ]
      },
      gemini: {
        title: "Контент-план коуча на месяц за вечер",
        body: "План прост:\n\n• 4 поста «ошибка → решение»\n• 4 кейса «было → стало»\n• 4 формата «вопрос → мой ответ»\n• 4 личных истории\n\nЭто 16 готовых слотов. Каждую неделю — один день написания, остальное делает очередь автопостинга.\n\nСохраните структуру — и ваш календарь перестанет быть пустым.",
        slots: [
          { time: "Вт · 10:00", channel: "telegram", label: "Вт · 10:00", likes: "1 240 просм." },
          { time: "Чт · 09:30", channel: "linkedin", label: "Чт · 09:30", likes: "342 реакций" },
          { time: "Сб · 12:00", channel: "instagram", label: "Сб · 12:00", likes: "860 охват" }
        ]
      },
      llama: {
        title: "Честный разбор: почему «продающий» пост не продаёт",
        body: "Прямо скажу: длинные «продающие» посты не работают. Работает короткий формат:\n\n— боль клиента в первой строке;\n— одно решение;\n— один шаг.\n\n7 строк. 40 секунд. Больше конверсий, чем у лонгрида на 3000 знаков.",
        slots: [
          { time: "Пн · 10:00", channel: "telegram", label: "Пн · 10:00", likes: "1 240 просм." },
          { time: "Ср · 09:30", channel: "linkedin", label: "Ср · 09:30", likes: "342 реакций" },
          { time: "Чт · 19:00", channel: "instagram", label: "Чт · 19:00", likes: "860 охват" }
        ]
      }
    },
    founder: {
      claude: {
        title: "Что я понял, когда наш первый клиент отказался",
        body: "Мы девять месяцев пилили продукт. Показали клиенту — «интересно, но не сейчас».\n\nТогда я перестал строить и начал продавать черновик: одна страница, один сценарий, одна цена.\n\nЧерез две недели — первый контракт. Вывод простой: рынок платит не за инженерное совершенство, а за снятую боль. Стройте на диалоге, а не на гипотезах.",
        slots: [
          { time: "Пн · 09:00", channel: "linkedin", label: "Пн · 09:00", likes: "512 реакций" },
          { time: "Ср · 12:00", channel: "telegram", label: "Ср · 12:00", likes: "2 100 просм." },
          { time: "Пт · 18:00", channel: "instagram", label: "Пт · 18:00", likes: "940 охват" }
        ]
      },
      gpt4o: {
        title: "MVP за 3 недели: чек-лист фаундера",
        body: "Как мы выкатили MVP за 21 день:\n\n1. День 1–3: один пользовательский сценарий.\n2. День 4–10: только ядро, без админки.\n3. День 11–14: ручной онбординг первых 10 клиентов.\n4. День 15–21: метрика retention, а не фичи.\n\nГлавный фильтр каждого решения: «приближает ли это нас к первой оплате?» Всё остальное — потом.",
        slots: [
          { time: "Пн · 09:00", channel: "linkedin", label: "Пн · 09:00", likes: "512 реакций" },
          { time: "Ср · 12:00", channel: "telegram", label: "Ср · 12:00", likes: "2 100 просм." },
          { time: "Пт · 18:00", channel: "instagram", label: "Пт · 18:00", likes: "940 охват" }
        ]
      },
      gemini: {
        title: "Демо-день вместо роадмапа",
        body: "Мы отменили роадмап и ввели демо-день: каждую пятницу команда показывает работающий билд.\n\nЧто изменилось:\n• фичи нарезаются на живые куски;\n• продажи видят прогресс каждый день;\n• демо — это и есть маркетинг.\n\nКлип с демо уходит в соцсети в тот же вечер. Контент и продукт едут в одной повозке.",
        slots: [
          { time: "Вт · 09:00", channel: "linkedin", label: "Вт · 09:00", likes: "512 реакций" },
          { time: "Чт · 12:00", channel: "telegram", label: "Чт · 12:00", likes: "2 100 просм." },
          { time: "Сб · 11:00", channel: "instagram", label: "Сб · 11:00", likes: "940 охват" }
        ]
      },
      llama: {
        title: "Коротко: почему не надо искать второго со-фаундера",
        body: "Спрашивают часто. Отвечаю коротко:\n\n— Второй со-фаундер не заменит продажи.\n— Продажи не заменит продукт.\n— Ищите клиентов, а не партнёров.\n\nКогда появятся 10 платящих, вопросы про «синергию» отпадут сами.",
        slots: [
          { time: "Пн · 09:00", channel: "linkedin", label: "Пн · 09:00", likes: "512 реакций" },
          { time: "Ср · 12:00", channel: "telegram", label: "Ср · 12:00", likes: "2 100 просм." },
          { time: "Пт · 18:00", channel: "instagram", label: "Пт · 18:00", likes: "940 охват" }
        ]
      }
    },
    services: {
      claude: {
        title: "Как салон увеличил запись из соцсетей в 3 раза",
        body: "Салону из Алматы мы переписали контент за месяц.\n\nБыло: репосты прайса. Стало: истории мастеров, «до/после», ответы на реальные вопросы клиентов.\n\nРезультат: заявки из Instagram выросли в 3 раза, а администратор перестал отвечать на одни и те же вопросы — их закрыл контент.\n\nЛюди записываются туда, где им понятно и тепло.",
        slots: [
          { time: "Вт · 11:00", channel: "instagram", label: "Вт · 11:00", likes: "1 480 охват" },
          { time: "Чт · 18:00", channel: "telegram", label: "Чт · 18:00", likes: "980 просм." },
          { time: "Сб · 12:00", channel: "linkedin", label: "Сб · 12:00", likes: "230 реакций" }
        ]
      },
      gpt4o: {
        title: "5 тем, которые приводят клиентов в сервисный бизнес",
        body: "Контент-план для салона, студии или клиники на месяц:\n\n1. Кейс «было → стало».\n2. Ответ на частый вопрос клиента.\n3. Ошибки, которые дорого обходятся.\n4. День из жизни команды.\n5. Срочная причина прийти сейчас.\n\nКаждый слот = 15 минут на написание с AI-черновиком. Публикация — по расписанию, без ручного постинга.",
        slots: [
          { time: "Вт · 11:00", channel: "instagram", label: "Вт · 11:00", likes: "1 480 охват" },
          { time: "Чт · 18:00", channel: "telegram", label: "Чт · 18:00", likes: "980 просм." },
          { time: "Сб · 12:00", channel: "linkedin", label: "Сб · 12:00", likes: "230 реакций" }
        ]
      },
      gemini: {
        title: "Визуал решает: как мы упакывали студию",
        body: "У студии интерьеров был сильный продукт и слабая лента. Что сделали:\n\n• единый свет в съёмке;\n• шаблоны каруселей в фирменном стиле;\n• подписи в одном тоне.\n\nОхват вырос в 2,4 раза, лиды — на 60%. Красиво + системно = заявки.",
        slots: [
          { time: "Ср · 11:00", channel: "instagram", label: "Ср · 11:00", likes: "1 480 охват" },
          { time: "Пт · 18:00", channel: "telegram", label: "Пт · 18:00", likes: "980 просм." },
          { time: "Вс · 12:00", channel: "linkedin", label: "Вс · 12:00", likes: "230 реакций" }
        ]
      },
      llama: {
        title: "Короткий ответ: сколько постов нужно малому бизнесу",
        body: "Частый вопрос. Отвечаю честно:\n\n— 3 поста в неделю достаточно.\n— Если они про клиента, а не про вас.\n— Регулярность важнее объёма.\n\nПоставьте очередь на месяц и не думайте о постах каждый день.",
        slots: [
          { time: "Вт · 11:00", channel: "instagram", label: "Вт · 11:00", likes: "1 480 охват" },
          { time: "Чт · 18:00", channel: "telegram", label: "Чт · 18:00", likes: "980 просм." },
          { time: "Сб · 12:00", channel: "linkedin", label: "Сб · 12:00", likes: "230 реакций" }
        ]
      }
    }
  },
  en: {
    coach: {
      claude: {
        title: "Why nobody reads your posts",
        body: `I run six consulting sessions a week and see the same mistake: experts write about their process, not the client's outcome.

People don't buy methodology. They buy a vision of themselves "after".

Try this today: take your latest post and count how many sentences are about you — and how many are about the reader. Drop the number in the comments, let's break it down. 👇`,
        slots: [
          { time: "Mon · 10:00", channel: "telegram", label: "Mon · 10:00", likes: "1,240 views" },
          { time: "Wed · 09:30", channel: "linkedin", label: "Wed · 09:30", likes: "342 reactions" },
          { time: "Thu · 19:00", channel: "instagram", label: "Thu · 19:00", likes: "860 reach" }
        ]
      },
      gpt4o: {
        title: "3 content mistakes experts keep making",
        body: `Four years of working with experts, three mistakes repeat in 90% of cases:

1. The post is about the author, not the client.
2. Zero specifics — "I will change your life".
3. No CTA — the reader leaves silently.

A 5-minute check: open your last 3 posts, find a client name and a result number in each. Didn't find them? Here is how to fix that. Save this post.`,
        slots: [
          { time: "Mon · 10:00", channel: "telegram", label: "Mon · 10:00", likes: "1,240 views" },
          { time: "Wed · 09:30", channel: "linkedin", label: "Wed · 09:30", likes: "342 reactions" },
          { time: "Fri · 19:00", channel: "instagram", label: "Fri · 19:00", likes: "860 reach" }
        ]
      },
      gemini: {
        title: "A coach's monthly content plan in one evening",
        body: "Simple blueprint:\n\n• 4 posts: mistake → fix\n• 4 cases: before → after\n• 4 formats: question → my answer\n• 4 personal stories\n\nThat's 16 filled slots. Write one day a week — the auto-publishing queue does the rest.\n\nSave the structure and your calendar will never be empty again.",
        slots: [
          { time: "Tue · 10:00", channel: "telegram", label: "Tue · 10:00", likes: "1,240 views" },
          { time: "Thu · 09:30", channel: "linkedin", label: "Thu · 09:30", likes: "342 reactions" },
          { time: "Sat · 12:00", channel: "instagram", label: "Sat · 12:00", likes: "860 reach" }
        ]
      },
      llama: {
        title: `Honest take: why your "selling" post doesn't sell`,
        body: "Straight talk: long selling posts don't work. This does:\n\n— the client's pain in line one;\n— one solution;\n— one next step.\n\n7 lines. 40 seconds. More conversions than a 3,000-character essay.",
        slots: [
          { time: "Mon · 10:00", channel: "telegram", label: "Mon · 10:00", likes: "1,240 views" },
          { time: "Wed · 09:30", channel: "linkedin", label: "Wed · 09:30", likes: "342 reactions" },
          { time: "Thu · 19:00", channel: "instagram", label: "Thu · 19:00", likes: "860 reach" }
        ]
      }
    },
    founder: {
      claude: {
        title: "What I learned when our first client walked away",
        body: 'We polished the product for nine months. Showed it to a client — "interesting, but not now".\n\nSo I stopped building and started selling a draft: one page, one flow, one price.\n\nTwo weeks later — our first contract. The lesson: markets pay for removed pain, not engineering perfection. Build on dialogue, not on hypotheses.',
        slots: [
          { time: "Mon · 09:00", channel: "linkedin", label: "Mon · 09:00", likes: "512 reactions" },
          { time: "Wed · 12:00", channel: "telegram", label: "Wed · 12:00", likes: "2,100 views" },
          { time: "Fri · 18:00", channel: "instagram", label: "Fri · 18:00", likes: "940 reach" }
        ]
      },
      gpt4o: {
        title: "MVP in 3 weeks: a founder's checklist",
        body: 'How we shipped an MVP in 21 days:\n\n1. Days 1–3: one user flow, nothing else.\n2. Days 4–10: core only, no admin panel.\n3. Days 11–14: manual onboarding for the first 10 customers.\n4. Days 15–21: retention metrics, not features.\n\nThe filter for every decision: "does this get us closer to the first payment?" Everything else can wait.',
        slots: [
          { time: "Mon · 09:00", channel: "linkedin", label: "Mon · 09:00", likes: "512 reactions" },
          { time: "Wed · 12:00", channel: "telegram", label: "Wed · 12:00", likes: "2,100 views" },
          { time: "Fri · 18:00", channel: "instagram", label: "Fri · 18:00", likes: "940 reach" }
        ]
      },
      gemini: {
        title: "Demo day instead of a roadmap",
        body: "We killed the roadmap and introduced demo day: every Friday the team ships a working build.\n\nWhat changed:\n• features get sliced into live chunks;\n• sales see progress daily;\n• the demo itself becomes marketing.\n\nThe demo clip goes to socials the same evening. Product and content pull the same cart.",
        slots: [
          { time: "Tue · 09:00", channel: "linkedin", label: "Tue · 09:00", likes: "512 reactions" },
          { time: "Thu · 12:00", channel: "telegram", label: "Thu · 12:00", likes: "2,100 views" },
          { time: "Sat · 11:00", channel: "instagram", label: "Sat · 11:00", likes: "940 reach" }
        ]
      },
      llama: {
        title: "Short answer: you don't need a second co-founder",
        body: `Asked often, answered briefly:

— A second co-founder won't fix your sales.
— A product won't fix your sales either.
— Go find customers, not partners.

Once 10 paying clients show up, the "synergy" talk disappears on its own.`,
        slots: [
          { time: "Mon · 09:00", channel: "linkedin", label: "Mon · 09:00", likes: "512 reactions" },
          { time: "Wed · 12:00", channel: "telegram", label: "Wed · 12:00", likes: "2,100 views" },
          { time: "Fri · 18:00", channel: "instagram", label: "Fri · 18:00", likes: "940 reach" }
        ]
      }
    },
    services: {
      claude: {
        title: "How a salon tripled bookings from socials",
        body: "A salon in Almaty let us rebuild its content for one month.\n\nBefore: price-list reposts. After: stylist stories, before/after shots, answers to real client questions.\n\nResult: Instagram inquiries tripled and the front desk stopped answering the same questions — content closed them first.\n\nPeople book where it feels clear and human.",
        slots: [
          { time: "Tue · 11:00", channel: "instagram", label: "Tue · 11:00", likes: "1,480 reach" },
          { time: "Thu · 18:00", channel: "telegram", label: "Thu · 18:00", likes: "980 views" },
          { time: "Sat · 12:00", channel: "linkedin", label: "Sat · 12:00", likes: "230 reactions" }
        ]
      },
      gpt4o: {
        title: "5 topics that bring clients to service businesses",
        body: "A monthly content plan for salons, studios and clinics:\n\n1. Case: before → after.\n2. Answer to a frequent client question.\n3. Costly mistakes to avoid.\n4. A day in the life of the team.\n5. One timely reason to book now.\n\nEach slot takes 15 minutes with an AI draft. Publishing runs on schedule — no manual posting.",
        slots: [
          { time: "Tue · 11:00", channel: "instagram", label: "Tue · 11:00", likes: "1,480 reach" },
          { time: "Thu · 18:00", channel: "telegram", label: "Thu · 18:00", likes: "980 views" },
          { time: "Sat · 12:00", channel: "linkedin", label: "Sat · 12:00", likes: "230 reactions" }
        ]
      },
      gemini: {
        title: "Visuals decide: how we rebranded a studio feed",
        body: "An interior studio had a great product and a weak feed. What we did:\n\n• consistent lighting;\n• branded carousel templates;\n• one voice for all captions.\n\nReach grew 2.4x, leads up 60%. Beautiful + systematic = inquiries.",
        slots: [
          { time: "Wed · 11:00", channel: "instagram", label: "Wed · 11:00", likes: "1,480 reach" },
          { time: "Fri · 18:00", channel: "telegram", label: "Fri · 18:00", likes: "980 views" },
          { time: "Sun · 12:00", channel: "linkedin", label: "Sun · 12:00", likes: "230 reactions" }
        ]
      },
      llama: {
        title: "Short answer: how much should a small business post",
        body: "Common question, honest answer:\n\n— 3 posts a week is enough.\n— If they are about the client, not you.\n— Consistency beats volume.\n\nQueue up a month of posts and stop thinking about content daily.",
        slots: [
          { time: "Tue · 11:00", channel: "instagram", label: "Tue · 11:00", likes: "1,480 reach" },
          { time: "Thu · 18:00", channel: "telegram", label: "Thu · 18:00", likes: "980 views" },
          { time: "Sat · 12:00", channel: "linkedin", label: "Sat · 12:00", likes: "230 reactions" }
        ]
      }
    }
  }
};
const InteractiveDemo = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let t;
  let post;
  let slotsView;
  let selectedModel;
  let selectedChannel;
  let channelColor;
  let $lang, $$unsubscribe_lang;
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  let niche = "coach";
  let model = "claude";
  let channel = "telegram";
  t = $lang === "ru" ? {
    demoTitle: "Как это работает",
    demoSub: "Выберите нишу, модель и площадку — пайплайн пересоберёт пост и очередь публикации",
    niche: "Ниша",
    model: "Модель",
    channel: "Площадка",
    node1: "Бриф + Tone of Voice",
    node2: "AI-роутер",
    node3: "Черновик",
    node4: "Автопостинг",
    human: "Human-in-the-loop",
    active: "активен",
    done: "готово",
    preview: "Превью поста",
    queue: "Очередь календаря",
    chars: "символов",
    status: "Draft → Scheduled · 10:00",
    cta: "Сгенерировать свой план →",
    week: "Неделя"
  } : {
    demoTitle: "How it works",
    demoSub: "Pick a niche, a model and a channel — the pipeline re-builds the post and the publishing queue",
    niche: "Niche",
    model: "Model",
    channel: "Channel",
    node1: "Brief + Tone of Voice",
    node2: "AI Router",
    node3: "Draft",
    node4: "Auto-publish",
    human: "Human-in-the-loop",
    active: "active",
    done: "done",
    preview: "Post preview",
    queue: "Calendar queue",
    chars: "chars",
    status: "Draft → Scheduled · 10:00",
    cta: "Generate your own plan →",
    week: "Week"
  };
  post = POSTS[$lang === "ru" ? "ru" : "en"][niche][model];
  slotsView = post.slots.map((s) => ({
    ...s,
    color: (CHANNELS.find((c) => c.id === s.channel) || CHANNELS[0]).color
  }));
  selectedModel = MODELS.find((m) => m.id === model);
  selectedChannel = CHANNELS.find((c) => c.id === channel);
  channelColor = selectedChannel.color;
  $$unsubscribe_lang();
  return `<section id="demo" class="w-full py-24 px-4"><div class="max-w-6xl mx-auto"><div class="text-center mb-10"><p class="font-mono text-xs text-[#0D7EFF] mb-3 tracking-widest uppercase">${escape(t.demoTitle)}</p> <h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight">${escape(t.demoSub)}</h2></div>  <div class="rounded-xl border border-white/[0.08] bg-[#111114] p-4 md:p-6 mb-6"><div class="grid grid-cols-1 md:grid-cols-3 gap-4"><div><p class="font-mono text-xs text-gray-500 mb-2 uppercase tracking-wider">${escape(t.niche)}</p> <div class="flex flex-wrap gap-2">${each(NICHES, (n) => {
    return `<button class="${"font-mono text-xs px-3 py-1.5 rounded-md border transition-colors " + escape(
      niche === n.id ? "border-[#0D7EFF] bg-[#0D7EFF]/10 text-[#4DA3FF]" : "border-white/10 text-gray-400 hover:border-white/25",
      true
    )}">${escape($lang === "ru" ? n.ru : n.en)}</button>`;
  })}</div></div> <div><p class="font-mono text-xs text-gray-500 mb-2 uppercase tracking-wider">${escape(t.model)}</p> <div class="flex flex-wrap gap-2">${each(MODELS, (m) => {
    return `<button class="${"font-mono text-xs px-3 py-1.5 rounded-md border transition-colors " + escape(
      model === m.id ? "border-[#0D7EFF] bg-[#0D7EFF]/10 text-[#4DA3FF]" : "border-white/10 text-gray-400 hover:border-white/25",
      true
    )}">${escape(m.label)}</button>`;
  })}</div></div> <div><p class="font-mono text-xs text-gray-500 mb-2 uppercase tracking-wider">${escape(t.channel)}</p> <div class="flex flex-wrap gap-2">${each(CHANNELS, (c) => {
    return `<button class="${"font-mono text-xs px-3 py-1.5 rounded-md border transition-colors inline-flex items-center gap-1.5 " + escape(
      channel === c.id ? "border-[#0D7EFF] bg-[#0D7EFF]/10 text-[#4DA3FF]" : "border-white/10 text-gray-400 hover:border-white/25",
      true
    )}"><span class="${"w-1.5 h-1.5 rounded-full " + escape(c.color, true)}"></span>${escape(c.label)}</button>`;
  })}</div></div></div></div>  <div class="rounded-xl border border-white/[0.08] bg-[#13161F] p-5 md:p-8 mb-6 overflow-x-auto"><div class="flex items-stretch gap-0 min-w-[720px]">${each([t.node1, t.node2, t.node3, t.node4], (label, i) => {
    return `<div class="flex items-center flex-1"><div class="${"relative rounded-lg border px-3 py-4 md:px-4 text-center transition-all duration-300 flex-1 " + escape(
      "border-white/10",
      true
    ) + " " + escape(i === 1 ? "bg-[#0D7EFF]/10" : "bg-[#111114]", true)}"><p class="font-mono text-[10px] text-gray-500 mb-1">0${escape(i + 1)}</p> <p class="text-xs md:text-sm text-gray-200 font-medium whitespace-nowrap">${escape(label)}</p> <span class="${"absolute -top-2 -right-2 font-mono text-[9px] px-1.5 py-0.5 rounded-full " + escape(
      "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30",
      true
    )}">${escape(t.done)}</span> ${i === 2 ? `<p class="font-mono text-[9px] text-violet-300/80 mt-1">${escape(t.human)}</p>` : ``}</div> ${i < 3 ? `<div class="w-8 md:w-14 shrink-0 h-px bg-gradient-to-r from-[#0D7EFF]/70 via-[#0D7EFF]/40 to-white/10 relative" data-svelte-h="svelte-77mfno"><span class="absolute -right-0.5 -top-[3px] text-[#0D7EFF]/70 text-[10px]">▶</span> </div>` : ``} </div>`;
  })}</div> <p class="font-mono text-[10px] text-gray-600 mt-4 text-right">router: ${escape(selectedModel.label)} · ${escape(selectedModel.tone)} → ${escape(selectedChannel.label)}</p></div>  <div class="grid grid-cols-1 lg:grid-cols-2 gap-6"><div class="rounded-xl border border-white/[0.08] bg-[#111114] p-5 hover:border-blue-500/40 transition-colors"><div class="flex items-center justify-between mb-4"><p class="text-sm text-gray-300 font-medium">${escape(t.preview)}</p> <span class="font-mono text-[10px] px-2 py-0.5 rounded-full bg-[#0D7EFF]/15 text-[#4DA3FF] border border-[#0D7EFF]/30">${escape(t.status)}</span></div> <div class="rounded-lg bg-[#09090B] border border-white/[0.06] p-4"><p class="text-sm font-semibold text-white mb-2">${escape(post.title)}</p> <p class="text-xs text-gray-400 whitespace-pre-line leading-relaxed">${escape(post.body)}</p> <p class="font-mono text-[10px] text-gray-600 mt-3">${escape(post.body.length)} ${escape(t.chars)} · ${escape(selectedModel.label)} · ${escape(selectedChannel.label)}</p></div> <a href="/register" class="mt-4 inline-block text-sm font-semibold text-white px-4 py-2 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">${escape(t.cta)}</a></div> <div class="rounded-xl border border-white/[0.08] bg-[#111114] p-5 hover:border-blue-500/40 transition-colors"><div class="flex items-center justify-between mb-4"><p class="text-sm text-gray-300 font-medium">${escape(t.queue)}</p> <span class="font-mono text-[10px] text-gray-500">${escape(t.week)} · ${escape(post.slots.length)}+ ${escape(t.done)}</span></div> <div class="grid grid-cols-1 gap-2">${each(slotsView, (s) => {
    return `<div class="flex items-center justify-between rounded-lg bg-[#09090B] border border-white/[0.06] px-3 py-2.5"><div class="flex items-center gap-2.5"><span class="${"w-2 h-2 rounded-full " + escape(s.color, true)}"></span> <span class="font-mono text-xs text-gray-300">${escape(s.label)}</span></div> <div class="flex items-center gap-2"><span class="font-mono text-[10px] text-gray-600">${escape(s.likes)}</span> <span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" data-svelte-h="svelte-zcj0y4">✓</span></div> </div>`;
  })} <div class="flex items-center justify-between rounded-lg border border-dashed border-white/10 px-3 py-2.5"><div class="flex items-center gap-2.5"><span class="${"w-2 h-2 rounded-full " + escape(channelColor, true)}"></span> <span class="font-mono text-xs text-gray-500">+2 ${escape(t.queue)}</span></div> <span class="font-mono text-[10px] text-gray-600" data-svelte-h="svelte-1rr7t1y">auto</span></div></div></div></div></div></section>`;
});
const css = {
  code: ".landing-bg.svelte-du7nql{background-color:#09090b;background-image:radial-gradient(ellipse 80% 50% at 50% -10%, rgba(13, 126, 255, 0.12), transparent),\n			linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),\n			linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);background-size:100% 100%, 64px 64px, 64px 64px}",
  map: `{"version":3,"file":"+page.svelte","sources":["+page.svelte"],"sourcesContent":["<script lang=\\"ts\\">import { onMount } from \\"svelte\\";\\nimport { page } from \\"$app/stores\\";\\nimport { lang } from \\"$lib/i18n\\";\\nimport InteractiveDemo from \\"$lib/InteractiveDemo.svelte\\";\\nimport { trackEvent } from \\"$lib/analytics\\";\\nfunction botClick() {\\n  trackEvent(\\"tg_bot_click\\", { location: \\"landing\\" });\\n}\\nconst FALLBACK = {\\n  sub_pro: { id: \\"sub_pro\\", title: \\"Expert / Pro\\", is_subscription: true, price_usd_cents: 1900, price_kzt: 9900, price_uzs: 24e4, stars: 500 },\\n  sub_business: { id: \\"sub_business\\", title: \\"Business\\", is_subscription: true, price_usd_cents: 4900, price_kzt: 24900, price_uzs: 62e4, stars: 1500 },\\n  pack_plan_30: { id: \\"pack_plan_30\\", title: \\"Quick Start Pack\\", is_subscription: false, price_usd_cents: 900, price_kzt: 4700, price_uzs: 115e3, stars: 200 }\\n};\\nlet authed = false;\\nlet catalog = { ...FALLBACK };\\nlet catalogLoaded = false;\\nlet faqOpen = 0;\\n$: t = $lang === \\"ru\\" ? T_RU : T_EN;\\nconst MODELS_LIST = [\\"GPT-4o\\", \\"Claude 3.5 Sonnet\\", \\"Gemini Flash\\", \\"Llama 3.3\\", \\"Qwen Max\\", \\"DeepSeek V3\\", \\"Mistral Large\\", \\"Grok 2\\", \\"Command R+\\", \\"Phi-4\\", \\"Yi-Lightning\\"];\\nconst SOON = [\\"Threads\\", \\"Reels\\", \\"Dzen\\", \\"VK\\", \\"OK\\"];\\nfunction usd(p) {\\n  return p.price_usd_cents / 100;\\n}\\nonMount(async () => {\\n  authed = !!localStorage.getItem(\\"access_token\\");\\n  try {\\n    const res = await fetch(\\"/api/billing/web/catalog\\");\\n    if (res.ok) {\\n      const data = await res.json();\\n      const products = data.products || [];\\n      if (products.length) {\\n        const map = {};\\n        for (const p of products) map[p.id] = p;\\n        catalog = { ...FALLBACK, ...map };\\n      }\\n    }\\n  } catch (e) {\\n    console.error(\\"catalog fallback\\", e);\\n  } finally {\\n    catalogLoaded = true;\\n  }\\n});\\nconst T_RU = {\\n  heroBadge: \\"400+ LLM \\\\xB7 \\\\u0410\\\\u0432\\\\u0442\\\\u043E\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u0438\\\\u043D\\\\u0433 \\\\xB7 MCP-\\\\u0433\\\\u043E\\\\u0442\\\\u043E\\\\u0432\\\\u043E\\",\\n  h1: \\"AI-\\\\u0444\\\\u0430\\\\u0431\\\\u0440\\\\u0438\\\\u043A\\\\u0430 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442\\\\u0430, \\\\u043A\\\\u043E\\\\u0442\\\\u043E\\\\u0440\\\\u0430\\\\u044F \\\\u043F\\\\u0438\\\\u0448\\\\u0435\\\\u0442 \\\\u0432 \\\\u0432\\\\u0430\\\\u0448\\\\u0435\\\\u043C \\\\u0441\\\\u0442\\\\u0438\\\\u043B\\\\u0435 \\\\u0438 \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0443\\\\u0435\\\\u0442 \\\\u043F\\\\u043E \\\\u0440\\\\u0430\\\\u0441\\\\u043F\\\\u0438\\\\u0441\\\\u0430\\\\u043D\\\\u0438\\\\u044E\\",\\n  sub: \\"\\\\u0421\\\\u043E\\\\u0431\\\\u0435\\\\u0440\\\\u0438\\\\u0442\\\\u0435 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u043D\\\\u0430 \\\\u043C\\\\u0435\\\\u0441\\\\u044F\\\\u0446, \\\\u043F\\\\u0440\\\\u043E\\\\u0433\\\\u043E\\\\u043D\\\\u0438\\\\u0442\\\\u0435 \\\\u0447\\\\u0435\\\\u0440\\\\u043D\\\\u043E\\\\u0432\\\\u0438\\\\u043A\\\\u0438 \\\\u0447\\\\u0435\\\\u0440\\\\u0435\\\\u0437 400+ \\\\u043C\\\\u043E\\\\u0434\\\\u0435\\\\u043B\\\\u0435\\\\u0439 OpenRouter (GPT-4o, Claude, Gemini, Llama) \\\\u0438 \\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u0430\\\\u0432\\\\u044C\\\\u0442\\\\u0435 \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0430\\\\u0446\\\\u0438\\\\u0438 \\\\u0432 Telegram, LinkedIn \\\\u0438 Instagram \\\\u0437\\\\u0430 10 \\\\u043C\\\\u0438\\\\u043D\\\\u0443\\\\u0442.\\",\\n  ctaPrimary: \\"\\\\u041F\\\\u043E\\\\u043F\\\\u0440\\\\u043E\\\\u0431\\\\u043E\\\\u0432\\\\u0430\\\\u0442\\\\u044C \\\\u0431\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u043E\\",\\n  ctaTelegram: \\"\\\\u041E\\\\u0442\\\\u043A\\\\u0440\\\\u044B\\\\u0442\\\\u044C \\\\u0432 Telegram\\",\\n  trust: \\"\\\\u0411\\\\u0435\\\\u0437 \\\\u043F\\\\u0440\\\\u0438\\\\u0432\\\\u044F\\\\u0437\\\\u043A\\\\u0438 \\\\u043A\\\\u0430\\\\u0440\\\\u0442\\\\u044B \\\\xB7 1 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B, 1 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u0438 7 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432 \\\\u0431\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u043E\\",\\n  openWorkspace: \\"\\\\u041E\\\\u0442\\\\u043A\\\\u0440\\\\u044B\\\\u0442\\\\u044C \\\\u043A\\\\u0430\\\\u0431\\\\u0438\\\\u043D\\\\u0435\\\\u0442\\",\\n  login: \\"\\\\u0412\\\\u043E\\\\u0439\\\\u0442\\\\u0438\\",\\n  startFree: \\"\\\\u041D\\\\u0430\\\\u0447\\\\u0430\\\\u0442\\\\u044C \\\\u0431\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u043E\\",\\n  navDemo: \\"\\\\u0414\\\\u0435\\\\u043C\\\\u043E\\",\\n  navModels: \\"\\\\u041C\\\\u043E\\\\u0434\\\\u0435\\\\u043B\\\\u0438\\",\\n  navChannels: \\"\\\\u041F\\\\u043B\\\\u043E\\\\u0449\\\\u0430\\\\u0434\\\\u043A\\\\u0438\\",\\n  navPricing: \\"\\\\u0422\\\\u0430\\\\u0440\\\\u0438\\\\u0444\\\\u044B\\",\\n  liveNow: \\"\\\\u0420\\\\u0430\\\\u0431\\\\u043E\\\\u0442\\\\u0430\\\\u0435\\\\u0442 \\\\u0441\\\\u0435\\\\u0439\\\\u0447\\\\u0430\\\\u0441\\",\\n  soon: \\"\\\\u0421\\\\u043A\\\\u043E\\\\u0440\\\\u043E \\\\u0432 \\\\u0440\\\\u0435\\\\u043B\\\\u0438\\\\u0437\\\\u0435\\",\\n  chTelegram: \\"Telegram \\\\xB7 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B\\\\u044B, \\\\u0443\\\\u0432\\\\u0435\\\\u0434\\\\u043E\\\\u043C\\\\u043B\\\\u0435\\\\u043D\\\\u0438\\\\u044F \\\\u0438 \\\\u043E\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u0430 \\\\u0447\\\\u0435\\\\u0440\\\\u0435\\\\u0437 @VyudPublisherBot\\",\\n  chLinkedIn: \\"LinkedIn \\\\xB7 \\\\u043B\\\\u0438\\\\u0447\\\\u043D\\\\u044B\\\\u0435 \\\\u043F\\\\u0440\\\\u043E\\\\u0444\\\\u0438\\\\u043B\\\\u0438 \\\\u0438 \\\\u0441\\\\u0442\\\\u0440\\\\u0430\\\\u043D\\\\u0438\\\\u0446\\\\u044B \\\\u043A\\\\u043E\\\\u043C\\\\u043F\\\\u0430\\\\u043D\\\\u0438\\\\u0439\\",\\n  chInstagram: \\"Instagram \\\\xB7 \\\\u0430\\\\u0432\\\\u0442\\\\u043E\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u0438\\\\u043D\\\\u0433 \\\\u0438 \\\\u043F\\\\u043E\\\\u0434\\\\u0433\\\\u043E\\\\u0442\\\\u043E\\\\u0432\\\\u043A\\\\u0430 \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0430\\\\u0446\\\\u0438\\\\u0439\\",\\n  bentoTitle: \\"\\\\u0412\\\\u043E\\\\u0437\\\\u043C\\\\u043E\\\\u0436\\\\u043D\\\\u043E\\\\u0441\\\\u0442\\\\u0438\\",\\n  bentoSub: \\"\\\\u0412\\\\u0441\\\\u0451, \\\\u0447\\\\u0442\\\\u043E \\\\u043D\\\\u0443\\\\u0436\\\\u043D\\\\u043E \\\\u0434\\\\u043B\\\\u044F \\\\u0441\\\\u0438\\\\u0441\\\\u0442\\\\u0435\\\\u043C\\\\u043D\\\\u043E\\\\u0433\\\\u043E \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442\\\\u0430 \\\\u2014 \\\\u0432 \\\\u043E\\\\u0434\\\\u043D\\\\u043E\\\\u043C \\\\u043E\\\\u043A\\\\u043D\\\\u0435\\",\\n  b1: \\"400+ LLM \\\\u0432 \\\\u043E\\\\u0434\\\\u043D\\\\u043E\\\\u043C \\\\u043E\\\\u043A\\\\u043D\\\\u0435\\",\\n  b1sub: \\"OpenRouter \\\\u0434\\\\u0430\\\\u0451\\\\u0442 400+ \\\\u043C\\\\u043E\\\\u0434\\\\u0435\\\\u043B\\\\u0435\\\\u0439 \\\\u2014 \\\\u043F\\\\u0435\\\\u0440\\\\u0435\\\\u043A\\\\u043B\\\\u044E\\\\u0447\\\\u0430\\\\u0439\\\\u0442\\\\u0435\\\\u0441\\\\u044C \\\\u043F\\\\u043E\\\\u0434 \\\\u0437\\\\u0430\\\\u0434\\\\u0430\\\\u0447\\\\u0443 \\\\u0431\\\\u0435\\\\u0437 VPN \\\\u0438 \\\\u043F\\\\u043E\\\\u0434\\\\u043F\\\\u0438\\\\u0441\\\\u043E\\\\u043A.\\",\\n  b2: \\"Human-in-the-loop\\",\\n  b2sub: \\"\\\\u0427\\\\u0435\\\\u0440\\\\u043D\\\\u043E\\\\u0432\\\\u0438\\\\u043A \\\\u2192 \\\\u043F\\\\u0440\\\\u0430\\\\u0432\\\\u043A\\\\u0430 \\\\u0437\\\\u0430 5 \\\\u043C\\\\u0438\\\\u043D\\\\u0443\\\\u0442 \\\\u2192 \\\\u043E\\\\u0447\\\\u0435\\\\u0440\\\\u0435\\\\u0434\\\\u044C. \\\\u0412\\\\u0430\\\\u0448 \\\\u0441\\\\u0442\\\\u0438\\\\u043B\\\\u044C \\\\u0438 \\\\u0441\\\\u0442\\\\u043E\\\\u043F-\\\\u0441\\\\u043B\\\\u043E\\\\u0432\\\\u0430 \\\\u0441\\\\u043E\\\\u0445\\\\u0440\\\\u0430\\\\u043D\\\\u044F\\\\u044E\\\\u0442\\\\u0441\\\\u044F \\\\u2014 \\\\u0431\\\\u0435\\\\u0437 \\\\xAB\\\\u0437\\\\u0430\\\\u043F\\\\u0430\\\\u0445\\\\u0430 \\\\u043D\\\\u0435\\\\u0439\\\\u0440\\\\u043E\\\\u0441\\\\u0435\\\\u0442\\\\u0438\\\\xBB.\\",\\n  b3: \\"\\\\u041A\\\\u0430\\\\u043B\\\\u0435\\\\u043D\\\\u0434\\\\u0430\\\\u0440\\\\u044C \\\\u0438 \\\\u0430\\\\u0432\\\\u0442\\\\u043E\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u0438\\\\u043D\\\\u0433 24/7\\",\\n  b3sub: \\"\\\\u0412\\\\u0438\\\\u0437\\\\u0443\\\\u0430\\\\u043B\\\\u044C\\\\u043D\\\\u0430\\\\u044F \\\\u0441\\\\u0435\\\\u0442\\\\u043A\\\\u0430, \\\\u043F\\\\u0438\\\\u043A\\\\u043E\\\\u0432\\\\u044B\\\\u0435 \\\\u0441\\\\u043B\\\\u043E\\\\u0442\\\\u044B, \\\\u0430\\\\u0432\\\\u0442\\\\u043E\\\\u043C\\\\u0430\\\\u0442\\\\u0438\\\\u0447\\\\u0435\\\\u0441\\\\u043A\\\\u0430\\\\u044F \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0430\\\\u0446\\\\u0438\\\\u044F \\\\u043F\\\\u043E \\\\u0440\\\\u0430\\\\u0441\\\\u043F\\\\u0438\\\\u0441\\\\u0430\\\\u043D\\\\u0438\\\\u044E.\\",\\n  b4: \\"MCP & API-ready\\",\\n  b4sub: \\"\\\\u041D\\\\u0430\\\\u0442\\\\u0438\\\\u0432\\\\u043D\\\\u0430\\\\u044F \\\\u0441\\\\u043E\\\\u0432\\\\u043C\\\\u0435\\\\u0441\\\\u0442\\\\u0438\\\\u043C\\\\u043E\\\\u0441\\\\u0442\\\\u044C \\\\u0441 AI-\\\\u0430\\\\u0433\\\\u0435\\\\u043D\\\\u0442\\\\u0430\\\\u043C\\\\u0438 (Cline, Cursor, Claude) \\\\u0447\\\\u0435\\\\u0440\\\\u0435\\\\u0437 vyud-publisher-mcp \\\\u2014 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u0444\\\\u0430\\\\u0431\\\\u0440\\\\u0438\\\\u043A\\\\u0430 \\\\u043F\\\\u043E \\\\u043E\\\\u0434\\\\u043D\\\\u043E\\\\u0439 \\\\u043A\\\\u043E\\\\u043C\\\\u0430\\\\u043D\\\\u0434\\\\u0435.\\",\\n  b5: \\"\\\\u041E\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u0430 \\\\u0431\\\\u0435\\\\u0437 \\\\u0431\\\\u0430\\\\u0440\\\\u044C\\\\u0435\\\\u0440\\\\u043E\\\\u0432\\",\\n  b5sub: \\"\\\\u041F\\\\u0435\\\\u0440\\\\u0435\\\\u0432\\\\u043E\\\\u0434\\\\u044B Kaspi / Payme / Click, KG / TJ \\\\u0438 Telegram Stars \\\\u0432 2 \\\\u0442\\\\u0430\\\\u043F\\\\u0430.\\",\\n  models: \\"GPT-4o \\\\xB7 Claude \\\\xB7 Gemini \\\\xB7 Llama \\\\xB7 DeepSeek \\\\xB7 \\\\u0435\\\\u0449\\\\u0451 400+ \\\\u0447\\\\u0435\\\\u0440\\\\u0435\\\\u0437 OpenRouter\\",\\n  pricingTitle: \\"\\\\u0422\\\\u0430\\\\u0440\\\\u0438\\\\u0444\\\\u044B\\",\\n  pricingSub: \\"\\\\u041D\\\\u0430\\\\u0447\\\\u043D\\\\u0438\\\\u0442\\\\u0435 \\\\u0431\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u043E, \\\\u0440\\\\u0430\\\\u0441\\\\u0442\\\\u0438\\\\u0442\\\\u0435 \\\\u0442\\\\u043E\\\\u0433\\\\u0434\\\\u0430, \\\\u043A\\\\u043E\\\\u0433\\\\u0434\\\\u0430 \\\\u0441\\\\u0442\\\\u0430\\\\u043D\\\\u0435\\\\u0442 \\\\u0442\\\\u0435\\\\u0441\\\\u043D\\\\u043E\\",\\n  popular: \\"\\\\u041F\\\\u043E\\\\u043F\\\\u0443\\\\u043B\\\\u044F\\\\u0440\\\\u043D\\\\u044B\\\\u0439\\",\\n  take: \\"\\\\u0412\\\\u0437\\\\u044F\\\\u0442\\\\u044C \\\\u043F\\\\u0430\\\\u043A\\\\u0435\\\\u0442\\",\\n  choosePro: \\"\\\\u0412\\\\u044B\\\\u0431\\\\u0440\\\\u0430\\\\u0442\\\\u044C Pro\\",\\n  chooseBiz: \\"\\\\u0412\\\\u044B\\\\u0431\\\\u0440\\\\u0430\\\\u0442\\\\u044C Business\\",\\n  startFree2: \\"\\\\u041D\\\\u0430\\\\u0447\\\\u0430\\\\u0442\\\\u044C \\\\u0431\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u043E\\",\\n  month: \\"/\\\\u043C\\\\u0435\\\\u0441\\",\\n  oneTime: \\"\\\\u0440\\\\u0430\\\\u0437\\\\u043E\\\\u0432\\\\u043E\\",\\n  freeTitle: \\"Free\\",\\n  freeFeatures: \\"1 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B \\\\xB7 1 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\xB7 7 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432\\",\\n  packTitle: \\"Quick Start Pack\\",\\n  packFeatures: \\"\\\\u041A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u043D\\\\u0430 \\\\u043C\\\\u0435\\\\u0441\\\\u044F\\\\u0446 + 30 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432\\",\\n  proTitle: \\"Expert / Pro\\",\\n  proFeatures: \\"5 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B\\\\u043E\\\\u0432 \\\\xB7 300 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432/\\\\u043C\\\\u0435\\\\u0441 \\\\xB7 \\\\u0432\\\\u0441\\\\u0435 400+ \\\\u043C\\\\u043E\\\\u0434\\\\u0435\\\\u043B\\\\u0435\\\\u0439\\",\\n  bizTitle: \\"Business\\",\\n  bizFeatures: \\"\\\\u0414\\\\u043E 20 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B\\\\u043E\\\\u0432 \\\\xB7 \\\\u0434\\\\u043B\\\\u044F \\\\u043A\\\\u043E\\\\u043C\\\\u0430\\\\u043D\\\\u0434 \\\\u0438 \\\\u0430\\\\u0433\\\\u0435\\\\u043D\\\\u0442\\\\u0441\\\\u0442\\\\u0432\\",\\n  payLine: \\"Kaspi \\\\xB7 Payme \\\\xB7 Click \\\\xB7 KG / TJ \\\\xB7 Telegram Stars\\",\\n  faqTitle: \\"\\\\u0427\\\\u0430\\\\u0441\\\\u0442\\\\u044B\\\\u0435 \\\\u0432\\\\u043E\\\\u043F\\\\u0440\\\\u043E\\\\u0441\\\\u044B\\",\\n  finalTitle: \\"\\\\u0417\\\\u0430\\\\u043F\\\\u0443\\\\u0441\\\\u0442\\\\u0438\\\\u0442\\\\u0435 \\\\u0441\\\\u0432\\\\u043E\\\\u044E AI-\\\\u0444\\\\u0430\\\\u0431\\\\u0440\\\\u0438\\\\u043A\\\\u0443 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442\\\\u0430 \\\\u0441\\\\u0435\\\\u0433\\\\u043E\\\\u0434\\\\u043D\\\\u044F\\",\\n  finalSub: \\"\\\\u0411\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u044B\\\\u0439 \\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u0431\\\\u0435\\\\u0437 \\\\u043A\\\\u0430\\\\u0440\\\\u0442\\\\u044B. \\\\u041F\\\\u043E\\\\u043B\\\\u043D\\\\u044B\\\\u0439 \\\\u043C\\\\u0435\\\\u0441\\\\u044F\\\\u0446 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442\\\\u0430 \\\\u2014 \\\\u0437\\\\u0430 \\\\u043E\\\\u0434\\\\u0438\\\\u043D \\\\u0432\\\\u0435\\\\u0447\\\\u0435\\\\u0440.\\",\\n  footerEco: \\"\\\\u042D\\\\u043A\\\\u043E\\\\u0441\\\\u0438\\\\u0441\\\\u0442\\\\u0435\\\\u043C\\\\u0430 vyud.tech\\",\\n  faq: [\\n    { q: \\"\\\\u0422\\\\u0435\\\\u043A\\\\u0441\\\\u0442\\\\u044B \\\\u043D\\\\u0435 \\\\u0431\\\\u0443\\\\u0434\\\\u0443\\\\u0442 \\\\u043F\\\\u0430\\\\u0445\\\\u043D\\\\u0443\\\\u0442\\\\u044C \\\\xAB\\\\u043D\\\\u0435\\\\u0439\\\\u0440\\\\u043E\\\\u0441\\\\u0435\\\\u0442\\\\u044C\\\\u044E\\\\xBB?\\", a: \\"\\\\u041D\\\\u0435\\\\u0442. VYUD \\\\u0440\\\\u0430\\\\u0431\\\\u043E\\\\u0442\\\\u0430\\\\u0435\\\\u0442 \\\\u043F\\\\u043E \\\\u0441\\\\u0445\\\\u0435\\\\u043C\\\\u0435 Human-in-the-loop: AI \\\\u0433\\\\u043E\\\\u0442\\\\u043E\\\\u0432\\\\u0438\\\\u0442 \\\\u0447\\\\u0435\\\\u0440\\\\u043D\\\\u043E\\\\u0432\\\\u0438\\\\u043A \\\\u0432 \\\\u0432\\\\u0430\\\\u0448\\\\u0435\\\\u043C Tone of Voice, \\\\u0430 \\\\u0432\\\\u044B \\\\u043F\\\\u0440\\\\u0430\\\\u0432\\\\u0438\\\\u0442\\\\u0435 \\\\u0437\\\\u0430 5 \\\\u043C\\\\u0438\\\\u043D\\\\u0443\\\\u0442 \\\\u043F\\\\u0435\\\\u0440\\\\u0435\\\\u0434 \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0430\\\\u0446\\\\u0438\\\\u0435\\\\u0439. \\\\u0412\\\\u0430\\\\u0448 \\\\u0441\\\\u0442\\\\u0438\\\\u043B\\\\u044C, \\\\u0441\\\\u0442\\\\u043E\\\\u043F-\\\\u0441\\\\u043B\\\\u043E\\\\u0432\\\\u0430 \\\\u0438 \\\\u043B\\\\u0438\\\\u0447\\\\u043D\\\\u044B\\\\u0435 \\\\u0444\\\\u043E\\\\u0440\\\\u043C\\\\u0443\\\\u043B\\\\u0438\\\\u0440\\\\u043E\\\\u0432\\\\u043A\\\\u0438 \\\\u0441\\\\u043E\\\\u0445\\\\u0440\\\\u0430\\\\u043D\\\\u044F\\\\u044E\\\\u0442\\\\u0441\\\\u044F \\\\u2014 \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0443\\\\u0435\\\\u0442\\\\u0441\\\\u044F \\\\u0442\\\\u043E\\\\u043B\\\\u044C\\\\u043A\\\\u043E \\\\u0442\\\\u043E, \\\\u0447\\\\u0442\\\\u043E \\\\u0432\\\\u044B \\\\u043E\\\\u0434\\\\u043E\\\\u0431\\\\u0440\\\\u0438\\\\u043B\\\\u0438.\\" },\\n    { q: \\"\\\\u041A\\\\u0430\\\\u043A\\\\u0438\\\\u0435 \\\\u043F\\\\u043B\\\\u043E\\\\u0449\\\\u0430\\\\u0434\\\\u043A\\\\u0438 \\\\u043C\\\\u043E\\\\u0436\\\\u043D\\\\u043E \\\\u043F\\\\u043E\\\\u0434\\\\u043A\\\\u043B\\\\u044E\\\\u0447\\\\u0438\\\\u0442\\\\u044C?\\", a: \\"\\\\u0421\\\\u0435\\\\u0439\\\\u0447\\\\u0430\\\\u0441 \\\\u0440\\\\u0430\\\\u0431\\\\u043E\\\\u0442\\\\u0430\\\\u044E\\\\u0442 Telegram (\\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B\\\\u044B, \\\\u0443\\\\u0432\\\\u0435\\\\u0434\\\\u043E\\\\u043C\\\\u043B\\\\u0435\\\\u043D\\\\u0438\\\\u044F \\\\u0438 \\\\u043E\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u0430 \\\\u0447\\\\u0435\\\\u0440\\\\u0435\\\\u0437 @VyudPublisherBot), LinkedIn (\\\\u043B\\\\u0438\\\\u0447\\\\u043D\\\\u044B\\\\u0435 \\\\u043F\\\\u0440\\\\u043E\\\\u0444\\\\u0438\\\\u043B\\\\u0438 \\\\u0438 \\\\u0441\\\\u0442\\\\u0440\\\\u0430\\\\u043D\\\\u0438\\\\u0446\\\\u044B \\\\u043A\\\\u043E\\\\u043C\\\\u043F\\\\u0430\\\\u043D\\\\u0438\\\\u0439) \\\\u0438 Instagram (\\\\u0430\\\\u0432\\\\u0442\\\\u043E\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u0438\\\\u043D\\\\u0433 \\\\u0438 \\\\u043F\\\\u043E\\\\u0434\\\\u0433\\\\u043E\\\\u0442\\\\u043E\\\\u0432\\\\u043A\\\\u0430 \\\\u043F\\\\u0443\\\\u0431\\\\u043B\\\\u0438\\\\u043A\\\\u0430\\\\u0446\\\\u0438\\\\u0439). Threads, Reels, \\\\u0414\\\\u0437\\\\u0435\\\\u043D, VK \\\\u0438 OK \\\\u2014 \\\\u0432 \\\\u0431\\\\u043B\\\\u0438\\\\u0436\\\\u0430\\\\u0439\\\\u0448\\\\u0438\\\\u0445 \\\\u0440\\\\u0435\\\\u043B\\\\u0438\\\\u0437\\\\u0430\\\\u0445.\\" },\\n    { q: \\"\\\\u041A\\\\u0430\\\\u043A \\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u0438\\\\u0442\\\\u044C \\\\u0438\\\\u0437 \\\\u041A\\\\u0430\\\\u0437\\\\u0430\\\\u0445\\\\u0441\\\\u0442\\\\u0430\\\\u043D\\\\u0430 \\\\u0438\\\\u043B\\\\u0438 \\\\u0423\\\\u0437\\\\u0431\\\\u0435\\\\u043A\\\\u0438\\\\u0441\\\\u0442\\\\u0430\\\\u043D\\\\u0430?\\", a: \\"\\\\u041C\\\\u044B \\\\u043F\\\\u043E\\\\u0434\\\\u0434\\\\u0435\\\\u0440\\\\u0436\\\\u0438\\\\u0432\\\\u0430\\\\u0435\\\\u043C \\\\u043B\\\\u043E\\\\u043A\\\\u0430\\\\u043B\\\\u044C\\\\u043D\\\\u044B\\\\u0435 \\\\u0441\\\\u043F\\\\u043E\\\\u0441\\\\u043E\\\\u0431\\\\u044B \\\\u043E\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u044B: Kaspi (KZT), Payme \\\\u0438 Click (UZS), \\\\u0430 \\\\u0442\\\\u0430\\\\u043A\\\\u0436\\\\u0435 \\\\u043F\\\\u0435\\\\u0440\\\\u0435\\\\u0432\\\\u043E\\\\u0434\\\\u044B \\\\u0438\\\\u0437 \\\\u041A\\\\u044B\\\\u0440\\\\u0433\\\\u044B\\\\u0437\\\\u0441\\\\u0442\\\\u0430\\\\u043D\\\\u0430 \\\\u0438 \\\\u0422\\\\u0430\\\\u0434\\\\u0436\\\\u0438\\\\u043A\\\\u0438\\\\u0441\\\\u0442\\\\u0430\\\\u043D\\\\u0430 \\\\u0432 USD \\\\u0438 Telegram Stars. \\\\u0421\\\\u0447\\\\u0451\\\\u0442 \\\\u0438 \\\\u043F\\\\u0435\\\\u0440\\\\u0435\\\\u0432\\\\u043E\\\\u0434 \\\\u2014 \\\\u0432 2 \\\\u0442\\\\u0430\\\\u043F\\\\u0430 \\\\u043F\\\\u0440\\\\u044F\\\\u043C\\\\u043E \\\\u0432 \\\\u0431\\\\u043E\\\\u0442\\\\u0435.\\" },\\n    { q: \\"\\\\u041C\\\\u043E\\\\u0436\\\\u043D\\\\u043E \\\\u043B\\\\u0438 \\\\u043F\\\\u043E\\\\u043F\\\\u0440\\\\u043E\\\\u0431\\\\u043E\\\\u0432\\\\u0430\\\\u0442\\\\u044C \\\\u0431\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u043E, \\\\u0431\\\\u0435\\\\u0437 \\\\u043A\\\\u0430\\\\u0440\\\\u0442\\\\u044B?\\", a: \\"\\\\u0414\\\\u0430. \\\\u0411\\\\u0435\\\\u0441\\\\u043F\\\\u043B\\\\u0430\\\\u0442\\\\u043D\\\\u044B\\\\u0439 \\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u043D\\\\u0435 \\\\u0442\\\\u0440\\\\u0435\\\\u0431\\\\u0443\\\\u0435\\\\u0442 \\\\u043F\\\\u0440\\\\u0438\\\\u0432\\\\u044F\\\\u0437\\\\u043A\\\\u0438 \\\\u043A\\\\u0430\\\\u0440\\\\u0442\\\\u044B: 1 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B, 1 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u0438 7 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432. \\\\u042D\\\\u0442\\\\u043E\\\\u0433\\\\u043E \\\\u0434\\\\u043E\\\\u0441\\\\u0442\\\\u0430\\\\u0442\\\\u043E\\\\u0447\\\\u043D\\\\u043E, \\\\u0447\\\\u0442\\\\u043E\\\\u0431\\\\u044B \\\\u0441\\\\u043E\\\\u0431\\\\u0440\\\\u0430\\\\u0442\\\\u044C \\\\u043F\\\\u0435\\\\u0440\\\\u0432\\\\u044B\\\\u0439 \\\\u043C\\\\u0435\\\\u0441\\\\u044F\\\\u0446 \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442\\\\u0430 \\\\u0438 \\\\u043E\\\\u0446\\\\u0435\\\\u043D\\\\u0438\\\\u0442\\\\u044C \\\\u043A\\\\u0430\\\\u0447\\\\u0435\\\\u0441\\\\u0442\\\\u0432\\\\u043E \\\\u0433\\\\u0435\\\\u043D\\\\u0435\\\\u0440\\\\u0430\\\\u0446\\\\u0438\\\\u0438.\\" },\\n    { q: \\"\\\\u0427\\\\u0435\\\\u043C Quick Start Pack \\\\u043E\\\\u0442\\\\u043B\\\\u0438\\\\u0447\\\\u0430\\\\u0435\\\\u0442\\\\u0441\\\\u044F \\\\u043E\\\\u0442 \\\\u043F\\\\u043E\\\\u0434\\\\u043F\\\\u0438\\\\u0441\\\\u043A\\\\u0438?\\", a: \\"Quick Start Pack ($9) \\\\u2014 \\\\u0440\\\\u0430\\\\u0437\\\\u043E\\\\u0432\\\\u044B\\\\u0439 \\\\u043F\\\\u0430\\\\u043A\\\\u0435\\\\u0442: \\\\u043A\\\\u043E\\\\u043D\\\\u0442\\\\u0435\\\\u043D\\\\u0442-\\\\u043F\\\\u043B\\\\u0430\\\\u043D \\\\u043D\\\\u0430 \\\\u043C\\\\u0435\\\\u0441\\\\u044F\\\\u0446 + 30 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432, \\\\u0431\\\\u0435\\\\u0437 \\\\u0430\\\\u0432\\\\u0442\\\\u043E\\\\u0441\\\\u043F\\\\u0438\\\\u0441\\\\u0430\\\\u043D\\\\u0438\\\\u0439. \\\\u041F\\\\u043E\\\\u0434\\\\u043F\\\\u0438\\\\u0441\\\\u043A\\\\u0430 Expert / Pro ($19/\\\\u043C\\\\u0435\\\\u0441) \\\\u0434\\\\u0430\\\\u0451\\\\u0442 5 \\\\u043A\\\\u0430\\\\u043D\\\\u0430\\\\u043B\\\\u043E\\\\u0432, 300 AI-\\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u0432 \\\\u0432 \\\\u043C\\\\u0435\\\\u0441\\\\u044F\\\\u0446 \\\\u0438 \\\\u0434\\\\u043E\\\\u0441\\\\u0442\\\\u0443\\\\u043F \\\\u043A\\\\u043E \\\\u0432\\\\u0441\\\\u0435\\\\u043C 400+ \\\\u043C\\\\u043E\\\\u0434\\\\u0435\\\\u043B\\\\u044F\\\\u043C OpenRouter \\\\u043D\\\\u0430 \\\\u043F\\\\u043E\\\\u0441\\\\u0442\\\\u043E\\\\u044F\\\\u043D\\\\u043D\\\\u043E\\\\u0439 \\\\u043E\\\\u0441\\\\u043D\\\\u043E\\\\u0432\\\\u0435.\\" }\\n  ]\\n};\\nconst T_EN = {\\n  heroBadge: \\"400+ LLM \\\\xB7 Multi-Channel Auto-Publishing \\\\xB7 MCP Ready\\",\\n  h1: \\"The AI Content Engine That Writes in Your Voice and Publishes on Schedule\\",\\n  sub: \\"Generate a monthly content plan, draft with 400+ OpenRouter models (GPT-4o, Claude, Gemini, Llama), and auto-publish to Telegram, LinkedIn, and Instagram in 10 minutes.\\",\\n  ctaPrimary: \\"Start Free\\",\\n  ctaTelegram: \\"Open in Telegram\\",\\n  trust: \\"No credit card required \\\\xB7 1 channel, 1 content plan & 7 AI posts free\\",\\n  openWorkspace: \\"Open Workspace\\",\\n  login: \\"Log in\\",\\n  startFree: \\"Start Free\\",\\n  navDemo: \\"Live Demo\\",\\n  navModels: \\"Models\\",\\n  navChannels: \\"Channels\\",\\n  navPricing: \\"Pricing\\",\\n  liveNow: \\"Live now\\",\\n  soon: \\"Coming soon\\",\\n  chTelegram: \\"Telegram \\\\xB7 channels, notifications & payments via @VyudPublisherBot\\",\\n  chLinkedIn: \\"LinkedIn \\\\xB7 personal profiles and company pages\\",\\n  chInstagram: \\"Instagram \\\\xB7 auto-publishing and post preparation\\",\\n  bentoTitle: \\"Capabilities\\",\\n  bentoSub: \\"Everything you need for systematic content \\\\u2014 in one window\\",\\n  b1: \\"400+ LLMs in one window\\",\\n  b1sub: \\"OpenRouter brings 400+ models \\\\u2014 switch per task, no VPNs or subscriptions.\\",\\n  b2: \\"Human-in-the-loop\\",\\n  b2sub: 'Draft \\\\u2192 5-minute edit \\\\u2192 queue. Your voice and stop-words are preserved \\\\u2014 no \\"AI smell\\".',\\n  b3: \\"Calendar & 24/7 auto-publishing\\",\\n  b3sub: \\"Visual grid, peak slots, automatic scheduled publishing.\\",\\n  b4: \\"MCP & API-ready\\",\\n  b4sub: \\"Native compatibility with AI agents (Cline, Cursor, Claude) via vyud-publisher-mcp \\\\u2014 a content factory in one command.\\",\\n  b5: \\"Frictionless payments\\",\\n  b5sub: \\"Bank transfers Kaspi / Payme / Click, KG / TJ and Telegram Stars in two taps.\\",\\n  models: \\"GPT-4o \\\\xB7 Claude \\\\xB7 Gemini \\\\xB7 Llama \\\\xB7 DeepSeek \\\\xB7 400+ more via OpenRouter\\",\\n  pricingTitle: \\"Pricing\\",\\n  pricingSub: \\"Start free, upgrade when you outgrow it\\",\\n  popular: \\"Popular\\",\\n  take: \\"Get the pack\\",\\n  choosePro: \\"Choose Pro\\",\\n  chooseBiz: \\"Choose Business\\",\\n  startFree2: \\"Start Free\\",\\n  month: \\"/mo\\",\\n  oneTime: \\"one-time\\",\\n  freeTitle: \\"Free\\",\\n  freeFeatures: \\"1 channel \\\\xB7 1 content plan \\\\xB7 7 AI posts\\",\\n  packTitle: \\"Quick Start Pack\\",\\n  packFeatures: \\"Monthly content plan + 30 AI posts\\",\\n  proTitle: \\"Expert / Pro\\",\\n  proFeatures: \\"5 channels \\\\xB7 300 AI posts/mo \\\\xB7 all 400+ models\\",\\n  bizTitle: \\"Business\\",\\n  bizFeatures: \\"Up to 20 channels \\\\xB7 for teams and agencies\\",\\n  payLine: \\"Kaspi \\\\xB7 Payme \\\\xB7 Click \\\\xB7 KG / TJ \\\\xB7 Telegram Stars\\",\\n  faqTitle: \\"FAQ\\",\\n  finalTitle: \\"Launch your AI content factory today\\",\\n  finalSub: \\"Free plan, no card. A full month of content \\\\u2014 in one evening.\\",\\n  footerEco: \\"vyud.tech ecosystem\\",\\n  faq: [\\n    { q: \\"Will the texts smell like AI?\\", a: \\"No. VYUD runs a Human-in-the-loop flow: AI prepares drafts in your tone of voice, you spend 5 minutes editing before publishing. Your style, stop-words and personal phrasing are preserved \\\\u2014 only what you approve goes live.\\" },\\n    { q: \\"Which channels can I connect?\\", a: \\"Telegram (channels, notifications and payments via @VyudPublisherBot), LinkedIn (personal profiles and company pages) and Instagram (auto-publishing and post preparation) are live today. Threads, Reels, Dzen, VK and OK are shipping soon.\\" },\\n    { q: \\"How do I pay from Kazakhstan or Uzbekistan?\\", a: \\"We support local methods: Kaspi (KZT), Payme and Click (UZS), plus KG / TJ transfers in USD and Telegram Stars. Payment takes two taps right in the bot.\\" },\\n    { q: \\"Can I try it for free without a card?\\", a: \\"Yes. The free plan requires no credit card: 1 channel, 1 content plan and 7 AI posts \\\\u2014 enough to build your first month of content and judge generation quality.\\" },\\n    { q: \\"Quick Start Pack vs subscription?\\", a: \\"Quick Start Pack ($9) is a one-time pack: a monthly content plan + 30 AI posts, no auto-charges. The Expert / Pro subscription ($19/mo) gives 5 channels, 300 AI posts per month and access to all 400+ OpenRouter models on a rolling basis.\\" }\\n  ]\\n};\\n<\/script>\\n\\n<svelte:head>\\n\\t<title>VYUD Publisher — AI Content Engine for Telegram, LinkedIn & Instagram</title>\\n\\t<meta name=\\"description\\" content=\\"Generate a monthly content plan with 400+ frontier LLMs via OpenRouter and auto-publish to Telegram, LinkedIn and Instagram. Free plan, no credit card.\\" />\\n</svelte:head>\\n<div class=\\"relative min-h-screen text-gray-100 landing-bg\\">\\n\\t<!-- Sticky header -->\\n\\t<header class=\\"sticky top-0 z-50 border-b border-white/[0.08] bg-[#09090B]/80 backdrop-blur-md\\">\\n\\t\\t<div class=\\"max-w-6xl mx-auto px-4 h-16 flex items-center justify-between gap-4\\">\\n\\t\\t\\t<a href=\\"/\\" class=\\"flex items-center gap-2.5 shrink-0\\">\\n\\t\\t\\t\\t<img src=\\"/logo-mark.svg\\" alt=\\"VYUD\\" class=\\"w-8 h-8\\" />\\n\\t\\t\\t\\t<span class=\\"font-display font-bold text-lg tracking-tight leading-none\\">\\n\\t\\t\\t\\t\\t<span class=\\"text-white\\">VYUD</span><span class=\\"text-[#0D7EFF]\\"> Publisher</span>\\n\\t\\t\\t\\t</span>\\n\\t\\t\\t\\t<span class=\\"font-mono text-[10px] px-1.5 py-0.5 rounded border border-[#0D7EFF]/40 text-[#4DA3FF] bg-[#0D7EFF]/10\\">AI</span>\\n\\t\\t\\t</a>\\n\\t\\t\\t<nav class=\\"hidden md:flex items-center gap-6 text-sm text-gray-400\\">\\n\\t\\t\\t\\t<a href=\\"#demo\\" class=\\"hover:text-white transition-colors\\">{t.navDemo}</a>\\n\\t\\t\\t\\t<a href=\\"#models\\" class=\\"hover:text-white transition-colors\\">{t.navModels}</a>\\n\\t\\t\\t\\t<a href=\\"#channels\\" class=\\"hover:text-white transition-colors\\">{t.navChannels}</a>\\n\\t\\t\\t\\t<a href=\\"#pricing\\" class=\\"hover:text-white transition-colors\\">{t.navPricing}</a>\\n\\t\\t\\t</nav>\\n\\t\\t\\t<div class=\\"flex items-center gap-2\\">\\n\\t\\t\\t\\t<button\\n\\t\\t\\t\\t\\ton:click={() => lang.update((l) => (l === 'ru' ? 'en' : 'ru'))}\\n\\t\\t\\t\\t\\tclass=\\"font-mono text-xs px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] text-gray-300 hover:text-white transition-colors\\"\\n\\t\\t\\t\\t>{$lang === 'ru' ? 'EN' : 'RU'}</button>\\n\\t\\t\\t\\t{#if authed}\\n\\t\\t\\t\\t\\t<a href=\\"/calendar\\" class=\\"text-sm font-semibold text-white px-4 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors\\">{t.openWorkspace}</a>\\n\\t\\t\\t\\t{:else}\\n\\t\\t\\t\\t\\t<a href=\\"/login\\" class=\\"hidden sm:block text-sm text-gray-300 hover:text-white px-3 py-1.5 transition-colors\\">{t.login}</a>\\n\\t\\t\\t\\t\\t<a href=\\"/register\\" class=\\"text-sm font-semibold text-white px-4 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors\\">{t.startFree}</a>\\n\\t\\t\\t\\t{/if}\\n\\t\\t\\t</div>\\n\\t\\t</div>\\n\\t</header>\\n\\n\\t<!-- Hero -->\\n\\t<section class=\\"relative w-full px-4 pt-20 pb-24\\">\\n\\t\\t<div class=\\"max-w-5xl mx-auto text-center\\">\\n\\t\\t\\t<span class=\\"inline-block font-mono text-xs px-3 py-1.5 rounded-full border border-white/10 bg-white/[0.04] text-gray-300 mb-8\\">\\n\\t\\t\\t\\t<span class=\\"text-[#4DA3FF]\\">◆</span> {t.heroBadge}\\n\\t\\t\\t</span>\\n\\t\\t\\t<h1 class=\\"text-4xl md:text-6xl font-bold text-white tracking-tight leading-[1.08] mb-6\\">{t.h1}</h1>\\n\\t\\t\\t<p class=\\"text-base md:text-lg text-gray-400 max-w-3xl mx-auto mb-10 leading-relaxed\\">{t.sub}</p>\\n\\t\\t\\t<div class=\\"flex flex-col sm:flex-row items-center justify-center gap-4 mb-6\\">\\n\\t\\t\\t\\t<a\\n\\t\\t\\t\\t\\thref=\\"/register\\"\\n\\t\\t\\t\\t\\tclass=\\"w-full sm:w-auto text-base font-semibold text-white px-7 py-3.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors shadow-[0_0_30px_rgba(13,126,255,0.25)]\\"\\n\\t\\t\\t\\t>{t.ctaPrimary} →</a>\\n\\t\\t\\t\\t<a\\n\\t\\t\\t\\t\\ton:click={botClick}\\n\\t\\t\\t\\t\\thref=\\"https://t.me/VyudPublisherBot\\"\\n\\t\\t\\t\\t\\ttarget=\\"_blank\\"\\n\\t\\t\\t\\t\\trel=\\"noopener noreferrer\\"\\n\\t\\t\\t\\t\\tclass=\\"w-full sm:w-auto inline-flex items-center justify-center gap-2 text-base font-semibold text-gray-200 px-7 py-3.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] hover:border-white/25 transition-colors\\"\\n\\t\\t\\t\\t>\\n\\t\\t\\t\\t\\t<svg class=\\"w-5 h-5 text-[#29A9EB]\\" viewBox=\\"0 0 24 24\\" fill=\\"currentColor\\"><path d=\\"M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z\\"/></svg>\\n\\t\\t\\t\\t\\t{t.ctaTelegram}\\n\\t\\t\\t\\t</a>\\n\\t\\t\\t</div>\\n\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500\\">{t.trust}</p>\\n\\t\\t</div>\\n\\t</section>\\n\\t<InteractiveDemo />\\n\\n\\t<!-- Channels -->\\n\\t<section id=\\"channels\\" class=\\"w-full py-24 px-4 border-t border-white/[0.06]\\">\\n\\t\\t<div class=\\"max-w-6xl mx-auto\\">\\n\\t\\t\\t<div class=\\"text-center mb-12\\">\\n\\t\\t\\t\\t<h2 class=\\"text-2xl md:text-4xl font-bold text-white tracking-tight mb-3\\">{t.liveNow}</h2>\\n\\t\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500 uppercase tracking-widest\\">Telegram · LinkedIn · Instagram</p>\\n\\t\\t\\t</div>\\n\\t\\t\\t<div class=\\"grid grid-cols-1 md:grid-cols-3 gap-5 mb-10\\">\\n\\t\\t\\t\\t<div class=\\"group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<div class=\\"flex items-center justify-between mb-4\\">\\n\\t\\t\\t\\t\\t\\t<span class=\\"w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl\\">✈️</span>\\n\\t\\t\\t\\t\\t\\t<span class=\\"inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25\\"><span class=\\"w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse\\"></span>Live</span>\\n\\t\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t\\t<p class=\\"text-white font-semibold mb-1\\">Telegram</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-xs text-gray-400 leading-relaxed\\">{t.chTelegram}</p>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<div class=\\"group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<div class=\\"flex items-center justify-between mb-4\\">\\n\\t\\t\\t\\t\\t\\t<span class=\\"w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl\\">💼</span>\\n\\t\\t\\t\\t\\t\\t<span class=\\"inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25\\"><span class=\\"w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse\\"></span>Live</span>\\n\\t\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t\\t<p class=\\"text-white font-semibold mb-1\\">LinkedIn</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-xs text-gray-400 leading-relaxed\\">{t.chLinkedIn}</p>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<div class=\\"group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<div class=\\"flex items-center justify-between mb-4\\">\\n\\t\\t\\t\\t\\t\\t<span class=\\"w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl\\">📸</span>\\n\\t\\t\\t\\t\\t\\t<span class=\\"inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25\\"><span class=\\"w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse\\"></span>Live</span>\\n\\t\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t\\t<p class=\\"text-white font-semibold mb-1\\">Instagram</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-xs text-gray-400 leading-relaxed\\">{t.chInstagram}</p>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t</div>\\n\\t\\t\\t<div class=\\"flex flex-wrap items-center justify-center gap-3\\">\\n\\t\\t\\t\\t<span class=\\"font-mono text-xs text-gray-500 uppercase tracking-wider mr-2\\">{t.soon}:</span>\\n\\t\\t\\t\\t{#each SOON as s}\\n\\t\\t\\t\\t\\t<span class=\\"font-mono text-xs px-3 py-1.5 rounded-full border border-white/10 bg-white/[0.03] text-gray-400\\">{s === 'Dzen' ? ($lang === 'ru' ? 'Дзен' : 'Dzen') : s} <span class=\\"text-[#4DA3FF]/70\\">· {t.soon}</span></span>\\n\\t\\t\\t\\t{/each}\\n\\t\\t\\t</div>\\n\\t\\t</div>\\n\\t</section>\\n\\t<!-- Bento grid -->\\n\\t<section id=\\"models\\" class=\\"w-full py-24 px-4 border-t border-white/[0.06]\\">\\n\\t\\t<div class=\\"max-w-6xl mx-auto\\">\\n\\t\\t\\t<div class=\\"text-center mb-12\\">\\n\\t\\t\\t\\t<p class=\\"font-mono text-xs text-[#0D7EFF] mb-3 tracking-widest uppercase\\">{t.bentoTitle}</p>\\n\\t\\t\\t\\t<h2 class=\\"text-2xl md:text-4xl font-bold text-white tracking-tight\\">{t.bentoSub}</h2>\\n\\t\\t\\t</div>\\n\\t\\t\\t<div class=\\"grid grid-cols-1 md:grid-cols-6 gap-5\\">\\n\\t\\t\\t\\t<div class=\\"md:col-span-4 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest\\">01 · Multi-LLM</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-lg font-semibold text-white mb-1\\">{t.b1}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400 mb-4\\">{t.b1sub}</p>\\n\\t\\t\\t\\t\\t<div class=\\"flex flex-wrap gap-2\\">\\n\\t\\t\\t\\t\\t\\t{#each MODELS_LIST as m}\\n\\t\\t\\t\\t\\t\\t\\t<span class=\\"font-mono text-[10px] px-2 py-1 rounded border border-white/10 bg-[#09090B] text-gray-300\\">{m}</span>\\n\\t\\t\\t\\t\\t\\t{/each}\\n\\t\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<div class=\\"md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest\\">02 · HITL</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-lg font-semibold text-white mb-1\\">{t.b2}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400\\">{t.b2sub}</p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-gray-500 mt-4\\">Draft → Edit 5min → Queue ✓</p>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<div class=\\"md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest\\">03 · Calendar</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-lg font-semibold text-white mb-1\\">{t.b3}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400\\">{t.b3sub}</p>\\n\\t\\t\\t\\t\\t<div class=\\"mt-4 grid grid-cols-7 gap-1\\">\\n\\t\\t\\t\\t\\t\\t{#each Array(14) as _, i}\\n\\t\\t\\t\\t\\t\\t\\t<span class=\\"h-4 rounded-sm {i % 5 === 2 ? 'bg-[#0D7EFF]/70' : i % 3 === 1 ? 'bg-[#0D7EFF]/25' : 'bg-white/[0.06]'}\\"></span>\\n\\t\\t\\t\\t\\t\\t{/each}\\n\\t\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<div class=\\"md:col-span-2 rounded-xl border border-[#0D7EFF]/30 bg-gradient-to-b from-[#0D7EFF]/10 to-[#111114] p-6 hover:border-[#0D7EFF]/60 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest\\">04 · MCP</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-lg font-semibold text-white mb-1\\">{t.b4}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400\\">{t.b4sub}</p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-[#4DA3FF] mt-4\\">$ vyud-publisher-mcp → publish</p>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<div class=\\"md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest\\">05 · Payments</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-lg font-semibold text-white mb-1\\">{t.b5}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400\\">{t.b5sub}</p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-gray-500 mt-4\\">₸ · so'm · $ · ⭐</p>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t</div>\\n\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500 text-center mt-8\\">{t.models}</p>\\n\\t\\t</div>\\n\\t</section>\\n\\t<!-- Pricing -->\\n\\t<section id=\\"pricing\\" class=\\"w-full py-24 px-4 border-t border-white/[0.06]\\">\\n\\t\\t<div class=\\"max-w-6xl mx-auto\\">\\n\\t\\t\\t<div class=\\"text-center mb-14\\">\\n\\t\\t\\t\\t<h2 class=\\"text-2xl md:text-4xl font-bold text-white tracking-tight mb-3\\">{t.pricingTitle}</h2>\\n\\t\\t\\t\\t<p class=\\"text-base text-gray-400\\">{t.pricingSub}</p>\\n\\t\\t\\t</div>\\n\\t\\t\\t<div class=\\"grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 items-stretch\\">\\n\\t\\t\\t\\t<!-- Free -->\\n\\t\\t\\t\\t<div class=\\"rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500 mb-3\\">{t.freeTitle}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-3xl font-bold text-white mb-1\\">$0</p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-gray-600 mb-5\\">free forever</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400 mb-6 flex-1\\">{t.freeFeatures}</p>\\n\\t\\t\\t\\t\\t<a href=\\"/register\\" class=\\"block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors\\">{t.startFree2}</a>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<!-- Quick Start Pack -->\\n\\t\\t\\t\\t<div class=\\"rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500 mb-3\\">{t.packTitle}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-3xl font-bold text-white mb-1\\">\${catalogLoaded && catalog['pack_plan_30'] ? usd(catalog['pack_plan_30']) : 9}</p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-gray-600 mb-5\\">{t.oneTime}{catalogLoaded && catalog['pack_plan_30'] ? \` · \${catalog['pack_plan_30'].price_kzt.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} ₸ · \${catalog['pack_plan_30'].price_uzs.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} so'm · \${catalog['pack_plan_30'].stars} ⭐\` : ' · 4 700 ₸ · 115 000 so\\\\'m · 200 ⭐'}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400 mb-6 flex-1\\">{t.packFeatures}</p>\\n\\t\\t\\t\\t\\t<a href=\\"/register\\" class=\\"block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors\\">{t.take}</a>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<!-- Expert / Pro -->\\n\\t\\t\\t\\t<div class=\\"relative rounded-xl border border-[#0D7EFF]/50 bg-gradient-to-b from-[#0D7EFF]/15 to-[#111114] p-6 flex flex-col shadow-[0_0_40px_rgba(13,126,255,0.15)]\\">\\n\\t\\t\\t\\t\\t<span class=\\"absolute -top-3 left-1/2 -translate-x-1/2 font-mono text-[10px] px-3 py-1 rounded-full bg-[#0D7EFF] text-white\\">{t.popular}</span>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-xs text-[#4DA3FF] mb-3\\">{t.proTitle}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-3xl font-bold text-white mb-1\\">\${catalogLoaded && catalog['sub_pro'] ? usd(catalog['sub_pro']) : 19}<span class=\\"text-sm font-normal text-gray-400\\">{t.month}</span></p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-gray-500 mb-5\\">{catalogLoaded && catalog['sub_pro'] ? \`\${catalog['sub_pro'].price_kzt.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} ₸ · \${catalog['sub_pro'].price_uzs.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} so'm · \${catalog['sub_pro'].stars} ⭐\` : '9 900 ₸ · 240 000 so\\\\'m · 500 ⭐'}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-300 mb-6 flex-1\\">{t.proFeatures}</p>\\n\\t\\t\\t\\t\\t<a href=\\"/register\\" class=\\"block text-center text-sm font-semibold text-white px-4 py-2.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors\\">{t.choosePro}</a>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t<!-- Business -->\\n\\t\\t\\t\\t<div class=\\"rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors\\">\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500 mb-3\\">{t.bizTitle}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-3xl font-bold text-white mb-1\\">\${catalogLoaded && catalog['sub_business'] ? usd(catalog['sub_business']) : 49}<span class=\\"text-sm font-normal text-gray-400\\">{t.month}</span></p>\\n\\t\\t\\t\\t\\t<p class=\\"font-mono text-[10px] text-gray-600 mb-5\\">{catalogLoaded && catalog['sub_business'] ? \`\${catalog['sub_business'].price_kzt.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} ₸ · \${catalog['sub_business'].price_uzs.toLocaleString($lang === 'ru' ? 'ru-RU' : 'en-US')} so'm · \${catalog['sub_business'].stars} ⭐\` : '24 900 ₸ · 620 000 so\\\\'m · 1500 ⭐'}</p>\\n\\t\\t\\t\\t\\t<p class=\\"text-sm text-gray-400 mb-6 flex-1\\">{t.bizFeatures}</p>\\n\\t\\t\\t\\t\\t<a href=\\"/register\\" class=\\"block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors\\">{t.chooseBiz}</a>\\n\\t\\t\\t\\t</div>\\n\\t\\t\\t</div>\\n\\t\\t\\t<p class=\\"font-mono text-xs text-gray-500 text-center mt-10\\">{t.payLine}</p>\\n\\t\\t</div>\\n\\t</section>\\n\\t<!-- FAQ -->\\n\\t<section class=\\"w-full py-24 px-4 border-t border-white/[0.06]\\">\\n\\t\\t<div class=\\"max-w-3xl mx-auto\\">\\n\\t\\t\\t<h2 class=\\"text-2xl md:text-4xl font-bold text-white tracking-tight text-center mb-12\\">{t.faqTitle}</h2>\\n\\t\\t\\t<div class=\\"space-y-3\\">\\n\\t\\t\\t\\t{#each t.faq as item, i}\\n\\t\\t\\t\\t\\t<div class=\\"rounded-xl border border-white/[0.08] bg-[#111114] overflow-hidden\\">\\n\\t\\t\\t\\t\\t\\t<button\\n\\t\\t\\t\\t\\t\\t\\ton:click={() => (faqOpen = faqOpen === i ? null : i)}\\n\\t\\t\\t\\t\\t\\t\\tclass=\\"w-full flex items-center justify-between gap-4 text-left px-5 py-4 hover:bg-white/[0.02] transition-colors\\"\\n\\t\\t\\t\\t\\t\\t>\\n\\t\\t\\t\\t\\t\\t\\t<span class=\\"text-sm md:text-base font-medium text-gray-100\\">{item.q}</span>\\n\\t\\t\\t\\t\\t\\t\\t<span class=\\"font-mono text-[#4DA3FF] shrink-0 transition-transform {faqOpen === i ? 'rotate-45' : ''}\\">+</span>\\n\\t\\t\\t\\t\\t\\t</button>\\n\\t\\t\\t\\t\\t\\t{#if faqOpen === i}\\n\\t\\t\\t\\t\\t\\t\\t<p class=\\"px-5 pb-5 text-sm text-gray-400 leading-relaxed\\">{item.a}</p>\\n\\t\\t\\t\\t\\t\\t{/if}\\n\\t\\t\\t\\t\\t</div>\\n\\t\\t\\t\\t{/each}\\n\\t\\t\\t</div>\\n\\t\\t</div>\\n\\t</section>\\n\\n\\t<!-- Final CTA -->\\n\\t<section class=\\"w-full py-24 px-4 border-t border-white/[0.06]\\">\\n\\t\\t<div class=\\"max-w-4xl mx-auto rounded-2xl border border-[#0D7EFF]/30 bg-gradient-to-b from-[#0D7EFF]/15 to-[#111114] p-10 md:p-14 text-center\\">\\n\\t\\t\\t<h2 class=\\"text-2xl md:text-4xl font-bold text-white tracking-tight mb-4\\">{t.finalTitle}</h2>\\n\\t\\t\\t<p class=\\"text-base text-gray-400 mb-8\\">{t.finalSub}</p>\\n\\t\\t\\t<div class=\\"flex flex-col sm:flex-row items-center justify-center gap-4\\">\\n\\t\\t\\t\\t<a href=\\"/register\\" class=\\"w-full sm:w-auto text-base font-semibold text-white px-7 py-3.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors\\">{t.ctaPrimary} →</a>\\n\\t\\t\\t\\t<a on:click={botClick} href=\\"https://t.me/VyudPublisherBot\\" target=\\"_blank\\" rel=\\"noopener noreferrer\\" class=\\"w-full sm:w-auto inline-flex items-center justify-center gap-2 text-base font-semibold text-gray-200 px-7 py-3.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors\\">\\n\\t\\t\\t\\t\\t<svg class=\\"w-5 h-5 text-[#29A9EB]\\" viewBox=\\"0 0 24 24\\" fill=\\"currentColor\\"><path d=\\"M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z\\"/></svg>\\n\\t\\t\\t\\t\\t{t.ctaTelegram}\\n\\t\\t\\t\\t</a>\\n\\t\\t\\t</div>\\n\\t\\t</div>\\n\\t</section>\\n\\n\\t<!-- Footer -->\\n\\t<footer class=\\"w-full border-t border-white/[0.06] px-4 py-10\\">\\n\\t\\t<div class=\\"max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4\\">\\n\\t\\t\\t<div class=\\"flex items-center gap-2.5\\">\\n\\t\\t\\t\\t<img src=\\"/logo-mark.svg\\" alt=\\"VYUD\\" class=\\"w-6 h-6\\" />\\n\\t\\t\\t\\t<span class=\\"font-display font-bold text-sm\\"><span class=\\"text-white\\">VYUD</span><span class=\\"text-[#0D7EFF]\\"> Publisher</span></span>\\n\\t\\t\\t\\t<span class=\\"font-mono text-[10px] px-1.5 py-0.5 rounded border border-[#0D7EFF]/40 text-[#4DA3FF] bg-[#0D7EFF]/10\\">AI</span>\\n\\t\\t\\t</div>\\n\\t\\t\\t<div class=\\"flex items-center gap-5 text-sm text-gray-500\\">\\n\\t\\t\\t\\t<a on:click={botClick} href=\\"https://t.me/VyudPublisherBot\\" target=\\"_blank\\" rel=\\"noopener noreferrer\\" class=\\"hover:text-gray-300 transition-colors\\">@VyudPublisherBot</a>\\n\\t\\t\\t\\t<a href=\\"https://vyud.tech\\" target=\\"_blank\\" rel=\\"noopener noreferrer\\" class=\\"hover:text-gray-300 transition-colors\\">{t.footerEco}</a>\\n\\t\\t\\t\\t<a href=\\"/login\\" class=\\"hover:text-gray-300 transition-colors\\">{t.login}</a>\\n\\t\\t\\t</div>\\n\\t\\t\\t<button\\n\\t\\t\\t\\ton:click={() => lang.update((l) => (l === 'ru' ? 'en' : 'ru'))}\\n\\t\\t\\t\\tclass=\\"font-mono text-xs px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] text-gray-300 hover:text-white transition-colors\\"\\n\\t\\t\\t>{$lang === 'ru' ? 'EN' : 'RU'}</button>\\n\\t\\t</div>\\n\\t</footer>\\n</div>\\n\\n<style>\\n\\t.landing-bg {\\n\\t\\tbackground-color: #09090b;\\n\\t\\tbackground-image:\\n\\t\\t\\tradial-gradient(ellipse 80% 50% at 50% -10%, rgba(13, 126, 255, 0.12), transparent),\\n\\t\\t\\tlinear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),\\n\\t\\t\\tlinear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);\\n\\t\\tbackground-size: 100% 100%, 64px 64px, 64px 64px;\\n\\t}\\n</style>\\n"],"names":[],"mappings":"AA6aC,yBAAY,CACX,gBAAgB,CAAE,OAAO,CACzB,gBAAgB,CACf,gBAAgB,OAAO,CAAC,GAAG,CAAC,GAAG,CAAC,EAAE,CAAC,GAAG,CAAC,IAAI,CAAC,CAAC,KAAK,EAAE,CAAC,CAAC,GAAG,CAAC,CAAC,GAAG,CAAC,CAAC,IAAI,CAAC,CAAC,CAAC,WAAW,CAAC;AACtF,GAAG,gBAAgB,KAAK,GAAG,CAAC,CAAC,GAAG,CAAC,CAAC,GAAG,CAAC,CAAC,IAAI,CAAC,CAAC,GAAG,CAAC,CAAC,WAAW,CAAC,GAAG,CAAC;AAClE,GAAG,gBAAgB,KAAK,CAAC,CAAC,KAAK,GAAG,CAAC,CAAC,GAAG,CAAC,CAAC,GAAG,CAAC,CAAC,IAAI,CAAC,CAAC,GAAG,CAAC,CAAC,WAAW,CAAC,GAAG,CAAC,CACvE,eAAe,CAAE,IAAI,CAAC,IAAI,CAAC,CAAC,IAAI,CAAC,IAAI,CAAC,CAAC,IAAI,CAAC,IAC7C"}`
};
const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let t;
  let $lang, $$unsubscribe_lang;
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  let faqOpen = 0;
  const MODELS_LIST = [
    "GPT-4o",
    "Claude 3.5 Sonnet",
    "Gemini Flash",
    "Llama 3.3",
    "Qwen Max",
    "DeepSeek V3",
    "Mistral Large",
    "Grok 2",
    "Command R+",
    "Phi-4",
    "Yi-Lightning"
  ];
  const SOON = ["Threads", "Reels", "Dzen", "VK", "OK"];
  const T_RU = {
    heroBadge: "400+ LLM · Автопостинг · MCP-готово",
    h1: "AI-фабрика контента, которая пишет в вашем стиле и публикует по расписанию",
    sub: "Соберите контент-план на месяц, прогоните черновики через 400+ моделей OpenRouter (GPT-4o, Claude, Gemini, Llama) и поставьте публикации в Telegram, LinkedIn и Instagram за 10 минут.",
    ctaPrimary: "Попробовать бесплатно",
    ctaTelegram: "Открыть в Telegram",
    trust: "Без привязки карты · 1 канал, 1 контент-план и 7 AI-постов бесплатно",
    openWorkspace: "Открыть кабинет",
    login: "Войти",
    startFree: "Начать бесплатно",
    navDemo: "Демо",
    navModels: "Модели",
    navChannels: "Площадки",
    navPricing: "Тарифы",
    liveNow: "Работает сейчас",
    soon: "Скоро в релизе",
    chTelegram: "Telegram · каналы, уведомления и оплата через @VyudPublisherBot",
    chLinkedIn: "LinkedIn · личные профили и страницы компаний",
    chInstagram: "Instagram · автопостинг и подготовка публикаций",
    bentoTitle: "Возможности",
    bentoSub: "Всё, что нужно для системного контента — в одном окне",
    b1: "400+ LLM в одном окне",
    b1sub: "OpenRouter даёт 400+ моделей — переключайтесь под задачу без VPN и подписок.",
    b2: "Human-in-the-loop",
    b2sub: "Черновик → правка за 5 минут → очередь. Ваш стиль и стоп-слова сохраняются — без «запаха нейросети».",
    b3: "Календарь и автопостинг 24/7",
    b3sub: "Визуальная сетка, пиковые слоты, автоматическая публикация по расписанию.",
    b4: "MCP & API-ready",
    b4sub: "Нативная совместимость с AI-агентами (Cline, Cursor, Claude) через vyud-publisher-mcp — контент-фабрика по одной команде.",
    b5: "Оплата без барьеров",
    b5sub: "Переводы Kaspi / Payme / Click, KG / TJ и Telegram Stars в 2 тапа.",
    models: "GPT-4o · Claude · Gemini · Llama · DeepSeek · ещё 400+ через OpenRouter",
    pricingTitle: "Тарифы",
    pricingSub: "Начните бесплатно, растите тогда, когда станет тесно",
    popular: "Популярный",
    take: "Взять пакет",
    choosePro: "Выбрать Pro",
    chooseBiz: "Выбрать Business",
    startFree2: "Начать бесплатно",
    month: "/мес",
    oneTime: "разово",
    freeTitle: "Free",
    freeFeatures: "1 канал · 1 контент-план · 7 AI-постов",
    packTitle: "Quick Start Pack",
    packFeatures: "Контент-план на месяц + 30 AI-постов",
    proTitle: "Expert / Pro",
    proFeatures: "5 каналов · 300 AI-постов/мес · все 400+ моделей",
    bizTitle: "Business",
    bizFeatures: "До 20 каналов · для команд и агентств",
    payLine: "Kaspi · Payme · Click · KG / TJ · Telegram Stars",
    faqTitle: "Частые вопросы",
    finalTitle: "Запустите свою AI-фабрику контента сегодня",
    finalSub: "Бесплатный план без карты. Полный месяц контента — за один вечер.",
    footerEco: "Экосистема vyud.tech",
    faq: [
      {
        q: "Тексты не будут пахнуть «нейросетью»?",
        a: "Нет. VYUD работает по схеме Human-in-the-loop: AI готовит черновик в вашем Tone of Voice, а вы правите за 5 минут перед публикацией. Ваш стиль, стоп-слова и личные формулировки сохраняются — публикуется только то, что вы одобрили."
      },
      {
        q: "Какие площадки можно подключить?",
        a: "Сейчас работают Telegram (каналы, уведомления и оплата через @VyudPublisherBot), LinkedIn (личные профили и страницы компаний) и Instagram (автопостинг и подготовка публикаций). Threads, Reels, Дзен, VK и OK — в ближайших релизах."
      },
      {
        q: "Как платить из Казахстана или Узбекистана?",
        a: "Мы поддерживаем локальные способы оплаты: Kaspi (KZT), Payme и Click (UZS), а также переводы из Кыргызстана и Таджикистана в USD и Telegram Stars. Счёт и перевод — в 2 тапа прямо в боте."
      },
      {
        q: "Можно ли попробовать бесплатно, без карты?",
        a: "Да. Бесплатный план не требует привязки карты: 1 канал, 1 контент-план и 7 AI-постов. Этого достаточно, чтобы собрать первый месяц контента и оценить качество генерации."
      },
      {
        q: "Чем Quick Start Pack отличается от подписки?",
        a: "Quick Start Pack ($9) — разовый пакет: контент-план на месяц + 30 AI-постов, без автосписаний. Подписка Expert / Pro ($19/мес) даёт 5 каналов, 300 AI-постов в месяц и доступ ко всем 400+ моделям OpenRouter на постоянной основе."
      }
    ]
  };
  const T_EN = {
    heroBadge: "400+ LLM · Multi-Channel Auto-Publishing · MCP Ready",
    h1: "The AI Content Engine That Writes in Your Voice and Publishes on Schedule",
    sub: "Generate a monthly content plan, draft with 400+ OpenRouter models (GPT-4o, Claude, Gemini, Llama), and auto-publish to Telegram, LinkedIn, and Instagram in 10 minutes.",
    ctaPrimary: "Start Free",
    ctaTelegram: "Open in Telegram",
    trust: "No credit card required · 1 channel, 1 content plan & 7 AI posts free",
    openWorkspace: "Open Workspace",
    login: "Log in",
    startFree: "Start Free",
    navDemo: "Live Demo",
    navModels: "Models",
    navChannels: "Channels",
    navPricing: "Pricing",
    liveNow: "Live now",
    soon: "Coming soon",
    chTelegram: "Telegram · channels, notifications & payments via @VyudPublisherBot",
    chLinkedIn: "LinkedIn · personal profiles and company pages",
    chInstagram: "Instagram · auto-publishing and post preparation",
    bentoTitle: "Capabilities",
    bentoSub: "Everything you need for systematic content — in one window",
    b1: "400+ LLMs in one window",
    b1sub: "OpenRouter brings 400+ models — switch per task, no VPNs or subscriptions.",
    b2: "Human-in-the-loop",
    b2sub: 'Draft → 5-minute edit → queue. Your voice and stop-words are preserved — no "AI smell".',
    b3: "Calendar & 24/7 auto-publishing",
    b3sub: "Visual grid, peak slots, automatic scheduled publishing.",
    b4: "MCP & API-ready",
    b4sub: "Native compatibility with AI agents (Cline, Cursor, Claude) via vyud-publisher-mcp — a content factory in one command.",
    b5: "Frictionless payments",
    b5sub: "Bank transfers Kaspi / Payme / Click, KG / TJ and Telegram Stars in two taps.",
    models: "GPT-4o · Claude · Gemini · Llama · DeepSeek · 400+ more via OpenRouter",
    pricingTitle: "Pricing",
    pricingSub: "Start free, upgrade when you outgrow it",
    popular: "Popular",
    take: "Get the pack",
    choosePro: "Choose Pro",
    chooseBiz: "Choose Business",
    startFree2: "Start Free",
    month: "/mo",
    oneTime: "one-time",
    freeTitle: "Free",
    freeFeatures: "1 channel · 1 content plan · 7 AI posts",
    packTitle: "Quick Start Pack",
    packFeatures: "Monthly content plan + 30 AI posts",
    proTitle: "Expert / Pro",
    proFeatures: "5 channels · 300 AI posts/mo · all 400+ models",
    bizTitle: "Business",
    bizFeatures: "Up to 20 channels · for teams and agencies",
    payLine: "Kaspi · Payme · Click · KG / TJ · Telegram Stars",
    faqTitle: "FAQ",
    finalTitle: "Launch your AI content factory today",
    finalSub: "Free plan, no card. A full month of content — in one evening.",
    footerEco: "vyud.tech ecosystem",
    faq: [
      {
        q: "Will the texts smell like AI?",
        a: "No. VYUD runs a Human-in-the-loop flow: AI prepares drafts in your tone of voice, you spend 5 minutes editing before publishing. Your style, stop-words and personal phrasing are preserved — only what you approve goes live."
      },
      {
        q: "Which channels can I connect?",
        a: "Telegram (channels, notifications and payments via @VyudPublisherBot), LinkedIn (personal profiles and company pages) and Instagram (auto-publishing and post preparation) are live today. Threads, Reels, Dzen, VK and OK are shipping soon."
      },
      {
        q: "How do I pay from Kazakhstan or Uzbekistan?",
        a: "We support local methods: Kaspi (KZT), Payme and Click (UZS), plus KG / TJ transfers in USD and Telegram Stars. Payment takes two taps right in the bot."
      },
      {
        q: "Can I try it for free without a card?",
        a: "Yes. The free plan requires no credit card: 1 channel, 1 content plan and 7 AI posts — enough to build your first month of content and judge generation quality."
      },
      {
        q: "Quick Start Pack vs subscription?",
        a: "Quick Start Pack ($9) is a one-time pack: a monthly content plan + 30 AI posts, no auto-charges. The Expert / Pro subscription ($19/mo) gives 5 channels, 300 AI posts per month and access to all 400+ OpenRouter models on a rolling basis."
      }
    ]
  };
  $$result.css.add(css);
  t = $lang === "ru" ? T_RU : T_EN;
  $$unsubscribe_lang();
  return `${$$result.head += `<!-- HEAD_svelte-1sqkyii_START -->${$$result.title = `<title>VYUD Publisher — AI Content Engine for Telegram, LinkedIn &amp; Instagram</title>`, ""}<meta name="description" content="Generate a monthly content plan with 400+ frontier LLMs via OpenRouter and auto-publish to Telegram, LinkedIn and Instagram. Free plan, no credit card."><!-- HEAD_svelte-1sqkyii_END -->`, ""} <div class="relative min-h-screen text-gray-100 landing-bg svelte-du7nql"> <header class="sticky top-0 z-50 border-b border-white/[0.08] bg-[#09090B]/80 backdrop-blur-md"><div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between gap-4"><a href="/" class="flex items-center gap-2.5 shrink-0" data-svelte-h="svelte-56tij7"><img src="/logo-mark.svg" alt="VYUD" class="w-8 h-8"> <span class="font-display font-bold text-lg tracking-tight leading-none"><span class="text-white">VYUD</span><span class="text-[#0D7EFF]">Publisher</span></span> <span class="font-mono text-[10px] px-1.5 py-0.5 rounded border border-[#0D7EFF]/40 text-[#4DA3FF] bg-[#0D7EFF]/10">AI</span></a> <nav class="hidden md:flex items-center gap-6 text-sm text-gray-400"><a href="#demo" class="hover:text-white transition-colors">${escape(t.navDemo)}</a> <a href="#models" class="hover:text-white transition-colors">${escape(t.navModels)}</a> <a href="#channels" class="hover:text-white transition-colors">${escape(t.navChannels)}</a> <a href="#pricing" class="hover:text-white transition-colors">${escape(t.navPricing)}</a></nav> <div class="flex items-center gap-2"><button class="font-mono text-xs px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] text-gray-300 hover:text-white transition-colors">${escape($lang === "ru" ? "EN" : "RU")}</button> ${`<a href="/login" class="hidden sm:block text-sm text-gray-300 hover:text-white px-3 py-1.5 transition-colors">${escape(t.login)}</a> <a href="/register" class="text-sm font-semibold text-white px-4 py-1.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">${escape(t.startFree)}</a>`}</div></div></header>  <section class="relative w-full px-4 pt-20 pb-24"><div class="max-w-5xl mx-auto text-center"><span class="inline-block font-mono text-xs px-3 py-1.5 rounded-full border border-white/10 bg-white/[0.04] text-gray-300 mb-8"><span class="text-[#4DA3FF]" data-svelte-h="svelte-1bfb8lu">◆</span> ${escape(t.heroBadge)}</span> <h1 class="text-4xl md:text-6xl font-bold text-white tracking-tight leading-[1.08] mb-6">${escape(t.h1)}</h1> <p class="text-base md:text-lg text-gray-400 max-w-3xl mx-auto mb-10 leading-relaxed">${escape(t.sub)}</p> <div class="flex flex-col sm:flex-row items-center justify-center gap-4 mb-6"><a href="/register" class="w-full sm:w-auto text-base font-semibold text-white px-7 py-3.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors shadow-[0_0_30px_rgba(13,126,255,0.25)]">${escape(t.ctaPrimary)} →</a> <a href="https://t.me/VyudPublisherBot" target="_blank" rel="noopener noreferrer" class="w-full sm:w-auto inline-flex items-center justify-center gap-2 text-base font-semibold text-gray-200 px-7 py-3.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] hover:border-white/25 transition-colors"><svg class="w-5 h-5 text-[#29A9EB]" viewBox="0 0 24 24" fill="currentColor"><path d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"></path></svg> ${escape(t.ctaTelegram)}</a></div> <p class="font-mono text-xs text-gray-500">${escape(t.trust)}</p></div></section> ${validate_component(InteractiveDemo, "InteractiveDemo").$$render($$result, {}, {}, {})}  <section id="channels" class="w-full py-24 px-4 border-t border-white/[0.06]"><div class="max-w-6xl mx-auto"><div class="text-center mb-12"><h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight mb-3">${escape(t.liveNow)}</h2> <p class="font-mono text-xs text-gray-500 uppercase tracking-widest" data-svelte-h="svelte-1ku0wv9">Telegram · LinkedIn · Instagram</p></div> <div class="grid grid-cols-1 md:grid-cols-3 gap-5 mb-10"><div class="group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><div class="flex items-center justify-between mb-4" data-svelte-h="svelte-blmdvi"><span class="w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl">✈️</span> <span class="inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>Live</span></div> <p class="text-white font-semibold mb-1" data-svelte-h="svelte-1pv7vjt">Telegram</p> <p class="text-xs text-gray-400 leading-relaxed">${escape(t.chTelegram)}</p></div> <div class="group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><div class="flex items-center justify-between mb-4" data-svelte-h="svelte-h4gotm"><span class="w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl">💼</span> <span class="inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>Live</span></div> <p class="text-white font-semibold mb-1" data-svelte-h="svelte-1y1qq1e">LinkedIn</p> <p class="text-xs text-gray-400 leading-relaxed">${escape(t.chLinkedIn)}</p></div> <div class="group rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><div class="flex items-center justify-between mb-4" data-svelte-h="svelte-31z49q"><span class="w-10 h-10 rounded-lg bg-[#0D7EFF]/10 border border-[#0D7EFF]/25 flex items-center justify-center text-xl">📸</span> <span class="inline-flex items-center gap-1.5 font-mono text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/25"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>Live</span></div> <p class="text-white font-semibold mb-1" data-svelte-h="svelte-y6u54w">Instagram</p> <p class="text-xs text-gray-400 leading-relaxed">${escape(t.chInstagram)}</p></div></div> <div class="flex flex-wrap items-center justify-center gap-3"><span class="font-mono text-xs text-gray-500 uppercase tracking-wider mr-2">${escape(t.soon)}:</span> ${each(SOON, (s) => {
    return `<span class="font-mono text-xs px-3 py-1.5 rounded-full border border-white/10 bg-white/[0.03] text-gray-400">${escape(s === "Dzen" ? $lang === "ru" ? "Дзен" : "Dzen" : s)} <span class="text-[#4DA3FF]/70">· ${escape(t.soon)}</span></span>`;
  })}</div></div></section>  <section id="models" class="w-full py-24 px-4 border-t border-white/[0.06]"><div class="max-w-6xl mx-auto"><div class="text-center mb-12"><p class="font-mono text-xs text-[#0D7EFF] mb-3 tracking-widest uppercase">${escape(t.bentoTitle)}</p> <h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight">${escape(t.bentoSub)}</h2></div> <div class="grid grid-cols-1 md:grid-cols-6 gap-5"><div class="md:col-span-4 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest" data-svelte-h="svelte-12vg083">01 · Multi-LLM</p> <p class="text-lg font-semibold text-white mb-1">${escape(t.b1)}</p> <p class="text-sm text-gray-400 mb-4">${escape(t.b1sub)}</p> <div class="flex flex-wrap gap-2">${each(MODELS_LIST, (m) => {
    return `<span class="font-mono text-[10px] px-2 py-1 rounded border border-white/10 bg-[#09090B] text-gray-300">${escape(m)}</span>`;
  })}</div></div> <div class="md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest" data-svelte-h="svelte-1vtk2x2">02 · HITL</p> <p class="text-lg font-semibold text-white mb-1">${escape(t.b2)}</p> <p class="text-sm text-gray-400">${escape(t.b2sub)}</p> <p class="font-mono text-[10px] text-gray-500 mt-4" data-svelte-h="svelte-hxfm36">Draft → Edit 5min → Queue ✓</p></div> <div class="md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest" data-svelte-h="svelte-2jj8gi">03 · Calendar</p> <p class="text-lg font-semibold text-white mb-1">${escape(t.b3)}</p> <p class="text-sm text-gray-400">${escape(t.b3sub)}</p> <div class="mt-4 grid grid-cols-7 gap-1">${each(Array(14), (_, i) => {
    return `<span class="${"h-4 rounded-sm " + escape(
      i % 5 === 2 ? "bg-[#0D7EFF]/70" : i % 3 === 1 ? "bg-[#0D7EFF]/25" : "bg-white/[0.06]",
      true
    )}"></span>`;
  })}</div></div> <div class="md:col-span-2 rounded-xl border border-[#0D7EFF]/30 bg-gradient-to-b from-[#0D7EFF]/10 to-[#111114] p-6 hover:border-[#0D7EFF]/60 transition-colors"><p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest" data-svelte-h="svelte-1h96t7r">04 · MCP</p> <p class="text-lg font-semibold text-white mb-1">${escape(t.b4)}</p> <p class="text-sm text-gray-400">${escape(t.b4sub)}</p> <p class="font-mono text-[10px] text-[#4DA3FF] mt-4" data-svelte-h="svelte-o81j6r">$ vyud-publisher-mcp → publish</p></div> <div class="md:col-span-2 rounded-xl border border-white/[0.08] bg-[#111114] p-6 hover:border-blue-500/40 transition-colors"><p class="font-mono text-[10px] text-[#4DA3FF] mb-2 uppercase tracking-widest" data-svelte-h="svelte-1k113z9">05 · Payments</p> <p class="text-lg font-semibold text-white mb-1">${escape(t.b5)}</p> <p class="text-sm text-gray-400">${escape(t.b5sub)}</p> <p class="font-mono text-[10px] text-gray-500 mt-4" data-svelte-h="svelte-9sgm2v">₸ · so&#39;m · $ · ⭐</p></div></div> <p class="font-mono text-xs text-gray-500 text-center mt-8">${escape(t.models)}</p></div></section>  <section id="pricing" class="w-full py-24 px-4 border-t border-white/[0.06]"><div class="max-w-6xl mx-auto"><div class="text-center mb-14"><h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight mb-3">${escape(t.pricingTitle)}</h2> <p class="text-base text-gray-400">${escape(t.pricingSub)}</p></div> <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 items-stretch"> <div class="rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors"><p class="font-mono text-xs text-gray-500 mb-3">${escape(t.freeTitle)}</p> <p class="text-3xl font-bold text-white mb-1" data-svelte-h="svelte-s353ox">$0</p> <p class="font-mono text-[10px] text-gray-600 mb-5" data-svelte-h="svelte-jyqf0t">free forever</p> <p class="text-sm text-gray-400 mb-6 flex-1">${escape(t.freeFeatures)}</p> <a href="/register" class="block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">${escape(t.startFree2)}</a></div>  <div class="rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors"><p class="font-mono text-xs text-gray-500 mb-3">${escape(t.packTitle)}</p> <p class="text-3xl font-bold text-white mb-1">$${escape(9)}</p> <p class="font-mono text-[10px] text-gray-600 mb-5">${escape(t.oneTime)}${escape(" · 4 700 ₸ · 115 000 so'm · 200 ⭐")}</p> <p class="text-sm text-gray-400 mb-6 flex-1">${escape(t.packFeatures)}</p> <a href="/register" class="block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">${escape(t.take)}</a></div>  <div class="relative rounded-xl border border-[#0D7EFF]/50 bg-gradient-to-b from-[#0D7EFF]/15 to-[#111114] p-6 flex flex-col shadow-[0_0_40px_rgba(13,126,255,0.15)]"><span class="absolute -top-3 left-1/2 -translate-x-1/2 font-mono text-[10px] px-3 py-1 rounded-full bg-[#0D7EFF] text-white">${escape(t.popular)}</span> <p class="font-mono text-xs text-[#4DA3FF] mb-3">${escape(t.proTitle)}</p> <p class="text-3xl font-bold text-white mb-1">$${escape(19)}<span class="text-sm font-normal text-gray-400">${escape(t.month)}</span></p> <p class="font-mono text-[10px] text-gray-500 mb-5">${escape("9 900 ₸ · 240 000 so'm · 500 ⭐")}</p> <p class="text-sm text-gray-300 mb-6 flex-1">${escape(t.proFeatures)}</p> <a href="/register" class="block text-center text-sm font-semibold text-white px-4 py-2.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">${escape(t.choosePro)}</a></div>  <div class="rounded-xl border border-white/[0.08] bg-[#111114] p-6 flex flex-col hover:border-blue-500/40 transition-colors"><p class="font-mono text-xs text-gray-500 mb-3">${escape(t.bizTitle)}</p> <p class="text-3xl font-bold text-white mb-1">$${escape(49)}<span class="text-sm font-normal text-gray-400">${escape(t.month)}</span></p> <p class="font-mono text-[10px] text-gray-600 mb-5">${escape("24 900 ₸ · 620 000 so'm · 1500 ⭐")}</p> <p class="text-sm text-gray-400 mb-6 flex-1">${escape(t.bizFeatures)}</p> <a href="/register" class="block text-center text-sm font-semibold text-gray-100 px-4 py-2.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors">${escape(t.chooseBiz)}</a></div></div> <p class="font-mono text-xs text-gray-500 text-center mt-10">${escape(t.payLine)}</p></div></section>  <section class="w-full py-24 px-4 border-t border-white/[0.06]"><div class="max-w-3xl mx-auto"><h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight text-center mb-12">${escape(t.faqTitle)}</h2> <div class="space-y-3">${each(t.faq, (item, i) => {
    return `<div class="rounded-xl border border-white/[0.08] bg-[#111114] overflow-hidden"><button class="w-full flex items-center justify-between gap-4 text-left px-5 py-4 hover:bg-white/[0.02] transition-colors"><span class="text-sm md:text-base font-medium text-gray-100">${escape(item.q)}</span> <span class="${"font-mono text-[#4DA3FF] shrink-0 transition-transform " + escape(faqOpen === i ? "rotate-45" : "", true)}">+</span></button> ${faqOpen === i ? `<p class="px-5 pb-5 text-sm text-gray-400 leading-relaxed">${escape(item.a)}</p>` : ``} </div>`;
  })}</div></div></section>  <section class="w-full py-24 px-4 border-t border-white/[0.06]"><div class="max-w-4xl mx-auto rounded-2xl border border-[#0D7EFF]/30 bg-gradient-to-b from-[#0D7EFF]/15 to-[#111114] p-10 md:p-14 text-center"><h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight mb-4">${escape(t.finalTitle)}</h2> <p class="text-base text-gray-400 mb-8">${escape(t.finalSub)}</p> <div class="flex flex-col sm:flex-row items-center justify-center gap-4"><a href="/register" class="w-full sm:w-auto text-base font-semibold text-white px-7 py-3.5 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors">${escape(t.ctaPrimary)} →</a> <a href="https://t.me/VyudPublisherBot" target="_blank" rel="noopener noreferrer" class="w-full sm:w-auto inline-flex items-center justify-center gap-2 text-base font-semibold text-gray-200 px-7 py-3.5 rounded-lg border border-white/15 bg-white/[0.05] hover:bg-white/[0.09] transition-colors"><svg class="w-5 h-5 text-[#29A9EB]" viewBox="0 0 24 24" fill="currentColor"><path d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"></path></svg> ${escape(t.ctaTelegram)}</a></div></div></section>  <footer class="w-full border-t border-white/[0.06] px-4 py-10"><div class="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4"><div class="flex items-center gap-2.5" data-svelte-h="svelte-1346nrb"><img src="/logo-mark.svg" alt="VYUD" class="w-6 h-6"> <span class="font-display font-bold text-sm"><span class="text-white">VYUD</span><span class="text-[#0D7EFF]">Publisher</span></span> <span class="font-mono text-[10px] px-1.5 py-0.5 rounded border border-[#0D7EFF]/40 text-[#4DA3FF] bg-[#0D7EFF]/10">AI</span></div> <div class="flex items-center gap-5 text-sm text-gray-500"><a href="https://t.me/VyudPublisherBot" target="_blank" rel="noopener noreferrer" class="hover:text-gray-300 transition-colors" data-svelte-h="svelte-15fommq">@VyudPublisherBot</a> <a href="https://vyud.tech" target="_blank" rel="noopener noreferrer" class="hover:text-gray-300 transition-colors">${escape(t.footerEco)}</a> <a href="/login" class="hover:text-gray-300 transition-colors">${escape(t.login)}</a></div> <button class="font-mono text-xs px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/[0.03] hover:bg-white/[0.07] text-gray-300 hover:text-white transition-colors">${escape($lang === "ru" ? "EN" : "RU")}</button></div></footer> </div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-CKkm8QlC.js.map
