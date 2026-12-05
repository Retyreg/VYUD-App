import { c as create_ssr_component, f as add_attribute, e as escape } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import '../../../chunks/exports.js-pSybUuQm.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let email = "";
  let password = "";
  let password2 = "";
  return `${$$result.head += `<!-- HEAD_svelte-sg2dm6_START -->${$$result.title = `<title>Регистрация — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-sg2dm6_END -->`, ""} <div class="min-h-screen bg-gray-950 flex items-center justify-center p-4"><div class="w-full max-w-sm"><h1 class="text-center text-violet-400 text-2xl font-bold mb-1" data-svelte-h="svelte-xz1i0">VYUD Publisher</h1> <p class="text-center text-gray-400 text-sm mb-2" data-svelte-h="svelte-aprfiu">Создайте аккаунт</p> <p class="text-center text-gray-500 text-xs mb-8" data-svelte-h="svelte-x60dhs">Стартовый пакет: 10 бесплатных AI-постов сразу после регистрации</p> <div class="bg-gray-900 border border-gray-800 rounded-2xl p-8 shadow-xl"><form class="flex flex-col gap-4"><div class="flex flex-col gap-1"><label for="email" class="text-sm text-gray-400" data-svelte-h="svelte-k7f1rp">Email</label> <input id="email" type="email" required autocomplete="email" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="you@example.com"${add_attribute("value", email, 0)}></div> <div class="flex flex-col gap-1"><label for="password" class="text-sm text-gray-400" data-svelte-h="svelte-1iun8ws">Пароль</label> <input id="password" type="password" required${add_attribute("minlength", 6, 0)} autocomplete="new-password" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="••••••••"${add_attribute("value", password, 0)}></div> <div class="flex flex-col gap-1"><label for="password2" class="text-sm text-gray-400" data-svelte-h="svelte-xg7lh4">Повторите пароль</label> <input id="password2" type="password" required autocomplete="new-password" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="••••••••"${add_attribute("value", password2, 0)}></div> ${``} <button type="submit" ${""} class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors">${escape("Зарегистрироваться")}</button></form></div> <p class="text-center text-sm text-gray-400 mt-6" data-svelte-h="svelte-zndlyi">Уже есть аккаунт?
			<a href="/login" class="text-violet-400 hover:text-violet-300 font-medium">Войти</a></p></div></div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-CfVT8EVh.js.map
