"""One-off: publish a real test post to the OK.ru group via OKProvider.

This is the actual correctness check for the OK integration — the _sign unit
tests (tests/test_ok_provider.py) only prove the signature is stable, not
that it matches OK's real fb.do algorithm. This script needs a live,
already-connected OK account (see backend/OK_SETUP.md) and cannot run in CI.

Run on the SERVER (or locally with the prod .env), after connecting an OK
account through Settings (OAuth or manual paste):

    cd /home/deploy/apps/publisher_app/backend
    source venv/bin/activate
    python -m scripts.ok_smoketest                    # text-only
    python -m scripts.ok_smoketest --image-url <url>  # text + photo

NOTE: this checks the PROVIDER path only — it calls OKProvider directly and
never touches the posts table, so a pass here does NOT prove the scheduler
writes status=published / platform_post_id. After this passes, schedule a
real post through the app and verify that row in the DB. That two-step is
deliberate: VK once looked healthy at this layer while nothing reached the
wall for a month.

By default it looks up the OK account already stored in publisher_accounts
(errors out if there's none or more than one — pass --account-id to pick a
specific row). It does NOT go through the scheduler's token-refresh step, so
if the stored access_token is already stale you'll see an OK auth error —
that's expected; reconnect the account via OAuth to get a fresh one first.
"""

import argparse
import asyncio
import os
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()

from services.providers.ok import OKProvider  # noqa: E402

SUPABASE_URL = os.environ["SUPABASE_URL"]
SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]
_HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
}


async def _fetch_ok_account(account_id: str | None) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        params = {"platform": "eq.ok"}
        if account_id:
            params["id"] = f"eq.{account_id}"
        resp = await client.get(
            f"{SUPABASE_URL}/rest/v1/publisher_accounts", headers=_HEADERS, params=params
        )
        resp.raise_for_status()
        rows = resp.json()

    if not rows:
        sys.exit("No OK account found in publisher_accounts. Connect one via Settings first.")
    if len(rows) > 1 and not account_id:
        ids = ", ".join(r["id"] for r in rows)
        sys.exit(f"Multiple OK accounts found — pass --account-id one of: {ids}")
    return rows[0]


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-id", help="publisher_accounts.id to use (default: the only OK row)")
    parser.add_argument("--image-url", help="Public image URL to attach (omit for text-only)")
    parser.add_argument(
        "--text",
        default="VYUD Publisher → OK, тест интеграции ✅",
        help="Post text (default matches the OK_SETUP.md smoke test)",
    )
    args = parser.parse_args()

    account = await _fetch_ok_account(args.account_id)
    provider = OKProvider.from_account(account)

    ok, err = await provider.validate()
    if not ok:
        sys.exit(f"Account failed validate() before posting: {err}")

    result = await provider.publish(args.text, image_url=args.image_url)

    # A missing topic_id means OK accepted the call but we have no proof a post
    # exists — treat that as FAILURE, not success. Exiting 0 here with
    # "topic_id=None" is exactly how the VK breakage stayed invisible: the call
    # looked fine, the wall stayed empty. Never report success without an id.
    if not result.platform_post_id:
        sys.exit(
            "FAILED: OK returned no topic_id — the post is NOT confirmed. "
            f"Raw response: {result.raw!r}"
        )

    print(f"OK: published, topic_id={result.platform_post_id}")
    print(f"Verify the post is really on the wall: https://ok.ru/group/{account['channel_id']}")
    print(
        "NOT DONE YET: this only proves the provider works. Now schedule a post "
        "through the app and confirm status=published + platform_post_id in the DB."
    )


if __name__ == "__main__":
    asyncio.run(main())
