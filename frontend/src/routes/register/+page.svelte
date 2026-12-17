<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { trackEvent } from '$lib/analytics';
	import { lang } from '$lib/i18n';

	let L: any;
	$: L = $lang === 'ru'
		? {
			title: 'Регистрация', createTitle: 'Создайте аккаунт',
			bonus: '{L.bonus}',
			password: 'Пароль', password2: 'Повторите пароль', wait: 'Подождите...', register: 'Зарегистрироваться', login: 'Войти',
			haveAccount: '{L.haveAccount}',
			errShort: 'Пароль должен быть минимум 6 символов', errMismatch: 'Пароли не совпадают',
			errRegister: 'Не удалось зарегистрироваться', errNetwork: 'Ошибка сети. Попробуйте снова.',
			errCreated: 'Аккаунт создан. Проверьте почту для подтверждения, затем войдите.',
			errExists: 'Пользователь с таким email уже зарегистрирован',
			errShort2: 'Пароль слишком короткий — минимум 6 символов',
			errEmail: 'Некорректный email',
			errRate: 'Слишком много попыток. Подождите минуту и попробуйте снова.'
		}
		: {
			title: 'Sign up', createTitle: 'Create an account',
			bonus: 'Starter pack: 10 free AI posts right after registration',
			password: 'Password', password2: 'Repeat the password', wait: 'Please wait...', register: 'Sign up', login: 'Log in',
			haveAccount: 'Already have an account?',
			errShort: 'The password must be at least 6 characters', errMismatch: 'Passwords do not match',
			errRegister: 'Registration failed', errNetwork: 'Network error. Please try again.',
			errCreated: 'Account created. Check your email to confirm, then log in.',
			errExists: 'A user with this email is already registered',
			errShort2: 'The password is too short — at least 6 characters',
			errEmail: 'Invalid email',
			errRate: 'Too many attempts. Wait a minute and try again.'
		};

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
			error = L.errShort;
			return;
		}
		if (password !== password2) {
			error = L.errMismatch;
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
				error = translateError(data.detail || L.errRegister);
				return;
			}
			if (data.access_token) {
				localStorage.setItem('access_token', data.access_token);
				trackEvent('sign_up', { method: 'email' });
				goto('/calendar');
			} else {
				// Email confirmation enabled: no session returned.
				trackEvent('sign_up', { method: 'email', confirmed: false });
				error = L.errCreated;
			}
		} catch (e) {
			error = L.errNetwork;
		} finally {
			loading = false;
		}
	}

	function translateError(detail: string): string {
		const d = (detail || '').toLowerCase();
		if (d.includes('already registered') || d.includes('already been registered'))
			return L.errExists;
		if (d.includes('password') && d.includes('at least'))
			return L.errShort2;
		if (d.includes('unable to validate email') || d.includes('invalid'))
			return L.errEmail;
		if (d.includes('rate limit'))
			return L.errRate;
		return detail;
	}
</script>

<svelte:head>
	<title>{L.title} — VYUD Publisher</title>
</svelte:head>

<div class="min-h-screen bg-gray-950 flex items-center justify-center p-4">
	<div class="w-full max-w-sm">
		<h1 class="text-center text-violet-400 text-2xl font-bold mb-1">VYUD Publisher</h1>
		<p class="text-center text-gray-400 text-sm mb-2">{L.createTitle}</p>
		<p class="text-center text-gray-500 text-xs mb-8">
			{L.bonus}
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
						minlength={6}
						autocomplete="new-password"
						class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500"
						placeholder="••••••••"
					/>
				</div>

				<div class="flex flex-col gap-1">
					<label for="password2" class="text-sm text-gray-400">{L.password2}</label>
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
					{loading ? L.wait : L.register}
				</button>
			</form>
		</div>

		<p class="text-center text-sm text-gray-400 mt-6">
			{L.haveAccount}
			<a href="/login" class="text-violet-400 hover:text-violet-300 font-medium">{L.login}</a>
		</p>
	</div>
</div>
