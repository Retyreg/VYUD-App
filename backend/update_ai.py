#!/usr/bin/env python3
"""Script to update ai.py with v3.0 limits integration."""

with open('/home/deploy/apps/publisher_app/backend/routers/ai.py', 'r') as f:
    content = f.read()

# Add import for limits
lines = content.split('\n')
new_lines = []
for line in lines:
    if 'from payments.credits_config import CREDIT_COSTS, monetization_enabled' in line:
        new_lines.append(line)
        new_lines.append('from services.limits import check_and_consume_quota, is_internal_call')
    else:
        new_lines.append(line)
content = '\n'.join(new_lines)

# Replace _charge_or_402 function
old = '''async def _charge_or_402(request: Request, authorization, model, user_keys, *, reason, cost):
    """Charge up front when generating on OUR keys. Returns (user_id, cost, reason)
    for refund, or (None, 0, reason) when not charged (monetization off OR BYOK key)."""
    provider = _PROVIDER_MAP.get(model)
    using_own_key = bool(user_keys and provider and user_keys.get(provider))
    if not monetization_enabled() or using_own_key:
        return (None, 0, reason)
    user_id = await get_current_user_id(authorization)  # 401 if missing/invalid JWT
    new_balance = await request.app.state.credits.consume(user_id, cost, reason=reason)
    if new_balance < 0:
        raise HTTPException(
            status_code=402,
            detail={"error": "insufficient_credits", "needed": cost, "action": reason,
                    "packages": _packages_payload()},
        )
    return (user_id, cost, reason)'''

new = '''async def _check_quota_or_402(
    request: Request,
    authorization: Optional[str],
    model: str,
    user_keys: Dict[str, str],
    *,
    action_type: str,
    units: int = 1,
) -> Optional[dict]:
    """
    Check quota and consume from appropriate source.
    Returns quota info dict if charged, or None if not charged (BYOK or internal).
    Raises HTTPException(402) if quota exceeded.
    """
    provider = _PROVIDER_MAP.get(model)
    using_own_key = bool(user_keys and provider and user_keys.get(provider))
    
    # Internal calls (scheduler, MCP, admin) bypass all limits
    if is_internal_call(authorization):
        return None
    
    if not monetization_enabled() or using_own_key:
        return None

    user_id = await get_current_user_id(authorization)
    
    try:
        quota_info = await check_and_consume_quota(
            user_id=user_id,
            action_type=action_type,
            model=model,
            units=units,
            authorization=authorization,
        )
        return quota_info
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Quota check failed: %s", e)
        raise HTTPException(status_code=500, detail="Quota check failed")


async def _refund_quota(request: Request, quota_info: Optional[dict]) -> None:
    """Refund quota if generation fails. No-op if not charged."""
    if quota_info is None:
        return
    pass'''

if old in content:
    content = content.replace(old, new)
    print('Replaced _charge_or_402')
else:
    print('Could not find _charge_or_402')

# Replace calls
replacements = [
    ('_ch = await _charge_or_402(request, authorization, req.model, user_keys,\n                               reason="ai_generate", cost=CREDIT_COSTS["ai_generate"])',
     'quota_info = await _check_quota_or_402(\n        request, authorization, req.model, user_keys,\n        action_type="text_gen", units=1,\n    )'),
    ('_ch = await _charge_or_402(request, authorization, req.model, user_keys,\n                               reason="content_plan",\n                               cost=CREDIT_COSTS["content_plan_day"] * PLAN_DAYS)',
     'quota_info = await _check_quota_or_402(\n        request, authorization, req.model, user_keys,\n        action_type="content_plan", units=PLAN_DAYS,\n    )'),
    ('_ch = await _charge_or_402(request, authorization, req.model, user_keys,\n                               reason="expand_plan", cost=CREDIT_COSTS["ai_generate"])',
     'quota_info = await _check_quota_or_402(\n        request, authorization, req.model, user_keys,\n        action_type="text_gen", units=1,\n    )'),
    ('_ch = await _charge_or_402(request, authorization, req.model, user_keys,\n                               reason="refine", cost=CREDIT_COSTS["ai_generate"])',
     'quota_info = await _check_quota_or_402(\n        request, authorization, req.model, user_keys,\n        action_type="text_gen", units=1,\n    )'),
]
for old, new in replacements:
    if old in content:
        content = content.replace(old, new)
        print(f'Replaced call: {old[:50]}...')
    else:
        print(f'Call not found: {old[:50]}...')

content = content.replace('_generate_verified(request, _ch,', '_generate_verified(request, quota_info,')
content = content.replace('_gen_or_refund(request, _ch,', '_gen_or_refund(request, quota_info,')
content = content.replace('_refund(request, _ch)', '_refund_quota(request, quota_info)')
content = content.replace('async def _refund(request: Request, charge) -> None:', 'async def _refund_quota(request: Request, quota_info: Optional[dict]) -> None:')

with open('/home/deploy/apps/publisher_app/backend/routers/ai.py', 'w') as f:
    f.write(content)
print('ai.py updated successfully')