import hashlib
import json
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    Response,
    status,
)
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import (
    ICPProfile,
    Lead,
    LeadActivity,
    QualificationJob,
    QualificationResult,
)
from app.schemas.activity import ActivityCreate, ActivityRead
from app.schemas.icp_profile import ICPProfileRead, ICPProfileUpdate
from app.schemas.lead import (
    LeadCreate,
    LeadRead,
    LeadStatus,
    LeadTier,
    LeadUpdate,
)
from app.schemas.qualification import (
    QualificationResultCreate,
    QualificationResultRead,
)
from app.schemas.qualification_job import (
    QualificationJobCreate,
    QualificationJobRead,
    QualificationJobUpdate,
)
from app.services.scoring import calculate_score

router = APIRouter(prefix="/leads", tags=["Leads"])
@router.get("/analytics/summary")
def get_analytics_summary(db: Session = Depends(get_db)):
    """Return database-wide lead analytics, independent of list pagination."""

    total_leads = db.scalar(
        select(func.count()).select_from(Lead)
    ) or 0

    status_rows = db.execute(
        select(Lead.status, func.count())
        .group_by(Lead.status)
    ).all()

    tier_rows = db.execute(
        select(Lead.tier, func.count())
        .where(Lead.tier.is_not(None))
        .group_by(Lead.tier)
    ).all()

    score_stats = db.execute(
        select(
            func.count(Lead.score),
            func.avg(Lead.score),
        )
    ).one()

    # Use a portable Python cutoff so SQLite and PostgreSQL both work.
    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=29)
    start_datetime = datetime.combine(
        start_date,
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    recent_leads = db.scalars(
        select(Lead.created_at).where(
            Lead.created_at >= start_datetime
        )
    ).all()

    daily_counts = {
        (start_date + timedelta(days=offset)).isoformat(): 0
        for offset in range(30)
    }

    for created_at in recent_leads:
        if created_at is not None:
            day = created_at.date().isoformat()
            if day in daily_counts:
                daily_counts[day] += 1

    source_rows = db.execute(
        select(Lead.source, func.count(), func.sum(
            case((Lead.status == "converted", 1), else_=0)
        )).group_by(Lead.source).order_by(func.count().desc())
    ).all()

    return {
        "total_leads": total_leads,
        "status_counts": {
            status_name: count for status_name, count in status_rows
        },
        "tier_counts": {
            tier_name: count for tier_name, count in tier_rows
        },
        "scored_leads": score_stats[0] or 0,
        "average_score": (
            round(float(score_stats[1]), 2)
            if score_stats[1] is not None
            else None
        ),
        "creation_trend": [
            {"date": date, "count": count}
            for date, count in daily_counts.items()
        ],
        "trend_days": 30,
        "source_counts": {source or "unknown": count for source, count, _ in source_rows},
        "source_conversion": [
            {"source": source or "unknown", "leads": count, "converted": converted or 0,
             "conversion_rate": round((converted or 0) / count, 4) if count else 0}
            for source, count, converted in source_rows
        ],
    }


@router.get("/analytics/qualification-report")
def qualification_report(db: Session = Depends(get_db)):
    """Aggregate persisted results; this is descriptive, not a labeled-data accuracy claim."""
    result_count, average_score, average_confidence = db.execute(select(
        func.count(QualificationResult.id), func.avg(QualificationResult.total_score),
        func.avg(QualificationResult.confidence),
    )).one()
    tier_rows = db.execute(select(QualificationResult.tier, func.count())
                           .group_by(QualificationResult.tier)).all()
    prompt_rows = db.execute(select(QualificationResult.prompt_version, func.count())
                             .group_by(QualificationResult.prompt_version)).all()
    job_rows = db.execute(select(QualificationJob.status, func.count())
                           .group_by(QualificationJob.status)).all()
    return {
        "result_count": result_count or 0,
        "average_score": round(float(average_score), 2) if average_score is not None else None,
        "average_confidence": round(float(average_confidence), 3) if average_confidence is not None else None,
        "tier_counts": dict(tier_rows), "prompt_versions": dict(prompt_rows),
        "job_outcomes": dict(job_rows),
        "quality_note": "Operational summary only; no labeled evaluation dataset or accuracy estimate is available.",
    }


@router.get("/qualification/icp", response_model=ICPProfileRead)
def get_icp_profile(db: Session = Depends(get_db)):
    profile = db.get(ICPProfile, "default")
    if profile is None:
        # Return an unsaved starter profile; no migration-time seed is required.
        from datetime import UTC, datetime
        return {"key": "default", "name": "Default ICP", "criteria": {
            "target_industries": [], "target_job_roles": [], "company_size": "",
            "priority_needs": [], "budget_guidance": "", "timeline_guidance": "",
        }, "updated_at": datetime.now(UTC)}
    return profile


@router.put("/qualification/icp", response_model=ICPProfileRead)
def update_icp_profile(payload: ICPProfileUpdate, db: Session = Depends(get_db)):
    profile = db.get(ICPProfile, "default")
    if profile is None:
        profile = ICPProfile(key="default", name=payload.name, criteria=payload.criteria)
        db.add(profile)
    else:
        profile.name = payload.name
        profile.criteria = payload.criteria
    try:
        db.commit()
        db.refresh(profile)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the ICP profile. Please retry.",
        )
    return profile

