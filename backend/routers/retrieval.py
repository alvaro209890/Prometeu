"""Endpoints de diagnóstico da memória local do DigitalMind."""

from fastapi import APIRouter, Query

from retrieval import diagnostic, load_json
from settings import PROFILE_PATH

router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


@router.get("/test")
def test_retrieval(q: str = Query(..., min_length=1)):
    return diagnostic(q)


@router.get("/profile")
def profile_summary():
    profile = load_json(PROFILE_PATH)
    if not profile:
        return {"ok": False, "error": "Perfil local não encontrado. Rode `python ingest.py` no backend."}
    return {"ok": True, "profile": profile}
