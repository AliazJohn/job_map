from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
import uuid
from pathlib import Path

from tasks.ingest_resume import ingest_resume_task
from services.ingestion import store

router = APIRouter()

UPLOAD_DIR = Path(__file__).parents[3] / "data" / "resumes"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

@router.post("/", summary="Upload one or many Resumes (PDF/DOCX).")
async def upload_resumes(background_tasks: BackgroundTasks, files: list[UploadFile] = File(...)):
    uploaded_ids = []
    for file in files:
        if file.content_type not in ALLOWED_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported file type for {file.filename}")
        resume_id = str(uuid.uuid4())
        dest_path = UPLOAD_DIR / f"{resume_id}{Path(file.filename).suffix}"
        content = await file.read()
        with open(dest_path, "wb") as out:
            out.write(content)
        store.set_resume_status(resume_id, {"status": "queued", "skills_mapped": 0, "mappings": []})
        background_tasks.add_task(
            ingest_resume_task,
            resume_id=resume_id,
            file_path=str(dest_path),
            candidate_name=file.filename,
        )
        uploaded_ids.append({"resume_id": resume_id, "filename": file.filename})
    return {"uploaded": uploaded_ids, "status": "queued"}

@router.get("/{resume_id}/status", summary="Get ingestion status for a Resume")
async def resume_status(resume_id: str):
    status = store.get_resume_status(resume_id)
    if status is None:
        raise HTTPException(status_code=404, detail=f"Resume {resume_id} not found")
    return {"resume_id": resume_id, **status}
