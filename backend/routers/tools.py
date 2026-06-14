"""Endpoints de ferramentas auxiliares do DigitalMind."""

from fastapi import APIRouter, Query

from web_search import search_web

router = APIRouter(prefix="/api/tools", tags=["tools"])


@router.get("/web-search")
async def web_search(q: str = Query(..., min_length=1), max_results: int = Query(5, ge=1, le=10)):
    results = await search_web(q, max_results=max_results)
    return {"query": q, "results": [result.__dict__ for result in results]}
