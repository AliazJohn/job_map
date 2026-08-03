from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
import uuid
from pathlib import Path

from tasks.ingest_job import ingest_job_task
from services.ingestion import store

router = APIRouter()

UPLOAD_DIR = Path(__file__).parents[3] / "data" / "jobs"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

@router.post("/", summary="Upload a Job Description (PDF/DOCX)")
async def upload_job(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use PDF or DOCX.")
    job_id = str(uuid.uuid4())
    dest_path = UPLOAD_DIR / f"{job_id}{Path(file.filename).suffix}"
    content = await file.read()
    with open(dest_path, "wb") as out:
        out.write(content)
    store.set_job_status(job_id, {"status": "queued", "skills_mapped": 0, "mappings": []})
    background_tasks.add_task(ingest_job_task, job_id=job_id, file_path=str(dest_path), title=file.filename)
    return {"job_id": job_id, "status": "queued", "filename": file.filename}

@router.get("/{job_id}/status", summary="Get ingestion status for a Job")
async def job_status(job_id: str):
    status = store.get_job_status(job_id)
    if status is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return {"job_id": job_id, **status}
