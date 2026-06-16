<script>
  // VYUD Publisher — marketing landing (v3.0).
  // Pricing is fetched live from /api/billing/products so it never drifts from billing.py.
  // Copy/visuals are working placeholders — hand off to a copywriter/designer to polish.
  import { onMount } from 'svelte';

  const BOT = 'VyudPublisherBot';                 // sales bot username
  const BOT_LINK = `https://t.me/${BOT}?start=landing`;
  const APP_LINK = 'https://publisher.vyud.tech';

  // Fallback mirrors services/billing.py PRODUCTS.
  let products = {
    sub_pro: { stars: 450, title: 'Pro' },
    sub_business: { stars: 1300, title: 'Business' },
    content_plan_30: { stars: 150 },
    credits_text_100: { stars: 100 },
    credits_image_50: { stars: 200 }
  };

  const STAR_USD = 0.02; // approx user-facing price per Star
  const usd = (stars) => `~$${Math.round(stars * STAR_USD)}`;

  onMount(async () => {
    try {
      const r = await fetch('/api/billing/products');
      if (r.ok) products = { ...products, ...(await r.json()) };
    } catch (e) { /* keep fallback */ }
  });

  const tiers = [
    { key: 'free', name: 'Free', price: '0', sub: 'навсегда',
      features: ['3 канала', '30 AI-генераций / мес', 'Автопостинг по расписанию', '15 запланированных постов'],
      cta: 'Начать бесплатно', highlight: false },
    { key: 'sub_pro', name: 'Pro', sub: 'в месяц',
      features: ['7 каналов', '500 генераций текста', '30 AI-картинок', 'Все 11 LLM', 'UTM + аналитика'],
      cta: 'Оформить Pro', highlight: true },
    { key: 'sub_business', name: 'Business', sub: 'в месяц',
      features: ['20 каналов', 'Безлимит текста', '150 AI-картинок', 'Командный доступ', 'Редактор промптов'],
      cta: 'Оформить Business', highlight: false }
  ];

  const steps = [
    { n: '1', t: 'Напиши тему', d: 'Бот сгенерирует 7 готовых постов бесплатно за минуту.' },
    { n: '2', t: 'Подключи каналы', d: 'Telegram и LinkedIn в пару кликов.' },
    { n: '3', t: 'Включи автопостинг', d: 'Планировщик публикует за тебя по расписанию.' }
  ];

  const faq = [
    { q: 'Как оплатить?', a: 'Прямо в Telegram через Stars — в 2 тапа, без карты и регистрации на сайте.' },
    { q: 'Можно отменить подписку?', a: 'Да, в любой момент. Доступ сохраняется до конца оплаченного периода.' },
    { q: 'Чем вы лучше Buffer и Postiz?', a: '11 AI-моделей на выбор, оплата внутри Telegram и цены ниже конкурентов.' },
    { q: 'Что если закончились генерации?', a: 'Докупи пакет генераций в один тап или подними тариф.' }
  ];
</script>

<svelte:head>
  <title>VYUD Publisher — AI-генерация и автопостинг в соцсети</title>
  <meta name="description" content="Генерируй контент 11 AI-моделями и постинг в Telegram и LinkedIn на автопилоте. Оплата в Telegram Stars. Дешевле Buffer, SMMPlanner и Postiz." />
</svelte:head>

