"""
In-memory store for ingestion results.
Keyed by job_id / resume_id → {status, skills_mapped, mappings, error}
"""
from typing import Dict, Any

_job_store:    Dict[str, Dict[str, Any]] = {}
_resume_store: Dict[str, Dict[str, Any]] = {}


def set_job_status(job_id: str, data: Dict[str, Any]) -> None:
    _job_store[job_id] = data

def get_job_status(job_id: str) -> Dict[str, Any] | None:
    return _job_store.get(job_id)

def set_resume_status(resume_id: str, data: Dict[str, Any]) -> None:
    _resume_store[resume_id] = data

def get_resume_status(resume_id: str) -> Dict[str, Any] | None:
    return _resume_store.get(resume_id)
