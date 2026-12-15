"""Seed database: pengguna demo, tabel referensi, aturan, dan data Posyandu.

Menjalankan ulang seed aman (idempoten): data yang sudah ada dilewati.

Sumber data:

* ``Rekap_Posyandu_Kalimas_2026.xlsx`` — BB/TB/LK/LiLA/Vit-A hasil transkripsi
  kartu Posyandu (label sumber ``asli``).
* Jenis kelamin, BBLR/prematur, imunisasi, sanitasi, dan faktor risiko lain
  **tidak ada** di rekap Excel, sehingga diisi sebagai ``asumsi``/``dummy``
  dan ditandai jelas di kolom ``data_source`` agar tidak diklaim sebagai data
  asli. Lihat ``docs/CATATAN_DATA.md``.
"""

from __future__ import annotations

import csv
import hashlib
import random
from datetime import date
from pathlib import Path

from sqlalchemy import select

from .config import settings
from .db import SessionLocal
from .models import (
    AuditLog,
    Child,
    Inference,
    Measurement,
    RiskFactor,
    Rule,
    RuleStatus,
    Sex,
    User,
    Visit,
    WhoLms,
    ZScore,
)
from .security import hash_password
from .services.inference import DEFAULT_RULES, validate_condition
from .services.zscore.references import INDICATORS, DATA_DIR, load_table

SEED_FILE = "Rekap_Posyandu_Kalimas_2026.xlsx"
POSYANDU_NAME = "Posyandu Kalimas"

MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Ags", "Sep", "Okt", "Nov", "Des",
]

DEMO_USERS = [
    ("kader", "Kader Posyandu", "kader123", "kader", POSYANDU_NAME),
    ("bidan", "Bidan Desa", "bidan123", "bidan", "Puskesmas Kalimas"),
    ("gizi", "Ahli Gizi Puskesmas", "gizi123", "ahli_gizi", "Puskesmas Kalimas"),
    ("dokter", "Dokter Puskesmas", "dokter123", "dokter", "Puskesmas Kalimas"),
    ("pakar", "Dosen Pakar Gizi", "pakar123", "pakar", "Universitas Bhayangkara"),
    ("admin", "Administrator Sistem", "admin123", "admin", "Universitas Bhayangkara"),
]


# ------------------------------------------------------------------ dasar
def seed_users(db) -> int:
    created = 0
    from .models import Role

    for username, full_name, password, role, fasilitas in DEMO_USERS:
        existing = (
            db.execute(select(User).where(User.username == username)).scalars().first()
        )
        if existing:
            continue
        db.add(
            User(
                username=username,
                full_name=full_name,
                password_hash=hash_password(password),
                role=Role(role),
                fasilitas=fasilitas,
            )
        )
        created += 1

    db.flush()

    # Akun administrasi cadangan bila daftar pengguna demo diubah.
    if not db.execute(select(User).limit(1)).scalars().first():
        db.add(
            User(
                username="admin",
                full_name="Administrator",
                password_hash=hash_password("admin123"),
                role=Role.ADMIN,
                fasilitas="Sistem",
            )
        )
        created += 1
    db.commit()
    return created


def seed_reference_metadata(db) -> int:
    """Catat versi dan checksum tabel LMS yang dipakai (NFR-03, audit)."""
    created = 0
    for indicator, (filename, key_name) in INDICATORS.items():
        path = DATA_DIR / filename
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()[:32]
        for sex in ("1", "2"):
            exists = (
                db.execute(
                    select(WhoLms).where(
                        WhoLms.indicator == indicator, WhoLms.sex == sex
                    )
                )
                .scalars()
                .first()
            )
            if exists:
                continue
            table = load_table(indicator, sex)
            db.add(
                WhoLms(
                    indicator=indicator,
                    sex=sex,
                    version="who-2006",
                    key_name=key_name,
                    key_min=table.minimum,
                    key_max=table.maximum,
                    rows=len(table.keys),
                    checksum=checksum,
                )
            )
            created += 1
    db.commit()
    return created


def seed_rules(db) -> int:
    created = 0
    for rule in DEFAULT_RULES:
        if db.get(Rule, rule["rule_id"]) is not None:
            continue
        validate_condition(rule["condition"])
        db.add(
            Rule(
                rule_id=rule["rule_id"],
                title=rule["title"],
                condition=rule["condition"],
                action=rule["action"],
                cf=rule["cf"],
                priority=rule["priority"],
                level=rule["level"],
                source_ref=rule["source_ref"],
                status=RuleStatus.AKTIF,
                approved_by="Dr. Tb. Ai Munandar, S.Kom., MT (Dosen Pengampu)",
                created_by="seed",
            )
        )
        created += 1
    db.commit()
    return created


