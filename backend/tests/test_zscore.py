"""Uji unit mesin z-score (FR-02, NFR-03, NFR-04).

Angka acuan diambil dari kasus uji resmi paket ``anthro`` WHO (R), sehingga
selisih dapat dibandingkan langsung dengan implementasi rujukan.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.services.zscore import (
    ZScoreError,
    age_in_days,
    classify_lhfa,
    classify_wfa,
    classify_wfl,
    compute,
    compute_weight_for_length,
)
from app.services.zscore.calculator import _lms_z
from app.services.zscore.references import load_table

TOLERANCE = 0.01  # FR-02: selisih ≤ 0,01 SD terhadap kalkulator referensi


class TestReferenceCases:
    """Kasus uji dari WHO anthro: test-zscore-weight-for-age.R."""

    def test_wfa_girl_17kg_1522days(self):
        """anthro: weight 17 kg, umur 1522 hari, perempuan -> z = 0,24."""
        result = compute("wfa", "P", 17, age_days=1522)
        assert result.z == pytest.approx(0.24, abs=TOLERANCE)
        assert result.adjusted is False

    def test_lhfa_boy_50cm_44days(self):
        """anthro: 50 cm, 44 hari, laki-laki -> ((50/56,4833)-1)/(0,03492)."""
        expected = round(((50 / 56.4833) - 1) / (0.03492 * 1), 2)
        result = compute("lhfa", "L", 50, age_days=44)
        assert result.z == pytest.approx(expected, abs=TOLERANCE)

    def test_wfa_reference_lms_matches_table(self):
        table = load_table("wfa", "2")
        l, m, s = table.at(1522)
        assert m == pytest.approx(16.433, abs=1e-6)
        assert l == pytest.approx(-0.3387, abs=1e-6)
        assert s == pytest.approx(0.14051, abs=1e-6)
        assert _lms_z(17, l, m, s) == pytest.approx(0.24, abs=TOLERANCE)


class TestExtremeCorrection:
    """Koreksi nilai ekstrem (|z| > 3) hanya untuk indikator berbasis berat."""

    def test_high_weight_uses_who_extrapolation(self):
        """Di atas +3 SD, WHO memakai ekstrapolasi linear terhadap jarak SD2-SD3.

        Rumus: z = 3 + (y − SD3pos) / (SD3pos − SD2pos). Nilai ini tidak harus
        lebih kecil dari z LMS mentah; yang penting rumusnya sama dengan rujukan.
        """
        result = compute("wfa", "L", 25, age_days=180)
        assert result.z > 3
        assert result.adjusted is True

        l, m, s = result.l, result.m, result.s
        sd3 = m * (1 + l * s * 3) ** (1 / l)
        sd2 = m * (1 + l * s * 2) ** (1 / l)
        expected = 3 + (25 - sd3) / (sd3 - sd2)
        assert result.z == pytest.approx(expected, abs=1e-9)

    def test_low_weight_uses_who_extrapolation(self):
        """Di bawah −3 SD: z = −3 + (y − SD3neg) / (SD2neg − SD3neg)."""
        result = compute("wfa", "L", 3, age_days=180)
        assert result.z < -3
        assert result.adjusted is True

        l, m, s = result.l, result.m, result.s
        sd3 = m * (1 + l * s * -3) ** (1 / l)
        sd2 = m * (1 + l * s * -2) ** (1 / l)
        expected = -3 + (3 - sd3) / (sd2 - sd3)
        assert result.z == pytest.approx(expected, abs=1e-9)

    def test_within_three_sd_not_adjusted(self):
        result = compute("wfa", "L", 9.5, age_days=365)
        assert -3 < result.z < 3
        assert result.adjusted is False

    def test_length_for_age_not_corrected(self):
        """PB/U tidak memakai koreksi ekstrem karena sebaran referensinya valid."""
        result = compute("lhfa", "L", 50, age_days=44)
        assert result.adjusted is False


class TestBoundaries:
    """Uji batas klasifikasi pada ambang −3, −2, −1, +1, +2, +3 SD."""

    @pytest.mark.parametrize(
        "z,expected",
        [
            (-3.01, "Berat badan sangat kurang"),
            (-3.0, "Berat badan kurang"),
            (-2.01, "Berat badan kurang"),
            (-2.0, "Berat badan normal"),
            (1.0, "Berat badan normal"),
            (1.01, "Risiko berat badan lebih"),
        ],
    )
    def test_classify_wfa(self, z, expected):
        assert classify_wfa(z) == expected

    @pytest.mark.parametrize(
        "z,expected",
        [
            (-3.01, "Sangat pendek"),
            (-3.0, "Pendek"),
            (-2.01, "Pendek"),
            (-2.0, "Normal"),
            (3.0, "Normal"),
            (3.01, "Tinggi"),
        ],
    )
    def test_classify_lhfa(self, z, expected):
        assert classify_lhfa(z) == expected

    @pytest.mark.parametrize(
        "z,expected",
        [
            (-3.01, "Gizi buruk"),
            (-3.0, "Gizi kurang"),
            (-2.0, "Gizi baik"),
            (1.0, "Gizi baik"),
            (1.01, "Berisiko gizi lebih"),
            (2.0, "Berisiko gizi lebih"),
            (2.01, "Gizi lebih"),
            (3.0, "Gizi lebih"),
            (3.01, "Obesitas"),
        ],
    )
    def test_classify_wfl(self, z, expected):
        assert classify_wfl(z) == expected


class TestWeightForLength:
    def test_length_mode_uses_wfl_table(self):
        result = compute_weight_for_length("P", 5, 80, "length")
        assert result.indicator == "wfl"
        assert result.z < -3  # 5 kg untuk 80 cm memang sangat kurang

    def test_height_mode_uses_wfh_table(self):
        result = compute_weight_for_length("P", 11, 80, "height")
        assert result.indicator == "wfh"

    def test_length_out_of_range_raises(self):
        with pytest.raises(ZScoreError) as excinfo:
            compute_weight_for_length("P", 5, 200, "length")
        assert excinfo.value.field == "length_cm"
        assert "di luar rentang" in str(excinfo.value)


class TestValidation:
    def test_weight_zero_rejected(self):
        with pytest.raises(ZScoreError):
            compute("wfa", "L", 0, age_days=100)

    def test_negative_weight_rejected(self):
        with pytest.raises(ZScoreError):
            compute("wfa", "L", -1, age_days=100)

    def test_age_beyond_reference_rejected(self):
        with pytest.raises(ZScoreError) as excinfo:
            compute("wfa", "L", 20, age_days=1900)
        assert excinfo.value.field == "age_days"

    def test_unknown_sex_rejected(self):
        with pytest.raises(ValueError):
            compute("wfa", "X", 10, age_days=100)

    def test_measurement_before_birth_rejected(self):
        with pytest.raises(ZScoreError):
            age_in_days(date(2026, 5, 1), date(2026, 4, 1))


class TestAgeCalculation:
    def test_age_in_days_exact(self):
        assert age_in_days(date(2025, 1, 1), date(2026, 1, 1)) == 365

    def test_age_in_days_leap_year(self):
        assert age_in_days(date(2024, 1, 1), date(2025, 1, 1)) == 366


class TestTablesIntegrity:
    """NFR-03: tabel referensi lengkap dan versinya dapat diaudit."""

    @pytest.mark.parametrize("indicator", ["wfa", "lhfa", "wfl", "wfh", "muac"])
    @pytest.mark.parametrize("sex", ["1", "2"])
    def test_table_loaded_and_monotonic(self, indicator, sex):
        table = load_table(indicator, sex)
        assert len(table.keys) > 100
        assert list(table.keys) == sorted(table.keys)
        assert all(m > 0 for m in table.m)
        assert all(s > 0 for s in table.s)

    def test_wfa_range_covers_0_to_59_months(self):
        table = load_table("wfa", "1")
        assert table.minimum == 0
        assert table.maximum >= 1826

    def test_interpolation_midpoint(self):
        table = load_table("wfa", "1")
        exact = table.at(100.0)
        assert table.at(100.0) == exact
        # Interpolasi antara dua hari harus berada di antara nilai keduanya.
        low = table.at(100.0)[1]
        high = table.at(101.0)[1]
        mid = table.at(100.5)[1]
        assert low <= mid <= high
