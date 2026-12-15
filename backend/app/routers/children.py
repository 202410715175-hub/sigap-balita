"""Router data balita dan riwayat pertumbuhan."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    AuditLog,
    Child,
    Inference,
    Measurement,
    Sex,
    Visit,
    ZScore,
)
from ..schemas import (
    ChildCreate,
    ChildOut,
    ChildUpdate,
    GrowthOut,
    GrowthPoint,
    ZScoreOut,
)
from ..security import can, get_current_user, require_action
from ..models import User
from ..services.inference import detect_faltering
from ..services.zscore import load_table
from ..services.zscore.calculator import age_in_days

router = APIRouter(prefix="/children", tags=["children"])


def _next_pseudonym(db: Session, birth_year: int) -> str:
    count = db.execute(select(func.count()).select_from(Child)).scalar_one()
    return f"BLT-{birth_year}-{count + 1:04d}"


def _to_child_out(child: Child) -> ChildOut:
    today = date.today()
    try:
        months = age_in_days(child.birth_date, today) // 30
    except Exception:  # pragma: no cover - tanggal lahir masa depan
        months = 0
    return ChildOut(
        child_id=child.child_id,
        pseudonym=child.pseudonym,
        display_name=child.display_name,
        birth_date=child.birth_date,
        sex=child.sex,
        birth_weight_kg=child.birth_weight_kg,
        birth_length_cm=child.birth_length_cm,
        gestational_weeks=child.gestational_weeks,
        posyandu=child.posyandu,
        data_source=child.data_source,
        age_months=months,
    )


@router.get("", response_model=list[ChildOut], summary="Daftar balita")
def list_children(
    q: str | None = Query(default=None, description="Cari nama atau pseudonim"),
    posyandu: str | None = None,
    include_deleted: bool = False,
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> list[ChildOut]:
    stmt = select(Child)
    if not include_deleted:
        stmt = stmt.where(Child.deleted_at.is_(None))
    # Kader hanya melihat balita di fasilitasnya sendiri (RB-06 minimisasi data).
    if not can(user.role, "READ_ALL") and user.fasilitas:
        stmt = stmt.where(Child.posyandu == user.fasilitas)
    if q:
        pattern = f"%{q.lower()}%"
        stmt = stmt.where(
            func.lower(Child.display_name).like(pattern)
            | func.lower(Child.pseudonym).like(pattern)
        )
    if posyandu:
        stmt = stmt.where(Child.posyandu == posyandu)
    rows = db.execute(stmt.order_by(Child.pseudonym).limit(limit)).scalars().all()
    return [_to_child_out(row) for row in rows]


@router.post(
    "",
    response_model=ChildOut,
    status_code=status.HTTP_201_CREATED,
    summary="Daftarkan balita baru (pseudonim otomatis)",
)
def create_child(
    payload: ChildCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("ASSESS")),
) -> ChildOut:
    child = Child(
        pseudonym=_next_pseudonym(db, payload.birth_date.year),
        display_name=payload.display_name.strip(),
        birth_date=payload.birth_date,
        sex=payload.sex,
        birth_weight_kg=payload.birth_weight_kg,
        birth_length_cm=payload.birth_length_cm,
        gestational_weeks=payload.gestational_weeks,
        birth_history=payload.birth_history,
        data_source=payload.data_source,
        posyandu=payload.posyandu or user.fasilitas,
    )
    db.add(child)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="child.created",
            entity_type="child",
            entity_id=child.child_id,
            metadata_json={
                "pseudonym": child.pseudonym,
                "data_source": child.data_source,
                "posyandu": child.posyandu,
            },
        )
    )
    db.commit()
    db.refresh(child)
    return _to_child_out(child)


@router.get("/{child_id}", response_model=ChildOut, summary="Detail satu balita")
def get_child(
    child_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> ChildOut:
    child = db.get(Child, child_id)
    if child is None or child.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Balita tidak ditemukan.")
    return _to_child_out(child)


@router.patch(
    "/{child_id}",
    response_model=ChildOut,
    summary="Koreksi identitas balita (mis. jenis kelamin asumsi → kartu asli)",
)
def update_child(
    child_id: str,
    payload: ChildUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("ASSESS")),
) -> ChildOut:
    child = db.get(Child, child_id)
    if child is None or child.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Balita tidak ditemukan.")

    changes: dict[str, dict] = {}
    sex_changed = False

    for field_name in (
        "display_name",
        "sex",
        "birth_weight_kg",
        "birth_length_cm",
        "gestational_weeks",
        "posyandu",
    ):
        new_value = getattr(payload, field_name)
        if new_value is None:
            continue
        old_value = getattr(child, field_name)
        old_repr = old_value.value if hasattr(old_value, "value") else old_value
        new_repr = new_value.value if hasattr(new_value, "value") else new_value
        if str(old_repr) != str(new_repr):
            changes[field_name] = {"dari": str(old_repr), "ke": str(new_repr)}
            setattr(child, field_name, new_value)
            if field_name == "sex":
                sex_changed = True

    if payload.confirmed_from_card:
        child.data_source = "asli"

    recompute: dict | None = None
    if sex_changed:
        # Tabel LMS WHO dipisah laki-laki/perempuan: seluruh z-score harus
        # dihitung ulang dengan jenis kelamin baru.
        from ..services.recompute import recompute_child

        recompute = recompute_child(db, child)

    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="child.updated",
            entity_type="child",
            entity_id=child_id,
            metadata_json={
                "pseudonym": child.pseudonym,
                "changes": changes,
                "data_source": child.data_source,
                "recompute": recompute,
            },
        )
    )
    db.commit()
    db.refresh(child)
    return _to_child_out(child)


@router.delete(
    "/{child_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus data balita (soft delete, retensi UU PDP)",
)
def delete_child(
    child_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("MANAGE_USERS")),
) -> None:
    child = db.get(Child, child_id)
    if child is None:
        raise HTTPException(status_code=404, detail="Balita tidak ditemukan.")
    from datetime import datetime, timezone

    child.deleted_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="child.deleted",
            entity_type="child",
            entity_id=child_id,
            metadata_json={"pseudonym": child.pseudonym},
        )
    )
    db.commit()


@router.get(
    "/{child_id}/growth",
    response_model=GrowthOut,
    summary="Riwayat pengukuran + deteksi growth faltering (FR-08)",
)
def growth(
    child_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_OWN")),
) -> GrowthOut:
    child = db.get(Child, child_id)
    if child is None or child.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Balita tidak ditemukan.")

    rows = (
        db.execute(
            select(Visit, Measurement)
            .join(Measurement, Measurement.visit_id == Visit.visit_id)
            .where(Visit.child_id == child_id)
            .order_by(Visit.visit_date.asc())
        )
        .all()
    )

    points: list[GrowthPoint] = []
    history_for_faltering: list[dict] = []
    for visit, meas in rows:
        zrows = {
            z.indicator: z.z_value
            for z in db.execute(
                select(ZScore).where(ZScore.visit_id == visit.visit_id)
            )
            .scalars()
            .all()
        }
        try:
            days = age_in_days(child.birth_date, visit.visit_date)
        except Exception:  # pragma: no cover
            continue
        points.append(
            GrowthPoint(
                visit_date=visit.visit_date,
                age_days=days,
                age_months=round(days / 30.4375, 2),
                weight_kg=meas.weight_kg,
                length_cm=meas.length_cm,
                z_wfa=round(zrows["wfa"], 3) if "wfa" in zrows else None,
                z_lhfa=round(zrows["lhfa"], 3) if "lhfa" in zrows else None,
                z_wfl=round(zrows.get("wfl", zrows.get("wfh", 0)) or 0, 3)
                if ("wfl" in zrows or "wfh" in zrows)
                else None,
            )
        )
        history_for_faltering.append(
            {"visit_date": visit.visit_date, "weight_kg": meas.weight_kg}
        )

    faltering, reason = detect_faltering(history_for_faltering)

    # Pita referensi WHO untuk grafik: BB/U dan PB/U (median, −3, −2, +2 SD).
    import math

    sex_code = child.sex.value if hasattr(child.sex, "value") else str(child.sex)
    max_age = max([p.age_days for p in points], default=1826)
    age_limit = min(max_age + 60, 1856)

    def _band(indicator: str) -> list[dict[str, float]]:
        table = load_table(indicator, sex_code)
        rows_out: list[dict[str, float]] = []
        for day in range(0, age_limit + 1, 15):
            if day not in table:
                continue
            l, m, s = table.at(float(day))

            def sd(points_count: float) -> float:
                if abs(l) > 1e-12:
                    return m * (1.0 + l * s * points_count) ** (1.0 / l)
                return m * math.exp(s * points_count)

            rows_out.append(
                {
                    "age_days": day,
                    "median": round(m, 3),
                    "minus3": round(sd(-3), 3),
                    "minus2": round(sd(-2), 3),
                    "plus2": round(sd(2), 3),
                }
            )
        return rows_out

    band = _band("wfa")
    band_lhfa = _band("lhfa")

    return GrowthOut(
        child=_to_child_out(child),
        points=points,
        faltering=faltering,
        faltering_reason=reason,
        band_reference=band,
        band_reference_lhfa=band_lhfa,
    )
