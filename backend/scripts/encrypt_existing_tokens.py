"""One-off: encrypt existing plaintext tokens in publisher_accounts at rest.

The app tolerates legacy plaintext via decrypt_or_plaintext(), so this is not
required for it to work — but run it once after deploying the encrypt-at-rest
change to actually encrypt the rows that predate it. Idempotent: rows already
encrypted (or empty) are skipped, so it's safe to run repeatedly.

Run on the SERVER, where ENCRYPTION_KEY + SUPABASE_SERVICE_KEY are set:

    cd /home/deploy/apps/publisher_app/backend
    source venv/bin/activate
    python -m scripts.encrypt_existing_tokens

Run it as the `deploy` user (`sudo -u deploy -i`), not root — the working tree
belongs to deploy and root-owned files there break the next deploy.
"""

import asyncio
import os

import httpx
from dotenv import load_dotenv

# Load backend/.env the same way the app does, so a manual run has the same
# SUPABASE_URL / SERVICE_KEY / ENCRYPTION_KEY the service uses.
load_dotenv()

from services.encryption import decrypt, encrypt

SUPABASE_URL = os.environ["SUPABASE_URL"]
SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]
_HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}


def _already_encrypted(value: str) -> bool:
    """True if value is empty or a valid Fernet ciphertext (nothing to do)."""
    if not value:
        return True
    try:
        decrypt(value)
        return True
    except Exception:
        return False


async def main() -> None:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts",
            headers=_HEADERS,
            params={"select": "id,token,refresh_token"},
        )
        resp.raise_for_status()
        rows = resp.json()

        changed = 0
        for row in rows:
            updates = {}
            if row.get("token") and not _already_encrypted(row["token"]):
                updates["token"] = encrypt(row["token"])
            if row.get("refresh_token") and not _already_encrypted(row["refresh_token"]):
                updates["refresh_token"] = encrypt(row["refresh_token"])
            if updates:
                patch = await client.patch(
                    f"{SUPABASE_URL}/rest/v1/publisher_accounts",
                    headers=_HEADERS,
                    params={"id": f"eq.{row['id']}"},
                    json=updates,
                )
                patch.raise_for_status()
                changed += 1

        print(f"Encrypted {changed} of {len(rows)} accounts (rest already encrypted/empty).")


if __name__ == "__main__":
    asyncio.run(main())
