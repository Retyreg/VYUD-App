#!/usr/bin/env python3
"""Dump the system prompts from Supabase into prompts/_archive/.

The prompts are production behaviour that lives only in the database, which
makes rollback and before/after comparison impossible and leaves nothing to
rebuild from when the model changes. Run this after editing any system prompt
so git keeps a copy.

    SUPABASE_URL=... SUPABASE_SERVICE_KEY=... python3 scripts/export_system_prompts.py

Writes prompts/_archive/<date>_system_prompts_snapshot.md and one .txt per
prompt under prompts/_archive/prompts/, so a single prompt can be diffed
without reading the whole snapshot.
"""

import os
import re
import sys
from datetime import date, timezone, datetime
from pathlib import Path

import httpx

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ.get("SUPABASE_KEY", "")

ARCHIVE = Path(__file__).resolve().parent.parent / "prompts" / "_archive"


def slugify(value: str) -> str:
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE).strip().lower()
    return re.sub(r"[\s_]+", "-", value) or "prompt"


def fetch_prompts() -> list:
    if not SUPABASE_URL or not SUPABASE_KEY:
        sys.exit("SUPABASE_URL and SUPABASE_SERVICE_KEY (or SUPABASE_KEY) must be set")
    resp = httpx.get(
        f"{SUPABASE_URL}/rest/v1/prompts",
        headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}"},
        params={
            "is_system": "eq.true",
            "select": "id,name,type,platform,goal,is_default,content,created_at",
            "order": "type,platform,goal",
        },
        timeout=30.0,
    )
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    prompts = fetch_prompts()
    stamp = date.today().isoformat()
    (ARCHIVE / "prompts").mkdir(parents=True, exist_ok=True)

    lines = [
        f"# Снимок системных промтов — {stamp}",
        "",
        f"Выгружено из `{SUPABASE_URL}`, таблица `prompts`, `is_system = true`. "
        f"Всего: {len(prompts)}.",
        f"Сгенерировано `scripts/export_system_prompts.py` "
        f"({datetime.now(timezone.utc).isoformat(timespec='seconds')}).",
        "",
    ]

    current_type = None
    for p in prompts:
        if p["type"] != current_type:
            current_type = p["type"]
            lines += ["---", "", f"## {current_type}", ""]

        header = f"### {p['name']} — `{p['id']}`"
        meta = [f"platform={p.get('platform')}", f"goal={p.get('goal')}"]
        if p.get("is_default"):
            meta.append("is_default=true")
        lines += [f"{header} — {', '.join(meta)}", "", "```", p["content"], "```", ""]

        slug = f"{p['type']}_{p.get('platform') or 'none'}_{slugify(p['name'])}.txt"
        (ARCHIVE / "prompts" / slug).write_text(p["content"], encoding="utf-8")

    out = ARCHIVE / f"{stamp}_system_prompts_snapshot.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out} ({len(prompts)} prompts) and {len(prompts)} files in {ARCHIVE / 'prompts'}")


if __name__ == "__main__":
    main()
