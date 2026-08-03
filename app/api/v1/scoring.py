from fastapi import APIRouter, HTTPException
from typing import List, Dict

from services.scoring.matcher import ScoringEngine

router = APIRouter()

# Lazy singleton — instantiated on first request, not at import time
_scoring_engine: ScoringEngine | None = None

def _engine() -> ScoringEngine:
    global _scoring_engine
    if _scoring_engine is None:
        _scoring_engine = ScoringEngine()
    return _scoring_engine


@router.post("/{job_id}/run", summary="Run scoring for a Job against all uploaded resumes")
async def run_scoring(job_id: str):
    try:
        results = _engine().score_job(job_id)
        return {
            "job_id":          job_id,
            "status":          "completed",
            "candidate_count": len(results),
            "results":         results,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{job_id}/results", summary="Get ranked candidate list for a Job")
async def get_results(job_id: str) -> List[Dict]:
    try:
        return _engine().score_job(job_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{job_id}/explain/{resume_id}", summary="Explain the match between a Job and a Resume")
async def explain(job_id: str, resume_id: str) -> Dict:
    explanation = _engine().explain_match(job_id, resume_id)
    return explanation
