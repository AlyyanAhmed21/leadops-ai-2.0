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
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Lead, LeadActivity, QualificationResult
from app.schemas.activity import ActivityCreate, ActivityRead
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

router = APIRouter(prefix="/leads", tags=["Leads"])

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

    total_score = (
        payload.budget_score
        + payload.authority_score
        + payload.need_score
        + payload.timeline_score
    )

    if total_score >= 75:
        tier = "hot"
    elif total_score >= 50:
        tier = "warm"
    else:
        tier = "cold"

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
