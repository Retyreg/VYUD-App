import asyncio
import httpx
import os

SUPABASE_URL = "https://vdduyndldbetdhwtilks.supabase.co"
SERVICE_KEY = "sb_secret_WZpR-We9-t-ZI1U-T_4iWw_eNXYVl2r"

with open('/home/deploy/apps/publisher_app/backend/migrations/002_v3_monetization.sql', 'r') as f:
    sql = f.read()

async def run_migration():
    statements = [s.strip() for s in sql.split(';') if s.strip() and not s.strip().startswith('--')]
    
    async with httpx.AsyncClient(base_url=f'{SUPABASE_URL}/rest/v1', headers={
        'apikey': SERVICE_KEY,
        'Authorization': f'Bearer {SERVICE_KEY}',
        'Content-Type': 'application/json',
        'Prefer': 'return=minimal',
    }, timeout=30) as client:
        for i, stmt in enumerate(statements):
            if not stmt:
                continue
            try:
                resp = await client.post('/rpc/exec_sql', json={'sql': stmt})
                if resp.status_code >= 400:
                    print(f'Statement {i} failed ({resp.status_code}): {resp.text[:200]}')
                else:
                    print(f'Statement {i} OK')
            except Exception as e:
                print(f'Statement {i} error: {e}')
    print('Migration attempted')

asyncio.run(run_migration())
