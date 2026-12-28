import asyncio
import sys
import httpx
import os

SUPABASE_URL = os.getenv('SUPABASE_URL')
SERVICE_KEY = os.getenv('SUPABASE_SERVICE_KEY') or os.getenv('SUPABASE_SECRET_KEY')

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

if not SUPABASE_URL:
    sys.exit('Error: SUPABASE_URL is not set')
if not SERVICE_KEY:
    sys.exit('Error: SUPABASE_SERVICE_KEY (or SUPABASE_SECRET_KEY) is not set')

asyncio.run(run_migration())
