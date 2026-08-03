import logging
from services.ingestion.graph_writer import add_resume_skills
from services.ingestion import store

logger = logging.getLogger("esco_platform")


def ingest_resume_task(resume_id: str, file_path: str, candidate_name: str = "") -> dict:
    """Background task: parse a resume, extract skills via LLM, map to ESCO, write to graph."""
    store.set_resume_status(resume_id, {"status": "processing", "skills_mapped": 0, "mappings": []})
    try:
        result = add_resume_skills(resume_id, file_path, candidate_name)
        logger.info("Resume %s ingested — %d extracted, %d ESCO-mapped",
                    resume_id, result['skills_extracted'], result['skills_mapped'])
        store.set_resume_status(resume_id, {
            "status": "processed",
            "skills_mapped": result["skills_mapped"],
            "skills_extracted": result["skills_extracted"],
            "mappings": result["mappings"],
        })
        return {"resume_id": resume_id, "status": "processed", "skills_mapped": result["skills_mapped"]}
    except Exception as exc:
        logger.error("Error ingesting resume %s: %s", resume_id, exc, exc_info=True)
        store.set_resume_status(resume_id, {"status": "error", "error": str(exc), "mappings": []})
        return {"resume_id": resume_id, "status": "error", "error": str(exc)}
