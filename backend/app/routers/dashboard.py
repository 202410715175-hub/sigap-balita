"""Router dashboard agregat (FR-13, UC-06) dan audit log (FR-14)."""

from __future__ import annotations

from datetime import date, timedelta

import csv
import io

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import (
    AuditLog,
    Child,
    Inference,
    Measurement,
    RiskFactor,
    User,
    Visit,
    WhoLms,
    Rule,
    RuleStatus,
)
from ..schemas import AuditOut, DashboardBucket, DashboardOut, HealthOut
from ..security import get_current_user, require_action
from ..services.zscore.references import INDICATORS, load_table

router = APIRouter(tags=["dashboard"])


def _bucket_query(db: Session, column) -> list[DashboardBucket]:
    rows = (
        db.execute(
            select(column, func.count())
            .join(Visit, Visit.visit_id == Inference.visit_id)
            .group_by(column)
        )
        .all()
    )
    return [DashboardBucket(label=str(label), value=int(count)) for label, count in rows]


@router.get(
    "/dashboard",
    response_model=DashboardOut,
    summary="Rekap agregat prevalensi risiko & status rujukan per wilayah (FR-13)",
)
def dashboard(
    posyandu: str | None = None,
    months: int = Query(default=12, ge=1, le=60),
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_ALL")),
) -> DashboardOut:
    since = date.today() - timedelta(days=months * 30)

    child_stmt = select(func.count()).select_from(Child).where(
        Child.deleted_at.is_(None)
    )
    if posyandu:
        child_stmt = child_stmt.where(Child.posyandu == posyandu)
    total_children = db.execute(child_stmt).scalar_one()

    visit_stmt = (
        select(func.count())
        .select_from(Visit)
        .join(Inference, Inference.visit_id == Visit.visit_id)
        .where(Visit.visit_date >= since)
    )
    if posyandu:
        visit_stmt = visit_stmt.join(Child, Child.child_id == Visit.child_id).where(
            Child.posyandu == posyandu
        )
    total_visits = db.execute(visit_stmt).scalar_one()

    # Distribusi status memakai kolom eksplisit pada tabel inferences agar
    # query tetap portabel antara SQLite (demo) dan PostgreSQL (produksi).
    def distribution(column) -> list[DashboardBucket]:
        stmt = (
            select(column, func.count())
            .select_from(Inference)
            .join(Visit, Visit.visit_id == Inference.visit_id)
            .where(Visit.visit_date >= since)
            .group_by(column)
        )
        if posyandu:
            stmt = stmt.join(Child, Child.child_id == Visit.child_id).where(
                Child.posyandu == posyandu
            )
        rows = db.execute(stmt).all()
        return [
            DashboardBucket(label=str(label or "Tidak diketahui"), value=int(count))
            for label, count in rows
        ]

    status_distribution = distribution(Inference.status_gizi)
    stunting_distribution = distribution(Inference.status_stunting)
    wasting_distribution = distribution(Inference.status_wasting)

    referral_rows = (
        db.execute(
            select(Inference.referral_level, func.count())
            .join(Visit, Visit.visit_id == Inference.visit_id)
            .where(Visit.visit_date >= since)
            .group_by(Inference.referral_level)
        )
        .all()
    )
    referral_labels = {
        0: "Pemantauan rutin",
        1: "Konseling di Posyandu",
        2: "Puskesmas",
        3: "Rumah sakit",
    }
    referral_distribution = [
        DashboardBucket(
            label=referral_labels.get(int(level), str(level)), value=int(count)
        )
        for level, count in sorted(referral_rows, key=lambda r: r[0])
    ]

    # Faktor risiko terbanyak per posyandu.
    risk_rows = (
        db.execute(
            select(
                Child.posyandu,
                RiskFactor.factor_code,
                func.count(RiskFactor.id),
            )
            .join(Visit, Visit.visit_id == RiskFactor.visit_id)
            .join(Child, Child.child_id == Visit.child_id)
            .where(RiskFactor.value == "ya", Visit.visit_date >= since)
            .group_by(Child.posyandu, RiskFactor.factor_code)
        )
        .all()
    )
    risk_by_posyandu = [
        {"posyandu": pos or "(tidak diisi)", "factor": code, "count": int(count)}
        for pos, code, count in sorted(
            risk_rows, key=lambda r: (-r[2], r[0] or "", r[1])
        )[:30]
    ]

    measured = db.execute(
        select(func.count()).select_from(Measurement).join(
            Visit, Visit.visit_id == Measurement.visit_id
        ).where(Visit.visit_date >= since)
    ).scalar_one()
    coverage = {
        "children": int(total_children),
        "assessed_visits": int(total_visits),
        "measured": int(measured),
        "coverage_pct": round(100 * total_visits / total_children, 1)
        if total_children
        else 0.0,
        "period_months": months,
    }

    return DashboardOut(
        total_children=int(total_children),
        total_visits=int(total_visits),
        period=f"{months} bulan terakhir",
        status_distribution=status_distribution,
        stunting_distribution=stunting_distribution,
        wasting_distribution=wasting_distribution,
        referral_distribution=referral_distribution,
        risk_by_posyandu=risk_by_posyandu,
        coverage=coverage,
    )


