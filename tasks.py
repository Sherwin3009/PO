import os
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv
from celery import Celery

from database import SessionLocal, POTracking, EmailTracking, VendorMemory
from extractor import extract_po_with_gemini

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))

celery_app = Celery("po_tasks", broker=REDIS_URL, backend=REDIS_URL)


def send_batch_summary_email(batch_id: str, db):
    records = db.query(POTracking).filter(POTracking.batch_id == batch_id).all()
    approved = sum(1 for r in records if r.status == "AUTO_APPROVED")
    review = sum(1 for r in records if r.status == "NEEDS_REVIEW")
    failed = sum(1 for r in records if r.status == "FAILED")

    body = (
        f"Batch ID: {batch_id}\n"
        f"Total Files: {len(records)}\n"
        f"Auto-Approved: {approved}\n"
        f"Needs Human Review: {review}\n"
        f"Failed: {failed}\n\n"
        f"Open the HITL Portal to review exceptions: http://localhost:5173\n"
    )

    msg = MIMEText(body)
    msg["Subject"] = f"[PO Auto-Heal] Batch {batch_id} Complete ({review} need review)"
    msg["From"] = "noreply@po-auto-heal.local"
    msg["To"] = "accounts@company.local"

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.send_message(msg)
    except Exception as exc:
        print(f"Mailpit send failed (is mailpit running?): {exc}")


@celery_app.task(name="process_po_task")
def process_po_task(po_id: int):
    db = SessionLocal()
    try:
        record = db.query(POTracking).filter(POTracking.id == po_id).first()
        if not record:
            return

        record.status = "PROCESSING"
        db.commit()

        # Load any saved vendor memory hints so Gemini self-heals known quirks
        memories = db.query(VendorMemory).all()
        vendor_hint = "\n".join(
            f"- {m.vendor_name}: {m.correction_notes}" for m in memories
        ) or None

        extracted, error = extract_po_with_gemini(record.file_path, vendor_hint)

        if extracted:
            record.extracted_json = extracted
            record.vendor_name = extracted.get("vendor_name")
            record.po_number = extracted.get("po_number")

        if error:
            record.status = "NEEDS_REVIEW" if extracted else "FAILED"
            record.error_message = error
        else:
            record.status = "AUTO_APPROVED"
            record.error_message = None

        db.commit()

        # Update batch progress and trigger Mailpit summary email when done
        batch = (
            db.query(EmailTracking)
            .filter(EmailTracking.batch_id == record.batch_id)
            .first()
        )
        if batch:
            batch.processed_files += 1
            if batch.processed_files >= batch.total_files and batch.email_sent == "NO":
                send_batch_summary_email(batch.batch_id, db)
                batch.email_sent = "YES"
            db.commit()
    finally:
        db.close()