#!/usr/bin/env python3
"""Generic migration runner for VYUD Publisher.

Usage: python apply_migration.py <path/to/migration.sql> [--print-only]

Tries to execute each top-level statement via the Supabase `exec_sql` RPC.
If the RPC is not installed in the project, prints the SQL and instructions
to run it in the Supabase SQL Editor instead (DDL is not possible over the
PostgREST API without the RPC).
Credentials are read from backend/.env (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY);
secrets are never printed.
"""
import asyncio
import os
import sys

import httpx

ENV_PATH = os.path.join(os.path.dirname(__file__), "..", ".env")


def load_env(path):
    env = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def split_statements(sql):
    """Split on ';' at top level, respecting $$ dollar-quoted blocks."""
    out, buf, in_dollar = [], [], False
    i = 0
    while i < len(sql):
        if not in_dollar and sql.startswith("$$", i):
            in_dollar = True
            buf.append("$$")
            i += 2
            continue
        if in_dollar and sql.startswith("$$", i):
            in_dollar = False
            buf.append("$$")
            i += 2
            continue
        ch = sql[i]
        if ch == ";" and not in_dollar:
            stmt = "".join(buf).strip()
            if stmt and not all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
                out.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


async def main():
    if len(sys.argv) < 2:
        print("Usage: apply_migration.py <migration.sql> [--print-only]")
        sys.exit(2)
    sql_path = sys.argv[1]
    print_only = "--print-only" in sys.argv
    with open(sql_path) as f:
        sql = f.read()

    if print_only:
        print(sql)
        return

    env = load_env(ENV_PATH)
    url = env.get("SUPABASE_URL", "").rstrip("/")
    key = env.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        print("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not found in backend/.env")
        sys.exit(1)

    statements = split_statements(sql)
    print(f"{len(statements)} statements")
    failed = 0
    async with httpx.AsyncClient(
        base_url=f"{url}/rest/v1",
        headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        timeout=30,
    ) as client:
        for i, stmt in enumerate(statements):
            try:
                resp = await client.post("/rpc/exec_sql", json={"sql": stmt})
            except Exception as e:
                print(f"  [{i}] error: {e}")
                failed += 1
                continue
            if resp.status_code >= 400:
                failed += 1
                body = resp.text[:200]
                if "Could not find the function" in body:
                    print("  RPC exec_sql is not installed in this Supabase project.")
                    print("  → Run this migration in Supabase Dashboard → SQL Editor,")
                    print(f"    file: {os.path.abspath(sql_path)}")
                    print("    (or create the exec_sql RPC, then re-run this script).")
                    sys.exit(3)
                print(f"  [{i}] failed ({resp.status_code}): {body}")
            else:
                print(f"  [{i}] OK")
    print("DONE" if not failed else f"FAILED statements: {failed}")


asyncio.run(main())
