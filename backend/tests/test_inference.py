"""Uji unit mesin inferensi: forward chaining, CF, resolusi konflik, rujukan."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.services.inference import (
    DEFAULT_RULES,
    RuleSpec,
    RuleValidationError,
    WorkingMemory,
    combine_cf,
    detect_faltering,
    evaluate,
    infer,
    run_forward_chaining,
    validate_condition,
)
from app.services.inference.engine import cf_label


def build_rules() -> list[RuleSpec]:
    return [
        RuleSpec(
            rule_id=r["rule_id"],
            title=r["title"],
            condition=r["condition"],
            action=r["action"],
            cf=r["cf"],
            priority=r["priority"],
            level=r["level"],
            source_ref=r["source_ref"],
        )
        for r in DEFAULT_RULES
    ]


def base_wm(**overrides) -> WorkingMemory:
    wm = WorkingMemory()
    wm.set("age_days", 900)
    wm.set("age_months", 29)
    wm.set("weight_kg", 12.5)
    wm.set("length_cm", 90.0)
    wm.set("risk_count", 0)
    wm.set("active_risk_codes", [])
    for key, value in overrides.items():
        wm.set(key, value)
    return wm


VISIT = date(2026, 12, 15)


class TestConditionEvaluation:
    def test_comparators(self):
        wm = base_wm(z_wfa=-2.5)
        assert evaluate({"fact": "z_wfa", "op": "lt", "value": -2}, wm)
        assert evaluate({"fact": "z_wfa", "op": "lte", "value": -2.5}, wm)
        assert not evaluate({"fact": "z_wfa", "op": "gt", "value": -2}, wm)

    def test_all_any_not(self):
        wm = base_wm(z_wfa=-2.5, edema=False)
        assert evaluate(
            {"all": [{"fact": "z_wfa", "op": "lt", "value": -2}]}, wm
        )
        assert evaluate(
            {
                "any": [
                    {"fact": "z_wfa", "op": "lt", "value": -9},
                    {"fact": "z_wfa", "op": "lt", "value": -2},
                ]
            },
            wm,
        )
        assert evaluate({"not": {"fact": "edema", "op": "eq", "value": True}}, wm)

    def test_missing_fact_is_false(self):
        wm = base_wm()
        assert not evaluate({"fact": "tidak_ada", "op": "eq", "value": True}, wm)

    def test_in_and_exists(self):
        wm = base_wm(status="Pendek")
        assert evaluate({"fact": "status", "in": ["Pendek", "Sangat pendek"]}, wm)
        assert evaluate({"fact": "status", "exists": True}, wm)
        assert evaluate({"fact": "lain", "exists": False}, wm)

    def test_validation_rejects_bad_structure(self):
        with pytest.raises(RuleValidationError):
            validate_condition({"op": "lt", "value": 1})
        with pytest.raises(RuleValidationError):
            validate_condition({"fact": "x", "op": "salah", "value": 1})
        with pytest.raises(RuleValidationError):
            validate_condition({"all": []})

    def test_all_default_rules_are_valid(self):
        for rule in DEFAULT_RULES:
            validate_condition(rule["condition"])


class TestCertaintyFactor:
    def test_single(self):
        assert combine_cf([0.8]) == pytest.approx(0.8)

    def test_two_positive(self):
        """CF = CF1 + CF2 × (1 − CF1)."""
        assert combine_cf([0.6, 0.5]) == pytest.approx(0.8)

    def test_three_positive(self):
        assert combine_cf([0.5, 0.5, 0.5]) == pytest.approx(0.875)

    def test_bounded(self):
        assert 0 <= combine_cf([0.99, 0.99, 0.99]) <= 1

    def test_label_thresholds(self):
        assert cf_label(0.9) == "tinggi"
        assert cf_label(0.75) == "sedang"
        assert cf_label(0.5) == "rendah"


class TestFaltering:
    def test_detects_two_consecutive_failures(self):
        history = [
            {"visit_date": date(2026, 1, 15), "weight_kg": 10.0},
            {"visit_date": date(2026, 2, 15), "weight_kg": 9.8},
            {"visit_date": date(2026, 3, 15), "weight_kg": 9.7},
        ]
        faltering, reason = detect_faltering(history)
        assert faltering is True
        assert "tidak naik" in reason

    def test_normal_growth_not_flagged(self):
        history = [
            {"visit_date": date(2026, 1, 15), "weight_kg": 10.0},
            {"visit_date": date(2026, 2, 15), "weight_kg": 10.4},
            {"visit_date": date(2026, 3, 15), "weight_kg": 10.9},
        ]
        faltering, _ = detect_faltering(history)
        assert faltering is False

    def test_insufficient_history(self):
        history = [{"visit_date": date(2026, 1, 15), "weight_kg": 10.0}]
        faltering, _ = detect_faltering(history)
        assert faltering is False


class TestForwardChaining:
    def test_severe_underweight_fires_r01(self):
        wm = base_wm(z_wfa=-3.4, z_lhfa=-1.0)
        result = infer(wm, build_rules(), VISIT)
        fired = {f.rule.rule_id for f in result.fired}
        assert "R-01" in fired
        assert result.referral_level >= 2
        assert result.category.startswith("Berat badan sangat kurang")

    def test_stunted_child_fires_r05(self):
        wm = base_wm(z_wfa=-1.2, z_lhfa=-2.6, faltering=False)
        result = infer(wm, build_rules(), VISIT)
        fired = {f.rule.rule_id for f in result.fired}
        assert "R-05" in fired
        assert result.referral_level >= 1

    def test_danger_sign_dominates_conflict(self):
        """RB-03: tanda bahaya mengalahkan klasifikasi dan risiko."""
        wm = base_wm(z_wfl=-3.6, z_wfa=-1.0, z_lhfa=-1.0, edema=True)
        result = infer(wm, build_rules(), VISIT)
        assert result.urgent is True
        assert result.referral_level == 3
        assert "bahaya" in result.category.lower()
        # R-03 harus dijalankan paling awal.
        assert result.fired[0].rule.rule_id == "R-03"

    def test_normal_growth(self):
        wm = base_wm(z_wfa=0.2, z_lhfa=0.1, z_wfl=0.3, risk_count=0)
        result = infer(wm, build_rules(), VISIT)
        fired = {f.rule.rule_id for f in result.fired}
        assert "R-09" in fired
        assert result.referral_level == 0
        assert result.category == "Pertumbuhan normal"

    def test_risk_factor_multiple(self):
        wm = base_wm(z_wfa=-1.0, z_lhfa=-1.0, risk_count=3)
        result = infer(wm, build_rules(), VISIT)
        fired = {f.rule.rule_id for f in result.fired}
        assert "R-06" in fired
        assert result.referral_level >= 1

    def test_rule_fires_only_once(self):
        """Prinsip refraction: aturan yang sama tidak menyala berulang."""
        wm = base_wm(z_wfa=-3.5)
        fired, _ = run_forward_chaining(build_rules(), wm)
        ids = [f.rule.rule_id for f in fired]
        assert len(ids) == len(set(ids))


class TestDataGaps:
    def test_missing_length_blocks_full_classification(self):
        wm = WorkingMemory()
        wm.set("age_days", 400)
        wm.set("age_months", 13)
        wm.set("weight_kg", 9.0)
        wm.set("risk_count", 0)
        wm.set("active_risk_codes", [])
        wm.set("z_wfa", -1.0)
        result = infer(wm, build_rules(), VISIT)
        assert result.data_complete is False
        assert any("panjang" in gap.lower() for gap in result.data_gaps)
        assert "R-10" in {f.rule.rule_id for f in result.fired}
        # CF diturunkan karena data tidak lengkap (RB-04).
        assert result.certainty_label in {"rendah", "sedang"}

    def test_implausible_measurement_halts_classification(self):
        """Nilai tidak masuk akal: sistem minta ukur ulang, bukan mengklasifikasi."""
        wm = base_wm(weight_kg=30.0, length_cm=60.0, z_wfa=-1.0, z_lhfa=-1.0)
        result = infer(wm, build_rules(), VISIT)
        assert "Data tidak valid" in result.category
        fired = {f.rule.rule_id for f in result.fired}
        assert fired == {"R-10"}
        assert "ukur ulang" in result.summary.lower()


class TestRecommendations:
    def test_every_recommendation_has_rule_and_reference(self):
        """FR-06: tiap rekomendasi wajib punya ID aturan dan rujukan pedoman."""
        wm = base_wm(z_wfa=-3.4, z_lhfa=-3.2)
        result = infer(wm, build_rules(), VISIT)
        assert result.recommendations
        for rec in result.recommendations:
            assert rec["rule_id"]
            assert rec["guideline_ref"]
            assert rec["content"]

    def test_follow_up_date_respects_level(self):
        wm = base_wm(z_wfl=-3.5, edema=True)
        result = infer(wm, build_rules(), VISIT)
        assert result.referral_level == 3
        for rec in result.recommendations:
            assert rec["follow_up_date"] <= VISIT + timedelta(days=1)

    def test_default_package_when_no_rule_recommends(self):
        wm = base_wm(z_wfa=-1.0, z_lhfa=-1.0)
        rules = [
            r for r in build_rules() if not r.action.get("recommendations")
        ]
        result = infer(wm, rules, VISIT)
        assert result.recommendations
        assert all(rec["rule_id"] for rec in result.recommendations)


class TestExplainability:
    def test_trace_records_reason(self):
        wm = base_wm(z_wfa=-3.2)
        result = infer(wm, build_rules(), VISIT)
        assert result.fired
        for item in result.fired:
            assert item.reason
            assert item.rule.source_ref

    def test_conflict_resolution_logged(self):
        wm = base_wm(z_wfa=-3.5, z_lhfa=-3.1, risk_count=3)
        result = infer(wm, build_rules(), VISIT)
        assert result.conflict_resolution

    def test_summary_uses_plain_language(self):
        wm = base_wm(z_wfa=0.1, z_lhfa=0.1)
        result = infer(wm, build_rules(), VISIT)
        assert "rekomendasi pendukung keputusan" in result.summary.lower()
        assert "diagnosis" in result.summary.lower()