@router.post(
    "",
    response_model=LeadRead,
    status_code=status.HTTP_201_CREATED,
)
def create_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
):
    normalized_email = str(payload.email).strip().lower()

    existing_lead = db.scalar(
        select(Lead).where(
            func.lower(func.trim(Lead.email)) == normalized_email
        )
    )

    if existing_lead:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A lead with this email already exists.",
        )

    lead_data = payload.model_dump(exclude={"email"})
    lead = Lead(**lead_data, email=normalized_email)

    try:
        db.add(lead)
        db.flush()

        db.add(
            LeadActivity(
                lead_id=lead.id,
                type="lead_created",
                description="Lead created.",
                metadata_json={"source": lead.source},
            )
        )

        db.commit()
        db.refresh(lead)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A lead with this email already exists.",
        )

    return lead


@router.get("", response_model=list[LeadRead])
def list_leads(
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status_filter: LeadStatus | None = Query(
        default=None,
        alias="status",
    ),
    tier_filter: LeadTier | None = Query(
        default=None,
        alias="tier",
    ),
    db: Session = Depends(get_db),
):
    query = select(Lead).order_by(
        Lead.created_at.desc(),
        Lead.id,
    )

    if status_filter is not None:
        query = query.where(Lead.status == status_filter)

    if tier_filter is not None:
        query = query.where(Lead.tier == tier_filter)

    query = query.offset(skip).limit(limit)

    return list(db.scalars(query).all())


@router.get("/{lead_id}", response_model=LeadRead)
def get_lead(
    lead_id: UUID,
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found.",
        )

    return lead


@router.patch("/{lead_id}", response_model=LeadRead)
def update_lead(
    lead_id: UUID,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found.",
        )

    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates and updates["email"] is not None:
        normalized_email = str(updates["email"]).strip().lower()
        updates["email"] = normalized_email

        duplicate = db.scalar(
            select(Lead).where(
                func.lower(func.trim(Lead.email)) == normalized_email,
                Lead.id != lead_id,
            )
        )

        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A lead with this email already exists.",
            )

    previous_status = lead.status

    for field, value in updates.items():
        setattr(lead, field, value)

    try:
        if lead.status != previous_status:
            db.add(
                LeadActivity(
                    lead_id=lead.id,
                    type="status_changed",
                    description=(
                        f"Status changed from {previous_status} "
                        f"to {lead.status}."
                    ),
                    metadata_json={
                        "previous_status": previous_status,
                        "new_status": lead.status,
                    },
                )
            )

        db.commit()
        db.refresh(lead)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The update conflicts with an existing lead.",
        )

    return lead


@router.post(
    "/{lead_id}/activities",
    response_model=ActivityRead,
    status_code=status.HTTP_201_CREATED,
)
def create_activity(
    lead_id: UUID,
    payload: ActivityCreate,
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found.",
        )

    activity = LeadActivity(
        lead_id=lead_id,
        type=payload.type,
        description=payload.description.strip(),
        metadata_json=payload.metadata_json,
    )

    try:
        db.add(activity)
        db.commit()
        db.refresh(activity)
    except SQLAlchemyError:
        db.rollback()
        raise

    return activity


