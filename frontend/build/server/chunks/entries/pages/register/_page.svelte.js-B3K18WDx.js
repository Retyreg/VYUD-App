import { c as create_ssr_component, b as subscribe, e as escape, f as add_attribute } from '../../../chunks/ssr.js-DUXB9Nhi.js';
import '../../../chunks/client.js-Uer3RSIO.js';
import { l as lang } from '../../../chunks/i18n.js-X-TWIswQ.js';
import '../../../chunks/exports.js-pSybUuQm.js';
import '../../../chunks/index.js-C7_p4tRd.js';

const Page = create_ssr_component(($$result, $$props, $$bindings, slots) => {
  let $lang, $$unsubscribe_lang;
  $$unsubscribe_lang = subscribe(lang, (value) => $lang = value);
  let L;
  let email = "";
  let password = "";
  let password2 = "";
  L = $lang === "ru" ? {
    title: "Регистрация",
    createTitle: "Создайте аккаунт",
    bonus: "{L.bonus}",
    password: "Пароль",
    password2: "Повторите пароль",
    wait: "Подождите...",
    register: "Зарегистрироваться",
    login: "Войти",
    haveAccount: "{L.haveAccount}",
    errShort: "Пароль должен быть минимум 6 символов",
    errMismatch: "Пароли не совпадают",
    errRegister: "Не удалось зарегистрироваться",
    errNetwork: "Ошибка сети. Попробуйте снова.",
    errCreated: "Аккаунт создан. Проверьте почту для подтверждения, затем войдите.",
    errExists: "Пользователь с таким email уже зарегистрирован",
    errShort2: "Пароль слишком короткий — минимум 6 символов",
    errEmail: "Некорректный email",
    errRate: "Слишком много попыток. Подождите минуту и попробуйте снова."
  } : {
    title: "Sign up",
    createTitle: "Create an account",
    bonus: "Starter pack: 10 free AI posts right after registration",
    password: "Password",
    password2: "Repeat the password",
    wait: "Please wait...",
    register: "Sign up",
    login: "Log in",
    haveAccount: "Already have an account?",
    errShort: "The password must be at least 6 characters",
    errMismatch: "Passwords do not match",
    errRegister: "Registration failed",
    errNetwork: "Network error. Please try again.",
    errCreated: "Account created. Check your email to confirm, then log in.",
    errExists: "A user with this email is already registered",
    errShort2: "The password is too short — at least 6 characters",
    errEmail: "Invalid email",
    errRate: "Too many attempts. Wait a minute and try again."
  };
  $$unsubscribe_lang();
  return `${$$result.head += `<!-- HEAD_svelte-1wepk1i_START -->${$$result.title = `<title>${escape(L.title)} — VYUD Publisher</title>`, ""}<!-- HEAD_svelte-1wepk1i_END -->`, ""} <div class="min-h-screen bg-gray-950 flex items-center justify-center p-4"><div class="w-full max-w-sm"><h1 class="text-center text-violet-400 text-2xl font-bold mb-1" data-svelte-h="svelte-xz1i0">VYUD Publisher</h1> <p class="text-center text-gray-400 text-sm mb-2">${escape(L.createTitle)}</p> <p class="text-center text-gray-500 text-xs mb-8">${escape(L.bonus)}</p> <div class="bg-gray-900 border border-gray-800 rounded-2xl p-8 shadow-xl"><form class="flex flex-col gap-4"><div class="flex flex-col gap-1"><label for="email" class="text-sm text-gray-400" data-svelte-h="svelte-k7f1rp">Email</label> <input id="email" type="email" required autocomplete="email" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="you@example.com"${add_attribute("value", email, 0)}></div> <div class="flex flex-col gap-1"><label for="password" class="text-sm text-gray-400">${escape(L.password)}</label> <input id="password" type="password" required${add_attribute("minlength", 6, 0)} autocomplete="new-password" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="••••••••"${add_attribute("value", password, 0)}></div> <div class="flex flex-col gap-1"><label for="password2" class="text-sm text-gray-400">${escape(L.password2)}</label> <input id="password2" type="password" required autocomplete="new-password" class="bg-gray-50 text-gray-900 rounded-xl px-4 py-3 text-sm outline-none focus:ring-2 focus:ring-violet-500" placeholder="••••••••"${add_attribute("value", password2, 0)}></div> ${``} <button type="submit" ${""} class="bg-violet-600 hover:bg-violet-500 disabled:opacity-60 text-white font-semibold rounded-xl py-3 transition-colors">${escape(L.register)}</button></form></div> <p class="text-center text-sm text-gray-400 mt-6">${escape(L.haveAccount)} <a href="/login" class="text-violet-400 hover:text-violet-300 font-medium">${escape(L.login)}</a></p></div></div>`;
});

export { Page as default };
//# sourceMappingURL=_page.svelte.js-B3K18WDx.js.map
