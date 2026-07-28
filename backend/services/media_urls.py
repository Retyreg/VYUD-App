"""Where a post's media is allowed to come from.

Shared by the API boundary (routers/posts.py) and the point a request
actually leaves the process (services/providers/*), so both apply the same
rule to the same normalised string.
"""

import os

import httpx

# The bucket routers/media.py uploads into.
MEDIA_BUCKET = "post-media"


def _public_prefix() -> str:
    """Read SUPABASE_URL at call time — main.py loads .env after import."""
    base = os.getenv("SUPABASE_URL") or ""
    return f"{base}/storage/v1/object/public/{MEDIA_BUCKET}/" if base else ""


def is_own_media_url(url: object) -> bool:
    """True only for a public URL inside our own storage bucket.

    Providers fetch attachment URLs server-side at publish time, so an
    arbitrary URL would make the publisher an SSRF probe whose response gets
    re-uploaded into a channel. Everything legitimate comes from
    POST /api/media/upload-document, which returns exactly this prefix.

    The comparison is against the *normalised* URL, because httpx collapses
    ``..`` segments when it builds the request — a raw string starting with
    the right prefix can still be requested as an entirely different path
    (``…/post-media/../../rest/v1/…``). Checking the raw string would
    validate one URL and fetch another.
    """
    prefix = _public_prefix()
    raw = str(url or "")
    if not prefix or not raw.startswith(("http://", "https://")):
        return False
    try:
        normalised = str(httpx.URL(raw))
    except Exception:
        return False
    return normalised.startswith(prefix)
