# Куда встроить в коде бота

Кода бота в этой сессии не было видно (репозитория у него нет, SSH из облака
недоступен), поэтому ниже — точки интеграции по контракту, а не готовый diff.
Имена функций и модулей сверить на месте.

Что про бота известно точно: aiogram 3, asyncpg, APScheduler, Python 3.13,
база — Supabase VyudAI, схема `speech`, таймзона пользователя `Asia/Almaty`.

## 1. Найти текущий выбор вопроса

```bash
ssh vyud-vps 'cd /opt/vyud-speech-bot && grep -rn "random.choice\|QUESTIONS\|MOCK_QUESTIONS" --include="*.py" .'
```

Ожидаемое: список из 20 строк-вопросов прямо в коде и `random.choice(...)`
в двух местах — хендлер `/mock` и джоба утреннего дрилла.

## 2. Хендлер `/mock`

Было (примерно):

```python
question = random.choice(MOCK_QUESTIONS)
await message.answer(f"🎤 Мок-интервью:\n\n<i>{question}</i>\n\nОтветь голосовым или кружочком 👇")
```

Стало:

```python
from question_rotation import MODE_MOCK, mark_asked, pick_question

question, cycle = await pick_question(conn, user_id, MODE_MOCK)
await message.answer(
    f"🎤 Мок-интервью:\n\n<i>{question.text}</i>\n\nОтветь голосовым или кружочком 👇"
)
await mark_asked(conn, user_id, MODE_MOCK, question, cycle)  # только после отправки
```

Если в FSM хранится текущий вопрос — класть туда `question.id`, а не текст:
после Sprint 3 он же пойдёт в `sessions.question_id`.

## 3. Утренний дрилл

Тот же вызов с `MODE_DRILL`. Дрилл уже пишет свой вопрос в `speech.daily_drill`
— эту запись оставить как есть, `question_usage` её не заменяет: `daily_drill`
про «что было в этот день», `question_usage` про «что уже спрашивали».

```python
from question_rotation import MODE_DRILL, mark_asked, pick_question

question, cycle = await pick_question(conn, user_id, MODE_DRILL)
# ... отправка дрилла ...
await mark_asked(conn, user_id, MODE_DRILL, question, cycle)
# существующий upsert в daily_drill — без изменений, question=question.text
```

## 4. Старый список вопросов удалить

После переезда на `mock_questions.json` хардкод в коде убрать целиком, иначе
через полгода правки уедут в файл, который никто не читает.

## 5. Соединение

`pick_question` и `mark_asked` принимают `conn` — то же соединение/пул asyncpg,
что и остальной код. Свой пул не заводить. Если в боте используется
`async with pool.acquire() as conn` — обе функции вызывать внутри одного блока.

## 6. Если вопрос генерирует LLM

Судя по банку — нет, вопросы статические. Но если где-то есть LLM-ветка,
её тоже надо прикрыть: передавать в промпт последние 20 текстов из
`question_usage` с инструкцией не повторять и не перефразировать, а на выходе
отбраковывать дубли (нормализация + `rapidfuzz.token_set_ratio > 85`),
максимум 2 регенерации, дальше фолбэк на банк.

## 7. Тесты

```bash
python3 tests/test_question_rotation.py     # без pytest
pytest tests -q                             # если pytest стоит
```

Тесты не ходят в БД: соединение подменено фейком, но SQL-контракт (какие поля
читаются и пишутся) в нём зафиксирован — при правке запросов в
`question_rotation.py` фейк придётся править тоже, и это намеренно.