@router.get(
    "/{lead_id}/activities",
    response_model=list[ActivityRead],
)
def list_activities(
    lead_id: UUID,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found.",
        )

    query = (
        select(LeadActivity)
        .where(LeadActivity.lead_id == lead_id)
        .order_by(
            LeadActivity.created_at.desc(),
            LeadActivity.id,
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(query).all())


@router.get(
    "/{lead_id}/qualification-results",
    response_model=list[QualificationResultRead],
)
def list_qualification_results(
    lead_id: UUID,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
):
    if db.get(Lead, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return list(db.scalars(
        select(QualificationResult)
        .where(QualificationResult.lead_id == lead_id)
        .order_by(QualificationResult.created_at.desc())
        .offset(skip).limit(limit)
    ).all())


@router.post(
    "/{lead_id}/qualification-results",
    response_model=QualificationResultRead,
    status_code=status.HTTP_201_CREATED,
)
def create_qualification_result(
    lead_id: UUID,
    payload: QualificationResultCreate,
    response: Response,
    idempotency_key: Annotated[
        str | None,
        Header(alias="Idempotency-Key", min_length=8, max_length=255),
    ] = None,
    db: Session = Depends(get_db),
):
    normalized_key = idempotency_key.strip() if idempotency_key else None

    if idempotency_key is not None and not normalized_key:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Idempotency-Key cannot be blank.",
        )

    request_hash = None

    if normalized_key:
        request_data = {
            "lead_id": str(lead_id),
            "payload": payload.model_dump(mode="json"),
        }
        canonical_payload = json.dumps(
            request_data,
            sort_keys=True,
            separators=(",", ":"),
        )
        request_hash = hashlib.sha256(
            canonical_payload.encode("utf-8")
        ).hexdigest()

        existing_result = db.scalar(
            select(QualificationResult).where(
                QualificationResult.idempotency_key == normalized_key
            )
        )

        if existing_result is not None:
            if existing_result.request_hash != request_hash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Idempotency-Key was already used "
                        "for a different request."
                    ),
                )

            response.status_code = status.HTTP_200_OK
            return existing_result

    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found.",
        )

    calculated = calculate_score(payload.budget_score, payload.authority_score, payload.need_score, payload.timeline_score)
    total_score, tier = calculated.total, calculated.tier

    evidence = {
        **payload.evidence,
        "red_flags": payload.red_flags,
        "talking_points": payload.talking_points,
    }

    result = QualificationResult(
        lead_id=lead.id,
        model=payload.model,
        prompt_version=payload.prompt_version,
        budget_score=payload.budget_score,
        authority_score=payload.authority_score,
        need_score=payload.need_score,
        timeline_score=payload.timeline_score,
        total_score=total_score,
        tier=tier,
        reasoning=payload.summary,
        evidence=evidence,
        confidence=payload.confidence,
        idempotency_key=normalized_key,
        request_hash=request_hash,
    )

    previous_status = lead.status
    lead.score = total_score
    lead.tier = tier
    lead.status = "qualified"

    activity = LeadActivity(
        lead_id=lead.id,
        type="lead_qualified",
        description=(
            f"Lead qualified with a score of {total_score}/100 ({tier})."
        ),
        metadata_json={
            "total_score": total_score,
            "tier": tier,
            "previous_status": previous_status,
            "new_status": lead.status,
        },
    )

    try:
        db.add(result)
        db.add(activity)
        db.commit()
        db.refresh(result)

    except IntegrityError:
        db.rollback()

        # A concurrent request may have created this result first.
        if normalized_key:
            existing_result = db.scalar(
                select(QualificationResult).where(
                    QualificationResult.idempotency_key == normalized_key
                )
            )

            if existing_result is not None:
                if existing_result.request_hash != request_hash:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            "Idempotency-Key was already used "
                            "for a different request."
                        ),
                    )

                response.status_code = status.HTTP_200_OK
                return existing_result

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The qualification conflicts with an existing database record.",
        )

    return result


@router.post("/{lead_id}/qualification-jobs", response_model=QualificationJobRead, status_code=status.HTTP_202_ACCEPTED)
def create_qualification_job(lead_id: UUID, payload: QualificationJobCreate, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    existing = db.scalar(select(QualificationJob).where(QualificationJob.lead_id == lead_id, QualificationJob.request_id == payload.request_id))
    if existing is not None:
        return existing
    job = QualificationJob(lead_id=lead_id, request_id=payload.request_id, status="queued", attempt_count=0)
    db.add(job)
    try:
        db.commit()
        db.refresh(job)
    except IntegrityError:
        db.rollback()
        job = db.scalar(select(QualificationJob).where(QualificationJob.lead_id == lead_id, QualificationJob.request_id == payload.request_id))
        if job is None:
            raise HTTPException(status_code=409, detail="Could not create qualification job.")
    return job

@router.get("/{lead_id}/qualification-jobs", response_model=list[QualificationJobRead])
def list_qualification_jobs(lead_id: UUID, db: Session = Depends(get_db)):
    if db.get(Lead, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return list(db.scalars(select(QualificationJob).where(QualificationJob.lead_id == lead_id).order_by(QualificationJob.created_at.desc()).limit(50)).all())

@router.patch("/{lead_id}/qualification-jobs/{job_id}", response_model=QualificationJobRead)
def update_qualification_job(
    lead_id: UUID,
    job_id: UUID,
    payload: QualificationJobUpdate,
    db: Session = Depends(get_db),
):
    """Update orchestration state; repeated terminal updates are safely rejected."""
    job = db.scalar(select(QualificationJob).where(
        QualificationJob.id == job_id, QualificationJob.lead_id == lead_id
    ))
    if job is None:
        raise HTTPException(status_code=404, detail="Qualification job not found.")

    transitions = {
        "queued": {"running", "failed"},
        "retryable": {"running", "failed"},
        "running": {"running", "succeeded", "retryable", "failed"},
        "succeeded": {"succeeded"},
        "failed": {"failed"},
    }
    new_status = payload.status
    if new_status not in transitions.get(job.status, set()):
        raise HTTPException(status_code=409, detail=f"Invalid job transition: {job.status} -> {new_status}")

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    if new_status == "running":
        # Do not count duplicate running callbacks as a new attempt.
        if job.status != "running":
            job.attempt_count += 1
        job.started_at = job.started_at or now
        job.completed_at = None
    elif new_status in {"succeeded", "failed"}:
        job.completed_at = job.completed_at or now
    job.status = new_status
    job.last_error = payload.last_error[:2000] if payload.last_error else None
    if payload.result_id is not None:
        job.result_id = payload.result_id
    if payload.metadata_json is not None:
        job.metadata_json = payload.metadata_json
    db.commit()
    db.refresh(job)
    return job
