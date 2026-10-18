# Фикстуры страницы канала Дзена

**Синтетические.** Собраны вручную по известным признакам вёрстки Дзена,
потому что из песочницы разработки dzen.ru недоступен. Они проверяют логику
парсера (JSON → текст → капча), а не то, что парсер понимает сегодняшний
Дзен.

Первым делом после деплоя снять настоящую страницу и добавить её сюда:

```bash
ssh aistack-root 'sudo -u deploy bash -c "set -a; . /home/deploy/apps/publisher_app/backend/.env; set +a; \
  cd /home/deploy/apps/publisher_app/backend && \
  venv/bin/python -m collectors.dzen_stats --dry-run --save-html /tmp/dzen-pages"'
scp aistack-root:/tmp/dzen-pages/*.html backend/tests/fixtures/dzen/
```

Затем добавить в `test_dzen_stats_parse.py` кейс с реальными числами,
которые видно на странице глазами.

| Файл | Что моделирует |
|---|---|
| `channel_json.html` | Данные во встроенном `<script type="application/json">`, карточка повторяется дважды |
| `channel_state.html` | Данные в `window.__INITIAL_STATE__ = {...};` |
| `channel_text.html` | JSON нет, только текст: «12,3 тыс. подписчиков», «1,2 тыс. просмотров» |
| `captcha.html` | Заглушка SmartCaptcha вместо страницы |
| `unknown.html` | Страница без узнаваемых данных — должна дать `NotParsed` |
