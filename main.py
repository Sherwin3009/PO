import os
import uuid
import hashlib
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import SessionLocal, POTracking, EmailTracking, VendorMemory, init_db
from tasks import process_po_task

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage")
os.makedirs(STORAGE_DIR, exist_ok=True)

init_db()

app = FastAPI(title="PO Auto-Heal API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ResolvePayload(BaseModel):
    extracted_json: Dict[str, Any]
    correction_notes: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
async def upload_pos(
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    batch_id = f"BATCH-{uuid.uuid4().hex[:8].upper()}"
    queued = []
    skipped = []

    for file in files:
        content = await file.read()
        file_hash = hashlib.sha256(content).hexdigest()

        existing = db.query(POTracking).filter(POTracking.file_hash == file_hash).first()
        if existing:
            skipped.append({"filename": file.filename, "reason": "Duplicate file"})
            continue

        safe_name = f"{file_hash[:12]}_{file.filename}"
        file_path = os.path.join(STORAGE_DIR, safe_name)
        with open(file_path, "wb") as f:
            f.write(content)

        record = POTracking(
            batch_id=batch_id,
            filename=file.filename,
            file_hash=file_hash,
            file_path=file_path,
            status="PENDING",
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        queued.append(record)

    if queued:
        batch = EmailTracking(
            batch_id=batch_id,
            total_files=len(queued),
            processed_files=0,
            email_sent="NO",
        )
        db.add(batch)
        db.commit()

        for rec in queued:
            process_po_task.delay(rec.id)

    return {
        "batch_id": batch_id,
        "queued_count": len(queued),
        "skipped": skipped,
    }


@app.get("/pos")
def list_pos(db: Session = Depends(get_db)):
    records = db.query(POTracking).order_by(POTracking.id.desc()).all()
    return [
        {
            "id": r.id,
            "batch_id": r.batch_id,
            "filename": r.filename,
            "status": r.status,
            "vendor_name": r.vendor_name,
            "po_number": r.po_number,
            "extracted_json": r.extracted_json,
            "error_message": r.error_message,
            "created_at": r.created_at,
        }
        for r in records
    ]


@app.get("/pos/{po_id}/pdf")
def get_po_pdf(po_id: int, db: Session = Depends(get_db)):
    record = db.query(POTracking).filter(POTracking.id == po_id).first()
    if not record or not os.path.exists(record.file_path):
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(record.file_path, media_type="application/pdf")


@app.post("/pos/{po_id}/resolve")
def resolve_po(
    po_id: int,
    payload: ResolvePayload,
    db: Session = Depends(get_db),
):
    record = db.query(POTracking).filter(POTracking.id == po_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="PO not found")

    record.extracted_json = payload.extracted_json
    record.vendor_name = payload.extracted_json.get("vendor_name", record.vendor_name)
    record.po_number = payload.extracted_json.get("po_number", record.po_number)
    record.status = "APPROVED_BY_HUMAN"
    record.error_message = None

    if payload.correction_notes and record.vendor_name:
        memory = (
            db.query(VendorMemory)
            .filter(VendorMemory.vendor_name == record.vendor_name)
            .first()
        )
        if memory:
            memory.correction_notes = payload.correction_notes
            memory.sample_json = payload.extracted_json
        else:
            db.add(
                VendorMemory(
                    vendor_name=record.vendor_name,
                    correction_notes=payload.correction_notes,
                    sample_json=payload.extracted_json,
                )
            )

    db.commit()
    return {"status": "APPROVED_BY_HUMAN", "po_id": po_id}