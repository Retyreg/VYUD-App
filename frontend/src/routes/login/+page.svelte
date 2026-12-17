<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { lang } from '$lib/i18n';

	let L: any;
	$: L = $lang === 'ru'
		? {
			title: 'Вход',
			createTitle: 'Создайте аккаунт', loginTitle: 'Войдите в систему',
			password: 'Пароль', wait: 'Подождите...', register: 'Зарегистрироваться', login: 'Войти',
			haveAccount: 'Уже есть аккаунт?', noAccount: 'Нет аккаунта?', registerLink: 'Зарегистрируйтесь',
			errLogin: 'Ошибка входа', errNoToken: 'Не получен токен авторизации', errNetwork: 'Ошибка сети. Попробуйте снова.'
		}
		: {
			title: 'Log in',
			createTitle: 'Create an account', loginTitle: 'Log in to your account',
			password: 'Password', wait: 'Please wait...', register: 'Sign up', login: 'Log in',
			haveAccount: 'Already have an account?', noAccount: 'No account yet?', registerLink: 'Sign up',
			errLogin: 'Login failed', errNoToken: 'No auth token received', errNetwork: 'Network error. Please try again.'
		};

	let email = '';
	let password = '';
	let error = '';
	let loading = false;
	let isRegister = false;

	onMount(() => {
		if (typeof localStorage !== 'undefined' && localStorage.getItem('access_token')) {
			goto('/calendar');
		}
	});

	async function submit() {
		error = '';
		loading = true;
		const endpoint = isRegister ? '/api/auth/register' : '/api/auth/login';
		try {
			const res = await fetch(endpoint, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ email, password })
			});
			const data = await res.json();
			if (!res.ok) {
				error = data.detail || L.errLogin;
				return;
			}
			if (data.access_token) {
				localStorage.setItem('access_token', data.access_token);
				goto('/calendar');
			} else {
				error = L.errNoToken;
			}
		} catch (e) {
			error = L.errNetwork;
		} finally {
			loading = false;
		}
	}
</script>

<svelte:head>
	<title>{L.title} — VYUD Publisher</title>
</svelte:head>

<div class="min-h-screen bg-gray-950 flex items-center justify-center p-4">
	<div class="w-full max-w-sm">
		<h1 class="text-center text-violet-400 text-2xl font-bold mb-1">VYUD Publisher</h1>
		<p class="text-center text-gray-400 text-sm mb-8">
			{isRegister ? L.createTitle : L.loginTitle}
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
					<label for="password" class="text-sm text-gray-400">{L.password}</label>
					<input
						id="password"
						type="password"
						bind:value={password}
						required
						autocomplete={isRegister ? 'new-password' : 'current-password'}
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
					{loading ? L.wait : isRegister ? L.register : L.login}
				</button>
			</form>
		</div>

		<p class="text-center text-sm text-gray-400 mt-6">
			{#if isRegister}
				{L.haveAccount}
				<button
					on:click={() => { isRegister = false; error = ''; }}
					class="text-violet-400 hover:text-violet-300 font-medium"
				>{L.login}</button>
			{:else}
				{L.noAccount}
				<button
					on:click={() => { isRegister = true; error = ''; }}
					class="text-violet-400 hover:text-violet-300 font-medium"
				>{L.registerLink}</button>
			{/if}
		</p>
	</div>
</div>
