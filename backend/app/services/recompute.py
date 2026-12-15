"""Hitung ulang z-score tersimpan setelah identitas/data balita dikoreksi.

Dipakai bila identitas anak berubah (mis. jenis kelamin asumsi → hasil
konfirmasi kartu). Tabel LMS WHO dipisah laki-laki/perempuan, jadi semua
z-score historis harus dihitung ulang dengan jenis kelamin yang baru.

Inferensi lama yang sudah tersimpan dihapus karena dapat tidak sesuai lagi
dengan z-score baru; halaman detail tetap menampilkan riwayat pengukuran dan
z-score terbaru.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Child, Visit, ZScore
from ..schemas import AssessmentRequest
from .assessment import CALC_VERSION, compute_zscores, reinfer_visit
from .zscore import age_in_days


def recompute_child(db: Session, child: Child) -> dict:
    """Hitung ulang seluruh z-score kunjungan milik ``child``."""
    visits = (
        db.execute(
            select(Visit)
            .where(Visit.child_id == child.child_id)
            .order_by(Visit.visit_date.asc())
        )
        .scalars()
        .all()
    )

    visits_updated = 0
    zscore_count = 0
    inferences_refreshed = 0

    for visit in visits:
        meas = visit.measurement
        if meas is None:
            continue
        try:
            days = age_in_days(child.birth_date, visit.visit_date)
        except Exception:
            continue
        if days < 0 or days > 1856:
            continue

        payload = AssessmentRequest(
            child_id=child.child_id,
            visit_date=visit.visit_date,
            weight_kg=meas.weight_kg,
            length_cm=meas.length_cm,
            head_circ_cm=meas.head_circ_cm,
            muac_cm=meas.muac_cm,
            measure_mode=meas.measure_mode,
            edema=meas.edema,
            vit_a=meas.vit_a,
        )
        zresults, _notes = compute_zscores(child, payload, days)

        for row in list(visit.zscores):
            db.delete(row)
        db.flush()
        visit.zscores = []
        for item in zresults:
            res = item["result"]
            visit.zscores.append(
                ZScore(
                    visit_id=visit.visit_id,
                    indicator=item["indicator"],
                    z_value=round(res.z, 4),
                    l=res.l,
                    m=res.m,
                    s=res.s,
                    category=item["category"],
                    adjusted=res.adjusted,
                    calc_version=CALC_VERSION,
                )
            )
            zscore_count += 1

        reinfer_visit(db, child, visit, zresults, _notes)
        inferences_refreshed += 1

        visits_updated += 1

    db.commit()
    return {
        "visits_recomputed": visits_updated,
        "zscores": zscore_count,
        "inferences_refreshed": inferences_refreshed,
    }
