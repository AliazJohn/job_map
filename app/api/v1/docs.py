from fastapi import APIRouter
from fastapi.responses import JSONResponse, RedirectResponse

router = APIRouter()


@router.get("/", summary="API Documentation Index")
async def docs_index():
    """Returns a summary of all available API endpoints and their purpose."""
    return JSONResponse(content={
        "platform": "ESCO Talent Intelligence Platform",
        "version": "0.1.0",
        "endpoints": {
            "jobs": {
                "POST /api/v1/jobs/": "Upload a job description (PDF/DOCX) for ingestion and skill extraction",
            },
            "resumes": {
                "POST /api/v1/resumes/": "Upload a candidate resume (PDF/DOCX) for ingestion and skill extraction",
            },
            "scoring": {
                "POST /api/v1/scoring/{job_id}/run": "Run graph-based candidate scoring for a given job",
                "GET  /api/v1/scoring/{job_id}/results": "Retrieve ranked candidate list for a job",
                "GET  /api/v1/scoring/{job_id}/explain/{resume_id}": "Explain the skill-graph matching path between a job and a resume",
            },
            "health": {
                "GET /api/v1/health": "Service health check and active graph backend info",
            },
            "docs": {
                "GET /api/v1/docs/": "This endpoint — API documentation index",
                "GET /api/v1/docs/schema": "ESCO skill-graph schema overview",
            },
        },
    })


@router.get("/schema", summary="ESCO Graph Schema Overview")
async def schema_overview():
    """Returns a description of the ESCO knowledge-graph node and edge types."""
    return JSONResponse(content={
        "node_types": {
            "Job": "A job posting with extracted skill requirements",
            "Resume": "A candidate resume with extracted skills",
            "Skill": "A canonical ESCO skill concept (mapped from free-text mentions)",
            "SkillGroup": "An ESCO skill group aggregating related skills",
            "Occupation": "An ESCO occupation linked to relevant skills",
        },
        "edge_types": {
            "REQUIRES": "Job → Skill — job requires this skill",
            "HAS_SKILL": "Resume → Skill — candidate possesses this skill",
            "BROADER": "Skill / SkillGroup → SkillGroup — ESCO taxonomy hierarchy",
            "RELATED_TO": "Skill ↔ Skill — lateral ESCO skill relationships",
            "ASSOCIATED_WITH": "Occupation ↔ Skill — ESCO occupation-skill associations",
        },
        "scoring": {
            "algorithm": "Weighted graph traversal (BFS/Dijkstra) over ESCO hierarchy",
            "output": "Ranked list of resumes with match score and explanation path",
        },
    })
