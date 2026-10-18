# Канал `dzen` — публикация в Дзен через RSS и статистика канала

Publisher публикует в Дзен тем же путём, что в Telegram или блог: аккаунт +
пост + шедулер. Разница в том, **кто кого вызывает**: у Дзена нет открытого API
публикации, поэтому Publisher отдаёт RSS-ленту, а Дзен сам её забирает.
Логина в Дзен и автоматизации Дзен-Студии нет и не будет — это хрупко и против
правил площадки.

```
Publisher                                        Дзен
─────────                                        ────
пост platform=dzen ─ шедулер ─▶ status=published
                                     │
GET /api/dzen/feed/<токен>.xml ◀─────┴──────────── робот Дзена обходит ленту
  (опубликованные посты аккаунта, ≤50)              и создаёт публикации в канале
GET /api/dzen/p/<post_id>       ◀──────────────── <link> каждой публикации

collectors/dzen_stats (таймер, раз в 3 ч) ──GET──▶ https://dzen.ru/<канал> (анонимно)
  └─▶ vyud_dzen_channel_stats (подписчики, просмотры)
        └─▶ GET /api/analytics/dzen/channels
```

## Файлы

| Файл | Назначение |
|---|---|
| `backend/services/dzen_meta.py` | Схема и проверка `posts.dzen_meta` (одна функция для API и для публикации) |
| `backend/services/dzen_feed.py` | Сборка RSS, страница публикации, `check_feed()` — автотест требований |
| `backend/services/providers/dzen.py` | `DzenProvider`: publish = проверка + ссылка, наружу не ходит |
| `backend/routers/dzen.py` | Публичные `GET /api/dzen/feed/{token}.xml` и `GET /api/dzen/p/{post_id}` |
| `backend/routers/accounts.py` | `POST /api/accounts/dzen`, `GET …/{id}/dzen-feed`, `POST …/{id}/dzen-feed/rotate` |
| `backend/routers/posts.py` | Поле `dzen_meta`, 400 при постановке в расписание с негодным `dzen_meta` |
| `backend/routers/analytics.py` | `GET /api/analytics/dzen/channels` |
| `backend/services/dzen_stats.py` | Сводка замеров за период (чистые функции) |
| `backend/collectors/dzen_stats/` | Сборщик статистики (`parse.py` — разбор страницы без сети) |
| `scripts/systemd/vyud-dzen-stats.{service,timer}` | Oneshot-юнит и таймер раз в 3 часа |
| `migrations/2026-10-18_dzen.sql` | `posts.dzen_meta`, `publisher_accounts.feed_token_hash`, `vyud_dzen_channel_stats` |
| `backend/tests/test_dzen_*.py`, `backend/tests/fixtures/dzen/` | Тесты и фикстуры |

## Требования Дзена к RSS-ленте

