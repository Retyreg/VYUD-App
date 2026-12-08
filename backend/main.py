import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# httpx logs every request line at INFO, including the full URL. The Telegram
# Bot API carries the bot token in the URL path (/bot<token>/method), so those
# INFO lines would leak the token straight into journald. Quiet httpx (and its
# httpcore backend) to WARNING so secrets never reach the logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:3000,https://publisher.vyud.tech"
    ).split(",")
    if o.strip()
]
if not ALLOWED_ORIGINS:
    logger.warning("ALLOWED_ORIGINS is empty — defaulting to localhost:3000")
    ALLOWED_ORIGINS = ["http://localhost:3000"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    from services.scheduler import start_scheduler, stop_scheduler
    from payments.credits import CreditsService
    from payments.telegram_stars import TelegramStars
    from services.billing import BillingService

    logger.info("Starting VYUD Publisher API v3.0.0")
    await start_scheduler()
    # Monetization (Telegram Stars credits). Charged only when generating on OUR
    # keys (user has no BYOK key for the model's provider). See routers/ai.py.
    app.state.credits = CreditsService()
    app.state.stars = TelegramStars(app.state.credits)
    app.state.billing = BillingService(app.state.credits)

    # Register the Telegram webhook on startup so a token rotation or redeploy
    # never silently leaves the bot unreachable. No-op when unconfigured; on a
    # bad/revoked token this surfaces a warning in the logs (instead of the bot
    # going quiet with no trace). Never blocks startup.
    webhook_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET")
    public_base_url = os.getenv("PUBLIC_BASE_URL", "https://publisher.vyud.tech")
    if webhook_secret and public_base_url:
        try:
            await app.state.stars.set_webhook(public_base_url, webhook_secret)
            logger.info(
                "Telegram webhook registered at %s/api/telegram/webhook",
                public_base_url.rstrip("/"),
            )
        except Exception as e:
            logger.warning("Failed to register Telegram webhook on startup: %s", e)
    else:
        logger.info("Telegram webhook auto-registration skipped (TELEGRAM_WEBHOOK_SECRET unset)")

    yield
    await app.state.billing.close()
    await app.state.stars.close()
    await app.state.credits.close()
    await stop_scheduler()
    logger.info("VYUD Publisher API stopped")


app = FastAPI(title="VYUD Publisher API", version="3.0.0", lifespan=lifespan)

# Backstop so any unhandled exception returns a generic body (not a raw
# str(e)/traceback) while the full error is logged server-side.
from errors import register_exception_handlers  # noqa: E402

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from routers import accounts, admin, ai, analytics, api_keys, auth, billing, dzen, media, posts, prompts, public_api, reels  # noqa: E402 — env must be loaded first via load_dotenv() above
from payments.routes_credits import router as credits_router  # noqa: E402

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(posts.router, prefix="/api/posts", tags=["posts"])
app.include_router(accounts.router, prefix="/api/accounts", tags=["accounts"])
app.include_router(ai.router, prefix="/api/ai", tags=["ai"])
app.include_router(prompts.router, prefix="/api/prompts", tags=["prompts"])
app.include_router(api_keys.router, prefix="/api/api-keys", tags=["api-keys"])
app.include_router(media.router, prefix="/api/media", tags=["media"])
app.include_router(reels.router, prefix="/api/reels", tags=["reels"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
# Публичные: RSS-лента для Дзена (доступ по токену в URL) и страница публикации.
app.include_router(dzen.router, prefix="/api/dzen", tags=["dzen"])
app.include_router(credits_router)  # /api/credits/* + /api/telegram/webhook
app.include_router(billing.router)  # /api/billing/*
from routers.web_billing import router as web_billing_router  # noqa: E402
app.include_router(web_billing_router)  # /api/billing/web/*, /request-invoice
# Public REST API (/v1) — X-API-Key auth for external integrations (N8N/Make).
# A separate prefix on purpose: /v1 reads API keys, /api reads JWT sessions.
app.include_router(public_api.router, prefix="/v1", tags=["public-api"])



@app.get("/health")
async def health():
    return {"status": "ok", "version": "3.0.0"}