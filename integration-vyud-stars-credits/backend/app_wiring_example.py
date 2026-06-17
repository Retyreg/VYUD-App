"""Copy these snippets into your existing FastAPI app (e.g. backend/main.py).

This file is illustrative — it is NOT meant to run on its own. It shows the two
edits needed: (1) create the services on startup, (2) include the router.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI

from credits import CreditsService
from telegram_stars import TelegramStars
from routes_credits import router as credits_router


# --- 1) Lifespan: create services once, close them on shutdown --------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.credits = CreditsService()
    app.state.stars = TelegramStars(app.state.credits)
    try:
        yield
    finally:
        await app.state.stars.close()
        await app.state.credits.close()


app = FastAPI(lifespan=lifespan)

# --- 2) Mount the credits + Telegram webhook routes -------------------------
app.include_router(credits_router)


# --- 3) Gate your existing paid endpoints -----------------------------------
# Add `Depends(require_credits("<action>"))` to the endpoints you want to charge.
# Example patch of your existing AI generation route:
#
#   from deps import require_credits
#
#   @app.post("/api/ai/generate-post")
#   async def generate_post(body: GenerateIn,
#                           hold = Depends(require_credits("ai_generate"))):
#       # ... your existing generation logic ...
#       # If this raises, the credit is auto-refunded.
#       return result
#
# Suggested mapping (costs live in credits_config.CREDIT_COSTS):
#   POST /api/ai/generate-post   -> require_credits("ai_generate")
#   POST /api/ai/content-plan    -> require_credits("content_plan_day")  # x days, see note
#   POST /api/posts/  (publish)  -> require_credits("publish")
#   POST /api/posts/  (schedule) -> require_credits("schedule")
#   POST /api/analytics/refresh  -> require_credits("analytics_refresh")
#
# Note on content-plan: it generates N days at once. To charge per day, call
# svc.consume(user_id, cost * days, reason="content_plan") inside the endpoint
# instead of the per-request dependency.
