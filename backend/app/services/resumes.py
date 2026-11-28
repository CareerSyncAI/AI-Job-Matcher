from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Resume
from app.models.enums import AttentionReason, ProcessingStatus
from app.services.storage import read_validated_upload, store_upload


class ResumeService:
    @staticmethod
    async def ingest(db: Session, *, upload: UploadFile, job_id=None, candidate_id=None) -> Resume:
        filename, mime_type, payload, extension = await read_validated_upload(upload)
        import hashlib

        digest = hashlib.sha256(payload).hexdigest()
        duplicate = None
        if job_id is not None:
            duplicate = (
                db.query(Resume)
                .filter(Resume.ingestion_job_id == job_id, Resume.sha256 == digest)
                .one_or_none()
            )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An identical file was already uploaded to this job.",
            )
        upload_id = uuid4()
        stored = store_upload(payload, extension, upload_id)
        resume = Resume(
            id=upload_id,
            ingestion_job_id=job_id,
            candidate_id=candidate_id,
            original_filename=filename,
            storage_key=stored.storage_key,
            mime_type=mime_type,
            byte_size=len(payload),
            sha256=digest,
            processing_status=ProcessingStatus.QUEUED,
        )
        db.add(resume)
        try:
            db.flush()
        except IntegrityError as error:
            db.rollback()
            ResumeService.delete_storage_key(stored.storage_key, db=db)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate resume upload.") from error
        except Exception:
            db.rollback()
            ResumeService.delete_storage_key(stored.storage_key, db=db)
            raise

        return resume

    @staticmethod
    def enqueue_worker(resume_id: UUID, *, db: Session) -> bool:
        """Dispatch Celery task strictly after database transaction commit."""
        if not get_settings().enable_worker:
            return False

        from app.workers.tasks import process_resume

        try:
            process_resume.delay(str(resume_id))  # pyright: ignore[reportFunctionMemberAccess]
            return True
        except Exception as exc:
            import logging

            logger = logging.getLogger(__name__)
            logger.error("Failed to enqueue resume %s for worker execution: %s", resume_id, exc)
            try:
                resume = db.get(Resume, resume_id)
                if resume and resume.processing_status is ProcessingStatus.QUEUED:
                    resume.processing_status = ProcessingStatus.NEEDS_ATTENTION
                    resume.needs_attention_reason = AttentionReason.ANALYSIS_FAILED
                    db.commit()
            except Exception:
                db.rollback()
                logger.exception("Could not persist worker enqueue failure for resume %s", resume_id)
            return False

    @staticmethod
    async def ingest_for_job(db: Session, *, job_id, upload: UploadFile) -> Resume:
        return await ResumeService.ingest(db, job_id=job_id, upload=upload)

    @staticmethod
    def recover_stale_processing(db: Session, timeout_seconds: int = 300) -> int:
        """Recovers any abandoned resumes stuck in PROCESSING state beyond timeout_seconds."""
        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=timeout_seconds)
        result = db.execute(
            update(Resume)
            .where(
                Resume.processing_status == ProcessingStatus.PROCESSING,
                Resume.updated_at < cutoff,
            )
            .values(
                processing_status=ProcessingStatus.NEEDS_ATTENTION,
                needs_attention_reason=AttentionReason.ANALYSIS_FAILED,
                updated_at=now,
            )
            .execution_options(synchronize_session=False)
        )
        if (result.rowcount or 0) > 0:
            db.commit()
            db.expire_all()
        return int(result.rowcount or 0)

    @staticmethod
    def delete_storage_key(storage_key: str, db: Session | None = None) -> bool:
        """Safely delete an uncommitted or orphaned stored file.

        Guarantees that a file currently referenced by a committed database record is not deleted.
        If a database session is provided, it verifies against the database; if the session is in
        an unrolled-back error state, it rolls back and verifies safely. If verification cannot
        succeed due to a database exception, deletion is refused.
        """
        if not storage_key:
            return False

        if db is not None:
            try:
                referenced = db.query(Resume).filter(Resume.storage_key == storage_key).first()
                if referenced is not None:
                    return False
            except Exception:
                try:
                    db.rollback()
                    referenced = db.query(Resume).filter(Resume.storage_key == storage_key).first()
                    if referenced is not None:
                        return False
                except Exception:
                    return False

        from app.services.storage import delete_file

        return delete_file(storage_key)
