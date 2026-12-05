import { c as create_ssr_component, e as escape, f as add_attribute } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import '../../../chunks/exports.js-pSybUuQm.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let email = "";
  let password = "";
  return `${$$result.head += `<!-- HEAD_svelte-16i95ov_START -->${$$result.title = `<title>Вход — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-16i95ov_END -->`, ""} <div class="min-h-screen bg-gray-950 flex items-center justify-center p-4"><div class="w-full max-w-sm"><h1 class="text-center text-violet-400 text-2xl font-bold mb-1" data-svelte-h="svelte-xz1i0">VYUD Publisher</h1> <p class="text-center text-gray-400 text-sm mb-8">${escape("Войдите в систему")}</p> <div class="bg-gray-900 border border-gray-800 rounded-2xl p-8 shadow-xl"><form class="flex flex-col gap-4"><div class="flex flex-col gap-1"><label for="email" class="text-sm text-gray-400" data-svelte-h="svelte-k7f1rp">Email</label> <input id="email" type="email" required autocomplete="email" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="you@example.com"${add_attribute("value", email, 0)}></div> <div class="flex flex-col gap-1"><label for="password" class="text-sm text-gray-400" data-svelte-h="svelte-1iun8ws">Пароль</label> <input id="password" type="password" required${add_attribute("autocomplete", "current-password", 0)} class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="••••••••"${add_attribute("value", password, 0)}></div> ${``} <button type="submit" ${""} class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors">${escape("Войти")}</button></form></div> <p class="text-center text-sm text-gray-400 mt-6">${`Нет аккаунта?
				<button class="text-violet-400 hover:text-violet-300 font-medium" data-svelte-h="svelte-13l1yfw">Зарегистрируйтесь</button>`}</p></div></div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-oBwHH9oJ.js.map