<div class="min-h-screen bg-slate-950 text-slate-100">
  <!-- Nav -->
  <header class="max-w-6xl mx-auto px-6 py-5 flex items-center justify-between">
    <div class="font-bold text-xl">VYUD <span class="text-indigo-400">Publisher</span></div>
    <nav class="flex items-center gap-4 text-sm">
      <a href="#pricing" class="text-slate-300 hover:text-white">Тарифы</a>
      <a href={APP_LINK} class="text-slate-300 hover:text-white">Войти</a>
      <a href={BOT_LINK} class="bg-indigo-500 hover:bg-indigo-400 px-4 py-2 rounded-lg font-medium">Попробовать</a>
    </nav>
  </header>

  <!-- Hero -->
  <section class="max-w-4xl mx-auto px-6 pt-16 pb-20 text-center">
    <span class="inline-block bg-indigo-500/15 text-indigo-300 text-xs font-medium px-3 py-1 rounded-full mb-6">11 AI-моделей · Telegram + LinkedIn</span>
    <h1 class="text-4xl md:text-6xl font-extrabold tracking-tight leading-tight">
      Контент для соцсетей<br /><span class="text-indigo-400">на автопилоте</span>
    </h1>
    <p class="mt-6 text-lg text-slate-300 max-w-2xl mx-auto">
      Генерируй посты 11 нейросетями, планируй и публикуй в Telegram и LinkedIn автоматически. Оплата прямо в Telegram — без карты.
    </p>
    <div class="mt-9 flex flex-col sm:flex-row gap-3 justify-center">
      <a href={BOT_LINK} class="bg-indigo-500 hover:bg-indigo-400 px-7 py-3.5 rounded-xl font-semibold text-lg">✍️ 7 постов бесплатно</a>
      <a href={APP_LINK} class="border border-slate-700 hover:border-slate-500 px-7 py-3.5 rounded-xl font-semibold text-lg">Открыть приложение</a>
    </div>
    <p class="mt-4 text-sm text-slate-500">Дешевле Buffer, SMMPlanner и Postiz</p>
  </section>

  <!-- Value props -->
  <section class="max-w-6xl mx-auto px-6 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
    {#each [
      { i: '🧠', t: '11 нейросетей', d: 'GPT-4o, Claude, Gemini, Llama и др. на выбор' },
      { i: '🤖', t: 'Автопостинг', d: 'Публикация по расписанию без тебя' },
      { i: '📡', t: 'Мультиплатформа', d: 'Telegram и LinkedIn из одного окна' },
      { i: '⭐', t: 'Оплата в 2 тапа', d: 'Telegram Stars — без карты и банка' }
    ] as v}
      <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-6">
        <div class="text-3xl mb-3">{v.i}</div>
        <div class="font-semibold mb-1">{v.t}</div>
        <div class="text-sm text-slate-400">{v.d}</div>
      </div>
    {/each}
  </section>

  <!-- How it works -->
  <section class="max-w-6xl mx-auto px-6 py-20">
    <h2 class="text-3xl font-bold text-center mb-12">Как это работает</h2>
    <div class="grid md:grid-cols-3 gap-6">
      {#each steps as s}
        <div class="text-center">
          <div class="w-12 h-12 mx-auto rounded-full bg-indigo-500/20 text-indigo-300 font-bold flex items-center justify-center text-xl mb-4">{s.n}</div>
          <div class="font-semibold text-lg mb-2">{s.t}</div>
          <div class="text-slate-400 text-sm max-w-xs mx-auto">{s.d}</div>
        </div>
      {/each}
    </div>
  </section>

  <!-- Pricing -->
  <section id="pricing" class="max-w-6xl mx-auto px-6 py-12">
    <h2 class="text-3xl font-bold text-center mb-3">Простые тарифы</h2>
    <p class="text-center text-slate-400 mb-12">Оплата в Telegram Stars. Отмена в любой момент.</p>
    <div class="grid md:grid-cols-3 gap-6">
      {#each tiers as t}
        <div class="rounded-2xl p-7 border {t.highlight ? 'border-indigo-500 bg-indigo-500/10 relative' : 'border-slate-800 bg-slate-900/60'}">
          {#if t.highlight}
            <span class="absolute -top-3 left-1/2 -translate-x-1/2 bg-indigo-500 text-xs font-semibold px-3 py-1 rounded-full">Популярный</span>
          {/if}
          <div class="font-semibold text-lg">{t.name}</div>
          <div class="mt-3 flex items-baseline gap-2">
            {#if t.key === 'free'}
              <span class="text-4xl font-extrabold">0 ⭐</span>
            {:else}
              <span class="text-4xl font-extrabold">{products[t.key].stars} ⭐</span>
              <span class="text-slate-400 text-sm">{usd(products[t.key].stars)}</span>
            {/if}
          </div>
          <div class="text-slate-500 text-sm">{t.sub}</div>
          <ul class="mt-6 space-y-2.5 text-sm">
            {#each t.features as f}
              <li class="flex gap-2"><span class="text-indigo-400">✓</span><span class="text-slate-300">{f}</span></li>
            {/each}
          </ul>
          <a href={BOT_LINK} class="mt-7 block text-center px-5 py-3 rounded-xl font-semibold {t.highlight ? 'bg-indigo-500 hover:bg-indigo-400' : 'border border-slate-700 hover:border-slate-500'}">{t.cta}</a>
        </div>
      {/each}
    </div>

    <!-- Credit packs -->
    <div class="mt-8 bg-slate-900/60 border border-slate-800 rounded-2xl p-6 text-center">
      <div class="font-semibold mb-3">Нужно больше? Докупай в один тап</div>
      <div class="flex flex-wrap justify-center gap-3 text-sm">
        <span class="px-4 py-2 rounded-lg bg-slate-800">📅 Контент-план 30 постов — {products.content_plan_30.stars} ⭐</span>
        <span class="px-4 py-2 rounded-lg bg-slate-800">➕ 100 генераций — {products.credits_text_100.stars} ⭐</span>
        <span class="px-4 py-2 rounded-lg bg-slate-800">🖼 50 AI-картинок — {products.credits_image_50.stars} ⭐</span>
      </div>
    </div>
  </section>

  <!-- FAQ -->
  <section class="max-w-3xl mx-auto px-6 py-20">
    <h2 class="text-3xl font-bold text-center mb-10">Частые вопросы</h2>
    <div class="space-y-4">
      {#each faq as f}
        <details class="bg-slate-900/60 border border-slate-800 rounded-xl p-5">
          <summary class="font-medium cursor-pointer">{f.q}</summary>
          <p class="mt-3 text-slate-400 text-sm">{f.a}</p>
        </details>
      {/each}
    </div>
  </section>

  <!-- CTA -->
  <section class="max-w-4xl mx-auto px-6 pb-24 text-center">
    <div class="bg-gradient-to-br from-indigo-600 to-violet-600 rounded-3xl p-12">
      <h2 class="text-3xl font-bold">Попробуй прямо сейчас</h2>
      <p class="mt-3 text-indigo-100">7 готовых постов бесплатно. Без карты и регистрации.</p>
      <a href={BOT_LINK} class="mt-7 inline-block bg-white text-indigo-700 px-8 py-3.5 rounded-xl font-semibold text-lg hover:bg-indigo-50">Открыть в Telegram</a>
    </div>
  </section>

  <!-- Footer -->
  <footer class="border-t border-slate-900 py-10 text-center text-sm text-slate-500">
    <div class="mb-3">Часть экосистемы <a href="https://vyud.tech" class="text-slate-300 hover:text-white">VYUD AI</a></div>
    <div class="flex justify-center gap-5">
      <a href="https://vyud.tech" class="hover:text-white">VYUD AI</a>
      <a href={APP_LINK} class="hover:text-white">Приложение</a>
      <a href={BOT_LINK} class="hover:text-white">Бот</a>
    </div>
  </footer>
</div>
