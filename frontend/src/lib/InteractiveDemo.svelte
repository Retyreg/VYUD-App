<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { lang } from '$lib/i18n';
	import { NICHES, MODELS, CHANNELS, POSTS } from './demo-data';

	let niche: string = 'coach';
	let model: string = 'claude';
	let channel: string = 'telegram';
	let flash = false;

	$: t = $lang === 'ru'
		? {
			demoTitle: 'Как это работает',
			demoSub: 'Выберите нишу, модель и площадку — пайплайн пересоберёт пост и очередь публикации',
			niche: 'Ниша', model: 'Модель', channel: 'Площадка',
			node1: 'Бриф + Tone of Voice', node2: 'AI-роутер', node3: 'Черновик', node4: 'Автопостинг',
			human: 'Human-in-the-loop', active: 'активен', done: 'готово',
			preview: 'Превью поста', queue: 'Очередь календаря', chars: 'символов',
			status: 'Draft → Scheduled · 10:00',
			cta: 'Сгенерировать свой план →',
			week: 'Неделя'
		}
		: {
			demoTitle: 'How it works',
			demoSub: 'Pick a niche, a model and a channel — the pipeline re-builds the post and the publishing queue',
			niche: 'Niche', model: 'Model', channel: 'Channel',
			node1: 'Brief + Tone of Voice', node2: 'AI Router', node3: 'Draft', node4: 'Auto-publish',
			human: 'Human-in-the-loop', active: 'active', done: 'done',
			preview: 'Post preview', queue: 'Calendar queue', chars: 'chars',
			status: 'Draft → Scheduled · 10:00',
			cta: 'Generate your own plan →',
			week: 'Week'
		};

	$: post = POSTS[$lang === 'ru' ? 'ru' : 'en'][niche as 'coach'][model as 'claude'];
	$: slotsView = post.slots.map((s) => ({
		...s,
		color: (CHANNELS.find((c) => c.id === s.channel) || CHANNELS[0]).color
	}));
	$: selectedModel = MODELS.find((m) => m.id === model)!;
	$: selectedChannel = CHANNELS.find((c) => c.id === channel)!;
	$: channelColor = selectedChannel.color;

	function reflash() {
		flash = false;
		tick().then(() => (flash = true));
		setTimeout(() => (flash = false), 450);
	}

	function pickNiche(id: string) { niche = id; reflash(); }
	function pickModel(id: string) { model = id; reflash(); }
	function pickChannel(id: string) { channel = id; reflash(); }

	onMount(() => {
		flash = true;
		setTimeout(() => (flash = false), 500);
	});
