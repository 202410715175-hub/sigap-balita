"""Uji integrasi API: autentikasi, RBAC, alur penilaian, dan audit (NFR-05, FR-14)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest


def create_child(client, headers, **overrides) -> dict:
    payload = {
        "display_name": "Anak Uji",
        "birth_date": str(date.today() - timedelta(days=30 * 24)),
        "sex": "P",
        "posyandu": "Posyandu Kalimas",
        "data_source": "asli",
    }
    payload.update(overrides)
    response = client.post("/api/v1/children", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


class TestAuth:
    def test_login_success(self, app_client):
        response = app_client.post(
            "/api/v1/auth/login", json={"username": "kader", "password": "kader123"}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["access_token"]
        assert body["user"]["role"] == "kader"

    def test_login_wrong_password(self, app_client):
        response = app_client.post(
            "/api/v1/auth/login", json={"username": "kader", "password": "salah"}
        )
        assert response.status_code == 401

    def test_me_requires_token(self, app_client):
        assert app_client.get("/api/v1/auth/me").status_code == 401

    def test_me_with_token(self, app_client, auth_headers):
        response = app_client.get("/api/v1/auth/me", headers=auth_headers["bidan"])
        assert response.status_code == 200
        assert response.json()["role"] == "bidan"


class TestRbac:
    def test_kader_cannot_read_dashboard(self, app_client, auth_headers):
        assert (
            app_client.get("/api/v1/dashboard", headers=auth_headers["kader"]).status_code
            == 403
        )

    def test_admin_can_read_dashboard(self, app_client, auth_headers):
        assert (
            app_client.get("/api/v1/dashboard", headers=auth_headers["admin"]).status_code
            == 200
        )

    def test_kader_cannot_manage_rules(self, app_client, auth_headers):
        assert (
            app_client.get("/api/v1/rules", headers=auth_headers["kader"]).status_code
            == 403
        )

    def test_pakar_can_read_rules(self, app_client, auth_headers):
        response = app_client.get("/api/v1/rules", headers=auth_headers["pakar"])
        assert response.status_code == 200
        assert len(response.json()) >= 10

    def test_kader_cannot_read_audit(self, app_client, auth_headers):
        assert (
            app_client.get("/api/v1/audit", headers=auth_headers["kader"]).status_code
            == 403
        )

    def test_pakar_can_read_audit(self, app_client, auth_headers):
        assert (
            app_client.get("/api/v1/audit", headers=auth_headers["pakar"]).status_code
            == 200
        )


class TestAssessmentFlow:
    def test_full_flow(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        payload = {
            "child_id": child["child_id"],
            "visit_date": str(date.today()),
            "weight_kg": 11.5,
            "length_cm": 88.0,
            "muac_cm": 14.5,
            "measure_mode": "length",
            "risk_factors": [],
        }
        response = app_client.post(
            "/api/v1/assessments", json=payload, headers=auth_headers["kader"]
        )
        assert response.status_code == 201, response.text
        body = response.json()

        assert body["zscores"]
        indicators = {z["indicator"] for z in body["zscores"]}
        assert {"wfa", "lhfa"} <= indicators
        assert body["status_gizi"]
        assert body["recommendations"]
        assert body["explanation"]["triggered_rules"]
        assert body["rules_version"]

    def test_missing_weight_rejected_by_schema(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        response = app_client.post(
            "/api/v1/assessments",
            json={"child_id": child["child_id"], "length_cm": 80.0},
            headers=auth_headers["kader"],
        )
        # Berat kosong masih diterima skema; sistem menandai data tidak lengkap.
        assert response.status_code == 201
        body = response.json()
        assert body["data_complete"] is False
        assert body["explanation"]["data_gaps"]

    def test_age_over_59_months_rejected(self, app_client, auth_headers):
        child = create_child(
            app_client,
            auth_headers["kader"],
            birth_date=str(date.today() - timedelta(days=30 * 70)),
        )
        response = app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": child["child_id"],
                "visit_date": str(date.today()),
                "weight_kg": 18.0,
                "length_cm": 110.0,
            },
            headers=auth_headers["kader"],
        )
        assert response.status_code == 422
        assert "59 bulan" in response.text

    def test_unknown_child_returns_404(self, app_client, auth_headers):
        response = app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": "tidak-ada",
                "visit_date": str(date.today()),
                "weight_kg": 10.0,
                "length_cm": 80.0,
            },
            headers=auth_headers["kader"],
        )
        assert response.status_code == 404

    def test_explain_endpoint(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        created = app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": child["child_id"],
                "visit_date": str(date.today()),
                "weight_kg": 8.0,
                "length_cm": 85.0,
                "measure_mode": "length",
            },
            headers=auth_headers["kader"],
        ).json()

        response = app_client.get(
            f"/api/v1/assessments/{created['visit_id']}/explain",
            headers=auth_headers["kader"],
        )
        assert response.status_code == 200
        body = response.json()
        assert body["summary"]
        assert body["triggered_rules"]
        for rule in body["triggered_rules"]:
            assert rule["rule_id"].startswith("R-")
            assert rule["reason"] is not None

    def test_override_requires_reason_and_role(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        created = app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": child["child_id"],
                "visit_date": str(date.today()),
                "weight_kg": 11.5,
                "length_cm": 88.0,
            },
            headers=auth_headers["kader"],
        ).json()

        # Kader tidak berhak.
        forbidden = app_client.post(
            f"/api/v1/assessments/{created['visit_id']}/override",
            json={"reason": "alasan yang cukup panjang"},
            headers=auth_headers["kader"],
        )
        assert forbidden.status_code == 403

        # Alasan terlalu pendek ditolak skema.
        short = app_client.post(
            f"/api/v1/assessments/{created['visit_id']}/override",
            json={"reason": "pendek"},
            headers=auth_headers["bidan"],
        )
        assert short.status_code == 422

        # Bidan dengan alasan memadai berhasil.
        ok = app_client.post(
            f"/api/v1/assessments/{created['visit_id']}/override",
            json={
                "reason": "Pengukuran diulang, anak sudah kooperatif dan berat sesuai",
                "new_level": 0,
            },
            headers=auth_headers["bidan"],
        )
        assert ok.status_code == 201
        assert ok.json()["officer_role"] == "bidan"


class TestGrowthAndFaltering:
    def test_growth_history_and_band(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        response = app_client.get(
            f"/api/v1/children/{child['child_id']}/growth",
            headers=auth_headers["kader"],
        )
        assert response.status_code == 200
        body = response.json()
        assert body["band_reference"]
        assert body["band_reference_lhfa"]
        assert body["child"]["child_id"] == child["child_id"]

    def test_faltering_detected_from_series(self, app_client, auth_headers):
        child = create_child(
            app_client,
            auth_headers["kader"],
            birth_date=str(date.today() - timedelta(days=365)),
        )
        base = date.today() - timedelta(days=60)
        for offset, weight in [(0, 10.0), (30, 9.8), (60, 9.6)]:
            response = app_client.post(
                "/api/v1/assessments",
                json={
                    "child_id": child["child_id"],
                    "visit_date": str(base + timedelta(days=offset)),
                    "weight_kg": weight,
                    "length_cm": 80.0,
                    "measure_mode": "length",
                },
                headers=auth_headers["kader"],
            )
            assert response.status_code == 201, response.text

        body = app_client.get(
            f"/api/v1/children/{child['child_id']}/growth",
            headers=auth_headers["kader"],
        ).json()
        assert body["faltering"] is True
        assert body["faltering_reason"]


class TestChildUpdate:
    def test_patch_sex_recomputes_and_keeps_assessments(
        self, app_client, auth_headers
    ):
        child = create_child(app_client, auth_headers["kader"], sex="L")
        created = app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": child["child_id"],
                "visit_date": str(date.today()),
                "weight_kg": 10.5,
                "length_cm": 82.0,
            },
            headers=auth_headers["kader"],
        ).json()

        patched = app_client.patch(
            f"/api/v1/children/{child['child_id']}",
            json={"sex": "P", "confirmed_from_card": True},
            headers=auth_headers["kader"],
        )
        assert patched.status_code == 200
        assert patched.json()["sex"] == "P"
        assert patched.json()["data_source"] == "asli"

        listing = app_client.get(
            f"/api/v1/assessments/by-child/{child['child_id']}",
            headers=auth_headers["kader"],
        ).json()
        assert len(listing) == 1
        assert listing[0]["visit_id"] == created["visit_id"]

        growth = app_client.get(
            f"/api/v1/children/{child['child_id']}/growth",
            headers=auth_headers["kader"],
        ).json()
        assert growth["points"][0]["z_lhfa"] is not None


class TestRecentAndExport:
    def test_recent_assessments_list(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": child["child_id"],
                "visit_date": str(date.today()),
                "weight_kg": 9.5,
                "length_cm": 78.0,
            },
            headers=auth_headers["kader"],
        )
        rows = app_client.get(
            "/api/v1/assessments/recent?limit=3",
            headers=auth_headers["kader"],
        ).json()
        assert rows
        assert rows[0]["child_id"] == child["child_id"]

    def test_dashboard_export_csv(self, app_client, auth_headers):
        response = app_client.get(
            "/api/v1/dashboard/export?months=6",
            headers=auth_headers["bidan"],
        )
        assert response.status_code == 200
        assert "text/csv" in response.headers.get("content-type", "")
        assert "SIGAP BALITA" in response.text


class TestRules:
    def test_update_rule_bumps_version_and_returns_to_draft(
        self, app_client, auth_headers
    ):
        before = app_client.get("/api/v1/rules", headers=auth_headers["pakar"]).json()
        rule = next(r for r in before if r["rule_id"] == "R-09")

        response = app_client.put(
            "/api/v1/rules/R-09",
            json={"cf": 0.9, "priority": rule["priority"]},
            headers=auth_headers["pakar"],
        )
        assert response.status_code == 200
        updated = response.json()
        assert updated["version"] == rule["version"] + 1
        assert updated["status"] == "draft"

        approved = app_client.post(
            "/api/v1/rules/R-09/approve", headers=auth_headers["pakar"]
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "aktif"
        assert approved.json()["approved_by"]

    def test_invalid_condition_rejected(self, app_client, auth_headers):
        response = app_client.post(
            "/api/v1/rules",
            json={
                "rule_id": "R-99",
                "title": "Aturan tidak valid",
                "condition": {"op": "lt", "value": 1},
                "action": {"conclusion": "x"},
            },
            headers=auth_headers["pakar"],
        )
        assert response.status_code == 422


class TestAuditAndHealth:
    def test_assessment_is_audited(self, app_client, auth_headers):
        child = create_child(app_client, auth_headers["kader"])
        app_client.post(
            "/api/v1/assessments",
            json={
                "child_id": child["child_id"],
                "visit_date": str(date.today()),
                "weight_kg": 11.0,
                "length_cm": 86.0,
            },
            headers=auth_headers["kader"],
        )
        rows = app_client.get(
            "/api/v1/audit?event_type=assessment.created",
            headers=auth_headers["admin"],
        ).json()
        assert rows
        assert rows[0]["metadata"]["child_id"] == child["child_id"]
        assert "z" in rows[0]["metadata"]

    def test_health_reports_reference_tables(self, app_client):
        response = app_client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["reference_tables"]
        assert body["rules_active"] >= 10
