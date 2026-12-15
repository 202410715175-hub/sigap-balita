"""Router penilaian: kirim data ukur, terima klasifikasi + penjelasan."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AuditLog, Child, Inference, Override, User, Visit
from ..models import Role
from ..schemas import (
    AssessmentOut,
    AssessmentRequest,
    ExplanationOut,
    OverrideIn,
    OverrideOut,
    RecentAssessment,
)
from ..security import can
from ..security import require_action
from ..services.assessment import (
    AssessmentError,
    assess,
    to_assessment_payload,
)
from ..services.zscore import age_in_days

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post(
    "",
    response_model=AssessmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Kirim data ukur, terima status gizi + rekomendasi + penjelasan",
)
def create_assessment(
    payload: AssessmentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("ASSESS")),
) -> AssessmentOut:
    child = db.get(Child, payload.child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="Balita tidak ditemukan.")
    try:
        result = assess(
            db, child, payload, actor=user.username, actor_role=user.role.value
        )
    except AssessmentError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(exc), "field": exc.field},
        ) from exc
    return AssessmentOut.model_validate(result)


@router.get(
    "/recent",
    response_model=list[RecentAssessment],
    summary="Penilaian terbaru (untuk aktivitas di beranda)",
)
def recent_assessments(
    limit: int = Query(default=8, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> list[RecentAssessment]:
    stmt = (
        select(Visit, Inference, Child)
        .join(Inference, Inference.visit_id == Visit.visit_id)
        .join(Child, Child.child_id == Visit.child_id)
        .where(Child.deleted_at.is_(None))
        .order_by(Visit.visit_date.desc(), Inference.created_at.desc())
        .limit(limit)
    )
    if not can(user.role, "READ_ALL") and user.fasilitas:
        stmt = stmt.where(Child.posyandu == user.fasilitas)
    rows = db.execute(stmt).all()
    return [
        RecentAssessment(
            visit_id=visit.visit_id,
            child_id=child.child_id,
            child_name=child.display_name,
            pseudonym=child.pseudonym,
            visit_date=visit.visit_date,
            status_gizi=inf.status_gizi or "-",
            status_stunting=inf.status_stunting or "-",
            status_wasting=inf.status_wasting or "-",
            referral_level=inf.referral_level,
            certainty_label=inf.certainty_label,
            data_complete=inf.data_complete,
        )
        for visit, inf, child in rows
    ]


@router.get(
    "/by-child/{child_id}",
    response_model=list[AssessmentOut],
    summary="Semua penilaian milik satu balita",
)
def list_by_child(
    child_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> list[AssessmentOut]:
    child = db.get(Child, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="Balita tidak ditemukan.")
    visits = (
        db.execute(
            select(Visit)
            .join(Inference, Inference.visit_id == Visit.visit_id)
            .where(Visit.child_id == child_id)
            .order_by(Visit.visit_date.desc())
        )
        .scalars()
        .all()
    )
    out = []
    for visit in visits:
        days = age_in_days(child.birth_date, visit.visit_date)
        out.append(
            AssessmentOut.model_validate(
                to_assessment_payload(db, visit, child, days)
            )
        )
    return out


@router.get(
    "/{assessment_id}",
    response_model=AssessmentOut,
    summary="Ambil hasil penilaian yang sudah tersimpan",
)
def get_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> AssessmentOut:
    visit = db.get(Visit, assessment_id)
    if visit is None or visit.inference is None:
        raise HTTPException(status_code=404, detail="Penilaian tidak ditemukan.")
    child = db.get(Child, visit.child_id)
    days = age_in_days(child.birth_date, visit.visit_date)
    return AssessmentOut.model_validate(to_assessment_payload(db, visit, child, days))


@router.get(
    "/{assessment_id}/explain",
    response_model=ExplanationOut,
    summary="Jejak penalaran: aturan mana yang terpicu dan mengapa (FR-09)",
)
def explain(
    assessment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> ExplanationOut:
    visit = db.get(Visit, assessment_id)
    if visit is None or visit.inference is None:
        raise HTTPException(status_code=404, detail="Penilaian tidak ditemukan.")
    child = db.get(Child, visit.child_id)
    days = age_in_days(child.birth_date, visit.visit_date)
    payload = to_assessment_payload(db, visit, child, days)
    return ExplanationOut.model_validate(payload["explanation"])


@router.post(
    "/{assessment_id}/override",
    response_model=OverrideOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tenaga kesehatan mengoreksi hasil sistem (RB-07), alasan wajib",
)
def override(
    assessment_id: str,
    payload: OverrideIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("OVERRIDE")),
) -> OverrideOut:
    visit = db.get(Visit, assessment_id)
    if visit is None or visit.inference is None:
        raise HTTPException(status_code=404, detail="Penilaian tidak ditemukan.")
    inference = visit.inference

    existing = inference.override
    if existing is not None:
        db.delete(existing)
        db.flush()

    row = Override(
        inference_id=inference.inference_id,
        officer_id=user.user_id,
        officer_name=user.full_name,
        officer_role=user.role,
        reason=payload.reason,
        new_category=payload.new_category,
        new_level=payload.new_level,
    )
    db.add(row)

    if payload.new_level is not None:
        inference.referral_level = payload.new_level

    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="assessment.overridden",
            entity_type="visit",
            entity_id=visit.visit_id,
            metadata_json={
                "reason": payload.reason,
                "previous_category": inference.category,
                "new_category": payload.new_category,
                "previous_level": inference.referral_level,
                "new_level": payload.new_level,
            },
        )
    )
    db.commit()
    db.refresh(row)

    return OverrideOut(
        officer_name=row.officer_name,
        officer_role=row.officer_role,
        reason=row.reason,
        new_category=row.new_category,
        new_level=row.new_level,
        created_at=row.created_at,
    )
