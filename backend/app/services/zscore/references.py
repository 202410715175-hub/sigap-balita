"""Pemuatan tabel referensi LMS WHO Child Growth Standards.

Tabel LMS disimpan sebagai CSV di direktori ``data/``:

* ``wfa.csv``   - weight-for-age (BB/U), kunci: umur (hari)
* ``lhfa.csv``  - length/height-for-age (PB/U atau TB/U), kunci: umur (hari)
* ``wfl.csv``   - weight-for-length (BB/PB), kunci: panjang badan (cm)
* ``wfh.csv``   - weight-for-height (BB/TB), kunci: tinggi badan (cm)
* ``muac.csv``  - mid-upper arm circumference-for-age (LiLA/U), kunci: umur (hari)

Kolom: ``sex, key, l, m, s`` dengan ``sex`` 1 = laki-laki, 2 = perempuan.
Sumber: WHO Multicentre Growth Reference Study (2006).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

#: Nama indikator -> (berkas, nama kolom kunci)
INDICATORS = {
    "wfa": ("wfa.csv", "age"),
    "lhfa": ("lhfa.csv", "age"),
    "wfl": ("wfl.csv", "length"),
    "wfh": ("wfh.csv", "height"),
    "muac": ("muac.csv", "age"),
}

SEX_CODE = {
    "l": "1",
    "p": "2",
    "m": "1",
    "f": "2",
    "1": "1",
    "2": "2",
    "laki-laki": "1",
    "laki laki": "1",
    "lelaki": "1",
    "perempuan": "2",
}
SEX_LABEL = {"1": "Laki-laki", "2": "Perempuan"}


class ReferenceOutOfRange(ValueError):
    """Nilai ukur berada di luar rentang tabel referensi WHO."""

    def __init__(self, indicator: str, key: float, low: float, high: float) -> None:
        self.indicator = indicator
        self.key = key
        self.low = low
        self.high = high
        super().__init__(
            f"Nilai {key} di luar rentang tabel {indicator.upper()} "
            f"({low}-{high})."
        )


@dataclass(frozen=True)
class LmsTable:
    """Tabel LMS untuk satu indikator dan satu jenis kelamin."""

    indicator: str
    sex: str
    key_name: str
    keys: tuple[float, ...]
    l: tuple[float, ...]
    m: tuple[float, ...]
    s: tuple[float, ...]

    @property
    def minimum(self) -> float:
        return self.keys[0]

    @property
    def maximum(self) -> float:
        return self.keys[-1]

    def __contains__(self, value: float) -> bool:
        return self.minimum <= value <= self.maximum

    def at(self, value: float) -> tuple[float, float, float]:
        """Ambil (L, M, S) pada ``value``, dengan interpolasi linear bila perlu.

        Tabel BB/U dan PB/U WHO tersedia per hari sehingga interpolasi hampir
        selalu eksak. Tabel BB/PB dan BB/TB berjarak 0,1 cm.
        """
        if not self:
            raise ReferenceOutOfRange(
                self.indicator, value, self.minimum, self.maximum
            )
        keys = self.keys
        # Pencarian biner: tabel berukuran ~1800-2600 baris.
        lo, hi = 0, len(keys) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if keys[mid] == value:
                return self.l[mid], self.m[mid], self.s[mid]
            if keys[mid] < value:
                lo = mid + 1
            else:
                hi = mid - 1
        # lo = indeks pertama > value, hi = indeks terakhir < value
        lower = hi
        upper = lo
        if upper >= len(keys):
            return self.l[lower], self.m[lower], self.s[lower]
        k0, k1 = keys[lower], keys[upper]
        if k1 == k0:
            return self.l[lower], self.m[lower], self.s[lower]
        weight = (value - k0) / (k1 - k0)
        return (
            self.l[lower] + weight * (self.l[upper] - self.l[lower]),
            self.m[lower] + weight * (self.m[upper] - self.m[lower]),
            self.s[lower] + weight * (self.s[upper] - self.s[lower]),
        )


def normalize_sex(sex: str) -> str:
    """Terima 'L'/'P'/'laki-laki'/'perempuan'/1/2, kembalikan '1' atau '2'."""
    key = str(sex).strip().lower()
    if key not in SEX_CODE:
        raise ValueError(
            f"Jenis kelamin '{sex}' tidak dikenali. Gunakan 'L' atau 'P'."
        )
    return SEX_CODE[key]


@lru_cache(maxsize=16)
def load_table(indicator: str, sex: str) -> LmsTable:
    """Muat tabel LMS (di-cache agar tidak dibaca ulang tiap perhitungan)."""
    indicator = indicator.lower()
    if indicator not in INDICATORS:
        raise ValueError(f"Indikator '{indicator}' tidak dikenal.")
    filename, key_name = INDICATORS[indicator]
    code = normalize_sex(sex)

    keys: list[float] = []
    l_vals: list[float] = []
    m_vals: list[float] = []
    s_vals: list[float] = []

    with open(DATA_DIR / filename, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if row["sex"].strip() != code:
                continue
            keys.append(float(row[key_name]))
            l_vals.append(float(row["l"]))
            m_vals.append(float(row["m"]))
            s_vals.append(float(row["s"]))

    if not keys:
        raise RuntimeError(
            f"Tabel {indicator} untuk jenis kelamin {code} tidak ditemukan."
        )

    order = sorted(range(len(keys)), key=lambda i: keys[i])
    return LmsTable(
        indicator=indicator,
        sex=code,
        key_name=key_name,
        keys=tuple(keys[i] for i in order),
        l=tuple(l_vals[i] for i in order),
        m=tuple(m_vals[i] for i in order),
        s=tuple(s_vals[i] for i in order),
    )


def reference_bounds(indicator: str, sex: str) -> tuple[float, float]:
    """Rentang kunci yang tersedia untuk indikator, mis. (0, 1826) hari."""
    table = load_table(indicator, sex)
    return table.minimum, table.maximum
