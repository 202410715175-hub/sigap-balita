"""Mesin inferensi SIGAP BALITA: forward chaining + certainty factor.

Alur sesuai proposal bagian 5.5 (ALGORITMA SIGAP-BALITA-ASSESS):

1. Validasi request & otorisasi (ditangani lapisan API).
2. Validasi data: kelengkapan, rentang, konsistensi umur/ukuran (RB-04).
3. Bila data kritis tidak valid -> minta ukur ulang (R-10), tanpa klasifikasi.
4. Hitung z-score (dilakukan sebelum modul ini, hasilnya masuk sebagai fakta).
5. Bentuk working memory berisi fakta + z-score + riwayat.
6. Forward chaining: cocokkan premis aturan, resolusi konflik, jalankan aksi,
   tambahkan fakta baru sampai tidak ada aturan baru yang menyala.
7. Gabungkan CF untuk kesimpulan yang sama.
8. Tetapkan level rujukan (ambil level tertinggi yang terpicu).
9. Susun rekomendasi tata laksana + jadwal kontrol.
10. Susun penjelasan dari jejak aturan, catat audit.

Modul ini murni dan deterministik agar hasilnya dapat diuji dan diaudit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

# --------------------------------------------------------------------- konstanta

#: Prioritas resolusi konflik (RB-03): tanda bahaya > klasifikasi > risiko.
PRIORITY_BAND = {"bahaya": 1, "klasifikasi": 2, "rujukan": 3, "risiko": 4}

LEVEL_LABEL = {
    0: "Pemantauan rutin di Posyandu",
    1: "Konseling gizi & intervensi di Posyandu/Puskesmas",
    2: "Pemeriksaan dokter & ahli gizi di Puskesmas",
    3: "Rujukan ke rumah sakit / dokter spesialis anak",
}

CF_DEFAULT = 0.8
#: Ambang CF di bawah ini: hasil perlu konfirmasi tenaga kesehatan.
CF_CONFIRM_THRESHOLD = 0.70
#: Ambang CF tinggi.
CF_HIGH_THRESHOLD = 0.85


class RuleValidationError(ValueError):
    """Struktur aturan tidak valid."""


# ------------------------------------------------------------------------ fakta
@dataclass
class Fact:
    """Satu fakta di working memory beserta asal-usulnya."""

    name: str
    value: Any
    source: str = "input"
    cf: float = 1.0

    def as_dict(self) -> dict:
        return {"value": self.value, "source": self.source, "cf": round(self.cf, 3)}


@dataclass
class WorkingMemory:
    """Kumpulan fakta kasus yang sedang diproses."""

    facts: dict[str, Fact] = field(default_factory=dict)
    derived: dict[str, str] = field(default_factory=dict)  # fakta -> rule pencetus

    def set(self, name: str, value: Any, source: str = "input", cf: float = 1.0) -> None:
        self.facts[name] = Fact(name=name, value=value, source=source, cf=cf)

    def get(self, name: str, default: Any = None) -> Any:
        fact = self.facts.get(name)
        return default if fact is None else fact.value

    def has(self, name: str) -> bool:
        return name in self.facts

    def missing(self, names: list[str]) -> list[str]:
        return [n for n in names if n not in self.facts]

    def add_derived(self, name: str, value: Any, rule_id: str, cf: float) -> bool:
        """Tambahkan fakta turunan; kembalikan True bila benar-benar baru."""
        if name in self.facts and self.facts[name].value == value:
            return False
        self.facts[name] = Fact(
            name=name, value=value, source=f"rule:{rule_id}", cf=cf
        )
        self.derived[name] = rule_id
        return True


# ------------------------------------------------------------------ evaluasi AST
COMPARATORS = {
    "lt": lambda a, b: a < b,
    "lte": lambda a, b: a <= b,
    "gt": lambda a, b: a > b,
    "gte": lambda a, b: a >= b,
    "eq": lambda a, b: a == b,
    "ne": lambda a, b: a != b,
}


def validate_condition(node: dict | list) -> None:
    """Validasi struktur kondisi aturan sebelum disimpan (FR-12)."""
    if isinstance(node, list):
        for item in node:
            validate_condition(item)
        return
    if not isinstance(node, dict):
        raise RuleValidationError("Kondisi harus berupa objek atau daftar.")

    if "all" in node or "any" in node:
        key = "all" if "all" in node else "any"
        children = node[key]
        if not isinstance(children, list) or not children:
            raise RuleValidationError(f"'{key}' harus berisi daftar kondisi.")
        for child in children:
            validate_condition(child)
        return

    if "not" in node:
        validate_condition(node["not"])
        return

    if "fact" not in node:
        raise RuleValidationError(
            "Setiap kondisi butuh kunci 'fact', 'all', 'any', atau 'not'."
        )
    if not any(k in node for k in ("op", "in", "exists")):
        raise RuleValidationError(
            f"Kondisi untuk '{node['fact']}' butuh 'op', 'in', atau 'exists'."
        )
    if "op" in node and node["op"] not in COMPARATORS:
        raise RuleValidationError(
            f"Operator '{node['op']}' tidak dikenal. "
            f"Pilihan: {', '.join(sorted(COMPARATORS))}."
        )


def evaluate(node: dict, wm: WorkingMemory) -> bool:
    """Evaluasi AST kondisi terhadap working memory."""
    if not isinstance(node, dict):
        return False

    if "all" in node:
        return all(evaluate(child, wm) for child in node["all"])
    if "any" in node:
        return any(evaluate(child, wm) for child in node["any"])
    if "not" in node:
        return not evaluate(node["not"], wm)

    name = node["fact"]
    if "exists" in node:
        present = wm.has(name)
        return present if node["exists"] else not present
    if not wm.has(name):
        return False

    value = wm.get(name)
    if "in" in node:
        return value in node["in"]
    comparator = COMPARATORS[node["op"]]
    other = node["value"]
    if node.get("fact_ref"):
        # Bandingkan dengan fakta lain, mis. z_bbtb < z_tbu
        if not wm.has(other):
            return False
        other = wm.get(other)
    if value is None or other is None:
        return False
    try:
        return bool(comparator(value, other))
    except TypeError:
        return False


# ----------------------------------------------------------------- struktur aturan
@dataclass(frozen=True)
class RuleSpec:
    """Aturan IF-THEN beserta metadata CF dan level rujukan."""

    rule_id: str
    title: str
    condition: dict
    action: dict
    cf: float = CF_DEFAULT
    priority: int = 50
    level: int = 0
    source_ref: str = ""
    version: int = 1


@dataclass
class FiredRule:
    rule: RuleSpec
    order: int
    catalogue: str
    reason: str


def _priority_band(rule: RuleSpec) -> int:
    """Kelompokkan aturan untuk resolusi konflik (RB-03)."""
    tone = rule.action.get("band")
    if tone in PRIORITY_BAND:
        return PRIORITY_BAND[tone]
    return PRIORITY_BAND["klasifikasi"]


def _describe(rule: RuleSpec, wm: WorkingMemory) -> str:
    """Buat alasan singkat dari nilai fakta yang memicu aturan."""
    bits: list[str] = []

    def walk(node: dict) -> None:
        if "all" in node:
            for child in node["all"]:
                walk(child)
        elif "any" in node:
            for child in node["any"]:
                walk(child)
        elif "not" in node:
            walk(node["not"])
        elif "fact" in node:
            name = node["fact"]
            if wm.has(name):
                value = wm.get(name)
                if isinstance(value, float):
                    bits.append(f"{name}={value:+.2f}")
                elif isinstance(value, bool):
                    bits.append(f"{name}={'ya' if value else 'tidak'}")
                else:
                    bits.append(f"{name}={value}")

    walk(rule.condition)
    # hilangkan duplikat, pertahankan urutan
    seen: set[str] = set()
    unique = [b for b in bits if not (b in seen or seen.add(b))]
    return ", ".join(unique[:6])


def combine_cf(cf_list: list[float]) -> float:
    """Gabungkan beberapa CF untuk kesimpulan yang sama (Shortliffe & Buchanan).

    CF(A,B) = CF1 + CF2 × (1 − CF1) untuk keduanya positif, dan varian
    simetrisnya bila ada CF negatif.
    """
    result = 0.0
    for cf in cf_list:
        if result >= 0 and cf >= 0:
            result = result + cf * (1 - result)
        elif result <= 0 and cf <= 0:
            result = result + cf * (1 + result)
        else:
            result = (result + cf) / (1 - min(abs(result), abs(cf)))
    return round(max(-1.0, min(1.0, result)), 4)


def cf_label(cf_value: float) -> str:
    if cf_value >= CF_HIGH_THRESHOLD:
        return "tinggi"
    if cf_value >= CF_CONFIRM_THRESHOLD:
        return "sedang"
    return "rendah"


@dataclass
class InferenceResult:
    """Keluaran lengkap mesin inferensi."""

    status_gizi: str
    status_stunting: str
    status_wasting: str
    category: str
    referral_level: int
    referral_label: str
    urgency: str
    cf: float
    certainty_label: str
    data_complete: bool
    urgent: bool
    risk_flags: list[str]
    recommendations: list[dict]
    fired: list[FiredRule]
    facts: dict
    conflict_resolution: list[str]
    data_gaps: list[str]
    summary: str

    @property
    def rules_version(self) -> str:
        ids = sorted({f.rule.rule_id for f in self.fired})
        return "v1:" + ",".join(ids) if ids else "v1:none"


# ------------------------------------------------------------------ data kritis
CRITICAL_FACTS = ["age_days", "weight_kg", "length_cm"]

GAP_LABEL = {
    "age_days": "umur (tanggal lahir belum diisi)",
    "weight_kg": "berat badan (BB) belum diukur",
    "length_cm": "panjang/tinggi badan (PB/TB) belum diukur — klasifikasi "
    "stunting tidak bisa dilakukan",
    "muac_cm": "lingkar lengan atas (LiLA) belum diukur — skrining gizi "
    "buruk usia 6-59 bulan tidak lengkap",
}


def check_completeness(wm: WorkingMemory) -> tuple[list[str], list[str]]:
    """Periksa kelengkapan data (RB-04).

    Mengembalikan ``(gaps_kritis, gaps_opsional)``.

    * **Kritis** — tanpa BB, PB/TB, atau umur, klasifikasi tidak boleh
      dilakukan; sistem meminta ukur ulang (R-10).
    * **Opsional** — LiLA memperkuat skrining gizi buruk pada usia 6-59 bulan,
      tetapi di Posyandu tidak selalu diukur. Ketiadaannya hanya menurunkan
      tingkat keyakinan, bukan menghentikan klasifikasi.
    """
    critical: list[str] = []
    optional: list[str] = []

    for name in CRITICAL_FACTS:
        if not wm.has(name) or wm.get(name) in (None, 0):
            critical.append(GAP_LABEL[name])

    age_months = wm.get("age_months")
    if isinstance(age_months, int) and 6 <= age_months <= 59:
        if not wm.has("muac_cm") or wm.get("muac_cm") in (None, 0):
            optional.append(GAP_LABEL["muac_cm"])

    return critical, optional


def assess_plausibility(wm: WorkingMemory) -> list[str]:
    """Deteksi nilai yang tidak masuk akal; memicu permintaan ukur ulang."""
    problems: list[str] = []
    weight = wm.get("weight_kg")
    length = wm.get("length_cm")
    age_days = wm.get("age_days")

    if weight is not None and length is not None:
        # Batas kewajaran kasar BB vs TB (deteksi salah ketik satuan).
        if length >= 45 and weight > 0:
            ratio = weight / (length / 100)
            if ratio > 45 or ratio < 4:
                problems.append(
                    f"BB/TB tidak wajar ({weight} kg untuk {length} cm). "
                    "Periksa kembali satuan atau alat ukur."
                )
    if weight is not None:
        if wm.get("age_months", 0) < 1 and (weight < 1.0 or weight > 8.0):
            problems.append(f"BB {weight} kg tidak wajar untuk bayi baru lahir.")
    if length is not None and age_days is not None:
        if age_days < 30 and (length < 35 or length > 65):
            problems.append(f"PB {length} cm tidak wajar untuk bayi di bawah 1 bulan.")
        # Tinggi tidak boleh turun lebih dari 2 cm antar kunjungan.
        prev_len = wm.get("prev_length_cm")
        if prev_len and length < prev_len - 2.0:
            problems.append(
                f"PB/TB turun dari {prev_len} cm ke {length} cm "
                "(penyusutan > 2 cm). Kemungkinan salah ukur."
            )
    if weight is not None:
        prev_w = wm.get("prev_weight_kg")
        if prev_w and abs(weight - prev_w) > max(2.5, prev_w * 0.4):
            problems.append(
                f"BB berubah dari {prev_w} kg ke {weight} kg dalam satu kunjungan. "
                "Kemungkinan salah ukur."
            )
    return problems


def detect_faltering(history: list[dict]) -> tuple[bool, str | None]:
    """Deteksi growth faltering: BB tidak naik 2 kali berturut-turut (R-05).

    ``history`` berisi dict minimal ``{visit_date, weight_kg}`` urut lama->baru.
    """
    weights = [h["weight_kg"] for h in history if h.get("weight_kg") is not None]
    if len(weights) < 3:
        return False, None
    w = weights[-3:]
    if not (w[2] > w[1] > w[0]):
        if w[1] <= w[0] and w[2] <= w[1]:
            return True, (
                f"BB tidak naik dua pengukuran berturut-turut "
                f"({w[0]:g} → {w[1]:g} → {w[2]:g} kg)."
            )
        if w[1] <= w[0]:
            return True, (
                f"BB tidak naik dibanding pengukuran sebelumnya "
                f"({w[0]:g} → {w[1]:g} kg)."
            )
        if w[2] <= w[1]:
            return True, (
                f"BB tidak naik pada pengukuran terakhir "
                f"({w[1]:g} → {w[2]:g} kg)."
            )
    return False, None


# ------------------------------------------------------------------- forward chain
MAX_ITERATIONS = 12


def run_forward_chaining(
    rules: list[RuleSpec], wm: WorkingMemory
) -> tuple[list[FiredRule], list[str]]:
    """Jalankan forward chaining sampai tidak ada aturan baru yang menyala.

    Setiap aturan hanya menyala sekali per penilaian (prinsip *refraction*
    pada rule engine klasik). Resolusi konflik dilakukan per agendа: aturan
    dengan prioritas kelompok lebih tinggi (tanda bahaya) dijalankan lebih dulu.
    """
    fired: list[FiredRule] = []
    fired_ids: set[str] = set()
    resolution_log: list[str] = []
    order = 0

    for iteration in range(MAX_ITERATIONS):
        agenda = [
            rule
            for rule in rules
            if rule.rule_id not in fired_ids and evaluate(rule.condition, wm)
        ]
        if not agenda:
            break

        # Resolusi konflik untuk agendа iterasi ini.
        agenda.sort(key=lambda r: (_priority_band(r), r.priority))
        if len(agenda) > 1:
            first = agenda[0]
            others = ", ".join(r.rule_id for r in agenda[1:])
            resolution_log.append(
                f"Iterasi {iteration + 1}: {first.rule_id} "
                f"(band {first.action.get('band', 'klasifikasi')}, "
                f"prioritas {first.priority}) dijalankan sebelum {others}."
            )

        for rule in agenda:
            if rule.rule_id in fired_ids:
                continue
            order += 1
            reason = _describe(rule, wm)
            fired.append(
                FiredRule(
                    rule=rule,
                    order=order,
                    catalogue=rule.action.get("band", "klasifikasi"),
                    reason=reason,
                )
            )
            fired_ids.add(rule.rule_id)

            # Terapkan aksi: tambahkan fakta turunan ke working memory.
            action = rule.action
            for key, value in action.get("assert", {}).items():
                wm.add_derived(key, value, rule.rule_id, rule.cf)
            if action.get("level") is not None:
                wm.set(
                    "referral_level",
                    max(int(wm.get("referral_level", 0)), int(action["level"])),
                    source=f"rule:{rule.rule_id}",
                    cf=rule.cf,
                )
    return fired, resolution_log


# ------------------------------------------------------------------- rekomendasi
DEFAULT_PACKAGE = {
    "edukasi": [
        "Edukasi ibu tentang pemberian makan bergizi seimbang sesuai usia.",
        "Anjurkan ASI diteruskan sampai 2 tahun bila anak masih menyusu.",
    ],
    "antropometri": [
        "Ukur kembali BB dan PB/TB pada kunjungan Posyandu berikutnya.",
    ],
}


def _follow_up_date(base: date, level: int) -> date:
    if level >= 3:
        return base + timedelta(days=1)
    if level == 2:
        return base + timedelta(days=7)
    if level == 1:
        return base + timedelta(days=14)
    return base + timedelta(days=30)


def build_recommendations(
    fired: list[FiredRule], referral_level: int, visit_date: date
) -> list[dict]:
    """Susun paket tata laksana dari aksi aturan yang menyala (FR-06).

    Setiap rekomendasi wajib membawa ``rule_id`` dan ``guideline_ref`` agar
    dapat dilacak ke pedoman (FR-06, NFR-08).
    """
    out: list[dict] = []
    seen: set[str] = set()

    for item in fired:
        action = item.rule.action
        for rec in action.get("recommendations", []):
            content = rec.get("content")
            if not content or content in seen:
                continue
            seen.add(content)
            out.append(
                {
                    "type": rec.get("type", "edukasi"),
                    "content": content,
                    "urgency": rec.get("urgency", "rutin"),
                    "rule_id": item.rule.rule_id,
                    "guideline_ref": rec.get(
                        "guideline_ref", item.rule.source_ref or None
                    ),
                }
            )

    if not out:
        for kind, items in DEFAULT_PACKAGE.items():
            for content in items:
                if content in seen:
                    continue
                seen.add(content)
                out.append(
                    {
                        "type": kind,
                        "content": content,
                        "urgency": "rutin",
                        "rule_id": "R-09",
                        "guideline_ref": "Buku KIA; Permenkes No. 2 Tahun 2020",
                    }
                )

    follow_up = _follow_up_date(visit_date, referral_level)
    for rec in out:
        rec["follow_up_date"] = follow_up
    return out


# ---------------------------------------------------------------------- orkestrasi
def infer(
    wm: WorkingMemory,
    rules: list[RuleSpec],
    visit_date: date,
    *,
    missing_rules: bool = False,
) -> InferenceResult:
    """Jalankan satu siklus inferensi lengkap dan kembalikan hasilnya."""
    critical_gaps, optional_gaps = check_completeness(wm)
    implausible = assess_plausibility(wm)

    if implausible:
        # Nilai tidak masuk akal: paksa R-10 (minta ukur ulang) dan hentikan
        # klasifikasi agar tidak menyesatkan (RB-04). Aturan klasifikasi dan
        # risiko tidak dijalankan sama sekali.
        wm.set("data_valid", False, source="validasi")
        wm.set("data_complete", False, source="validasi")
        active_rules = [r for r in rules if r.rule_id == "R-10"]
        if not active_rules:
            active_rules = [
                r for r in rules if r.action.get("band") == "rujukan"
            ]
    else:
        wm.set("data_valid", True, source="validasi")
        # Data dianggap lengkap bila tidak ada data kritis yang hilang.
        wm.set("data_complete", not critical_gaps, source="validasi")
        active_rules = rules

    wm.set("data_gap_count", len(critical_gaps), source="validasi")

    fired, resolution = run_forward_chaining(active_rules, wm)

    # Kesimpulan: ambil aturan yang menentukan kategori utama.
    # Urutan: tanda bahaya (band bahaya) -> klasifikasi -> risiko.
    def sort_key(item: FiredRule) -> tuple[int, int, int]:
        return (_priority_band(item.rule), item.rule.priority, item.order)

    conclusive = [f for f in fired if f.rule.action.get("conclusion")]
    conclusive.sort(key=sort_key)

    category = "Belum dapat disimpulkan"
    referral_level = int(wm.get("referral_level", 0) or 0)
    urgent = False
    if conclusive:
        top = conclusive[0]
        category = top.rule.action["conclusion"]
        referral_level = max(referral_level, int(top.rule.action.get("level", 0)))
        urgent = bool(top.rule.action.get("urgent", False))
    if implausible:
        category = "Data tidak valid — perlu pengukuran ulang"
        urgent = False

    # Gabungkan CF untuk kesimpulan yang sama.
    same = [f for f in conclusive if f.rule.action.get("conclusion") == category]
    cf_value = combine_cf([f.rule.cf for f in same]) if same else 0.0
    if missing_rules:
        cf_value = round(cf_value * 0.9, 4)

    status_gizi = str(wm.get("status_gizi", wm.get("wfa_category", "-")))
    status_stunting = str(wm.get("status_stunting", wm.get("lhfa_category", "-")))
    status_wasting = str(wm.get("status_wasting", wm.get("wfl_category", "-")))

    risk_flags = [
        code
        for code in wm.get("active_risk_codes", [])
        if isinstance(code, str)
    ]

    recommendations = build_recommendations(fired, referral_level, visit_date)

    summary = _compose_summary(
        category=category,
        status_gizi=status_gizi,
        status_stunting=status_stunting,
        status_wasting=status_wasting,
        referral_level=referral_level,
        cf_value=cf_value,
        gaps=critical_gaps + optional_gaps,
        implausible=implausible,
    )

    return InferenceResult(
        status_gizi=status_gizi,
        status_stunting=status_stunting,
        status_wasting=status_wasting,
        category=category,
        referral_level=referral_level,
        referral_label=LEVEL_LABEL.get(referral_level, "-"),
        urgency="segera" if urgent else ("terjadwal" if referral_level else "rutin"),
        cf=cf_value,
        certainty_label="rendah" if implausible else cf_label(cf_value),
        data_complete=not critical_gaps and not implausible,
        urgent=urgent,
        risk_flags=risk_flags,
        recommendations=recommendations,
        fired=fired,
        facts={name: fact.as_dict() for name, fact in wm.facts.items()},
        conflict_resolution=resolution,
        data_gaps=critical_gaps + optional_gaps + implausible,
        summary=summary,
    )


def _compose_summary(
    *,
    category: str,
    status_gizi: str,
    status_stunting: str,
    status_wasting: str,
    referral_level: int,
    cf_value: float,
    gaps: list[str],
    implausible: list[str],
) -> str:
    """Ringkasan bahasa sederhana untuk orang tua (FR-11)."""
    if implausible:
        return (
            "Hasil pengukuran hari ini belum bisa dipakai karena ada angka yang "
            "tidak wajar. Mohon ukur ulang berat dan panjang/tinggi badan anak, "
            "lalu catat lagi. Ini bukan penilaian kondisi anak."
        )

    parts = [
        f"Status berat badan menurut umur: {status_gizi.lower()}.",
        f"Status tinggi badan menurut umur: {status_stunting.lower()}.",
        f"Status berat menurut tinggi badan: {status_wasting.lower()}.",
    ]
    if referral_level == 0:
        parts.append(
            "Pertumbuhan anak tergolong baik. Lanjutkan pemberian makan bergizi "
            "dan datang kembali ke Posyandu bulan depan untuk penimbangan rutin."
        )
    elif referral_level == 1:
        parts.append(
            "Anak perlu pendampingan makan dan pemantauan lebih rapat. Kader akan "
            "membantu menyusun menu dan menimbang ulang dalam dua minggu."
        )
    elif referral_level == 2:
        parts.append(
            "Anak perlu diperiksa bidan/ahli gizi di Puskesmas. Bawa buku KIA dan "
            "hasil pengukuran ini."
        )
    else:
        parts.append(
            "Anak perlu segera diperiksa dokter. Datang ke Puskesmas atau rumah "
            "sakit hari ini, jangan menunggu jadwal Posyandu berikutnya."
        )
    if gaps:
        parts.append(
            "Catatan: " + "; ".join(gaps).rstrip(".") + "."
        )
    parts.append(
        "Hasil ini adalah rekomendasi pendukung keputusan, bukan diagnosis. "
        "Pemeriksaan dan keputusan akhir tetap oleh tenaga kesehatan."
    )
    return " ".join(parts)