> ⚠️ **Откуда цифры.** Официальная справка Дзена — [Разметка и подключение
> ленты RSS](https://dzen.ru/help/ru/website/rss-modify.html) и [Экспорт
> контента в Дзен](https://dzen.ru/help/ru/export-content/export.html) — из
> песочницы разработки не открылась (сетевой прокси не пускает на dzen.ru).
> Требования ниже собраны по выдержкам из этих страниц в поисковой выдаче и по
> сторонним описаниям. **Перед подключением ленты сверь таблицу с живой
> справкой**, а расхождения — в `check_feed()` и сюда.

| Где | Требование | Как у нас |
|---|---|---|
| `<rss>` | RSS 2.0; объявлены `xmlns:content`, `xmlns:dc`, `xmlns:media`, `xmlns:atom`, `xmlns:georss` (как в примере Дзена) | Объявляем все пять, даже неиспользуемые |
| `<channel>` | `title`, `link`, `description`, `language` | Имя аккаунта, адрес канала, `ru`; плюс `atom:link rel=self` |
| `<item>` обязательно | `title`, `link`, `pubDate`, `guid`, `content:encoded` с полным текстом | Есть всегда |
| `link` | ЧПУ, без UTM-меток и прочих параметров | `https://publisher.vyud.tech/api/dzen/p/<uuid>` или `canonical_url` (проверяется на отсутствие `?`/`#`) |
| `pubDate` | RFC 822 | `Sun, 18 Oct 2026 09:30:00 +0000` из `posts.published_at` |
| `media:rating` | `adult` / `nonadult`, `scheme="urn:simple"` | Из `dzen_meta.adult`, по умолчанию `nonadult` |
| `category` формат | `format-article` (статья) или `format-post` (пост). Без категории Дзен определяет сам | Всегда явно из `dzen_meta.format` |
| `category` прочее | `index-index`/`index-noindex`, `comment-all`/`comment-subscribers`/`comment-none`, `native-draft` — в черновики Дзена; для черновика `pubDate` не действует | Из `index`, `comments`, `draft` |
| Обложка | `enclosure` с картинкой; ширина картинок от 700 px | `cover_url` или картинка поста; ширину не проверяем — см. риски |
| Статья | В `content:encoded` не меньше 300 знаков | Проверяем и в API, и в ленте |
| Пост | Больше 4000 знаков (и 10 картинок) — Дзен превращает в статью | Не даём поставить такой пост в расписание |
| HTML | Только разметка из рекомендаций Дзена, остальное (iframe и т.п.) вырезать | Текст поста экранируется и превращается в `<p>`/`<br>`; `check_feed` ловит любые теги вне белого списка |
| Подключение | Для первой разметки — минимум 3 публикации на сайте за последний месяц; в разных версиях справки встречаются и 10, и 50 материалов в ленте | **Риск для приёмки**, см. ниже |

`check_feed(xml)` в `services/dzen_feed.py` — машинная версия этой таблицы.
Каждая лента в `tests/test_dzen_feed.py` обязана проходить её без замечаний, а
отдельный параметризованный тест портит ленту по одному требованию и проверяет,
что `check_feed` это ловит.

Чего `check_feed` не проверяет (это видит только Дзен): уникальность текста,
размер картинок в пикселях, число публикаций, качество контента.

## `dzen_meta` поста

```json
{
  "format": "article",
  "title": "Осенний пилинг: что важно знать",
  "cover_url": "https://…/cover.jpg",
  "description": "Лид для карточки",
  "index": true,
  "comments": "all",
  "adult": false,
  "draft": false,
  "canonical_url": "https://granestetica.ru/blog/peeling"
}
```

| Поле | Обязательно | Правило |
|---|---|---|
| `format` | да | `article` или `post` |
| `title` | у статьи | ≤ 250 знаков (наш предохранитель). У поста без заголовка берётся первая строка текста |
| `cover_url` | у статьи (или `image_url` поста) | Абсолютный `https://` |
| `description` | нет | ≤ 1000 знаков |
| `index` / `adult` / `draft` | нет | `true`/`false`; по умолчанию `true`/`false`/`false` |
| `comments` | нет | `all` / `subscribers` / `none`, по умолчанию `all` |
| `canonical_url` | нет | `https://` без `?` и `#`. Если статья уже лежит на своём сайте — Дзен сошлётся туда |

Текст публикации — `posts.content`, плоский текст: пустая строка — новый абзац,
перевод строки — `<br>`. HTML в тексте **не** работает как разметка: `<b>` будет
виден как символы. Это сознательно: лента не должна ломаться от копипаста, а
Дзен — получать теги, которых не ждёт.

Знаки считаются со схлопнутыми пробелами: пустые строки между абзацами длину
статьи не набивают.

Ключи вне таблицы отклоняются: опечатка `titel` иначе молча дала бы пост без
заголовка.

Проверка срабатывает при постановке в расписание (`status=scheduled`) —
400 со списком всех проблем сразу. Черновики не проверяются. Если пост всё же
дошёл до шедулера битым (например, «опубликовать сейчас» из черновика),
`DzenProvider` откажется так же, и пост уйдёт в обычные ретраи → `failed`.
Опубликованный пост, у которого `dzen_meta` позже перестал проходить проверку,
из ленты молча пропускается (с warning в журнале), а не ломает её целиком.

## API

### Подключить канал

```bash
curl -X POST https://publisher.vyud.tech/api/accounts/dzen \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "content-type: application/json" \
  -d '{"name": "Грань Эстетика", "channel_url": "https://dzen.ru/<канал>"}'
# → {"id": "...", "feed_url": "https://publisher.vyud.tech/api/dzen/feed/<токен>.xml", ...}
```

`channel_url` — публичный адрес канала, `https://dzen.ru/<имя>` или
`https://dzen.ru/id/<24 hex>`. По нему ходит сборщик статистики, поэтому
чужие хосты отклоняются. Токен ленты — `secrets.token_urlsafe(32)`, в БД лежат
шифротекст (`token`) и `sha256` (`feed_token_hash`) для поиска.

### URL ленты ещё раз / новый токен

```bash
curl https://publisher.vyud.tech/api/accounts/<id>/dzen-feed -H "Authorization: Bearer $ACCESS_TOKEN"
curl -X POST https://publisher.vyud.tech/api/accounts/<id>/dzen-feed/rotate -H "Authorization: Bearer $ACCESS_TOKEN"
```

После `rotate` старый URL сразу отвечает 404 — новый надо вставить в Дзен.
`PATCH /api/accounts/<id>` не меняет у Дзен-аккаунта `token` и `config` (400):
свободная правка разорвала бы пару токен/хэш.

### Доступ к ленте

Лента и страница публикации — без авторизации (их читает робот Дзена).
Неизвестный, отозванный, кривой или чужой (не-Дзен) токен — один и тот же
`404 {"detail":"Not Found"}`: по ответу нельзя понять, существует ли аккаунт.
Чужой аккаунт в `/dzen-feed` и `/rotate` — тоже 404.

Страница `/api/dzen/p/<id>` отдаётся только для **опубликованных** постов
платформы `dzen`: черновик или пост в другую соцсеть по этому адресу не
прочитать. Страница с `noindex` — индексировать оригинал в поиске должен Дзен,
а не мы.

### Пост

```bash
curl -X POST https://publisher.vyud.tech/api/posts/ \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "content-type: application/json" \
  -d '{
    "platform": "dzen", "account_id": "<id>", "status": "scheduled",
    "scheduled_at": "2026-10-20T09:00:00Z",
    "content": "Свободные окна на пятницу!\nПишите в директ.",
    "dzen_meta": {"format": "post"}
  }'
```

После публикации `platform_post_id` — адрес оригинала (страница Publisher или
`canonical_url`). Адрес публикации **в Дзене** мы не узнаём: он появляется
только после обхода ленты, и API, чтобы его спросить, нет.

### Статистика

```bash
curl "https://publisher.vyud.tech/api/analytics/dzen/channels?since=2026-10-11" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

По каждому Дзен-аккаунту вызывающего: подписчики и просмотры на начало и конец
периода, разница, время последнего замера и `stale` (нет замеров больше суток).
Аккаунт без замеров тоже в ответе — с `warning`.

## Сборщик статистики

`python -m collectors.dzen_stats` (юнит `vyud-dzen-stats`, таймер раз в 3 часа)
берёт все `publisher_accounts` с `platform=dzen`, открывает
`config.channel_url` анонимно, как обычный браузер, и пишет строку в
`vyud_dzen_channel_stats`.

- **Подписчики** — со страницы канала.
- **Просмотры** — сумма счётчиков просмотров у карточек, **видимых на
  странице** (последние публикации), а не весь архив. Это тренд, а не точная
  метрика: когда старая публикация уходит из выдачи, сумма может уменьшиться.
- Разбор двухступенчатый: встроенный JSON страницы → текст «12,3 тыс.
  подписчиков». Откуда взяты числа, пишется в колонку `source`.
- Капча — канал пропускается до следующего тика (не «0 подписчиков»).
- Своих секретов нет, только `SUPABASE_*` из `backend/.env`.
- Код выхода 1 — только если каналы есть, но не собрался ни один.

```bash
# проверить без записи и сохранить страницы для фикстур
cd backend && python -m collectors.dzen_stats --dry-run --save-html /tmp/dzen-pages
```

> Фикстуры в `backend/tests/fixtures/dzen/` **синтетические**: из песочницы
> разработки dzen.ru недоступен. Парсер проверен на логике, а не на сегодняшней
> вёрстке Дзена. Снять настоящую страницу — первый шаг после деплоя (команда
> ниже и в `fixtures/dzen/README.md`).

## Что делает человек (Дима)

Claude готовит только файлы. Миграции, деплой, юниты и Дзен-Студия — руками.

1. **Миграция.** Supabase → SQL Editor → выполнить
   `migrations/2026-10-18_dzen.sql`. Она идемпотентна (`IF NOT EXISTS`) и не
   переписывает таблицы. Без неё `POST /api/accounts/dzen` упадёт: нет колонки
   `feed_token_hash`.

2. **Деплой backend** — обычной командой из `CLAUDE.md` (fetch + `merge --ff-only`
   + `systemctl restart publisher-api`). Новых зависимостей нет. Проверка:

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' https://publisher.vyud.tech/api/dzen/feed/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA.xml   # 404 — роутер жив
   ```

   nginx и DNS трогать не нужно: лента живёт под `/api/`, который уже
   проксируется в API (как вебхук Telegram и OAuth-колбэки).

3. **Юниты сборщика:**

   ```bash
   ssh aistack-root '
     cd /home/deploy/apps/publisher_app/scripts/systemd && \
     install -m 644 vyud-dzen-stats.service vyud-dzen-stats.timer /etc/systemd/system/ && \
     systemctl daemon-reload && systemctl enable --now vyud-dzen-stats.timer && \
     systemctl list-timers vyud-dzen-stats.timer --no-pager
   '
   ```

4. **Подключить канал** «Грань Эстетика» (`POST /api/accounts/dzen`, см. выше) и
   забрать `feed_url`.

5. **Проверить ленту глазами** и вставить её в Дзен: Дзен-Студия → настройки
   канала → импорт RSS (точное название раздела — в справке «Разметка и
   подключение ленты RSS»). Там же есть валидатор: всё, что он скажет, —
   повод поправить `check_feed()` и таблицу требований выше.

6. **Снять настоящую страницу канала** для фикстур:

   ```bash
   ssh aistack-root 'sudo -u deploy bash -c "set -a; . /home/deploy/apps/publisher_app/backend/.env; set +a; \
     cd /home/deploy/apps/publisher_app/backend && \
     venv/bin/python -m collectors.dzen_stats --dry-run --save-html /tmp/dzen-pages"'
   ```

   Если в журнале `NotParsed` или `Blocked` — пришли страницу из
   `/tmp/dzen-pages`, парсер поправим под неё.

## Приёмка

1. Тестовый пост в аккаунт «Грань Эстетика» → статус `published`.
2. Пост есть в ленте: `curl -s <feed_url> | grep '<guid'`.
3. Дзен его забрал: публикация видна в канале или в Дзен-Студии.
4. Не позже чем через 6 часов в `vyud_dzen_channel_stats` есть строка с
   подписчиками и просмотрами:

   ```sql
   select captured_at, channel, subscribers, views, source
   from vyud_dzen_channel_stats order by captured_at desc limit 5;
   ```

## Эксплуатация

- **Журнал сборщика:** `ssh aistack-root 'journalctl -u vyud-dzen-stats -n 50 --no-pager'`.
- **Сборщик молчит** — `/api/analytics/dzen/channels` показывает `stale` и
  `warning`. Причины по частоте: капча (`Blocked`), сменилась разметка
  (`NotParsed` → `--save-html` и обновить парсер), не задан `channel_url`.
- **Пост не попал в ленту** — warning `Dzen feed: пост … пропущен` в журнале
  `publisher-api`: у опубликованного поста битый `dzen_meta`.
- **Утёк URL ленты** — `POST /api/accounts/<id>/dzen-feed/rotate` и новый URL в
  Дзен. Утечка — это чтение уже опубликованных постов, писать через ленту
  нельзя ничего.

## Риски (Шаг 0)

1. **Требования не сверены с первоисточником.** Справка Дзена из песочницы не
   открывалась; таблица выше собрана по выдержкам. Сверить до подключения.
2. **Порог для подключения ленты.** Дзен требует минимум несколько публикаций
   на сайте за последний месяц (по справке — 3; в старых и сторонних
   источниках — 10 и 50 материалов). С одним тестовым постом подключение
   может не пройти — перед приёмкой положить в ленту 3+ настоящих публикации.
3. **Домен оригинала.** `link` ведёт на `publisher.vyud.tech`, а не на сайт
   бренда. Если Дзен потребует подтвердить права на сайт или откажет в
   импорте с чужого домена — использовать `canonical_url` на сайте «Грань
   Эстетики» (там статья должна реально лежать) или добавить подтверждение
   на страницу публикации. Заранее проверить нечем.
4. **Сроки приёмки.** Первое подключение ленты Дзен может модерировать днями,
   а частоту обхода он не публикует. «Через ≤6 ч» реально только для уже
   подключённой ленты; таймер сборщика — 3 часа с запасом.
5. **Статистика — скрейпинг.** Публичного API нет; разметка меняется без
   предупреждения, с IP VPS может прилетать капча. Фикстуры синтетические.
   Просмотры — сумма по видимым карточкам, не по каналу целиком. Подписчики
   при нескольких числах на странице берутся максимальные — канал крупнее
   нашего в блоке рекомендаций исказит замер (видно по скачку в истории).
6. **Картинки не проверяются на 700 px.** Это требует скачивать картинку на
   каждый запрос ленты; Дзен сам отбросит узкую обложку.
7. **Дубли контента.** Если тот же текст уходит в Telegram/VK, Дзен может
   понизить его как неуникальный. Это вопрос контента, не кода.
8. **Интерфейса нет.** Подключение канала и `dzen_meta` пока только через
   API (MCP `vyud-publisher-mcp` про `dzen_meta` тоже не знает) — UI отдельной
   задачей.
