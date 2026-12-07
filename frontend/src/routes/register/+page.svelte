<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { trackEvent } from '$lib/analytics';

	let email = '';
	let password = '';
	let password2 = '';
	let error = '';
	let loading = false;

	onMount(() => {
		if (typeof localStorage !== 'undefined' && localStorage.getItem('access_token')) {
			goto('/calendar');
		}
	});

	async function submit() {
		error = '';
		if (password.length < 6) {
			error = 'Пароль должен быть минимум 6 символов';
			return;
		}
		if (password !== password2) {
			error = 'Пароли не совпадают';
			return;
		}
		loading = true;
		try {
			const res = await fetch('/api/auth/register', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ email, password })
			});
			const data = await res.json();
			if (!res.ok) {
				error = translateError(data.detail || 'Не удалось зарегистрироваться');
				return;
			}
			if (data.access_token) {
				localStorage.setItem('access_token', data.access_token);
				trackEvent('sign_up', { method: 'email' });
				goto('/calendar');
			} else {
				// Email confirmation enabled: no session returned.
				trackEvent('sign_up', { method: 'email', confirmed: false });
				error = 'Аккаунт создан. Проверьте почту для подтверждения, затем войдите.';
			}
		} catch (e) {
			error = 'Ошибка сети. Попробуйте снова.';
		} finally {
			loading = false;
		}
	}

	function translateError(detail: string): string {
		const d = (detail || '').toLowerCase();
		if (d.includes('already registered') || d.includes('already been registered'))
			return 'Пользователь с таким email уже зарегистрирован';
		if (d.includes('password') && d.includes('at least'))
			return 'Пароль слишком короткий — минимум 6 символов';
		if (d.includes('unable to validate email') || d.includes('invalid'))
			return 'Некорректный email';
		if (d.includes('rate limit'))
			return 'Слишком много попыток. Подождите минуту и попробуйте снова.';
		return detail;
	}
</script>

<svelte:head>
	<title>Регистрация — VYUD Publisher</title>
</svelte:head>

<div class="min-h-screen bg-gray-950 flex items-center justify-center p-4">
	<div class="w-full max-w-sm">
		<h1 class="text-center text-violet-400 text-2xl font-bold mb-1">VYUD Publisher</h1>
		<p class="text-center text-gray-400 text-sm mb-2">Создайте аккаунт</p>
		<p class="text-center text-gray-500 text-xs mb-8">
			Стартовый пакет: 10 бесплатных AI-постов сразу после регистрации
		</p>

		<div class="bg-gray-900 border border-gray-800 rounded-2xl p-8 shadow-xl">
			<form on:submit|preventDefault={submit} class="flex flex-col gap-4">
				<div class="flex flex-col gap-1">
					<label for="email" class="text-sm text-gray-400">Email</label>
					<input
						id="email"
						type="email"
						bind:value={email}
						required
						autocomplete="email"
						class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500"
						placeholder="you@example.com"
					/>
				</div>

				<div class="flex flex-col gap-1">
					<label for="password" class="text-sm text-gray-400">Пароль</label>
					<input
						id="password"
						type="password"
						bind:value={password}
						required
						minlength={6}
						autocomplete="new-password"
						class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500"
						placeholder="••••••••"
					/>
				</div>

				<div class="flex flex-col gap-1">
					<label for="password2" class="text-sm text-gray-400">Повторите пароль</label>
					<input
						id="password2"
						type="password"
						bind:value={password2}
						required
						autocomplete="new-password"
						class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500"
						placeholder="••••••••"
					/>
				</div>

				{#if error}
					<div class="bg-red-900/50 border border-red-700 rounded-xl px-4 py-3 text-sm text-red-300">
						{error}
					</div>
				{/if}

				<button
					type="submit"
					disabled={loading}
					class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors"
				>
					{loading ? 'Подождите...' : 'Зарегистрироваться'}
				</button>
			</form>
		</div>

		<p class="text-center text-sm text-gray-400 mt-6">
			Уже есть аккаунт?
			<a href="/login" class="text-violet-400 hover:text-violet-300 font-medium">Войти</a>
		</p>
	</div>
</div>
