import logging
from services.ingestion.graph_writer import add_job_skills
from services.ingestion import store

logger = logging.getLogger("esco_platform")


def ingest_job_task(job_id: str, file_path: str, title: str = "") -> dict:
    """Background task: parse a JD, extract skills via LLM, map to ESCO, write to graph."""
    store.set_job_status(job_id, {"status": "processing", "skills_mapped": 0, "mappings": []})
    try:
        result = add_job_skills(job_id, file_path, title)
        logger.info("Job %s ingested — %d extracted, %d ESCO-mapped",
                    job_id, result['skills_extracted'], result['skills_mapped'])
        store.set_job_status(job_id, {
            "status": "processed",
            "skills_mapped": result["skills_mapped"],
            "skills_extracted": result["skills_extracted"],
            "mappings": result["mappings"],
        })
        return {"job_id": job_id, "status": "processed", "skills_mapped": result["skills_mapped"]}
    except Exception as exc:
        logger.error("Error ingesting job %s: %s", job_id, exc, exc_info=True)
        store.set_job_status(job_id, {"status": "error", "error": str(exc), "mappings": []})
        return {"job_id": job_id, "status": "error", "error": str(exc)}
