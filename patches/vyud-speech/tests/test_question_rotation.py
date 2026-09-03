"""Тесты ротации вопросов. Запуск: pytest patches/vyud-speech/tests -q

Соединение asyncpg подменено фейком поверх списка словарей — БД не нужна,
но SQL-контракт (какие поля читаются и пишутся) зафиксирован здесь же.
"""

from __future__ import annotations

import asyncio
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from question_rotation import (  # noqa: E402
    Question,
    load_bank,
    mark_asked,
    pick_question,
)


class FakeConn:
    """Минимальный asyncpg-подобный conn поверх списка строк question_usage."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def _scope(self, user_id: int, mode: str) -> list[dict]:
        return [r for r in self.rows if r["user_id"] == user_id and r["mode"] == mode]

    async def fetchval(self, sql: str, user_id: int, mode: str):
        assert "max(cycle)" in sql
        scoped = self._scope(user_id, mode)
        return max((r["cycle"] for r in scoped), default=None)

    async def fetch(self, sql: str, *args):
        if "count(*)" in sql:
            user_id, mode = args
            counts: dict[str, int] = {}
            for r in self._scope(user_id, mode):
                counts[r["competency"]] = counts.get(r["competency"], 0) + 1
            return [{"competency": c, "n": n} for c, n in counts.items()]
        user_id, mode, cycle = args
        return [
            {"question_id": r["question_id"]}
            for r in self._scope(user_id, mode)
            if r["cycle"] == cycle
        ]

    async def execute(self, sql: str, *args):
        user_id, mode, qid, text, comp, cycle, session_id = args
        key = (user_id, mode, qid, cycle)
        if any(
            (r["user_id"], r["mode"], r["question_id"], r["cycle"]) == key
            for r in self.rows
        ):
            return  # ON CONFLICT DO NOTHING
        self.rows.append(
            {
                "user_id": user_id,
                "mode": mode,
                "question_id": qid,
                "question_text": text,
                "competency": comp,
                "cycle": cycle,
                "session_id": session_id,
            }
        )


def bank_of(n: int) -> list[Question]:
    return [
        Question(id=f"q{i:02d}", text=f"question {i}", competency=f"c{i % 4}")
        for i in range(n)
    ]


async def ask(conn: FakeConn, user_id: int, mode: str, questions, rng) -> Question:
    q, cycle = await pick_question(conn, user_id, mode, questions, rng)
    await mark_asked(conn, user_id, mode, q, cycle)
    return q


def test_full_bank_no_repeats():
    """Проход по всему банку не повторяет ни одного вопроса."""

    async def scenario():
        conn, questions, rng = FakeConn(), bank_of(20), random.Random(1)
        asked = [await ask(conn, 1, "mock", questions, rng) for _ in range(20)]
        assert len({q.id for q in asked}) == 20

    asyncio.run(scenario())


def test_cycle_reopens_after_exhaustion():
    """Банк исчерпан — цикл растёт, вопросы открываются заново."""

    async def scenario():
        conn, questions, rng = FakeConn(), bank_of(5), random.Random(2)
        for _ in range(5):
            await ask(conn, 1, "mock", questions, rng)
        q, cycle = await pick_question(conn, 1, "mock", questions, rng)
        assert cycle == 2
        await mark_asked(conn, 1, "mock", q, cycle)
        second = [r for r in conn.rows if r["cycle"] == 2]
        assert len(second) == 1

    asyncio.run(scenario())


def test_modes_are_independent():
    """У /mock и дрилла свои циклы: история одного не выедает банк другого."""

    async def scenario():
        conn, questions, rng = FakeConn(), bank_of(6), random.Random(3)
        for _ in range(6):
            await ask(conn, 1, "drill", questions, rng)
        q, cycle = await pick_question(conn, 1, "mock", questions, rng)
        assert cycle == 1
        assert q.id in {x.id for x in questions}

    asyncio.run(scenario())


def test_users_are_independent():
    async def scenario():
        conn, questions, rng = FakeConn(), bank_of(4), random.Random(4)
        for _ in range(4):
            await ask(conn, 1, "mock", questions, rng)
        _, cycle = await pick_question(conn, 2, "mock", questions, rng)
        assert cycle == 1

    asyncio.run(scenario())


def test_least_covered_competency_first():
    """Из свободных выбирается наименее покрытая компетенция."""

    async def scenario():
        conn, rng = FakeConn(), random.Random(5)
        questions = [
            Question("a1", "a one", "alpha"),
            Question("a2", "a two", "alpha"),
            Question("b1", "b one", "beta"),
        ]
        await mark_asked(conn, 1, "mock", questions[0], 1)
        q, _ = await pick_question(conn, 1, "mock", questions, rng)
        assert q.competency == "beta"

    asyncio.run(scenario())


def test_mark_asked_is_idempotent():
    async def scenario():
        conn, questions = FakeConn(), bank_of(3)
        await mark_asked(conn, 1, "mock", questions[0], 1)
        await mark_asked(conn, 1, "mock", questions[0], 1)
        assert len(conn.rows) == 1

    asyncio.run(scenario())


def test_pick_does_not_write():
    """Выбор не пишет в БД: запись только после успешной отправки."""

    async def scenario():
        conn, questions, rng = FakeConn(), bank_of(3), random.Random(6)
        await pick_question(conn, 1, "mock", questions, rng)
        assert conn.rows == []

    asyncio.run(scenario())


def test_shipped_bank_is_valid_and_large_enough():
    """Реальный банк: id уникальны, вопросов заметно больше, чем дней в цикле."""
    questions = load_bank()
    assert len({q.id for q in questions}) == len(questions)
    assert len({q.text for q in questions}) == len(questions)
    assert len(questions) >= 60


def test_stable_ids_survive_bank_reorder():
    """История висит на id, а не на позиции: перестановка банка ничего не ломает."""

    async def scenario():
        conn, questions, rng = FakeConn(), bank_of(10), random.Random(7)
        for _ in range(4):
            await ask(conn, 1, "mock", questions, rng)
        used = {r["question_id"] for r in conn.rows}
        reordered = list(reversed(questions))
        for _ in range(6):
            q = await ask(conn, 1, "mock", reordered, rng)
            assert q.id not in used
            used.add(q.id)

    asyncio.run(scenario())


if __name__ == "__main__":  # pragma: no cover
    # Работает и под pytest, и как обычный скрипт — на сервере бота pytest может не стоять.
    failed = 0
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {exc!r}")
    raise SystemExit(1 if failed else 0)
