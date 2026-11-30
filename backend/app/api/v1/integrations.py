from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import HubSpotSync, Lead, QualificationJob
from app.services.hubspot import (
    HubSpotAPIError,
    HubSpotClient,
    HubSpotNotConfigured,
    lead_to_hubspot_properties,
)

router = APIRouter(prefix="/integrations", tags=["Integrations"])

@router.get("/hubspot/status")
def hubspot_status(db: Session = Depends(get_db)):
    rows = list(db.scalars(select(HubSpotSync)).all())
    return {
        "configured": bool(settings.HUBSPOT_ACCESS_TOKEN),
        "total": len(rows),
        "synced": sum(row.status == "synced" for row in rows),
        "failed": sum(row.status == "failed" for row in rows),
        "pending": sum(row.status == "pending" for row in rows),
    }

@router.get("/jobs")
def list_jobs(limit: int = 50, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    jobs = db.scalars(select(QualificationJob).order_by(QualificationJob.created_at.desc()).limit(limit)).all()
    leads = {str(lead.id): lead for lead in db.scalars(select(Lead).where(Lead.id.in_([j.lead_id for j in jobs]))).all()} if jobs else {}
    return [{
        "id": str(job.id), "lead_id": str(job.lead_id),
        "lead_name": " ".join(filter(None, [leads.get(str(job.lead_id)).first_name if leads.get(str(job.lead_id)) else None, leads.get(str(job.lead_id)).last_name if leads.get(str(job.lead_id)) else None])) or "Unknown lead",
        "request_id": job.request_id, "status": job.status, "attempt_count": job.attempt_count,
        "result_id": str(job.result_id) if job.result_id else None, "last_error": job.last_error,
        "created_at": job.created_at, "updated_at": job.updated_at, "completed_at": job.completed_at,
    } for job in jobs]

@router.post("/hubspot/leads/{lead_id}/sync")
def sync_lead_to_hubspot(lead_id: UUID, db: Session = Depends(get_db)):
    lead = db.scalar(select(Lead).where(Lead.id == lead_id).with_for_update())
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    row = db.scalar(select(HubSpotSync).where(HubSpotSync.lead_id == lead_id).with_for_update())
    if row is None:
        row = HubSpotSync(lead_id=lead_id, status="pending")
        db.add(row)
        try:
            db.commit()
            db.refresh(row)
        except IntegrityError:
            db.rollback()
            row = db.scalar(select(HubSpotSync).where(HubSpotSync.lead_id == lead_id).with_for_update())
            if row is None:
                raise
    try:
        client = HubSpotClient()
        contact_id = client.upsert_contact(lead_to_hubspot_properties(lead), row.hubspot_contact_id)
        row.hubspot_contact_id = contact_id
        row.status = "synced"
        row.last_error = None
        row.last_synced_at = datetime.now(timezone.utc)
        db.add(row)
        db.commit()
        db.refresh(row)
    except HubSpotNotConfigured as exc:
        row.status = "pending"
        row.last_error = str(exc)
        db.commit()
        raise HTTPException(status_code=503, detail=str(exc))
    except HubSpotAPIError as exc:
        row.status = "failed"
        row.last_error = str(exc)
        db.commit()
        raise HTTPException(status_code=502, detail="HubSpot sync failed. Check integration status for safe error details.")
    return {"lead_id": str(lead_id), "hubspot_contact_id": row.hubspot_contact_id, "status": row.status, "last_synced_at": row.last_synced_at}

@router.get("/hubspot/leads/{lead_id}")
def get_lead_hubspot_sync(lead_id: UUID, db: Session = Depends(get_db)):
    if db.get(Lead, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    row = db.scalar(select(HubSpotSync).where(HubSpotSync.lead_id == lead_id))
    if row is None:
        return {"lead_id": str(lead_id), "hubspot_contact_id": None, "status": "not_synced", "last_error": None, "last_synced_at": None}
    return {"lead_id": str(lead_id), "hubspot_contact_id": row.hubspot_contact_id, "status": row.status, "last_error": row.last_error, "last_synced_at": row.last_synced_at}
