<script lang="ts">
    export let data: {
        quota: any;
        subscription: any;
        link_code: string;
        deep_link: string;
        products: any[];
    };

    function formatTier(tier: string) {
        const names: Record<string, string> = { free: 'Free', pro: 'Pro', business: 'Business' };
        return names[tier] || tier;
    }

    function getQuotaDisplay(quota: any) {
        if (!quota) return { used: 0, limit: 0, remaining: 0 };
        const used = quota.used_subscription + quota.used_credits + quota.used_lead_magnet;
        const remaining = quota.limit === -1 ? '∞' : Math.max(0, quota.limit - used);
        return { used, limit: quota.limit, remaining, extra: quota.extra_credits, lead: quota.lead_magnet_remaining };
    }

    async function copyLink() {
        try {
            await navigator.clipboard.writeText(deepLink);
            alert('Ссылка скопирована в буфер обмена!');
        } catch (e) {
            alert('Не удалось скопировать: ' + e);
        }
    }

    async function openInvoice(productId: string) {
        if (!data.quota) {
            window.open('https://t.me/VyudPublisherBot?start=buy_' + productId, '_blank');
            return;
        }

        try {
            const token = localStorage.getItem('auth_token');
            const res = await fetch('/api/billing/invoice', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
                body: JSON.stringify({ product_id: productId })
            });
            const responseData = await res.json();
            if (responseData.invoice_link) {
                window.open(responseData.invoice_link, '_blank');
            }
        } catch (e) {
            console.error(e);
            window.open('https://t.me/VyudPublisherBot?start=buy_' + productId, '_blank');
        }
    }
</script>

