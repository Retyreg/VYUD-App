<script>
  // VYUD Publisher — marketing landing (v3.0).
  // Credit packs are fetched live from /api/credits/packages (Telegram Stars, XTR).
  // Public endpoint — no auth, plain fetch (the auth helper redirects to /login on 401).
  // Copy/visuals are working placeholders — hand off to a copywriter/designer to polish.
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n';

  const BOT = 'VyudPublisherBot';                 // sales bot username
  const BOT_LINK = `https://t.me/${BOT}?start=landing`;
  const APP_LINK = 'https://publisher.vyud.tech';

  // One-time credit packs paid in Telegram Stars (⭐, XTR).
  // Fallback mirrors backend credits_config.py — kept in sync with /api/credits/packages.
  let packages = [
    { id: 'start', title: 'Start', credits: 100, stars: 150, description: '100 credits — to try things out' },
    { id: 'pro', title: 'Pro', credits: 500, stars: 600, description: '500 credits — best for regular posting' },
    { id: 'agency', title: 'Agency', credits: 2000, stars: 2000, description: '2000 credits — for heavy / multi-client use' }
  ];

  const STAR_USD = 0.02; // approx user-facing price per Star
  const usd = (stars) => `~$${Math.round(stars * STAR_USD)}`;

  // Known pack ids have localized display names; unknown ids fall back to the API title.
  const KNOWN_PACKS = ['start', 'pro', 'agency'];
  $: packName = (p) => (KNOWN_PACKS.includes(p.id) ? $t('lp.pack.' + p.id) : p.title);

  onMount(async () => {
    try {
      const r = await fetch('/api/credits/packages');
      if (r.ok) {
        const data = await r.json();
        if (Array.isArray(data) && data.length) packages = data;
      }
    } catch (e) { /* keep fallback */ }
  });

  // Reactive so the language toggle re-renders these (top-level const would freeze them).
  $: steps = [
    { n: '1', t: $t('lp.how.1.t'), d: $t('lp.how.1.d') },
    { n: '2', t: $t('lp.how.2.t'), d: $t('lp.how.2.d') },
    { n: '3', t: $t('lp.how.3.t'), d: $t('lp.how.3.d') }
  ];

  $: faq = [
    { q: $t('lp.faq.1.q'), a: $t('lp.faq.1.a') },
    { q: $t('lp.faq.2.q'), a: $t('lp.faq.2.a') },
    { q: $t('lp.faq.3.q'), a: $t('lp.faq.3.a') },
    { q: $t('lp.faq.4.q'), a: $t('lp.faq.4.a') }
  ];

  $: valueProps = [
    { i: '🧠', t: $t('lp.value.1.t'), d: $t('lp.value.1.d') },
    { i: '🤖', t: $t('lp.value.2.t'), d: $t('lp.value.2.d') },
    { i: '📡', t: $t('lp.value.3.t'), d: $t('lp.value.3.d') },
    { i: '⭐', t: $t('lp.value.4.t'), d: $t('lp.value.4.d') }
  ];
</script>

<svelte:head>
  <title>{$t('lp.head.title')}</title>
  <meta name="description" content={$t('lp.head.description')} />
</svelte:head>

