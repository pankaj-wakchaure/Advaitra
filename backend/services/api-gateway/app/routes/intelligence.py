from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.stock_intelligence import research_stock

router = APIRouter(prefix="/intelligence", tags=["stock intelligence"])


class ResearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=100)
    refresh: bool = False


@router.post("/research")
async def stock_research(request: ResearchRequest):
    try:
        return await research_stock(request.query, refresh=request.refresh)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Stock research request failed: {exc}") from exc
