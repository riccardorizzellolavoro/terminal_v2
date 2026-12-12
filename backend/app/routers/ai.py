"""Optional BYOK AI Analyst endpoint."""

from fastapi import APIRouter, Header, HTTPException, Request
import httpx

from app.models.ai import AnalystQueryRequest, AnalystQueryResponse
from app.services.ai_analyst import MissingApiKeyError, query_byok_analyst


router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/analyze", response_model=AnalystQueryResponse)
async def analyze_with_byok_ai(
    body: AnalystQueryRequest,
    request: Request,
    x_opendesk_ai_key: str | None = Header(default=None),
) -> AnalystQueryResponse:
    settings = request.app.state.settings
    try:
        return await query_byok_analyst(
            body,
            header_api_key=x_opendesk_ai_key,
            settings=settings,
        )
    except MissingApiKeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Upstream AI provider returned HTTP {exc.response.status_code}",
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc
