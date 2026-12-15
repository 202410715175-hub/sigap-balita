"""Perhitungan z-score antropometri anak sesuai WHO Child Growth Standards.

Rujukan:
    WHO Multicentre Growth Reference Study Group, *WHO Child Growth Standards:
    Length/height-for-age, weight-for-age, weight-for-length, weight-for-height
    and body mass index-for-age*, WHO, Geneva, 2006.

Implementasi mengikuti ``anthro`` (paket R resmi WHO), termasuk:

* rumus LMS untuk nilai di dalam rentang ±3 SD;
* koreksi nilai ekstrem (|z| > 3) untuk indikator berbasis berat
  (BB/U, BB/PB, BB/TB) memakai selisih SD yang berdekatan;
* indikator berbasis panjang/tinggi (PB/U) dan LiLA tidak dikoreksi,
  karena sebaran referensinya tetap valid jauh dari median.

Modul ini murni fungsi (tidak menyentuh database) agar mudah diuji.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from .references import LmsTable, load_table, normalize_sex, reference_bounds

#: Toleransi selisih terhadap kalkulator referensi WHO (FR-02: ≤ 0,01 SD).
ACCEPTABLE_DELTA = 0.01

#: Indikator yang menerapkan koreksi nilai ekstrem.
WEIGHT_BASED = {"wfa", "wfl", "wfh"}

INDICATOR_LABEL = {
    "wfa": "BB/U",
    "lhfa": "PB/U",
    "wfl": "BB/PB",
    "wfh": "BB/TB",
    "muac": "LiLA/U",
}


class ZScoreError(ValueError):
    """Input tidak memenuhi syarat perhitungan z-score."""

    def __init__(self, message: str, field: str = "input") -> None:
        self.field = field
        super().__init__(message)


@dataclass(frozen=True)
class ZScoreResult:
    """Hasil satu perhitungan z-score."""

    indicator: str
    sex: str
    key_name: str
    key_value: float
    measure: float
    l: float
    m: float
    s: float
    z: float
    adjusted: bool
    formula: str

    @property
    def label(self) -> str:
        return INDICATOR_LABEL.get(self.indicator, self.indicator.upper())

    def as_dict(self) -> dict:
        return {
            "indicator": self.indicator,
            "label": self.label,
            "sex": self.sex,
            "key_name": self.key_name,
            "key_value": round(self.key_value, 2),
            "measure": self.measure,
            "lms": {"l": round(self.l, 6), "m": round(self.m, 6), "s": round(self.s, 6)},
            "z": round(self.z, 4),
            "adjusted": self.adjusted,
            "formula": self.formula,
        }


def age_in_days(birth_date: date, measured_on: date) -> int:
    """Umur dalam hari penuh (bukan bulan pecahan) sesuai konvensi WHO."""
    delta = (measured_on - birth_date).days
    if delta < 0:
        raise ZScoreError(
            "Tanggal pengukuran lebih awal daripada tanggal lahir.", field="measured_on"
        )
    return delta


def _lms_z(value: float, l: float, m: float, s: float) -> float:
    """Rumus LMS dasar (tanpa koreksi nilai ekstrem)."""
    if value <= 0 or m <= 0:
        raise ZScoreError("Nilai ukur dan median referensi harus positif.")
    if abs(l) < 1e-12:
        return math.log(value / m) / s
    return (((value / m) ** l) - 1.0) / (l * s)


def _scores_at(table: LmsTable, key_value: float, measure: float) -> tuple[float, float, float, float]:
    """Hitung z untuk satu nilai ukur.

    ``key_value`` adalah kunci tabel (umur dalam hari untuk indikator berbasis
    umur, panjang/tinggi dalam cm untuk BB/PB dan BB/TB), sedangkan ``measure``
    adalah nilai yang dinilai (berat badan, panjang badan, atau LiLA).

    Mengembalikan ``(z, l, m, s)`` dengan ``z`` sudah dikoreksi bila indikator
    berbasis berat dan |z| > 3.
    """
    l, m, s = table.at(key_value)
    z = _lms_z(measure, l, m, s)
    if table.indicator not in WEIGHT_BASED or -3.0 <= z <= 3.0:
        return z, l, m, s

    def sd(points: float) -> float:
        """Nilai ukur pada ``points`` SD dari median untuk LMS ini."""
        if abs(l) > 1e-12:
            return m * (1.0 + l * s * points) ** (1.0 / l)
        return m * math.exp(s * points)

    if z > 3.0:
        upper, lower = sd(3.0), sd(2.0)
        if upper - lower <= 0:
            return z, l, m, s
        return 3.0 + (measure - upper) / (upper - lower), l, m, s

    lower, upper = sd(-3.0), sd(-2.0)
    if upper - lower <= 0:
        return z, l, m, s
    return -3.0 + (measure - lower) / (upper - lower), l, m, s


def compute(
    indicator: str,
    sex: str,
    value: float,
    age_days: int | None = None,
    length_unit: str | None = None,
) -> ZScoreResult:
    """Hitung z-score untuk satu indikator.

    Args:
        indicator: ``wfa``, ``lhfa``, ``wfl``, ``wfh``, atau ``muac``.
        sex: ``L``/``P``.
        value: nilai ukur (kg untuk berat, cm untuk panjang/LiLA).
        age_days: umur dalam hari; wajib untuk indikator berbasis umur.
        length_unit: ``'length'`` (berbaring, < 24 bulan) atau ``'height'``
            (berdiri, ≥ 24 bulan). Menentukan tabel BB/PB vs BB/TB.

    Raises:
        ZScoreError: bila input tidak valid atau di luar rentang referensi.
    """
    indicator = (indicator or "").lower()
    if indicator not in INDICATOR_LABEL:
        raise ZScoreError(f"Indikator '{indicator}' tidak dikenal.", field="indicator")

    code = normalize_sex(sex)
    if value is None:
        raise ZScoreError("Nilai ukur wajib diisi.", field="value")
    if value <= 0:
        raise ZScoreError("Nilai ukur harus lebih besar dari nol.", field="value")

    if indicator in {"wfa", "lhfa", "muac"}:
        if age_days is None:
            raise ZScoreError("Umur (hari) wajib untuk indikator ini.", field="age_days")
        low, high = reference_bounds(indicator, code)
        if not (low <= age_days <= high):
            raise ZScoreError(
                f"Umur {age_days} hari di luar rentang referensi "
                f"{int(low)}-{int(high)} hari.",
                field="age_days",
            )
        table = load_table(indicator, code)
        z, l, m, s = _scores_at(table, float(age_days), float(value))
        raw = _lms_z(float(value), l, m, s)
        return ZScoreResult(
            indicator=indicator,
            sex=code,
            key_name="age",
            key_value=float(age_days),
            measure=float(value),
            l=l,
            m=m,
            s=s,
            z=z,
            adjusted=abs(raw - z) > 1e-9,
            formula="LMS" + (" + koreksi nilai ekstrem" if abs(raw - z) > 1e-9 else ""),
        )

    if indicator in {"wfl", "wfh"}:
        raise ZScoreError(
            "Gunakan compute_weight_for_length() untuk BB/PB dan BB/TB.",
            field="indicator",
        )

    raise ZScoreError(f"Indikator '{indicator}' tidak dikenal.", field="indicator")


def compute_weight_for_length(
    sex: str, weight_kg: float, length_cm: float, length_unit: str = "length"
) -> ZScoreResult:
    """Hitung BB/PB (anak < 24 bulan, diukur berbaring) atau BB/TB (≥ 24 bulan)."""
    code = normalize_sex(sex)
    if weight_kg is None or weight_kg <= 0:
        raise ZScoreError("Berat badan harus lebih besar dari nol.", field="weight_kg")
    if length_cm is None or length_cm <= 0:
        raise ZScoreError("Panjang/tinggi badan harus lebih besar dari nol.", field="length_cm")

    use_height = (length_unit or "length").lower() in {"height", "tb", "standing"}
    chosen = "wfh" if use_height else "wfl"
    low, high = reference_bounds(chosen, code)
    if not (low <= length_cm <= high):
        alternative = "wfl" if chosen == "wfh" else "wfh"
        alt_low, alt_high = reference_bounds(alternative, code)
        raise ZScoreError(
            f"Panjang/tinggi {length_cm:g} cm di luar rentang "
            f"{INDICATOR_LABEL[chosen]} ({low:g}-{high:g} cm). "
            f"Tabel {INDICATOR_LABEL[alternative]} tersedia "
            f"{alt_low:g}-{alt_high:g} cm.",
            field="length_cm",
        )

    table = load_table(chosen, code)
    z, l, m, s = _scores_at(table, float(length_cm), float(weight_kg))
    raw = _lms_z(float(weight_kg), l, m, s)

    return ZScoreResult(
        indicator=chosen,
        sex=code,
        key_name="length",
        key_value=float(length_cm),
        measure=float(weight_kg),
        l=l,
        m=m,
        s=s,
        z=z,
        adjusted=abs(raw - z) > 1e-9,
        formula="LMS" + (" + koreksi nilai ekstrem" if abs(raw - z) > 1e-9 else ""),
    )


def classify_wfa(z: float) -> str:
    """Kategori BB/U menurut Permenkes No. 2 Tahun 2020 (Tabel 8)."""
    if z < -3:
        return "Berat badan sangat kurang"
    if z < -2:
        return "Berat badan kurang"
    if z <= 1:
        return "Berat badan normal"
    return "Risiko berat badan lebih"


def classify_lhfa(z: float) -> str:
    """Kategori PB/U atau TB/U (usia 0-59 bulan)."""
    if z < -3:
        return "Sangat pendek"
    if z < -2:
        return "Pendek"
    if z <= 3:
        return "Normal"
    return "Tinggi"


def classify_wfl(z: float) -> str:
    """Kategori BB/PB atau BB/TB (gizi buruk .. obesitas)."""
    if z < -3:
        return "Gizi buruk"
    if z < -2:
        return "Gizi kurang"
    if z <= 1:
        return "Gizi baik"
    if z <= 2:
        return "Berisiko gizi lebih"
    if z <= 3:
        return "Gizi lebih"
    return "Obesitas"