<div class="min-h-screen bg-slate-950 text-slate-100">
  <!-- Nav -->
  <header class="max-w-6xl mx-auto px-6 py-5 flex items-center justify-between">
    <div class="font-bold text-xl">VYUD <span class="text-indigo-400">Publisher</span></div>
    <nav class="flex items-center gap-4 text-sm">
      <a href="#pricing" class="text-slate-300 hover:text-white">{$t('lp.nav.pricing')}</a>
      <a href={APP_LINK} class="text-slate-300 hover:text-white">{$t('lp.nav.login')}</a>
      <a href={BOT_LINK} class="bg-indigo-500 hover:bg-indigo-400 px-4 py-2 rounded-lg font-medium">{$t('lp.nav.try')}</a>
    </nav>
  </header>

  <!-- Hero -->
  <section class="max-w-4xl mx-auto px-6 pt-16 pb-20 text-center">
    <span class="inline-block bg-indigo-500/15 text-indigo-300 text-xs font-medium px-3 py-1 rounded-full mb-6">{$t('lp.hero.badge')}</span>
    <h1 class="text-4xl md:text-6xl font-extrabold tracking-tight leading-tight">
      {$t('lp.hero.title1')}<br /><span class="text-indigo-400">{$t('lp.hero.title2')}</span>
    </h1>
    <p class="mt-6 text-lg text-slate-300 max-w-2xl mx-auto">
      {$t('lp.hero.subtitle')}
    </p>
    <div class="mt-9 flex flex-col sm:flex-row gap-3 justify-center">
      <a href={BOT_LINK} class="bg-indigo-500 hover:bg-indigo-400 px-7 py-3.5 rounded-xl font-semibold text-lg">{$t('lp.hero.ctaPrimary')}</a>
      <a href={APP_LINK} class="border border-slate-700 hover:border-slate-500 px-7 py-3.5 rounded-xl font-semibold text-lg">{$t('lp.hero.ctaSecondary')}</a>
    </div>
    <p class="mt-4 text-sm text-slate-500">{$t('lp.hero.cheaper')}</p>
  </section>

  <!-- Value props -->
  <section class="max-w-6xl mx-auto px-6 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
    {#each valueProps as v}
      <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-6">
        <div class="text-3xl mb-3">{v.i}</div>
        <div class="font-semibold mb-1">{v.t}</div>
        <div class="text-sm text-slate-400">{v.d}</div>
      </div>
    {/each}
  </section>

  <!-- How it works -->
  <section class="max-w-6xl mx-auto px-6 py-20">
    <h2 class="text-3xl font-bold text-center mb-12">{$t('lp.how.title')}</h2>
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
    <h2 class="text-3xl font-bold text-center mb-3">{$t('lp.pricing.title')}</h2>
    <p class="text-center text-slate-400 mb-12">{$t('lp.pricing.subtitle')}</p>
    <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-6 max-w-4xl mx-auto">
      {#each packages as p}
        <div class="rounded-2xl p-7 border {p.id === 'pro' ? 'border-indigo-500 bg-indigo-500/10 relative' : 'border-slate-800 bg-slate-900/60'}">
          {#if p.id === 'pro'}
            <span class="absolute -top-3 left-1/2 -translate-x-1/2 bg-indigo-500 text-xs font-semibold px-3 py-1 rounded-full">{$t('lp.pricing.popular')}</span>
          {/if}
          <div class="font-semibold text-lg">{packName(p)}</div>
          <div class="mt-3 flex items-baseline gap-2">
            <span class="text-4xl font-extrabold">{p.stars} ⭐</span>
            <span class="text-slate-400 text-sm">{usd(p.stars)}</span>
          </div>
          <div class="text-slate-500 text-sm">{$t('lp.pricing.oneTime')}</div>
          <div class="mt-6 text-2xl font-bold text-indigo-300">{p.credits} {$t('lp.pricing.credits')}</div>
          <p class="mt-2 text-sm text-slate-400">{$t('lp.pricing.creditsHint')}</p>
          <a href={BOT_LINK} class="mt-7 block text-center px-5 py-3 rounded-xl font-semibold {p.id === 'pro' ? 'bg-indigo-500 hover:bg-indigo-400' : 'border border-slate-700 hover:border-slate-500'}">{$t('lp.pricing.buyFor')} {p.stars} ⭐</a>
        </div>
      {/each}
    </div>

    <p class="mt-8 text-center text-sm text-slate-500">{$t('lp.pricing.footer')}</p>
  </section>

  <!-- FAQ -->
  <section class="max-w-3xl mx-auto px-6 py-20">
    <h2 class="text-3xl font-bold text-center mb-10">{$t('lp.faq.title')}</h2>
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
      <h2 class="text-3xl font-bold">{$t('lp.cta.title')}</h2>
      <p class="mt-3 text-indigo-100">{$t('lp.cta.subtitle')}</p>
      <a href={BOT_LINK} class="mt-7 inline-block bg-white text-indigo-700 px-8 py-3.5 rounded-xl font-semibold text-lg hover:bg-indigo-50">{$t('lp.cta.button')}</a>
    </div>
  </section>

  <!-- Footer -->
  <footer class="border-t border-slate-900 py-10 text-center text-sm text-slate-500">
    <div class="mb-3">{$t('lp.footer.part')} <a href="https://vyud.tech" class="text-slate-300 hover:text-white">VYUD AI</a></div>
    <div class="flex justify-center gap-5">
      <a href="https://vyud.tech" class="hover:text-white">VYUD AI</a>
      <a href={APP_LINK} class="hover:text-white">{$t('lp.footer.app')}</a>
      <a href={BOT_LINK} class="hover:text-white">{$t('lp.footer.bot')}</a>
    </div>
  </footer>
</div>
