"""Router manajemen basis aturan (FR-12, UC-05)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AuditLog, Rule, RuleStatus, User
from ..schemas import RuleIn, RuleOut, RuleUpdate
from ..security import require_action
from ..services.inference import RuleValidationError, validate_condition

router = APIRouter(prefix="/rules", tags=["rules"])


@router.get("", response_model=list[RuleOut], summary="Daftar aturan")
def list_rules(
    status_filter: RuleStatus | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_ALL")),
) -> list[RuleOut]:
    stmt = select(Rule)
    if status_filter:
        stmt = stmt.where(Rule.status == status_filter)
    rows = db.execute(stmt.order_by(Rule.priority.desc(), Rule.rule_id)).scalars().all()
    return [RuleOut.model_validate(row) for row in rows]


@router.post(
    "",
    response_model=RuleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah aturan baru (status draft, menunggu persetujuan pakar)",
)
def create_rule(
    payload: RuleIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("MANAGE_RULES")),
) -> RuleOut:
    if db.get(Rule, payload.rule_id) is not None:
        raise HTTPException(status_code=409, detail="ID aturan sudah dipakai.")
    try:
        validate_condition(payload.condition)
    except RuleValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    row = Rule(
        rule_id=payload.rule_id,
        title=payload.title,
        condition=payload.condition,
        action=payload.action,
        cf=payload.cf,
        priority=payload.priority,
        level=payload.level,
        source_ref=payload.source_ref,
        status=RuleStatus.DRAFT,
        created_by=user.full_name,
    )
    db.add(row)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="rule.created",
            entity_type="rule",
            entity_id=payload.rule_id,
            metadata_json={"title": payload.title, "cf": payload.cf},
        )
    )
    db.commit()
    db.refresh(row)
    return RuleOut.model_validate(row)


@router.put(
    "/{rule_id}",
    response_model=RuleOut,
    summary="Ubah aturan: versi bertambah, status kembali ke draft (RB-05)",
)
def update_rule(
    rule_id: str,
    payload: RuleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("MANAGE_RULES")),
) -> RuleOut:
    row = db.get(Rule, rule_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Aturan tidak ditemukan.")

    before = {
        "title": row.title,
        "condition": row.condition,
        "action": row.action,
        "cf": row.cf,
        "priority": row.priority,
        "level": row.level,
        "version": row.version,
    }

    if payload.condition is not None:
        try:
            validate_condition(payload.condition)
        except RuleValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    for field_name in ("title", "condition", "action", "cf", "priority", "level", "source_ref"):
        value = getattr(payload, field_name)
        if value is not None:
            setattr(row, field_name, value)

    # Setiap perubahan wajib melalui validasi pakar lagi.
    row.version += 1
    row.status = RuleStatus.DRAFT
    row.approved_by = None
    row.approved_at = None

    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="rule.updated",
            entity_type="rule",
            entity_id=rule_id,
            metadata_json={
                "before": before,
                "after_version": row.version,
                "reason": "perubahan aturan memerlukan persetujuan ulang",
            },
        )
    )
    db.commit()
    db.refresh(row)
    return RuleOut.model_validate(row)


@router.post(
    "/{rule_id}/approve",
    response_model=RuleOut,
    summary="Setujui aturan sehingga aktif dipakai mesin inferensi",
)
def approve_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("MANAGE_RULES")),
) -> RuleOut:
    row = db.get(Rule, rule_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Aturan tidak ditemukan.")
    row.status = RuleStatus.AKTIF
    row.approved_by = user.full_name
    row.approved_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="rule.approved",
            entity_type="rule",
            entity_id=rule_id,
            metadata_json={"version": row.version, "approved_by": user.full_name},
        )
    )
    db.commit()
    db.refresh(row)
    return RuleOut.model_validate(row)
