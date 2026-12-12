"""Optional BYOK AI Analyst service grounded in any asset class's scanner, technicals, FA, or SEC text."""

from __future__ import annotations

import json
import httpx

from app.config import Settings
from app.models.ai import AnalystQueryRequest, AnalystQueryResponse


DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "gemini": "gemini-2.5-flash",
}


class MissingApiKeyError(ValueError):
    """Raised when no BYOK API key is provided in request, headers, or .env."""


def resolve_api_key(
    request_key: str | None,
    header_key: str | None,
    provider: str,
    settings: Settings,
) -> str:
    """Resolve optional BYOK API key without persisting or logging it."""
    env_map = {
        "openai": settings.openai_api_key,
        "anthropic": settings.anthropic_api_key,
        "gemini": settings.gemini_api_key,
    }
    for candidate in (request_key, header_key, env_map.get(provider)):
        if candidate and candidate.strip():
            return candidate.strip()
    raise MissingApiKeyError(
        f"No API key configured for provider '{provider}'. Supply a key in the AI Analyst sidebar or .env."
    )


def build_grounded_prompt(req: AnalystQueryRequest) -> tuple[str, str, list[str]]:
    """Build system and user prompts strictly grounded in active multi-market terminal context."""
    sources_used: list[str] = []
    sections: list[str] = [f"ACTIVE SYMBOL: {req.ticker.upper()} (CATEGORY: {req.category.upper()})"]

    if req.context.asset_profile:
        sources_used.append("asset_profile")
        sections.append(f"SCANNER & ASSET PROFILE:\n{json.dumps(req.context.asset_profile, indent=2)}")

    if req.context.quote:
        sources_used.append("quote")
        sections.append(f"QUOTE STATS:\n{json.dumps(req.context.quote, indent=2)}")

    if req.context.technicals:
        sources_used.append("technicals")
        sections.append(f"TECHNICAL INDICATORS:\n{json.dumps(req.context.technicals, indent=2)}")

    if req.context.fundamentals:
        sources_used.append("fundamentals")
        sections.append(f"FUNDAMENTALS:\n{json.dumps(req.context.fundamentals, indent=2)}")

    if req.context.sec_excerpt:
        sources_used.append("sec_excerpt")
        meta = json.dumps(req.context.sec_meta or {})
        sections.append(f"SEC FILING EXCERPT ({meta}):\n{req.context.sec_excerpt[:12000]}")

    if not sources_used:
        sources_used.append("none_attached")

    system_prompt = (
        "You are OpenDesk Terminal's concise multi-asset financial analyst assistant. "
        "Answer the user's question using ONLY the grounded terminal data supplied below. "
        "If specific numbers or facts are absent from the supplied context, state explicitly what is missing "
        "rather than fabricating figures. Keep responses crisp, structured, and terminal-friendly."
    )
    user_prompt = "\n\n".join(sections) + f"\n\nUSER QUESTION:\n{req.question}"
    return system_prompt, user_prompt, sources_used


async def query_byok_analyst(
    req: AnalystQueryRequest,
    *,
    header_api_key: str | None,
    settings: Settings,
) -> AnalystQueryResponse:
    """Dispatch a grounded query to the user-selected LLM provider using their BYOK key."""
    api_key = resolve_api_key(req.api_key, header_api_key, req.provider, settings)
    model = (req.model or DEFAULT_MODELS[req.provider]).strip()
    system_prompt, user_prompt, sources_used = build_grounded_prompt(req)

    async with httpx.AsyncClient(timeout=30.0) as client:
        if req.provider == "openai":
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            answer = data["choices"][0]["message"]["content"]

        elif req.provider == "anthropic":
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 1024,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            answer = "".join(
                block.get("text", "") for block in data.get("content", []) if block.get("type") == "text"
            )

        elif req.provider == "gemini":
            resp = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                params={"key": api_key},
                headers={"Content-Type": "application/json"},
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.2},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
            answer = "".join(p.get("text", "") for p in parts)

        else:
            raise ValueError(f"Unsupported provider: {req.provider}")

    return AnalystQueryResponse(
        answer=answer.strip(),
        provider=req.provider,
        model=model,
        context_sources_used=sources_used,
    )
