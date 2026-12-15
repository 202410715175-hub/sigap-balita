"""Skema Pydantic untuk request dan response API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import MeasureMode, Role, RuleStatus, Sex


# --------------------------------------------------------------------------- auth
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserOut"


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    username: str
    full_name: str
    role: Role
    fasilitas: str | None = None


# ------------------------------------------------------------------------ children
class ChildCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=160)
    birth_date: date
    sex: Sex
    birth_weight_kg: float | None = Field(default=None, gt=0, lt=10)
    birth_length_cm: float | None = Field(default=None, gt=20, lt=70)
    gestational_weeks: int | None = Field(default=None, ge=20, le=45)
    birth_history: str | None = None
    posyandu: str | None = None
    data_source: Literal["asli", "asumsi", "dummy"] = "asli"

    @field_validator("birth_date")
    @classmethod
    def not_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("Tanggal lahir tidak boleh di masa depan.")
        return value


class ChildOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    child_id: str
    pseudonym: str
    display_name: str
    birth_date: date
    sex: Sex
    birth_weight_kg: float | None = None
    birth_length_cm: float | None = None
    gestational_weeks: int | None = None
    posyandu: str | None = None
    data_source: str = "asli"
    age_months: int = 0


class ChildUpdate(BaseModel):
    """Koreksi identitas balita (mis. jenis kelamin yang semula asumsi)."""

    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    sex: Sex | None = None
    birth_weight_kg: float | None = Field(default=None, gt=0, lt=10)
    birth_length_cm: float | None = Field(default=None, gt=20, lt=70)
    gestational_weeks: int | None = Field(default=None, ge=20, le=45)
    posyandu: str | None = None
    #: set True bila data kini dikonfirmasi dari kartu asli
    confirmed_from_card: bool = False


# ------------------------------------------------------------------ risk factors
class RiskFactorIn(BaseModel):
    factor_code: str
    value: Literal["ya", "tidak"] = "ya"
    source: Literal["asli", "asumsi", "dummy"] = "asli"
    note: str | None = None


# --------------------------------------------------------------------- assessment
class AssessmentRequest(BaseModel):
    """Payload untuk POST /assessments (UC-01, UC-02)."""

    child_id: str
    visit_date: date = Field(default_factory=date.today)
    weight_kg: float | None = Field(default=None, gt=0, lt=60)
    length_cm: float | None = Field(default=None, gt=20, lt=130)
    head_circ_cm: float | None = Field(default=None, gt=20, lt=70)
    muac_cm: float | None = Field(default=None, gt=5, lt=30)
    measure_mode: MeasureMode = MeasureMode.LENGTH
    edema: bool = False
    vit_a: bool = False
    risk_factors: list[RiskFactorIn] = Field(default_factory=list)
    notes: str | None = None


class ZScoreOut(BaseModel):
    indicator: str
    label: str
    z: float
    category: str
    adjusted: bool = False
    lms: dict[str, float] = Field(default_factory=dict)
    formula: str = ""


class FiredRuleOut(BaseModel):
    rule_id: str
    title: str
    conclusion: str
    cf: float
    level: int
    priority: int
    order: int
    reason: str


class RecommendationOut(BaseModel):
    type: str
    content: str
    urgency: str
    follow_up_date: date | None = None
    rule_id: str | None = None
    guideline_ref: str | None = None


class ExplanationOut(BaseModel):
    summary: str
    triggered_rules: list[FiredRuleOut] = Field(default_factory=list)
    facts: dict[str, Any] = Field(default_factory=dict)
    conflict_resolution: list[str] = Field(default_factory=list)
    certainty: dict[str, Any] = Field(default_factory=dict)
    data_gaps: list[str] = Field(default_factory=list)


class AssessmentOut(BaseModel):
    visit_id: str
    child: ChildOut
    visit_date: date
    age_days: int
    age_months: int
    measures: dict[str, float | None]
    zscores: list[ZScoreOut]
    status_gizi: str
    status_stunting: str
    status_wasting: str
    risk_flags: list[str]
    referral_level: int
    referral_label: str
    urgency: str
    certainty_label: str
    certainty_cf: float
    data_complete: bool
    urgent: bool
    recommendations: list[RecommendationOut]
    explanation: ExplanationOut
    override: "OverrideOut | None" = None
    rules_version: str = ""


class OverrideIn(BaseModel):
    reason: str = Field(min_length=10)
    new_category: str | None = None
    new_level: int | None = Field(default=None, ge=0, le=3)


class OverrideOut(BaseModel):
    officer_name: str
    officer_role: Role
    reason: str
    new_category: str | None = None
    new_level: int | None = None
    created_at: datetime


# ----------------------------------------------------------------------- growth
class GrowthPoint(BaseModel):
    visit_date: date
    age_days: int
    age_months: float
    weight_kg: float | None = None
    length_cm: float | None = None
    z_wfa: float | None = None
    z_lhfa: float | None = None
    z_wfl: float | None = None
    flag: str | None = None


class GrowthOut(BaseModel):
    child: ChildOut
    points: list[GrowthPoint]
    faltering: bool
    faltering_reason: str | None = None
    band_reference: list[dict[str, float]] = Field(default_factory=list)
    #: pita referensi PB/U atau TB/U (median, −3 SD, −2 SD, +2 SD)
    band_reference_lhfa: list[dict[str, float]] = Field(default_factory=list)


class RecentAssessment(BaseModel):
    """Ringkasan penilaian terbaru untuk daftar aktivitas di beranda."""

    visit_id: str
    child_id: str
    child_name: str
    pseudonym: str
    visit_date: date
    status_gizi: str
    status_stunting: str
    status_wasting: str
    referral_level: int
    certainty_label: str
    data_complete: bool


# ------------------------------------------------------------------------ rules
class RuleIn(BaseModel):
    rule_id: str
    title: str
    condition: dict[str, Any]
    action: dict[str, Any]
    cf: float = Field(ge=0.0, le=1.0, default=0.8)
    priority: int = Field(ge=1, le=100, default=50)
    level: int = Field(ge=0, le=3, default=0)
    source_ref: str = ""


class RuleOut(RuleIn):
    model_config = ConfigDict(from_attributes=True)

    version: int
    status: RuleStatus
    approved_by: str | None = None
    created_at: datetime | None = None


class RuleUpdate(BaseModel):
    title: str | None = None
    condition: dict[str, Any] | None = None
    action: dict[str, Any] | None = None
    cf: float | None = Field(default=None, ge=0.0, le=1.0)
    priority: int | None = Field(default=None, ge=1, le=100)
    level: int | None = Field(default=None, ge=0, le=3)
    source_ref: str | None = None


# ---------------------------------------------------------------------- dashboard
class DashboardBucket(BaseModel):
    label: str
    value: int


class DashboardOut(BaseModel):
    total_children: int
    total_visits: int
    period: str
    status_distribution: list[DashboardBucket]
    stunting_distribution: list[DashboardBucket]
    wasting_distribution: list[DashboardBucket]
    referral_distribution: list[DashboardBucket]
    risk_by_posyandu: list[dict[str, Any]]
    coverage: dict[str, Any]


# -------------------------------------------------------------------------- audit
class AuditOut(BaseModel):
    event_id: str
    actor: str
    actor_role: str
    event_type: str
    entity_type: str | None = None
    entity_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime


class HealthOut(BaseModel):
    status: str
    version: str
    database: str
    rules_active: int
    reference_tables: dict[str, Any]


Token.model_rebuild()
AssessmentOut.model_rebuild()