<div class="min-h-screen bg-gray-50 dark:bg-gray-900 py-12 px-4 sm:px-6 lg:px-8">
    <div class="max-w-6xl mx-auto">
        <div class="mb-10 text-center">
            <h1 class="text-3xl font-bold text-gray-900 dark:text-white mb-2">💎 Тарифы и Кредиты</h1>
            <p class="text-gray-600 dark:text-gray-400">Оплата через Telegram Stars — быстро, безопасно, без комиссий</p>
        </div>

        <div class="billing-content">
            {#if data.quota}
            <div class="mb-10 grid grid-cols-1 md:grid-cols-4 gap-4">
                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700">
                    <div class="text-sm text-gray-500 dark:text-gray-400 mb-1">Текущий тариф</div>
                    <div class="text-2xl font-bold text-gray-900 dark:text-white">{formatTier(data.quota.tier)}</div>
                    {#if data.subscription && data.subscription.active}
                    <div class="text-sm text-green-600 dark:text-green-400 mt-1">Активен до {data.subscription.period_end?.split('T')[0]}</div>
                    {/if}
                </div>

                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700">
                    <div class="text-sm text-gray-500 dark:text-gray-400 mb-1">Тексты в месяце</div>
                    <div class="flex items-baseline gap-2">
                        <span class="text-2xl font-bold text-gray-900 dark:text-white">{getQuotaDisplay(data.quota.texts).remaining}</span>
                        <span class="text-sm text-gray-500 dark:text-gray-400">/ {data.quota.texts.limit === -1 ? '∞' : data.quota.texts.limit}</span>
                    </div>
                    {#if data.quota.texts.extra > 0}
                    <div class="text-xs text-green-600 dark:text-green-400 mt-1">+{data.quota.texts.extra} кредитов</div>
                    {/if}
                    {#if data.quota.texts.lead > 0}
                    <div class="text-xs text-blue-600 dark:text-blue-400 mt-1">Лид-магнит: {data.quota.texts.lead}</div>
                    {/if}
                </div>

                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700">
                    <div class="text-sm text-gray-500 dark:text-gray-400 mb-1">Картинки в месяце</div>
                    <div class="flex items-baseline gap-2">
                        <span class="text-2xl font-bold text-gray-900 dark:text-white">{getQuotaDisplay(data.quota.images).remaining}</span>
                        <span class="text-sm text-gray-500 dark:text-gray-400">/ {data.quota.images.limit === -1 ? '∞' : data.quota.images.limit}</span>
                    </div>
                    {#if data.quota.images.extra > 0}
                    <div class="text-xs text-green-600 dark:text-green-400 mt-1">+{data.quota.images.extra} кредитов</div>
                    {/if}
                </div>

                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700">
                    <div class="text-sm text-gray-500 dark:text-gray-400 mb-1">Каналы</div>
                    <div class="flex items-baseline gap-2">
                        <span class="text-2xl font-bold text-gray-900 dark:text-white">{data.quota.channels.used || 0}</span>
                        <span class="text-sm text-gray-500 dark:text-gray-400">/ {data.quota.channels.limit === -1 ? '∞' : data.quota.channels.limit}</span>
                    </div>
                </div>
            </div>

            {#if !data.subscription?.active && !data.quota.channels.limit}
            <div class="mb-10 p-6 bg-blue-50 dark:bg-blue-900/20 rounded-xl border border-blue-200 dark:border-blue-800">
                <h3 class="font-semibold text-blue-900 dark:text-blue-100 mb-2">🔗 Привяжите Telegram для покупок через Stars</h3>
                <p class="text-blue-700 dark:text-blue-300 mb-4">Для покупки тарифов и кредитов через Telegram Stars нужно привязать ваш аккаунт к боту <a href="https://t.me/VyudPublisherBot" target="_blank" class="underline">@VyudPublisherBot</a>.</p>
                <div class="flex flex-col sm:flex-row gap-3">
                    <button on:click={copyLink} class="flex-1 bg-blue-600 text-white py-3 px-6 rounded-lg hover:bg-blue-700 transition-colors font-medium">
                        📋 Скопировать ссылку-приглашение
                    </button>
                    <a href={deepLink} target="_blank" class="flex-1 bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200 py-3 px-6 rounded-lg text-center hover:bg-blue-200 dark:hover:bg-blue-800 transition-colors font-medium">
                        Открыть бота
                    </a>
                </div>
            </div>
            {/if}
            {/if}

            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
                {#each data.products as product (product.id)}
                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700 hover:border-blue-400 transition-colors">
                    <h3 class="text-lg font-bold mb-2 text-gray-900 dark:text-white">{product.title}</h3>
                    <div class="text-3xl font-bold text-blue-600 dark:text-blue-400 mb-1">{product.stars} ⭐</div>
                    <p class="text-sm text-gray-600 dark:text-gray-400 mb-4">{product.description}</p>
                    <button on:click={() => openInvoice(product.id)} class="w-full py-3 rounded-lg font-medium transition-colors
                        {product.is_subscription ? 'bg-blue-600 text-white hover:bg-blue-700' : 'bg-green-600 text-white hover:bg-green-700'}">
                        {product.is_subscription ? 'Подписаться за ' + product.stars + ' ⭐/мес' : 'Купить за ' + product.stars + ' ⭐'}
                    </button>
                </div>
                {/each}
            </div>

            <div class="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6">
                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700 text-center">
                    <div class="text-4xl mb-3">⚡</div>
                    <h3 class="text-lg font-semibold mb-2">Мгновенная активация</h3>
                    <p class="text-gray-600 dark:text-gray-400">Оплата Telegram Stars обрабатывается за секунды — тариф активируется сразу после оплаты.</p>
                </div>
                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700 text-center">
                    <div class="text-4xl mb-3">🔒</div>
                    <h3 class="text-lg font-semibold mb-2">Безопасность</h3>
                    <p class="text-gray-600 dark:text-gray-400">Оплата проходит через Telegram — никаких карт, CVV или реквизитов. Только Stars.</p>
                </div>
                <div class="bg-white dark:bg-gray-800 rounded-xl p-6 shadow-sm border border-gray-200 dark:border-gray-700 text-center">
                    <div class="text-4xl mb-3">🔄</div>
                    <h3 class="text-lg font-semibold mb-2">Автопродление</h3>
                    <p class="text-gray-600 dark:text-gray-400">Подписки продлеваются автоматически. Отменить можно в любой момент в боте или веб-кабинете.</p>
                </div>
            </div>
        </div>
    </div>
</div>

<style>
    .container { max-width: 1200px; }
    .billing-content { display: contents; }
</style>