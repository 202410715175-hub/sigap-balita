"""Orkestrasi penilaian: dari data ukur -> z-score -> inferensi -> simpan.

Lapisan ini menjembatani API, mesin z-score, mesin inferensi, dan database.
Semua keputusan klinis tetap dihasilkan oleh modul murni (``zscore`` dan
``inference``); di sini hanya penyimpanan, riwayat, dan pencatatan audit.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    AuditLog,
    Child,
    FiredRule as FiredRuleRow,
    Inference,
    Measurement,
    Recommendation,
    RiskFactor,
    Rule,
    RuleStatus,
    Visit,
    ZScore as ZScoreRow,
)
from ..schemas import AssessmentRequest, RiskFactorIn
from ..security import ROLE_ACCESS
from .inference import DEFAULT_RULES, RuleSpec, WorkingMemory, infer
from .inference.engine import LEVEL_LABEL
from .zscore import (
    ZScoreError,
    age_in_days,
    classify_lhfa,
    classify_wfa,
    classify_wfl,
    compute,
    compute_weight_for_length,
)

CALC_VERSION = "who-2006.1"

#: Faktor risiko -> nama fakta yang dipakai aturan.
RISK_FACT_TO_FACT = {
    "bblr": "bblr",
    "prematur": "prematur",
    "asi_eksklusif": "asi_eksklusif",
    "mpasi_tidak_adekuat": "mpasi_tidak_adekuat",
    "imunisasi_tidak_lengkap": "imunisasi_tidak_lengkap",
    "infeksi_berulang": "infeksi_berulang",
    "sanitasi_buruk": "sanitasi_buruk",
    "ibu_kek": "ibu_kek",
    "kontak_tbc": "kontak_tbc",
    "wilayah_endemis": "wilayah_endemis",
}


class AssessmentError(ValueError):
    """Kesalahan yang dapat ditampilkan ke pengguna."""

    def __init__(self, message: str, field: str = "input") -> None:
        self.field = field
        super().__init__(message)


def load_rule_specs(db: Session) -> tuple[list[RuleSpec], str, bool]:
    """Muat aturan aktif dari database; bila kosong pakai basis aturan bawaan."""
    rows = (
        db.execute(select(Rule).where(Rule.status == RuleStatus.AKTIF))
        .scalars()
        .all()
    )
    if not rows:
        specs = [
            RuleSpec(
                rule_id=r["rule_id"],
                title=r["title"],
                condition=r["condition"],
                action=r["action"],
                cf=r["cf"],
                priority=r["priority"],
                level=r["level"],
                source_ref=r["source_ref"],
                version=1,
            )
            for r in DEFAULT_RULES
        ]
        return specs, "default-v1", True

    specs = [
        RuleSpec(
            rule_id=row.rule_id,
            title=row.title,
            condition=row.condition,
            action=row.action,
            cf=row.cf,
            priority=row.priority,
            level=row.level,
            source_ref=row.source_ref,
            version=row.version,
        )
        for row in rows
    ]
    version = "db:" + ",".join(sorted(f"{r.rule_id}v{r.version}" for r in rows))
    return specs, version, False


def compute_zscores(
    child: Child, payload: AssessmentRequest, age_days: int
) -> tuple[list[dict], list[str]]:
    """Hitung semua z-score yang datanya tersedia.

    Mengembalikan ``(hasil, catatan)``; ``catatan`` menjelaskan indikator yang
    tidak dapat dihitung beserta alasannya (FR-10: turunkan keyakinan, tidak
    menghentikan proses).
    """
    results: list[dict] = []
    notes: list[str] = []
    sex = child.sex.value if hasattr(child.sex, "value") else str(child.sex)

    if payload.weight_kg:
        try:
            res = compute("wfa", sex, payload.weight_kg, age_days=age_days)
            results.append(
                {
                    "indicator": "wfa",
                    "result": res,
                    "category": classify_wfa(res.z),
                }
            )
        except ZScoreError as exc:
            notes.append(f"BB/U tidak dihitung: {exc}")

    if payload.length_cm:
        try:
            res = compute("lhfa", sex, payload.length_cm, age_days=age_days)
            results.append(
                {
                    "indicator": "lhfa",
                    "result": res,
                    "category": classify_lhfa(res.z),
                }
            )
        except ZScoreError as exc:
            notes.append(f"PB/U tidak dihitung: {exc}")

        if payload.weight_kg:
            try:
                res = compute_weight_for_length(
                    sex,
                    payload.weight_kg,
                    payload.length_cm,
                    length_unit=payload.measure_mode.value,
                )
                results.append(
                    {
                        "indicator": res.indicator,
                        "result": res,
                        "category": classify_wfl(res.z),
                    }
                )
            except ZScoreError as exc:
                notes.append(f"BB/PB atau BB/TB tidak dihitung: {exc}")

    if payload.muac_cm:
        try:
            res = compute("muac", sex, payload.muac_cm, age_days=age_days)
            results.append(
                {
                    "indicator": "muac",
                    "result": res,
                    "category": "LiLA terukur",
                }
            )
        except ZScoreError as exc:
            notes.append(f"LiLA/U tidak dihitung: {exc}")

    return results, notes


def _history(db: Session, child_id: str, before: date) -> list[dict]:
    rows = (
        db.execute(
            select(Visit, Measurement)
            .join(Measurement, Measurement.visit_id == Visit.visit_id)
            .where(Visit.child_id == child_id, Visit.visit_date < before)
            .order_by(Visit.visit_date.asc())
        )
        .all()
    )
    return [
        {
            "visit_date": visit.visit_date,
            "weight_kg": meas.weight_kg,
            "length_cm": meas.length_cm,
        }
        for visit, meas in rows
    ]


def _previous_zscore(db: Session, child_id: str, indicator: str) -> float | None:
    row = (
        db.execute(
            select(ZScoreRow.z_value)
            .join(Visit, Visit.visit_id == ZScoreRow.visit_id)
            .where(Visit.child_id == child_id, ZScoreRow.indicator == indicator)
            .order_by(Visit.visit_date.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )
    return row


def build_working_memory(
    db: Session,
    child: Child,
    payload: AssessmentRequest,
    age_days_value: int,
    zresults: list[dict],
    notes: list[str],
) -> tuple[WorkingMemory, dict[str, float | str]]:
    """Susun fakta untuk mesin inferensi (langkah 5 algoritma)."""
    wm = WorkingMemory()
    wm.set("age_days", age_days_value, source="input")
    wm.set("age_months", age_days_value // 30, source="input")
    if payload.weight_kg:
        wm.set("weight_kg", float(payload.weight_kg), source="input")
    if payload.length_cm:
        wm.set("length_cm", float(payload.length_cm), source="input")
    if payload.head_circ_cm:
        wm.set("head_circ_cm", float(payload.head_circ_cm), source="input")
    if payload.muac_cm:
        wm.set("muac_cm", float(payload.muac_cm), source="input")
    wm.set("edema", bool(payload.edema), source="input")
    wm.set("vit_a", bool(payload.vit_a), source="input")
    wm.set("sex", child.sex.value if hasattr(child.sex, "value") else str(child.sex))

    statuses: dict[str, str] = {}
    for item in zresults:
        indicator = item["indicator"]
        res = item["result"]
        wm.set(f"z_{indicator}", round(res.z, 4), source="zscore", cf=1.0)
        wm.set(f"{indicator}_category", item["category"], source="zscore")
        statuses[indicator] = item["category"]
        # Fakta klasifikasi untuk aturan lanjutan.
        if indicator == "wfa":
            wm.set("status_gizi", item["category"], source="zscore")
            if res.z < -2:
                wm.set("underweight", True, source="zscore")
            else:
                wm.set("underweight", False, source="zscore")
        elif indicator == "lhfa":
            wm.set("status_stunting", item["category"], source="zscore")
            wm.set(
                "stunting",
                item["category"] in {"Pendek", "Sangat pendek"},
                source="zscore",
            )
        elif indicator in {"wfl", "wfh"}:
            wm.set("status_wasting", item["category"], source="zscore")
            if item["category"] in {"Gizi buruk", "Gizi kurang"}:
                wm.set("wasted", True, source="zscore")
            else:
                wm.set("wasted", False, source="zscore")

    # Riwayat & growth faltering.
    history = _history(db, child.child_id, payload.visit_date)
    if history:
        last = history[-1]
        if last.get("weight_kg"):
            wm.set("prev_weight_kg", float(last["weight_kg"]), source="riwayat")
        if last.get("length_cm"):
            wm.set("prev_length_cm", float(last["length_cm"]), source="riwayat")

    from .inference import detect_faltering

    faltering, faltering_reason = detect_faltering(
        history + [{"visit_date": payload.visit_date, "weight_kg": payload.weight_kg}]
    )
    wm.set("faltering", faltering, source="riwayat")
    if faltering and faltering_reason:
        wm.set("faltering_reason", faltering_reason, source="riwayat")

    # Faktor risiko.
    active: list[str] = []
    for rf in payload.risk_factors:
        fact = RISK_FACT_TO_FACT.get(rf.factor_code, rf.factor_code)
        is_yes = rf.value == "ya"
        wm.set(fact, is_yes, source=rf.source, cf=0.9)
        if is_yes:
            active.append(rf.factor_code)
    # Faktor risiko yang tersimpan pada kunjungan sebelumnya tetap dianggap ada.
    for code in _carried_risk_factors(db, child.child_id, payload.visit_date):
        fact = RISK_FACT_TO_FACT.get(code, code)
        if not wm.has(fact):
            wm.set(fact, True, source="riwayat", cf=0.8)
            if code not in active:
                active.append(code)
    wm.set("active_risk_codes", active, source="input")
    wm.set("risk_count", len(active), source="input")
    # Faktor bawaan anak (BBLR/prematur dari data lahir).
    if child.birth_weight_kg is not None:
        wm.set("bblr", child.birth_weight_kg < 2.5, source="data_lahir")
    if child.gestational_weeks is not None:
        wm.set("prematur", child.gestational_weeks < 37, source="data_lahir")

    if notes:
        wm.set("zscore_notes", notes, source="zscore")

    return wm, statuses


def _carried_risk_factors(db: Session, child_id: str, before: date) -> list[str]:
    rows = (
        db.execute(
            select(RiskFactor.factor_code)
            .join(Visit, Visit.visit_id == RiskFactor.visit_id)
            .where(
                Visit.child_id == child_id,
                Visit.visit_date < before,
                RiskFactor.value == "ya",
            )
            .order_by(Visit.visit_date.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    return list(dict.fromkeys(rows))


def assess(
    db: Session, child: Child, payload: AssessmentRequest, actor: str, actor_role: str
) -> dict:
    """Jalankan penilaian lengkap dan simpan hasilnya."""
    if child.deleted_at is not None:
        raise AssessmentError("Data balita sudah dihapus.", field="child_id")

    try:
        age_days_value = age_in_days(child.birth_date, payload.visit_date)
    except ZScoreError as exc:
        raise AssessmentError(str(exc), field="visit_date") from exc

    if age_days_value > 1856:
        raise AssessmentError(
            "Usia anak di atas 59 bulan. SIGAP BALITA hanya untuk balita 0-59 bulan.",
            field="visit_date",
        )

    zresults, notes = compute_zscores(child, payload, age_days_value)
    wm, statuses = build_working_memory(
        db, child, payload, age_days_value, zresults, notes
    )
    rules, rules_version, used_default = load_rule_specs(db)

    result = infer(
        wm, rules, payload.visit_date, missing_rules=used_default and False
    )

    # ------------------------------------------------------------- persist
    visit = (
        db.execute(
            select(Visit).where(
                Visit.child_id == child.child_id, Visit.visit_date == payload.visit_date
            )
        )
        .scalars()
        .first()
    )
    if visit is None:
        visit = Visit(
            child_id=child.child_id,
            visit_date=payload.visit_date,
            officer_role=None,
            posyandu=child.posyandu,
        )
        db.add(visit)
    visit.notes = payload.notes
    db.flush()

    if visit.measurement is None:
        visit.measurement = Measurement(visit_id=visit.visit_id)
    meas = visit.measurement
    meas.weight_kg = payload.weight_kg
    meas.length_cm = payload.length_cm
    meas.head_circ_cm = payload.head_circ_cm
    meas.muac_cm = payload.muac_cm
    meas.measure_mode = payload.measure_mode
    meas.edema = payload.edema
    meas.vit_a = payload.vit_a

    # Ganti faktor risiko & z-score pada kunjungan yang sama (idempoten).
    # Ditulis lewat relasi agar koleksi dalam sesi ini ikut terbarui; kalau
    # memakai db.add() saja, koleksi yang sudah ter-cache tetap tampak kosong.
    for row in list(visit.risk_factors):
        db.delete(row)
    for row in list(visit.zscores):
        db.delete(row)
    db.flush()
    visit.risk_factors = []
    visit.zscores = []

    for rf in payload.risk_factors:
        visit.risk_factors.append(
            RiskFactor(
                visit_id=visit.visit_id,
                factor_code=rf.factor_code,
                value=rf.value,
                source=rf.source,
                note=rf.note,
            )
        )

    for item in zresults:
        res = item["result"]
        visit.zscores.append(
            ZScoreRow(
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

    if visit.inference is not None:
        db.delete(visit.inference)
        db.flush()

    inference = Inference(
        visit_id=visit.visit_id,
        category=result.category,
        status_gizi=result.status_gizi,
        status_stunting=result.status_stunting,
        status_wasting=result.status_wasting,
        referral_level=result.referral_level,
        cf=result.cf,
        certainty_label=result.certainty_label,
        urgent=result.urgent,
        data_complete=result.data_complete,
        explanation={
            "summary": result.summary,
            "facts": result.facts,
            "conflict_resolution": result.conflict_resolution,
            "data_gaps": result.data_gaps,
            "certainty": {
                "cf": result.cf,
                "label": result.certainty_label,
                "threshold_confirm": 0.70,
            },
            "reference_tables": "WHO Child Growth Standards 2006",
            "calc_version": CALC_VERSION,
        },
        rules_version=rules_version,
    )
    # Ditetapkan lewat relasi agar objek dalam sesi ini langsung melihatnya.
    visit.inference = inference
    db.flush()

    for fired in result.fired:
        inference.fired_rules.append(
            FiredRuleRow(
                inference_id=inference.inference_id,
                rule_id=fired.rule.rule_id,
                rule_version=fired.rule.version,
                order=fired.order,
                cf=fired.rule.cf,
                conclusion=str(fired.rule.action.get("conclusion", "")),
                reason=fired.reason,
            )
        )

    for rec in result.recommendations:
        inference.recommendations.append(
            Recommendation(
                inference_id=inference.inference_id,
                type=rec["type"],
                content=rec["content"],
                urgency=rec["urgency"],
                follow_up_date=rec.get("follow_up_date"),
                rule_id=rec.get("rule_id"),
                guideline_ref=rec.get("guideline_ref"),
            )
        )

    db.add(
        AuditLog(
            actor=actor,
            actor_role=actor_role,
            event_type="assessment.created",
            entity_type="visit",
            entity_id=visit.visit_id,
            metadata_json={
                "child_id": child.child_id,
                "pseudonym": child.pseudonym,
                "age_days": age_days_value,
                "z": {item["indicator"]: round(item["result"].z, 3) for item in zresults},
                "category": result.category,
                "referral_level": result.referral_level,
                "cf": result.cf,
                "rules_version": rules_version,
                "data_complete": result.data_complete,
            },
        )
    )
    db.commit()

    return to_assessment_payload(db, visit, child, age_days_value)


def reinfer_visit(
    db: Session,
    child: Child,
    visit: Visit,
    zresults: list,
    znotes: list[str],
) -> None:
    """Jalankan ulang inferensi untuk kunjungan yang sudah ada (z-score baru)."""
    meas = visit.measurement
    if meas is None:
        return
    try:
        days = age_in_days(child.birth_date, visit.visit_date)
    except ZScoreError:
        return

    risk_factors = [
        RiskFactorIn(
            factor_code=rf.factor_code,
            value=rf.value,
            source=rf.source or "asli",
            note=rf.note,
        )
        for rf in visit.risk_factors
    ]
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
        risk_factors=risk_factors,
        notes=visit.notes,
    )
    wm, _statuses = build_working_memory(db, child, payload, days, zresults, znotes)
    rules, rules_version, used_default = load_rule_specs(db)
    result = infer(
        wm, rules, visit.visit_date, missing_rules=used_default and False
    )

    if visit.inference is not None:
        db.delete(visit.inference)
        db.flush()

    inference = Inference(
        visit_id=visit.visit_id,
        category=result.category,
        status_gizi=result.status_gizi,
        status_stunting=result.status_stunting,
        status_wasting=result.status_wasting,
        referral_level=result.referral_level,
        cf=result.cf,
        certainty_label=result.certainty_label,
        urgent=result.urgent,
        data_complete=result.data_complete,
        explanation={
            "summary": result.summary,
            "facts": result.facts,
            "conflict_resolution": result.conflict_resolution,
            "data_gaps": result.data_gaps,
            "certainty": {
                "cf": result.cf,
                "label": result.certainty_label,
                "threshold_confirm": 0.70,
            },
            "reference_tables": "WHO Child Growth Standards 2006",
            "calc_version": CALC_VERSION,
        },
        rules_version=rules_version,
    )
    visit.inference = inference
    db.flush()

    for fired in result.fired:
        inference.fired_rules.append(
            FiredRuleRow(
                inference_id=inference.inference_id,
                rule_id=fired.rule.rule_id,
                rule_version=fired.rule.version,
                order=fired.order,
                cf=fired.rule.cf,
                conclusion=str(fired.rule.action.get("conclusion", "")),
                reason=fired.reason,
            )
        )
    for rec in result.recommendations:
        inference.recommendations.append(
            Recommendation(
                inference_id=inference.inference_id,
                type=rec["type"],
                content=rec["content"],
                urgency=rec["urgency"],
                follow_up_date=rec.get("follow_up_date"),
                rule_id=rec.get("rule_id"),
                guideline_ref=rec.get("guideline_ref"),
            )
        )


def to_assessment_payload(
    db: Session, visit: Visit, child: Child, age_days_value: int
) -> dict:
    """Bentuk response sesuai skema ``AssessmentOut``."""
    inference = visit.inference
    meas = visit.measurement
    zscores = []
    label = {"wfa": "BB/U", "lhfa": "PB/U", "wfl": "BB/PB", "wfh": "BB/TB", "muac": "LiLA/U"}
    for z in sorted(visit.zscores, key=lambda x: x.indicator):
        zscores.append(
            {
                "indicator": z.indicator,
                "label": label.get(z.indicator, z.indicator.upper()),
                "z": round(z.z_value, 3),
                "category": z.category,
                "adjusted": z.adjusted,
                "lms": {"l": round(z.l, 6), "m": round(z.m, 6), "s": round(z.s, 6)},
                "formula": "LMS WHO"
                + (" + koreksi nilai ekstrem" if z.adjusted else ""),
            }
        )

    explanation = inference.explanation or {}
    facts = explanation.get("facts", {})
    status_gizi = inference.status_gizi or str(
        facts.get("status_gizi", {}).get("value", "-")
    )
    status_stunting = inference.status_stunting or str(
        facts.get("status_stunting", {}).get("value", "-")
    )
    status_wasting = inference.status_wasting or str(
        facts.get("status_wasting", {}).get("value", "-")
    )
    risk_flags = facts.get("active_risk_codes", {}).get("value", []) or []

    fired = [
        {
            "rule_id": row.rule_id,
            "title": _rule_title(db, row.rule_id),
            "conclusion": row.conclusion,
            "cf": row.cf,
            "level": _rule_level(db, row.rule_id),
            "priority": _rule_priority(db, row.rule_id),
            "order": row.order,
            "reason": row.reason,
        }
        for row in sorted(visit.inference.fired_rules, key=lambda x: x.order)
    ]

    override = None
    if inference.override is not None:
        ov = inference.override
        override = {
            "officer_name": ov.officer_name,
            "officer_role": ov.officer_role,
            "reason": ov.reason,
            "new_category": ov.new_category,
            "new_level": ov.new_level,
            "created_at": ov.created_at,
        }

    return {
        "visit_id": visit.visit_id,
        "child": {
            "child_id": child.child_id,
            "pseudonym": child.pseudonym,
            "display_name": child.display_name,
            "birth_date": child.birth_date,
            "sex": child.sex,
            "birth_weight_kg": child.birth_weight_kg,
            "birth_length_cm": child.birth_length_cm,
            "gestational_weeks": child.gestational_weeks,
            "posyandu": child.posyandu,
            "data_source": child.data_source,
            "age_months": age_days_value // 30,
        },
        "visit_date": visit.visit_date,
        "age_days": age_days_value,
        "age_months": age_days_value // 30,
        "measures": {
            "weight_kg": meas.weight_kg if meas else None,
            "length_cm": meas.length_cm if meas else None,
            "head_circ_cm": meas.head_circ_cm if meas else None,
            "muac_cm": meas.muac_cm if meas else None,
            "edema": meas.edema if meas else False,
            "vit_a": meas.vit_a if meas else False,
        },
        "zscores": zscores,
        "status_gizi": status_gizi,
        "status_stunting": status_stunting,
        "status_wasting": status_wasting,
        "risk_flags": risk_flags,
        "referral_level": inference.referral_level,
        "referral_label": LEVEL_LABEL.get(inference.referral_level, "-"),
        "urgency": "segera" if inference.urgent else (
            "terjadwal" if inference.referral_level else "rutin"
        ),
        "certainty_label": inference.certainty_label,
        "certainty_cf": inference.cf,
        "data_complete": inference.data_complete,
        "urgent": inference.urgent,
        "recommendations": [
            {
                "type": r.type,
                "content": r.content,
                "urgency": r.urgency,
                "follow_up_date": r.follow_up_date,
                "rule_id": r.rule_id,
                "guideline_ref": r.guideline_ref,
            }
            for r in sorted(
                inference.recommendations, key=lambda x: (x.follow_up_date or date.max)
            )
        ],
        "explanation": {
            "summary": explanation.get("summary", ""),
            "triggered_rules": fired,
            "facts": facts,
            "conflict_resolution": explanation.get("conflict_resolution", []),
            "certainty": explanation.get("certainty", {}),
            "data_gaps": explanation.get("data_gaps", []),
        },
        "override": override,
        "rules_version": inference.rules_version,
    }


def _rule_meta(db: Session, rule_id: str) -> Rule | None:
    return db.get(Rule, rule_id)


def _rule_title(db: Session, rule_id: str) -> str:
    row = _rule_meta(db, rule_id)
    if row:
        return row.title
    for r in DEFAULT_RULES:
        if r["rule_id"] == rule_id:
            return r["title"]
    return rule_id


def _rule_level(db: Session, rule_id: str) -> int:
    row = _rule_meta(db, rule_id)
    if row:
        return row.level
    for r in DEFAULT_RULES:
        if r["rule_id"] == rule_id:
            return int(r["level"])
    return 0


def _rule_priority(db: Session, rule_id: str) -> int:
    row = _rule_meta(db, rule_id)
    if row:
        return row.priority
    for r in DEFAULT_RULES:
        if r["rule_id"] == rule_id:
            return int(r["priority"])
    return 50