# ------------------------------------------------------------ data posyandu
def _parse_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            from datetime import datetime

            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _num(value) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def read_rekap(path: Path) -> list[dict]:
    """Baca sheet ``Rekap Gabungan`` menjadi daftar per balita."""
    import openpyxl

    workbook = openpyxl.load_workbook(path, data_only=True)
    sheet = workbook["Rekap Gabungan"]
    rows = list(sheet.iter_rows(values_only=True))
    header_month, header_field = rows[0], rows[1]

    month_start: dict[str, int] = {}
    for index, value in enumerate(header_month):
        if isinstance(value, str) and value.strip() in MONTHS:
            month_start[value.strip()] = index

    children: list[dict] = []
    for row in rows[2:]:
        if row[0] is None or row[1] is None:
            continue
        child = {
            "no": int(row[0]),
            "name": str(row[1]).strip(),
            "birth_date": _parse_date(row[2]),
            "visits": [],
        }
        for month, start in month_start.items():
            bb, tb, lk, lila, vita = (
                row[start],
                row[start + 1],
                row[start + 2],
                row[start + 3],
                row[start + 4] if start + 4 < len(row) else None,
            )
            if all(v in (None, "") for v in (bb, tb, lk, lila, vita)):
                continue
            child["visits"].append(
                {
                    "month": month,
                    "weight_kg": _num(bb),
                    "length_cm": _num(tb),
                    "head_circ_cm": _num(lk),
                    "muac_cm": _num(lila),
                    "vit_a": str(vita).strip() == "✓" if vita else False,
                }
            )
        children.append(child)
    return children


def _visit_date(month: str, year: int = 2026) -> date:
    """Tanggal penimbangan bulanan: pertengahan bulan (tanggal 15)."""
    return date(year, MONTHS.index(month) + 1, 15)


#: Asumsi jenis kelamin. Rekap Excel tidak memuat kolom ini, padahal z-score
#: WHO wajib dipisah laki-laki/perempuan. Nilai di bawah adalah tebakan dari
#: nama dan ditandai ``asumsi`` pada ``Child.data_source``; petugas dapat
#: mengoreksinya lewat PATCH /children/{id}.
SEX_ASSUMPTION = {
    "Mediya Mega Humamira Sibarani": "P",
    "Beruasi Akira Wiar Sibarani": "P",
    "Gohi / Abigail Novena Gohi": "P",
    "Nabila Putri Ade": "P",
    "Zihan": "L",
    "Aira Dwi Rahmadani": "P",
    "Abia Octavine Gunawan": "P",
    "Kanzia Almahira": "P",
    "Delwyn Halsali Perangin Angin": "L",
    "Pepayosa Perangin Angin": "P",
    "Siti Fatimah": "P",
    "Naika (Cuci Naika Nurhasanah)": "P",
    "Kamila Syifa Azzahra": "P",
    "Azkia Meysha Kamari": "P",
    "Arsila Kenara Arifin (Inara)": "P",
    "Arsyila Safaluna": "P",
    "Yosei (Lionel?)": "L",
    "Hosen Liavtono": "L",
    "Keylin": "P",
    "Rafka Alfarezky Wira": "L",
    "Ghailan Xabi Andriansyah": "L",
    "M. Rayyan Al-Farizai": "L",
    "Ramdani Ardiyan": "L",
    "Enzo Malik Husain Ali": "L",
    "Xavier Gavenzlie Navarez": "L",
    "Ezrailan Afzal Wijaya": "L",
    "El Barca Kairan Pratama (bacaan perlu cek)": "L",
    "Muhammad Sidik": "L",
}

#: Faktor risiko contoh untuk demo (ditandai ``dummy`` pada RiskFactor.source).
RISK_DUMMY = {
    "Beruasi Akira Wiar Sibarani": ["imunisasi_tidak_lengkap", "sanitasi_buruk"],
    "Gohi / Abigail Novena Gohi": ["mpasi_tidak_adekuat"],
    "Nabila Putri Ade": ["infeksi_berulang", "sanitasi_buruk"],
    "Zihan": ["bblr"],
    "Aira Dwi Rahmadani": ["asi_eksklusif"],
    "Abia Octavine Gunawan": ["mpasi_tidak_adekuat", "imunisasi_tidak_lengkap"],
    "Delwyn Halsali Perangin Angin": ["sanitasi_buruk"],
    "Pepayosa Perangin Angin": ["infeksi_berulang"],
    "Siti Fatimah": ["mpasi_tidak_adekuat"],
    "Naika (Cuci Naika Nurhasanah)": ["wilayah_endemis"],
    "Kamila Syifa Azzahra": ["sanitasi_buruk", "imunisasi_tidak_lengkap"],
    "Azkia Meysha Kamari": ["asi_eksklusif"],
    "Yosei (Lionel?)": ["kontak_tbc"],
    "Hosen Liavtono": ["sanitasi_buruk", "infeksi_berulang"],
    "Keylin": ["mpasi_tidak_adekuat"],
    "Muhammad Sidik": ["imunisasi_tidak_lengkap"],
}


def seed_children(db, path: Path) -> tuple[int, int]:
    """Impor balita + kunjungan + pengukuran; hitung z-score tanpa inferensi."""
    from .services.zscore import (
        ZScoreError,
        age_in_days,
        classify_lhfa,
        classify_wfa,
        classify_wfl,
        compute,
        compute_weight_for_length,
    )

    data = read_rekap(path)
    created_children = 0
    created_visits = 0
    skipped: list[str] = []

    for index, item in enumerate(data, start=1):
        if item["birth_date"] is None:
            skipped.append(
                f"{item['name']}: tanggal lahir tidak terbaca pada kartu"
            )
            continue
        pseudonym = f"BLT-2026-{index:04d}"
        child = (
            db.execute(select(Child).where(Child.pseudonym == pseudonym))
            .scalars()
            .first()
        )
        if child is None:
            sex_value = SEX_ASSUMPTION.get(item["name"], "P")
            child = Child(
                pseudonym=pseudonym,
                display_name=item["name"],
                birth_date=item["birth_date"],
                sex=Sex(sex_value),
                data_source="asumsi",
                posyandu=POSYANDU_NAME,
                birth_history=(
                    "Jenis kelamin tidak tercatat pada rekap Excel; diisi sebagai "
                    "asumsi untuk keperluan demo (z-score WHO memerlukan pemisahan "
                    "laki-laki/perempuan)."
                ),
            )
            # Faktor risiko dummy yang bersifat bawaan anak.
            if "bblr" in RISK_DUMMY.get(item["name"], []):
                child.birth_weight_kg = 2.3
            db.add(child)
            db.flush()
            created_children += 1

        for visit_data in item["visits"]:
            vdate = _visit_date(visit_data["month"])
            if vdate < child.birth_date:
                skipped.append(
                    f"{item['name']}: kolom {visit_data['month']} 2026 jatuh "
                    "sebelum tanggal lahir (kemungkinan salah kolom bulan)"
                )
                continue
            exists = (
                db.execute(
                    select(Visit).where(
                        Visit.child_id == child.child_id, Visit.visit_date == vdate
                    )
                )
                .scalars()
                .first()
            )
            if exists:
                continue

            visit = Visit(
                child_id=child.child_id,
                visit_date=vdate,
                posyandu=POSYANDU_NAME,
                notes="Diimpor dari rekap kartu Posyandu (transkripsi).",
            )
            db.add(visit)
            db.flush()

            weight = visit_data["weight_kg"]
            length = visit_data["length_cm"]
            mode = "height" if (age_in_days(child.birth_date, vdate) // 30) >= 24 else "length"

            db.add(
                Measurement(
                    visit_id=visit.visit_id,
                    weight_kg=weight,
                    length_cm=length,
                    head_circ_cm=visit_data["head_circ_cm"],
                    muac_cm=visit_data["muac_cm"],
                    measure_mode=mode,
                    vit_a=visit_data["vit_a"],
                )
            )

            try:
                days = age_in_days(child.birth_date, vdate)
            except ZScoreError:
                days = None

            if days is not None and 0 <= days <= 1856:
                if weight:
                    try:
                        res = compute("wfa", child.sex.value, weight, age_days=days)
                        db.add(
                            ZScore(
                                visit_id=visit.visit_id,
                                indicator="wfa",
                                z_value=round(res.z, 4),
                                l=res.l, m=res.m, s=res.s,
                                category=classify_wfa(res.z),
                                adjusted=res.adjusted,
                            )
                        )
                    except ZScoreError:
                        pass
                if length:
                    try:
                        res = compute("lhfa", child.sex.value, length, age_days=days)
                        db.add(
                            ZScore(
                                visit_id=visit.visit_id,
                                indicator="lhfa",
                                z_value=round(res.z, 4),
                                l=res.l, m=res.m, s=res.s,
                                category=classify_lhfa(res.z),
                                adjusted=res.adjusted,
                            )
                        )
                    except ZScoreError:
                        pass
                if weight and length:
                    try:
                        res = compute_weight_for_length(
                            child.sex.value, weight, length, length_unit=mode
                        )
                        db.add(
                            ZScore(
                                visit_id=visit.visit_id,
                                indicator=res.indicator,
                                z_value=round(res.z, 4),
                                l=res.l, m=res.m, s=res.s,
                                category=classify_wfl(res.z),
                                adjusted=res.adjusted,
                            )
                        )
                    except ZScoreError:
                        pass

            created_visits += 1

        # Faktor risiko dummy pada kunjungan terakhir.
        factors = RISK_DUMMY.get(item["name"], [])
        if factors:
            last_visit = (
                db.execute(
                    select(Visit)
                    .where(Visit.child_id == child.child_id)
                    .order_by(Visit.visit_date.desc())
                    .limit(1)
                )
                .scalars()
                .first()
            )
            if last_visit is not None:
                for code in factors:
                    exists = (
                        db.execute(
                            select(RiskFactor).where(
                                RiskFactor.visit_id == last_visit.visit_id,
                                RiskFactor.factor_code == code,
                            )
                        )
                        .scalars()
                        .first()
                    )
                    if exists is None:
                        db.add(
                            RiskFactor(
                                visit_id=last_visit.visit_id,
                                factor_code=code,
                                value="ya",
                                source="dummy",
                                note="Faktor risiko contoh untuk demo; bukan data kartu.",
                            )
                        )
    db.commit()
    if skipped:
        print("[seed] baris dilewati:")
        for line in skipped:
            print("  -", line)
    return created_children, created_visits


def seed_inferences(db, limit: int = 200) -> int:
    """Hitung inferensi untuk kunjungan terakhir tiap balita yang belum punya.

    Hanya kunjungan dengan usia 0-59 bulan yang diproses, sesuai ruang lingkup
    sistem. Kunjungan di luar itu dilewati (bukan kesalahan data).
    """
    from .models import Child as ChildModel
    from .services.assessment import assess
    from .services.zscore import age_in_days
    from .schemas import AssessmentRequest

    count = 0
    skipped_out_of_scope = 0
    children = (
        db.execute(select(ChildModel).where(ChildModel.deleted_at.is_(None)))
        .scalars()
        .all()
    )
    for child in children:
        visits = (
            db.execute(
                select(Visit)
                .where(Visit.child_id == child.child_id)
                .order_by(Visit.visit_date.desc())
            )
            .scalars()
            .all()
        )
        target = None
        for visit in visits:
            days = age_in_days(child.birth_date, visit.visit_date)
            if 0 <= days <= 1856 and visit.measurement is not None:
                target = visit
                break
        if target is None:
            skipped_out_of_scope += 1
            continue
        if target.inference is not None:
            continue

        meas = target.measurement
        factors = [
            {"factor_code": rf.factor_code, "value": rf.value, "source": rf.source}
            for rf in target.risk_factors
        ]
        payload = AssessmentRequest(
            child_id=child.child_id,
            visit_date=target.visit_date,
            weight_kg=meas.weight_kg,
            length_cm=meas.length_cm,
            head_circ_cm=meas.head_circ_cm,
            muac_cm=meas.muac_cm,
            measure_mode=meas.measure_mode,
            edema=meas.edema,
            vit_a=meas.vit_a,
            risk_factors=factors,
            notes=target.notes,
        )
        try:
            assess(db, child, payload, actor="seed", actor_role="admin")
            count += 1
        except Exception as exc:
            db.rollback()
            print(f"[seed] inferensi dilewati untuk {child.pseudonym}: {exc}")
            continue
        if count >= limit:
            break

    if skipped_out_of_scope:
        print(
            f"[seed] {skipped_out_of_scope} balita tidak punya kunjungan "
            "dalam rentang 0-59 bulan."
        )
    return count


def seed_all() -> dict:
    """Jalankan seluruh seed. Mengembalikan ringkasan jumlah baris baru."""
    db = SessionLocal()
    summary: dict[str, int] = {}
    try:
        summary["users"] = seed_users(db)
        summary["reference_tables"] = seed_reference_metadata(db)
        summary["rules"] = seed_rules(db)

        path = settings.seed_dir / SEED_FILE
        if path.exists():
            children, visits = seed_children(db, path)
            summary["children"] = children
            summary["visits"] = visits
            summary["inferences"] = seed_inferences(db)
        else:
            summary["children"] = 0
            summary["visits"] = 0
            summary["inferences"] = 0

        db.add(
            AuditLog(
                actor="system",
                actor_role="system",
                event_type="seed.completed",
                metadata_json=summary,
            )
        )
        db.commit()
    finally:
        db.close()
    return summary


if __name__ == "__main__":
    print(seed_all())
