"""Model data SIGAP BALITA (Tabel 7 proposal).

Pemisahan tabel mengikuti proposal:

* ``users``            - identitas petugas dan peran (RBAC)
* ``children``         - data dasar balita (pseudonim sebagai kunci)
* ``visits``           - kunjungan/penimbangan
* ``measurements``     - data antropometri mentah per kunjungan
* ``risk_factors``     - faktor risiko (ASi, imunisasi, sanitasi, dst.)
* ``zscores``          - hasil perhitungan LMS
* ``who_lms``          - tabel referensi (metadata versi; nilai ada di CSV)
* ``rules``            - basis aturan IF-THEN berversi
* ``inferences``       - kesimpulan mesin inferensi
* ``fired_rules``      - jejak penalaran (rule mana yang menyala, urutannya)
* ``recommendations``  - tata laksana dan jadwal kontrol
* ``overrides``        - koreksi tenaga kesehatan
* ``audit_logs``       - catatan audit sistem
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    KADER = "kader"
    BIDAN = "bidan"
    AHLI_GIZI = "ahli_gizi"
    DOKTER = "dokter"
    PAKAR = "pakar"
    ADMIN = "admin"


class Sex(str, enum.Enum):
    L = "L"
    P = "P"


class MeasureMode(str, enum.Enum):
    LENGTH = "length"   # berbaring (PB), untuk < 24 bulan
    HEIGHT = "height"   # berdiri (TB), untuk >= 24 bulan


class RuleStatus(str, enum.Enum):
    DRAFT = "draft"
    AKTIF = "aktif"
    ARSIP = "arsip"


class ReferralLevel(int, enum.Enum):
    PEMANTAUAN = 0
    POSYANDU = 1
    PUSKESMAS = 2
    RUMAH_SAKIT = 3


#: Kode faktor risiko yang dikenali mesin inferensi (R-06).
RISK_FACTOR_CODES = {
    "bblr": "Berat lahir rendah (< 2500 g)",
    "prematur": "Lahir prematur (< 37 minggu)",
    "asi_eksklusif": "ASI eksklusif 6 bulan",
    "mpasi_tidak_adekuat": "MP-ASI tidak adekuat",
    "imunisasi_tidak_lengkap": "Imunisasi tidak lengkap",
    "infeksi_berulang": "Infeksi berulang (diare/ISPA)",
    "sanitasi_buruk": "Sanitasi & air bersih buruk",
    "ibu_kek": "Ibu KEK / TB ibu pendek",
    "kontak_tbc": "Kontak TBC serumah",
    "wilayah_endemis": "Wilayah endemis (malaria, TB)",
}


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role, native_enum=False), default=Role.KADER)
    # fasilitas: nama posyandu/puskesmas tempat bertugas
    fasilitas: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visits: Mapped[list["Visit"]] = relationship(back_populates="officer")


class Child(Base):
    """Data dasar balita. Kunci adalah pseudonim, bukan NIK."""

    __tablename__ = "children"

    child_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    #: pseudonim yang ditampilkan ke petugas, mis. BLT-2026-0014
    pseudonym: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    #: nama panggilan hanya untuk keperluan layanan di Posyandu
    display_name: Mapped[str] = mapped_column(String(160))
    birth_date: Mapped[date] = mapped_column(Date, index=True)
    sex: Mapped[Sex] = mapped_column(Enum(Sex, native_enum=False))
    birth_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    birth_length_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    gestational_weeks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    birth_history: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: asal-usul data: "asli" (kartu), "asumsi" (diturunkan), "dummy" (demo)
    data_source: Mapped[str] = mapped_column(String(16), default="asli")
    posyandu: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    #: soft delete demi retensi UU PDP (NF R-06)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    visits: Mapped[list["Visit"]] = relationship(
        back_populates="child", cascade="all, delete-orphan"
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (UniqueConstraint("child_id", "visit_date", name="uq_child_visit"),)

    visit_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.child_id"), index=True)
    visit_date: Mapped[date] = mapped_column(Date, index=True)
    officer_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.user_id"), nullable=True
    )
    officer_role: Mapped[Role | None] = mapped_column(
        Enum(Role, native_enum=False), nullable=True
    )
    posyandu: Mapped[str | None] = mapped_column(String(160), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    child: Mapped[Child] = relationship(back_populates="visits")
    officer: Mapped[User | None] = relationship(back_populates="visits")
    measurement: Mapped["Measurement | None"] = relationship(
        back_populates="visit", uselist=False, cascade="all, delete-orphan"
    )
    risk_factors: Mapped[list["RiskFactor"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan"
    )
    zscores: Mapped[list["ZScore"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan"
    )
    inference: Mapped["Inference | None"] = relationship(
        back_populates="visit", uselist=False, cascade="all, delete-orphan"
    )


class Measurement(Base):
    __tablename__ = "measurements"

    measurement_id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=_uuid
    )
    visit_id: Mapped[str] = mapped_column(
        ForeignKey("visits.visit_id"), unique=True, index=True
    )
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    length_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    head_circ_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    muac_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    measure_mode: Mapped[MeasureMode] = mapped_column(
        Enum(MeasureMode, native_enum=False), default=MeasureMode.LENGTH
    )
    edema: Mapped[bool] = mapped_column(Boolean, default=False)
    vit_a: Mapped[bool] = mapped_column(Boolean, default=False)
    #: nilai ukur dicatat berbeda jauh dari kunjungan sebelumnya
    flagged_outlier: Mapped[bool] = mapped_column(Boolean, default=False)

    visit: Mapped[Visit] = relationship(back_populates="measurement")


class RiskFactor(Base):
    __tablename__ = "risk_factors"
    __table_args__ = (UniqueConstraint("visit_id", "factor_code", name="uq_visit_factor"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    visit_id: Mapped[str] = mapped_column(ForeignKey("visits.visit_id"), index=True)
    factor_code: Mapped[str] = mapped_column(String(48), index=True)
    value: Mapped[str] = mapped_column(String(32), default="ya")
    source: Mapped[str] = mapped_column(String(16), default="asli")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    visit: Mapped[Visit] = relationship(back_populates="risk_factors")


class ZScore(Base):
    __tablename__ = "zscores"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    visit_id: Mapped[str] = mapped_column(ForeignKey("visits.visit_id"), index=True)
    indicator: Mapped[str] = mapped_column(String(8), index=True)
    z_value: Mapped[float] = mapped_column(Float)
    l: Mapped[float] = mapped_column(Float)
    m: Mapped[float] = mapped_column(Float)
    s: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(64))
    adjusted: Mapped[bool] = mapped_column(Boolean, default=False)
    calc_version: Mapped[str] = mapped_column(String(24), default="who-2006.1")

    visit: Mapped[Visit] = relationship(back_populates="zscores")


class WhoLms(Base):
    """Metadata versi tabel referensi yang dipakai (nilai ada di CSV)."""

    __tablename__ = "who_lms"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    indicator: Mapped[str] = mapped_column(String(8))
    sex: Mapped[str] = mapped_column(String(1))
    version: Mapped[str] = mapped_column(String(24), default="who-2006")
    key_name: Mapped[str] = mapped_column(String(16))
    key_min: Mapped[float] = mapped_column(Float)
    key_max: Mapped[float] = mapped_column(Float)
    rows: Mapped[int] = mapped_column(Integer)
    checksum: Mapped[str] = mapped_column(String(64))
    loaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Rule(Base):
    __tablename__ = "rules"

    rule_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(200))
    condition: Mapped[dict] = mapped_column(JSON)
    action: Mapped[dict] = mapped_column(JSON)
    cf: Mapped[float] = mapped_column(Float, default=0.8)
    priority: Mapped[int] = mapped_column(Integer, default=50)
    level: Mapped[int] = mapped_column(Integer, default=0)
    source_ref: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[RuleStatus] = mapped_column(
        Enum(RuleStatus, native_enum=False), default=RuleStatus.AKTIF
    )
    approved_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Inference(Base):
    __tablename__ = "inferences"

    inference_id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=_uuid
    )
    visit_id: Mapped[str] = mapped_column(
        ForeignKey("visits.visit_id"), unique=True, index=True
    )
    category: Mapped[str] = mapped_column(String(160))
    #: status per indikator, disalin ke kolom agar mudah diagregasi (FR-13).
    status_gizi: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status_stunting: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    status_wasting: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    referral_level: Mapped[int] = mapped_column(Integer, default=0)
    cf: Mapped[float] = mapped_column(Float, default=0.0)
    certainty_label: Mapped[str] = mapped_column(String(24), default="tinggi")
    urgent: Mapped[bool] = mapped_column(Boolean, default=False)
    data_complete: Mapped[bool] = mapped_column(Boolean, default=True)
    explanation: Mapped[dict] = mapped_column(JSON, default=dict)
    rules_version: Mapped[str] = mapped_column(String(512), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visit: Mapped[Visit] = relationship(back_populates="inference")
    fired_rules: Mapped[list["FiredRule"]] = relationship(
        back_populates="inference", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["Recommendation"]] = relationship(
        back_populates="inference", cascade="all, delete-orphan"
    )
    override: Mapped["Override | None"] = relationship(
        back_populates="inference", uselist=False, cascade="all, delete-orphan"
    )


class FiredRule(Base):
    __tablename__ = "fired_rules"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    inference_id: Mapped[str] = mapped_column(ForeignKey("inferences.inference_id"), index=True)
    rule_id: Mapped[str] = mapped_column(String(32))
    rule_version: Mapped[int] = mapped_column(Integer, default=1)
    order: Mapped[int] = mapped_column(Integer, default=0)
    cf: Mapped[float] = mapped_column(Float, default=0.0)
    conclusion: Mapped[str] = mapped_column(String(200))
    reason: Mapped[str] = mapped_column(Text, default="")

    inference: Mapped[Inference] = relationship(back_populates="fired_rules")


class Recommendation(Base):
    __tablename__ = "recommendations"

    recommendation_id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=_uuid
    )
    inference_id: Mapped[str] = mapped_column(
        ForeignKey("inferences.inference_id"), index=True
    )
    type: Mapped[str] = mapped_column(String(48))
    content: Mapped[str] = mapped_column(Text)
    urgency: Mapped[str] = mapped_column(String(24), default="rutin")
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rule_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    guideline_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)

    inference: Mapped[Inference] = relationship(back_populates="recommendations")


class Override(Base):
    __tablename__ = "overrides"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    inference_id: Mapped[str] = mapped_column(
        ForeignKey("inferences.inference_id"), unique=True, index=True
    )
    officer_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.user_id"), nullable=True
    )
    officer_name: Mapped[str] = mapped_column(String(160))
    officer_role: Mapped[Role] = mapped_column(
        Enum(Role, native_enum=False), default=Role.BIDAN
    )
    reason: Mapped[str] = mapped_column(Text)
    new_category: Mapped[str | None] = mapped_column(String(160), nullable=True)
    new_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    inference: Mapped[Inference] = relationship(back_populates="override")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    actor: Mapped[str] = mapped_column(String(160), default="system")
    actor_role: Mapped[str] = mapped_column(String(32), default="system")
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    entity_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
