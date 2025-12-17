from fastapi import FastAPI
from pydantic import BaseModel
import uuid
import time

app = FastAPI()

# Base de datos temporal (en memoria)
JOBS = {}

class JobCreate(BaseModel):
    user_id: int
    image_path: str
    prompt: str = ""

class JobUpdate(BaseModel):
    status: str
    result_video_path: str | None = None
    error: str | None = None

@app.post("/jobs")
def create_job(data: JobCreate):
    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "job_id": job_id,
        "user_id": data.user_id,
        "image_path": data.image_path,
        "prompt": data.prompt,
        "status": "queued",
        "created_at": time.time(),
        "result_video_path": None,
        "error": None,
    }
    return {"job_id": job_id}

@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return {"error": "job_not_found"}
    return job

@app.get("/jobs")
def list_jobs():
    return JOBS

@app.post("/jobs/{job_id}/update")
def update_job(job_id: str, data: JobUpdate):
    job = JOBS.get(job_id)
    if not job:
        return {"error": "job_not_found"}
    job["status"] = data.status
    job["result_video_path"] = data.result_video_path
    job["error"] = data.error
    return {"ok": True}
