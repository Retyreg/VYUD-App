"""Prompts router — CRUD for reusable AI prompt templates."""

import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException
from jinja2 import TemplateSyntaxError
from services.prompt_renderer import render_prompt, list_variables
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")


def _service_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


class PromptCreate(BaseModel):
    name: str
    platform: Optional[str] = "all"
    content: str
    type: str = "post"  # "post" template or "author_style"
    goal: Optional[str] = None


class PromptUpdate(BaseModel):
    name: Optional[str] = None
    platform: Optional[str] = None
    content: Optional[str] = None
    type: Optional[str] = None
    goal: Optional[str] = None


@router.get("/", response_model=List[Dict[str, Any]])
async def list_prompts():
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers=_service_headers(),
                params={"order": "created_at.desc", "select": "id,name,type,platform,goal,content,is_default,is_system,created_at"},
            )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error("Error listing prompts: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/", response_model=Dict[str, Any], status_code=201)
async def create_prompt(data: PromptCreate):
    # Honour the prompt type ("post" vs "author_style") and optional goal sent
    # by the UI — hardcoding type="post" silently turned author styles into
    # post templates and dropped goal-based filtering.
    payload: Dict[str, Any] = {
        "name": data.name,
        "platform": data.platform,
        "content": data.content,
        "type": data.type,
    }
    if data.goal:
        payload["goal"] = data.goal
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers=_service_headers(),
                json=payload,
            )
        resp.raise_for_status()
        result = resp.json()
        return result[0] if isinstance(result, list) else result
    except Exception as e:
        logger.error("Error creating prompt: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{prompt_id}", response_model=Dict[str, Any])
async def update_prompt(prompt_id: str, data: PromptUpdate):
    payload = {k: v for k, v in data.model_dump().items() if v is not None}
    if not payload:
        raise HTTPException(status_code=400, detail="No fields to update")
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.patch(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers=_service_headers(),
                params={"id": f"eq.{prompt_id}"},
                json=payload,
            )
        resp.raise_for_status()
        result = resp.json()
        return result[0] if isinstance(result, list) and result else {"id": prompt_id}
    except Exception as e:
        logger.error("Error updating prompt: %s", e)
        raise HTTPException(status_code=500, detail=str(e))




class PromptPreviewRequest(BaseModel):
    template: str
    variables: dict = {}


@router.post("/preview")
async def preview_prompt(data: PromptPreviewRequest):
    """Render a prompt template with test variables and return the result."""
    try:
        rendered = render_prompt(data.template, data.variables)
        vars_found = list_variables(data.template)
        return {"rendered": rendered, "variables_found": vars_found}
    except TemplateSyntaxError as e:
        raise HTTPException(status_code=422, detail=f"Template syntax error: {e.message} (line {e.lineno})")

@router.delete("/{prompt_id}", status_code=204)
async def delete_prompt(prompt_id: str):
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{SUPABASE_URL}/rest/v1/prompts",
                headers=_service_headers(),
                params={"id": f"eq.{prompt_id}"},
            )
        resp.raise_for_status()
    except Exception as e:
        logger.error("Error deleting prompt: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
