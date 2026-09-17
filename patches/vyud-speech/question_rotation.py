"""Ротация вопросов без повторов для /mock и утреннего дрилла VYUD Speech.

Кладётся рядом с кодом бота в /opt/vyud-speech-bot вместе с mock_questions.json.
Зависимостей нет: банк — JSON из stdlib, соединение asyncpg передаётся снаружи.

Контракт: выбор и запись разделены намеренно. `pick_question()` ничего не пишет,
`mark_asked()` вызывается ПОСЛЕ успешной отправки в Telegram — упавший sendMessage
не должен съедать вопрос.

    q, cycle = await pick_question(conn, user_id, "mock")
    await bot.send_message(chat_id, f"🎤 Мок-интервью:\n\n{q.text}")
    await mark_asked(conn, user_id, "mock", q, cycle)
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

BANK_PATH = Path(__file__).with_name("mock_questions.json")

# Режимы, которые ведут историю независимо: у дрилла и мока свои циклы,
# один и тот же вопрос может прийти в обоих — но внутри режима не повторится.
MODE_MOCK = "mock"
MODE_DRILL = "drill"


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    competency: str


def load_bank(path: Path | str = BANK_PATH) -> list[Question]:
    """Читает банк вопросов. id — стабильный ключ, порядок в файле не важен."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    bank = [
        Question(id=q["id"], text=q["text"], competency=q["competency"])
        for q in doc["questions"]
    ]
    if not bank:
        raise ValueError(f"пустой банк вопросов: {path}")
    ids = [q.id for q in bank]
    if len(set(ids)) != len(ids):
        raise ValueError("дублирующиеся id в банке вопросов")
    return bank


_BANK: list[Question] | None = None


def bank() -> list[Question]:
    """Ленивый синглтон банка — файл читается один раз за жизнь процесса."""
    global _BANK
    if _BANK is None:
        _BANK = load_bank()
    return _BANK


async def pick_question(
    conn,
    user_id: int,
    mode: str,
    questions: list[Question] | None = None,
    rng: random.Random | None = None,
) -> tuple[Question, int]:
    """Вопрос, которого пользователь ещё не получал в текущем цикле.

    Цикл = один полный проход по банку. Когда свободных вопросов не осталось,
    цикл увеличивается и банк открывается заново — повтор возможен только после
    того, как заданы все остальные, а не через два дня.

    Внутри свободных предпочитаем наименее покрытую компетенцию за всю историю:
    так ротация ощущается как программа подготовки, а не как рулетка.
    """
    questions = questions if questions is not None else bank()
    rng = rng or random

    cycle = await conn.fetchval(
        "SELECT coalesce(max(cycle), 1) FROM speech.question_usage "
        "WHERE user_id = $1 AND mode = $2",
        user_id,
        mode,
    ) or 1

    used = {
        row["question_id"]
        for row in await conn.fetch(
            "SELECT question_id FROM speech.question_usage "
            "WHERE user_id = $1 AND mode = $2 AND cycle = $3",
            user_id,
            mode,
            cycle,
        )
    }

    free = [q for q in questions if q.id not in used]
    if not free:  # круг пройден целиком — открываем новый
        cycle += 1
        free = list(questions)

    counts = {
        row["competency"]: row["n"]
        for row in await conn.fetch(
            "SELECT competency, count(*) AS n FROM speech.question_usage "
            "WHERE user_id = $1 AND mode = $2 GROUP BY competency",
            user_id,
            mode,
        )
    }
    least = min(counts.get(q.competency, 0) for q in free)
    pool = [q for q in free if counts.get(q.competency, 0) == least]

    return rng.choice(pool), cycle


async def mark_asked(
    conn,
    user_id: int,
    mode: str,
    question: Question,
    cycle: int,
    session_id: int | None = None,
) -> None:
    """Фиксирует заданный вопрос. Идемпотентно: повторный вызов ничего не ломает."""
    await conn.execute(
        "INSERT INTO speech.question_usage "
        "(user_id, mode, question_id, question_text, competency, cycle, session_id) "
        "VALUES ($1, $2, $3, $4, $5, $6, $7) "
        "ON CONFLICT (user_id, mode, question_id, cycle) DO NOTHING",
        user_id,
        mode,
        question.id,
        question.text,
        question.competency,
        cycle,
        session_id,
    )