</script>
<section id="demo" class="w-full py-24 px-4">
	<div class="max-w-6xl mx-auto">
		<div class="text-center mb-10">
			<p class="font-mono text-xs text-[#0D7EFF] mb-3 tracking-widest uppercase">{t.demoTitle}</p>
			<h2 class="text-2xl md:text-4xl font-bold text-white tracking-tight">{t.demoSub}</h2>
		</div>

		<!-- Control panel -->
		<div class="rounded-xl border border-white/[0.08] bg-[#111114] p-4 md:p-6 mb-6">
			<div class="grid grid-cols-1 md:grid-cols-3 gap-4">
				<div>
					<p class="font-mono text-xs text-gray-500 mb-2 uppercase tracking-wider">{t.niche}</p>
					<div class="flex flex-wrap gap-2">
						{#each NICHES as n}
							<button
								on:click={() => pickNiche(n.id)}
								class="font-mono text-xs px-3 py-1.5 rounded-md border transition-colors
									{niche === n.id ? 'border-[#0D7EFF] bg-[#0D7EFF]/10 text-[#4DA3FF]' : 'border-white/10 text-gray-400 hover:border-white/25'}"
							>{$lang === 'ru' ? n.ru : n.en}</button>
						{/each}
					</div>
				</div>
				<div>
					<p class="font-mono text-xs text-gray-500 mb-2 uppercase tracking-wider">{t.model}</p>
					<div class="flex flex-wrap gap-2">
						{#each MODELS as m}
							<button
								on:click={() => pickModel(m.id)}
								class="font-mono text-xs px-3 py-1.5 rounded-md border transition-colors
									{model === m.id ? 'border-[#0D7EFF] bg-[#0D7EFF]/10 text-[#4DA3FF]' : 'border-white/10 text-gray-400 hover:border-white/25'}"
							>{m.label}</button>
						{/each}
					</div>
				</div>
				<div>
					<p class="font-mono text-xs text-gray-500 mb-2 uppercase tracking-wider">{t.channel}</p>
					<div class="flex flex-wrap gap-2">
						{#each CHANNELS as c}
							<button
								on:click={() => pickChannel(c.id)}
								class="font-mono text-xs px-3 py-1.5 rounded-md border transition-colors inline-flex items-center gap-1.5
									{channel === c.id ? 'border-[#0D7EFF] bg-[#0D7EFF]/10 text-[#4DA3FF]' : 'border-white/10 text-gray-400 hover:border-white/25'}"
							><span class="w-1.5 h-1.5 rounded-full {c.color}"></span>{c.label}</button>
						{/each}
					</div>
				</div>
			</div>
		</div>
		<!-- Pipeline graph (n8n style) -->
		<div class="rounded-xl border border-white/[0.08] bg-[#13161F] p-5 md:p-8 mb-6 overflow-x-auto">
			<div class="flex items-stretch gap-0 min-w-[720px]">
				{#each [t.node1, t.node2, t.node3, t.node4] as label, i}
					<div class="flex items-center flex-1">
						<div
							class="relative rounded-lg border px-3 py-4 md:px-4 text-center transition-all duration-300 flex-1
								{flash ? 'border-[#0D7EFF] shadow-[0_0_18px_rgba(13,126,255,0.35)]' : 'border-white/10'}
								{i === 1 ? 'bg-[#0D7EFF]/10' : 'bg-[#111114]'}"
						>
							<p class="font-mono text-[10px] text-gray-500 mb-1">0{i + 1}</p>
							<p class="text-xs md:text-sm text-gray-200 font-medium whitespace-nowrap">{label}</p>
							<span
								class="absolute -top-2 -right-2 font-mono text-[9px] px-1.5 py-0.5 rounded-full
									{flash ? 'bg-[#0D7EFF] text-white' : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'}"
							>{flash ? t.active : t.done}</span>
							{#if i === 2}
								<p class="font-mono text-[9px] text-violet-300/80 mt-1">{t.human}</p>
							{/if}
						</div>
						{#if i < 3}
							<div class="w-8 md:w-14 shrink-0 h-px bg-gradient-to-r from-[#0D7EFF]/70 via-[#0D7EFF]/40 to-white/10 relative">
								<span class="absolute -right-0.5 -top-[3px] text-[#0D7EFF]/70 text-[10px]">▶</span>
							</div>
						{/if}
					</div>
				{/each}
			</div>
			<p class="font-mono text-[10px] text-gray-600 mt-4 text-right">router: {selectedModel.label} · {selectedModel.tone} → {selectedChannel.label}</p>
		</div>
		<!-- Preview + calendar queue -->
		<div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
			<div class="rounded-xl border border-white/[0.08] bg-[#111114] p-5 hover:border-blue-500/40 transition-colors">
				<div class="flex items-center justify-between mb-4">
					<p class="text-sm text-gray-300 font-medium">{t.preview}</p>
					<span class="font-mono text-[10px] px-2 py-0.5 rounded-full bg-[#0D7EFF]/15 text-[#4DA3FF] border border-[#0D7EFF]/30">{t.status}</span>
				</div>
				<div class="rounded-lg bg-[#09090B] border border-white/[0.06] p-4">
					<p class="text-sm font-semibold text-white mb-2">{post.title}</p>
					<p class="text-xs text-gray-400 whitespace-pre-line leading-relaxed">{post.body}</p>
					<p class="font-mono text-[10px] text-gray-600 mt-3">{post.body.length} {t.chars} · {selectedModel.label} · {selectedChannel.label}</p>
				</div>
				<a
					href="/register"
					class="mt-4 inline-block text-sm font-semibold text-white px-4 py-2 rounded-lg bg-[#0D7EFF] hover:bg-[#2E8FFF] transition-colors"
				>{t.cta}</a>
			</div>

			<div class="rounded-xl border border-white/[0.08] bg-[#111114] p-5 hover:border-blue-500/40 transition-colors">
				<div class="flex items-center justify-between mb-4">
					<p class="text-sm text-gray-300 font-medium">{t.queue}</p>
					<span class="font-mono text-[10px] text-gray-500">{t.week} · {post.slots.length}+ {t.done}</span>
				</div>
				<div class="grid grid-cols-1 gap-2">
					{#each slotsView as s}
					<div class="flex items-center justify-between rounded-lg bg-[#09090B] border border-white/[0.06] px-3 py-2.5">
						<div class="flex items-center gap-2.5">
							<span class="w-2 h-2 rounded-full {s.color}"></span>
								<span class="font-mono text-xs text-gray-300">{s.label}</span>
							</div>
							<div class="flex items-center gap-2">
								<span class="font-mono text-[10px] text-gray-600">{s.likes}</span>
								<span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">✓</span>
						</div>
					</div>
				{/each}
					<div class="flex items-center justify-between rounded-lg border border-dashed border-white/10 px-3 py-2.5">
						<div class="flex items-center gap-2.5">
							<span class="w-2 h-2 rounded-full {channelColor}"></span>
							<span class="font-mono text-xs text-gray-500">+2 {t.queue}</span>
						</div>
						<span class="font-mono text-[10px] text-gray-600">auto</span>
					</div>
				</div>
			</div>
		</div>
	</div>
</section>
