from __future__ import annotations

import asyncio
import logging
import uuid
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from beatbuddy.orchestrator import Orchestrator, STAGE_SEQUENCE
from beatbuddy.models import SongJob, ArtifactRecord, StageStatus
from beatbuddy.store import load_job, load_artifact, job_root, ensure_dir

# --- Path Resolution for Bundled App ---
if getattr(sys, 'frozen', False):
    # Running in a bundle (PyInstaller)
    PROJECT_ROOT = Path(sys._MEIPASS)
    DATA_ROOT = Path(os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))) / 'BeatBuddyV3'
else:
    # Running in normal python environment
    PROJECT_ROOT = Path.cwd()
    DATA_ROOT = PROJECT_ROOT / 'work'

WORK_DIR = DATA_ROOT / 'jobs'
ensure_dir(WORK_DIR)

class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    progress_pct: float
    current_stage: str | None = None
    stages: Dict[str, StageStatus]

app = FastAPI(title='BeatBuddy Pipeline V3 API')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

orchestrator = Orchestrator(project_root=PROJECT_ROOT)
# Important: Override default storage behavior to use DATA_ROOT
os.environ['BEATBUDDY_WORK_DIR'] = str(WORK_DIR)

app.mount('/artifacts', StaticFiles(directory=str(WORK_DIR)), name='artifacts')

active_jobs: Dict[str, asyncio.Task] = {}

async def run_pipeline_task(job: SongJob):
    try: await orchestrator.run_job_async(job)
    except Exception as e: logging.error(f'Job {job.id} failed: {e}')
    finally: active_jobs.pop(job.id, None)

@app.get('/health')
async def health_check(): return {'status': 'online', 'version': '3.0.0'}

@app.post('/jobs', response_model=Dict[str, str])
async def create_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    target_bpm: float | None = None,
    drumset_preset: str = 'Standard',
    export_mode: str = 'multi-part',
    humanize: bool = True,
    humanize_strength: float = 0.5,
    openai_enabled: bool = True
):
    uploads_dir = DATA_ROOT / 'uploads'
    ensure_dir(uploads_dir)
    input_path = uploads_dir / file.filename
    with input_path.open('wb') as buffer: buffer.write(await file.read())

    unique_id = f'{Path(file.filename).stem}-{uuid.uuid4().hex[:4]}'
    # The orchestrator will use job_root(project_root, id) which usually appends /work/jobs
    # We need to ensure store.py respects our custom DATA_ROOT
    job = orchestrator.create_job(
        input_path=input_path,
        job_id=unique_id,
        target_bpm=target_bpm,
        drumset_preset=drumset_preset,
        export_mode=export_mode,
        humanize=humanize,
        humanize_strength=humanize_strength,
        openai_enabled=openai_enabled
    )
    task = asyncio.create_task(run_pipeline_task(job))
    active_jobs[job.id] = task
    return {'job_id': job.id}

@app.get('/jobs', response_model=List[Dict[str, Any]])
async def list_jobs():
    if not WORK_DIR.exists(): return []
    results = []
    for path in sorted(WORK_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if path.is_dir() and (path / 'song_job.json').exists():
            try:
                job = load_job(PROJECT_ROOT, path.name)
                results.append({'id': job.id, 'created_at': job.created_at, 'input': Path(job.input_path).name})
            except Exception: continue
    return results[:20]

@app.get('/jobs/{job_id}', response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    try: job = load_job(PROJECT_ROOT, job_id)
    except Exception: raise HTTPException(status_code=404, detail='Job not found')
    stages_status = {}
    current_stage = None
    completed_count = 0
    for stage in STAGE_SEQUENCE:
        record = load_artifact(PROJECT_ROOT, job_id, stage)
        status = record.status if record else 'pending'
        stages_status[stage] = status
        if status in ('success', 'skipped'): completed_count += 1
        elif status == 'running': current_stage = stage
    progress = (completed_count / len(STAGE_SEQUENCE)) * 100
    overall_status = 'running' if job_id in active_jobs else 'completed'
    if any(s == 'failed' for s in stages_status.values()): overall_status = 'failed'
    return JobStatusResponse(job_id=job_id, status=overall_status, progress_pct=round(progress, 1), current_stage=current_stage, stages=stages_status)

@app.websocket('/jobs/{job_id}/logs')
async def websocket_logs(websocket: WebSocket, job_id: str):
    await websocket.accept()
    # Note: job_root currently hardcodes project_root / 'work' / 'jobs'
    # We might need to ensure this matches our DATA_ROOT
    log_file = WORK_DIR / job_id / f'{job_id}.log'
    try:
        if log_file.exists():
            initial_logs = await asyncio.to_thread(log_file.read_text, encoding='utf-8')
            for line in initial_logs.splitlines(): await websocket.send_text(line)
        last_size = log_file.stat().st_size if log_file.exists() else 0
        while True:
            if not log_file.exists():
                await asyncio.sleep(1)
                continue
            current_size = log_file.stat().st_size
            if current_size > last_size:
                def read_chunk(p, start):
                    with p.open('r') as f:
                        f.seek(start)
                        return f.read()
                chunk = await asyncio.to_thread(read_chunk, log_file, last_size)
                for line in chunk.splitlines():
                    if line.strip(): await websocket.send_text(line.strip())
                last_size = current_size
            await asyncio.sleep(0.5)
    except WebSocketDisconnect: pass
    except Exception as e:
        await websocket.send_text(f'Error: {e}')
        await websocket.close()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000)