@router.get(
    "/dashboard/export",
    summary="Unduh rekap dashboard sebagai CSV (tanpa identitas anak)",
)
def dashboard_export(
    posyandu: str | None = None,
    months: int = Query(default=12, ge=1, le=60),
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_ALL")),
) -> Response:
    data = dashboard(posyandu=posyandu, months=months, db=db, user=user)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["SIGAP BALITA — ekspor dashboard agregat"])
    writer.writerow(["Periode", data.period])
    writer.writerow([])
    writer.writerow(["Metrik", "Nilai"])
    writer.writerow(["Balita terdaftar", data.total_children])
    writer.writerow(["Penilaian dalam periode", data.total_visits])
    writer.writerow(["Cakupan penimbangan (%)", data.coverage.get("coverage_pct", 0)])

    def write_section(title: str, rows: list[DashboardBucket]) -> None:
        writer.writerow([])
        writer.writerow([title])
        writer.writerow(["Kategori", "Jumlah"])
        for row in rows:
            writer.writerow([row.label, row.value])

    write_section("Status BB/U", data.status_distribution)
    write_section("Status PB/U (stunting)", data.stunting_distribution)
    write_section("Status BB/PB (wasting)", data.wasting_distribution)
    write_section("Level rujukan", data.referral_distribution)

    filename = f"sigap-dashboard-{months}bln.csv"
    return Response(
        content="﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/audit",
    response_model=list[AuditOut],
    summary="Audit log (FR-14), hanya admin",
)
def audit(
    event_type: str | None = None,
    entity_id: str | None = None,
    limit: int = Query(default=100, le=1000),
    db: Session = Depends(get_db),
    user: User = Depends(require_action("READ_AUDIT")),
) -> list[AuditOut]:
    stmt = select(AuditLog)
    if event_type:
        stmt = stmt.where(AuditLog.event_type == event_type)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    rows = (
        db.execute(stmt.order_by(AuditLog.timestamp.desc()).limit(limit)).scalars().all()
    )
    return [
        AuditOut(
            event_id=row.event_id,
            actor=row.actor,
            actor_role=row.actor_role,
            event_type=row.event_type,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            metadata=row.metadata_json or {},
            timestamp=row.timestamp,
        )
        for row in rows
    ]


@router.get("/health", response_model=HealthOut, summary="Healthcheck layanan")
def health(db: Session = Depends(get_db)) -> HealthOut:
    database = "ok"
    rules_active = 0
    tables: dict[str, dict] = {}
    try:
        db.execute(select(1)).scalar_one()
        rules_active = int(
            db.execute(
                select(func.count()).select_from(Rule).where(
                    Rule.status == RuleStatus.AKTIF
                )
            ).scalar_one()
        )
        for row in db.execute(select(WhoLms)).scalars().all():
            tables[f"{row.indicator}_{row.sex}"] = {
                "version": row.version,
                "rows": row.rows,
                "range": [row.key_min, row.key_max],
            }
    except Exception as exc:  # pragma: no cover - jalur DB mati
        database = f"error: {exc}"

    if not tables:
        for indicator in INDICATORS:
            for sex in ("1", "2"):
                table = load_table(indicator, sex)
                tables[f"{indicator}_{sex}"] = {
                    "version": "who-2006",
                    "rows": len(table.keys),
                    "range": [table.minimum, table.maximum],
                }

    return HealthOut(
        status="ok" if database == "ok" else "degraded",
        version=settings.version,
        database=database,
        rules_active=rules_active,
        reference_tables=tables,
    )
